"""Tab 'Input Form': satu sell-in dan/atau stok akhir per toko + SKU."""
from datetime import date

import pandas as pd
import streamlit as st

from core.database import upsert_sellin, upsert_stock
from core.snapshot import build_snapshot


def _reset():
    st.session_state["f_tambah"] = 0
    st.session_state["f_akhir"] = None


def render_form(mo: pd.DataFrame, ms: pd.DataFrame, stock: pd.DataFrame, user: str):
    if st.session_state.pop("_do_reset", False):   # reset aman: dilakukan sebelum widget dibuat
        _reset()

    c1, c2, c3 = st.columns(3)
    tgl = c1.date_input("Tanggal", date.today(), key="f_tgl", format="DD/MM/YYYY")
    acc = c2.selectbox("Nama Account", sorted(mo["account"].unique()), key="f_acc")
    outs = mo[mo["account"] == acc].sort_values("outlet")
    outlet_name = c3.selectbox("Nama Toko", outs["outlet"].tolist(), key="f_toko")
    orow = outs[outs["outlet"] == outlet_name].iloc[0]
    id_outlet = orow["id_outlet"]

    st_o = stock[stock["id_outlet"].astype(str) == id_outlet]
    skus = ms[ms["id_product"].isin(st_o["id_product"].unique())] if not st_o.empty else ms
    skus = skus.sort_values("product")
    d1, d2 = st.columns([2, 1])
    produk = d1.selectbox("Produk (SKU)", skus["product"].tolist(), key="f_sku")
    id_product = int(skus.loc[skus["product"] == produk, "id_product"].iloc[0])

    prev = st_o[(st_o["id_product"] == id_product) & (st_o["date"] < pd.Timestamp(tgl))].sort_values("date")
    awal = int(prev["total_stock"].iloc[-1]) if not prev.empty else 0
    d2.number_input("Stok Awal (stok hari sebelumnya)", value=awal, disabled=True, key=f"awal_{id_outlet}_{id_product}_{tgl}",
                    help="Otomatis dari snapshot stok terakhir sebelum tanggal ini.")

    e1, e2 = st.columns(2)
    tambah = e1.number_input("Stok Tambahan (Sell-in)", min_value=0, step=1, value=0, key="f_tambah")
    akhir = e2.number_input("Stok Produk Akhir (opsional)", min_value=0, step=1, value=None, placeholder="Contoh: 80", key="f_akhir",
                            help="Isi bila Anda juga ingin mencatat stok hari ini. Disimpan sebagai snapshot stok.")
    total = awal + tambah
    info = f"Total stok = **{total:,}** (awal {awal:,} + tambah {tambah:,})"
    if akhir is not None:
        info += f" · Stok keluar = **{max(0, total - akhir):,}**"
    st.caption(info)

    b1, b2, _ = st.columns([1, 1.4, 5])
    b1.button("Reset", on_click=_reset)
    if b2.button("💾 Simpan ke Supabase", type="primary"):
        if tambah == 0 and akhir is None:
            st.warning("Isi Stok Tambahan (sell-in) dan/atau Stok Produk Akhir.")
        else:
            errs = []
            if tambah > 0:
                _, e = upsert_sellin(pd.DataFrame({"date": [tgl], "id_outlet": [id_outlet], "id_product": [id_product],
                                                   "qty": [int(tambah)], "notes": [None]}), "manual", user)
                errs += e
            if akhir is not None:
                _, e = upsert_stock(build_snapshot(stock, orow, id_product, produk, tgl, int(akhir)))
                errs += e
            if errs:
                st.error("\n".join(errs))
            else:
                st.success("Data tersimpan. Stok keluar, SPD & DSI sudah diperbarui.")
                st.session_state["_do_reset"] = True
                st.rerun()
