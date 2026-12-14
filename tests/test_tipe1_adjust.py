"""Tes penyesuaian tipe 1. Jalankan:  python tests/test_tipe1_adjust.py   (atau: pytest tests)"""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.calculations import aggregate_pairs, build_flow  # noqa: E402


def stock(vals, account="NAGA", outlet="OT-1", product=1):
    """vals = [(tanggal, stok), ...]"""
    return pd.DataFrame([dict(date=d, id_outlet=outlet, id_product=product, total_stock=s, account=account,
                              outlet=f"TOKO {outlet}", product=f"SKU {product}") for d, s in vals])


def sellin(rows, outlet="OT-1", product=1):
    return pd.DataFrame([dict(date=d, id_outlet=outlet, id_product=product, qty=q) for d, q in rows])


def day(flow, d):
    return flow[flow["date"] == pd.Timestamp(d)].iloc[0]


def test_turun_lalu_naik_sebagian():           # 100 -> 60 -> 90
    f = build_flow(stock([("2026-11-01", 100), ("2026-11-02", 60), ("2026-11-03", 90)]), None)
    assert day(f, "2026-11-02").keluar_mentah == 40
    assert day(f, "2026-11-02").total_keluar == 10 and day(f, "2026-11-02").penyesuaian == 30
    assert day(f, "2026-11-03").naik_pulih == 30 and day(f, "2026-11-03").stok_naik_tanpa_sellin == 0


def test_naik_melebihi_stok_semula():          # 100 -> 60 -> 105
    f = build_flow(stock([("2026-11-01", 100), ("2026-11-02", 60), ("2026-11-03", 105)]), None)
    assert day(f, "2026-11-02").total_keluar == 0
    assert day(f, "2026-11-03").naik_pulih == 40 and day(f, "2026-11-03").stok_naik_tanpa_sellin == 5


def test_terbaru_dulu():                       # 100 -> 80 -> 60 -> 90 (naik 30 membatalkan 20 + 10)
    f = build_flow(stock([("2026-11-01", 100), ("2026-11-02", 80), ("2026-11-03", 60), ("2026-11-04", 90)]), None)
    assert day(f, "2026-11-03").total_keluar == 0
    assert day(f, "2026-11-02").total_keluar == 10


def test_lewat_jendela_7_hari():               # penurunan 8 hari sebelum naik -> tidak dibatalkan
    f = build_flow(stock([("2026-11-01", 100), ("2026-11-02", 60), ("2026-11-10", 90)]), None)
    assert day(f, "2026-11-02").total_keluar == 40
    assert day(f, "2026-11-10").stok_naik_tanpa_sellin == 30 and day(f, "2026-11-10").naik_pulih == 0


def test_tepat_7_hari_masih_dibatalkan():
    f = build_flow(stock([("2026-11-01", 100), ("2026-11-02", 60), ("2026-11-09", 90)]), None)
    assert day(f, "2026-11-02").total_keluar == 10


def test_ada_sellin_di_antara_menghentikan():  # sell-in masuk di snapshot 3 -> penurunan hari 2 tidak dibatalkan
    f = build_flow(stock([("2026-11-01", 100), ("2026-11-02", 60), ("2026-11-03", 110), ("2026-11-04", 130)]),
                   sellin([("2026-11-03", 50)]))
    assert day(f, "2026-11-02").total_keluar == 40
    assert day(f, "2026-11-04").stok_naik_tanpa_sellin == 20 and day(f, "2026-11-04").naik_pulih == 0


def test_sellin_di_snapshot_yang_naik_hitung_normal():   # naik 100 = sell-in 50 + 50 tak terjelaskan
    f = build_flow(stock([("2026-11-01", 100), ("2026-11-02", 60), ("2026-11-03", 160)]),
                   sellin([("2026-11-03", 50)]))
    assert day(f, "2026-11-02").total_keluar == 40
    assert day(f, "2026-11-03").stok_naik_tanpa_sellin == 50 and day(f, "2026-11-03").naik_pulih == 0


def test_toko_dc_tanpa_penyesuaian():          # HARI HARI = dc (default config)
    f = build_flow(stock([("2026-11-01", 100), ("2026-11-02", 60), ("2026-11-03", 90)], account="HARI HARI"), None)
    assert (f["tipe_po"] == "dc").all()
    assert day(f, "2026-11-02").total_keluar == 40 and day(f, "2026-11-03").stok_naik_tanpa_sellin == 30


def test_override_per_toko():
    s = stock([("2026-11-01", 100), ("2026-11-02", 60), ("2026-11-03", 90)], account="HARI HARI")
    assert day(build_flow(s, None, {"OT-1": "direct"}), "2026-11-02").total_keluar == 10
    s2 = stock([("2026-11-01", 100), ("2026-11-02", 60), ("2026-11-03", 90)])
    assert day(build_flow(s2, None, {"OT-1": "dc"}), "2026-11-02").total_keluar == 40


def test_pasangan_tidak_saling_memengaruhi():
    s = pd.concat([stock([("2026-11-01", 100), ("2026-11-02", 60)], product=1),
                   stock([("2026-11-01", 10), ("2026-11-02", 50)], product=2)])
    f = build_flow(s, None)
    p1 = f[f["id_product"] == 1]
    assert p1["total_keluar"].sum() == 40       # kenaikan SKU 2 tidak membatalkan SKU 1


def test_selisih_bersih_tidak_berubah():       # Awal + Sell-in - Akhir tetap sama
    s = stock([("2026-11-01", 100), ("2026-11-02", 60), ("2026-11-03", 105), ("2026-11-04", 70)])
    f = build_flow(s, None)
    assert (f["keluar_mentah"] - f["total_keluar"]).sum() == f["naik_pulih"].sum()   # yang dikurangi = yang dipakai
    net = (f["total_keluar"] - f["stok_naik_tanpa_sellin"]).sum()
    assert net == 100 - 70


def test_aggregate_membawa_kolom_baru():
    f = build_flow(stock([("2026-11-01", 100), ("2026-11-02", 60), ("2026-11-03", 90)]), None)
    p = aggregate_pairs(f, "2026-11-01", "2026-11-30")
    r = p.iloc[0]
    assert r.total_keluar == 10 and r.keluar_mentah == 40 and r.penyesuaian == 30 and r.naik_pulih == 30


if __name__ == "__main__":
    ok = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            ok += 1
            print("OK ", name)
    print(f"\n{ok} tes lulus")
