"""
Logika bisnis murni (tanpa Streamlit/Supabase) supaya mudah dites.

Aturan:
  Keluar mentah = Stok hari sebelumnya + Sell-in - Stok hari ini          (minimal 0)
  Penyesuaian (toko tipe "direct"): stok naik TANPA sell-in dianggap barang terselip yang ketemu,
      sehingga membatalkan penurunan stok sebelumnya (terbaru dulu) maksimal JENDELA_ADJUST_HARI
      hari ke belakang. Berhenti di snapshot yang ada sell-in-nya. Jika di snapshot yang naik itu
      ada sell-in, hitung normal (tanpa penyesuaian).
  Total Keluar  = Keluar mentah setelah penyesuaian
  SPD           = Total Keluar / hari berjalan (default 12)
  DSI           = Stok Akhir / SPD
"""
import numpy as np
import pandas as pd

from core.config import (DEFAULT_RULE, DSI_CAP, DSI_RULES, JENDELA_ADJUST_HARI, STATUS_HIJAU,
                         STATUS_KUNING, STATUS_MERAH, TIPE_DC, TIPE_DEFAULT, TIPE_DIRECT,
                         TIPE_PER_ACCOUNT)

KEY = ["id_outlet", "id_product"]


def _prep_stock(stock: pd.DataFrame) -> pd.DataFrame:
    df = stock.copy()
    df["date"] = pd.to_datetime(df["date"]).astype("datetime64[ns]")
    df["id_outlet"] = df["id_outlet"].astype(str)
    df["id_product"] = df["id_product"].astype(int)
    df["total_stock"] = pd.to_numeric(df["total_stock"], errors="coerce").fillna(0)
    return df.sort_values(KEY + ["date"]).reset_index(drop=True)


def assign_sellin(sellin: pd.DataFrame, stock: pd.DataFrame) -> pd.DataFrame:
    """Setiap sell-in dikaitkan ke snapshot stok PERTAMA pada/ setelah tanggal sell-in
    (per outlet+SKU). Kolom baru `snap_date`; NaT = belum ada stok pembanding (pending)."""
    s = sellin.copy()
    if s.empty:
        s["snap_date"] = pd.NaT
        return s
    s["date"] = pd.to_datetime(s["date"]).astype("datetime64[ns]")
    s["id_outlet"] = s["id_outlet"].astype(str)
    s["id_product"] = s["id_product"].astype(int)
    snaps = _prep_stock(stock)[KEY + ["date"]].drop_duplicates()
    right = snaps.rename(columns={"date": "snap_date"})
    right["date"] = right["snap_date"]
    out = pd.merge_asof(s.sort_values("date"), right.sort_values("date"),
                        on="date", by=KEY, direction="forward")
    return out


def resolve_tipe(df: pd.DataFrame, override: dict | None = None) -> pd.Series:
    """Tipe PO tiap baris: default per account (config), ditimpa setelan per toko (tabel outlet_tipe)."""
    if "account" in df.columns:
        acc = df["account"].astype(str).str.strip().str.upper()
        tipe = acc.map(TIPE_PER_ACCOUNT).fillna(TIPE_DEFAULT)
    else:
        tipe = pd.Series(TIPE_DEFAULT, index=df.index)
    if override:
        o = df["id_outlet"].map(override)
        tipe = o.where(o.isin([TIPE_DIRECT, TIPE_DC]), tipe)
    return tipe


def _apply_adjustment(df: pd.DataFrame, naik_total: pd.Series, window_days: int) -> pd.DataFrame:
    """Batalkan penurunan stok yang 'pulih' lewat kenaikan tanpa sell-in (hanya toko tipe direct).

    Untuk tiap snapshot i yang stoknya naik melebihi sell-in DAN tanpa sell-in di snapshot itu:
    telusuri snapshot sebelumnya (terbaru dulu) dalam `window_days` hari, berhenti bila bertemu
    snapshot ber-sell-in; kurangi Stok Keluar-nya sebesar kenaikan yang tersedia.
    """
    keluar_mentah = df["keluar_mentah"].to_numpy(float)
    keluar = keluar_mentah.copy()
    naik = naik_total.to_numpy(float)
    sell_in = df["sell_in"].to_numpy(float)
    boleh = (df["tipe_po"] == TIPE_DIRECT).to_numpy()
    dates = df["date"].to_numpy("datetime64[D]")
    gid = df.groupby(KEY, sort=False).ngroup().to_numpy()
    pulih = np.zeros(len(df))

    for i in np.flatnonzero(boleh & (naik > 0) & (sell_in == 0)):
        sisa = naik[i]
        j = i - 1
        while j >= 0 and sisa > 0 and gid[j] == gid[i]:
            if (dates[i] - dates[j]).astype(int) > window_days or sell_in[j] > 0:
                break
            ambil = min(keluar[j], sisa)
            if ambil > 0:
                keluar[j] -= ambil
                sisa -= ambil
                pulih[i] += ambil
            j -= 1

    df["total_keluar"] = keluar
    df["penyesuaian"] = keluar_mentah - keluar            # pengurang di baris penurunan
    df["naik_pulih"] = pulih                              # kenaikan yang dipakai membatalkan
    df["stok_naik_tanpa_sellin"] = naik - pulih           # sisa kenaikan yang belum terjelaskan
    return df


def build_flow(stock: pd.DataFrame, sellin: pd.DataFrame, tipe_override: dict | None = None,
               window_days: int = JENDELA_ADJUST_HARI) -> pd.DataFrame:
    """Hitung pergerakan per snapshot (tanggal x outlet x SKU)."""
    df = _prep_stock(stock)
    grp = df.groupby(KEY)
    df["stok_awal"] = grp["total_stock"].shift()          # stok snapshot sebelumnya
    df["tgl_sebelumnya"] = grp["date"].shift()

    if sellin is None or sellin.empty:
        df["sell_in"] = 0
    else:
        a = assign_sellin(sellin, df).dropna(subset=["snap_date"])
        agg = (a.groupby(KEY + ["snap_date"], as_index=False)["qty"].sum()
                 .rename(columns={"qty": "sell_in", "snap_date": "date"}))
        df = df.merge(agg, on=KEY + ["date"], how="left")
    df["sell_in"] = df["sell_in"].fillna(0)

    has_prev = df["stok_awal"].notna()
    selisih = df["stok_awal"] + df["sell_in"] - df["total_stock"]
    df["keluar_mentah"] = selisih.clip(lower=0).where(has_prev, 0)
    # stok naik lebih dari sell-in tercatat (sebelum penyesuaian)
    naik_total = (-selisih).clip(lower=0).where(has_prev, 0)
    df["tipe_po"] = resolve_tipe(df, tipe_override)
    return _apply_adjustment(df.reset_index(drop=True), naik_total.reset_index(drop=True), window_days)


def aggregate_pairs(flow: pd.DataFrame, start, end) -> pd.DataFrame:
    """Ringkas per outlet x SKU untuk rentang tanggal [start, end]."""
    f = flow[(flow["date"] >= pd.Timestamp(start)) & (flow["date"] <= pd.Timestamp(end))]
    if f.empty:
        return pd.DataFrame()
    f = f.sort_values(KEY + ["date"])
    first = lambda s: s.iloc[0]  # noqa: E731  (groupby.first() melewati NaN, ini tidak)
    p = f.groupby(KEY).agg(
        account=("account", "last"), outlet=("outlet", "last"), product=("product", "last"),
        _awal=("stok_awal", first), _first_stock=("total_stock", first),
        stok_tambahan=("sell_in", "sum"), stok_akhir=("total_stock", "last"),
        total_keluar=("total_keluar", "sum"),
        keluar_mentah=("keluar_mentah", "sum"),
        penyesuaian=("penyesuaian", "sum"),
        naik_pulih=("naik_pulih", "sum"),
        stok_naik_tanpa_sellin=("stok_naik_tanpa_sellin", "sum"),
        tipe_po=("tipe_po", "last"),
        update_terakhir=("date", "max"),
    ).reset_index()
    p["stok_awal"] = p["_awal"].fillna(p["_first_stock"])
    return p.drop(columns=["_awal", "_first_stock"])


def _status(account: pd.Series, dsi: pd.Series) -> pd.Series:
    rules = account.astype(str).str.strip().str.upper().map(lambda a: DSI_RULES.get(a, DEFAULT_RULE))
    hijau = rules.map(lambda r: r[0])
    batas_atas = rules.map(lambda r: r[1])
    d = dsi.round(1)   # samakan dengan angka DSI yang ditampilkan (1 desimal)
    return pd.Series(np.select([d < hijau, d <= batas_atas], [STATUS_HIJAU, STATUS_KUNING],
                               default=STATUS_MERAH), index=dsi.index)


def compute_metrics(df: pd.DataFrame, hari: int) -> pd.DataFrame:
    """Tambahkan SPD, DSI, dan Status PO ke tabel yang punya stok_akhir & total_keluar."""
    d = df.copy()
    d["spd"] = d["total_keluar"] / hari
    dsi = (d["stok_akhir"] / d["spd"].where(d["spd"] > 0)).fillna(DSI_CAP)
    d["dsi"] = dsi.where(d["stok_akhir"] > 0, 0.0).clip(upper=DSI_CAP)   # stok 0 -> DSI 0
    d["status_po"] = _status(d["account"], d["dsi"]) if "account" in d.columns else ""
    return d


def rollup(pairs: pd.DataFrame, by: list[str], hari: int) -> pd.DataFrame:
    """Gabungkan hasil per outlet x SKU ke level lain (account / toko / produk) lalu hitung ulang SPD & DSI."""
    if pairs.empty:
        return pairs
    cols = ["stok_awal", "stok_tambahan", "stok_akhir", "total_keluar"]
    r = pairs.groupby(by, as_index=False)[cols].sum()
    return compute_metrics(r, hari)
