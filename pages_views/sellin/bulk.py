"""Tab 'Input Semua SKU (per Toko)': isi sell-in banyak SKU sekaligus."""
from datetime import date

import pandas as pd
import streamlit as st

from core.database import upsert_sellin


def render_bulk(mo: pd.DataFrame, ms: pd.DataFrame, stock: pd.DataFrame, sellin: pd.DataFrame, user: str):
    k1, k2, k3 = st.columns(3)
    b_tgl = k1.date_input("Tanggal sell-in", date.today(), key="b_tgl", format="DD/MM/YYYY")
    b_acc = k2.selectbox("Account", sorted(mo["account"].unique()), key="b_acc")
    b_outs = mo[mo["account"] == b_acc].sort_values("outlet")
    b_name = k3.selectbox("Toko", b_outs["outlet"].tolist(), key="b_toko")
    b_id = b_outs.loc[b_outs["outlet"] == b_name, "id_outlet"].iloc[0]
    st_b = stock[stock["id_outlet"].astype(str) == b_id]
    sk_b = (ms[ms["id_product"].isin(st_b["id_product"].unique())] if not st_b.empty else ms)
    last = st_b.sort_values("date").groupby("id_product")["total_stock"].last() if not st_b.empty else pd.Series(dtype=float)
    exist = (sellin[(sellin["id_outlet"].astype(str) == b_id) & (sellin["date"] == pd.Timestamp(b_tgl))]
             .set_index("id_product")["qty"] if not sellin.empty else pd.Series(dtype=int))
    grid = pd.DataFrame({"id_product": sk_b["id_product"].values, "Produk": sk_b["product"].values,
                         "Stok Terakhir": sk_b["id_product"].map(last).fillna(0).astype(int).values,
                         "Sell-in (pcs)": sk_b["id_product"].map(exist).fillna(0).astype(int).values}
                        ).sort_values("Produk").reset_index(drop=True)
    ed = st.data_editor(grid, hide_index=True, key=f"bulk_{b_id}_{b_tgl}", height=min(400, 38 * (len(grid) + 1)),
                        disabled=["id_product", "Produk", "Stok Terakhir"],
                        column_config={"Sell-in (pcs)": st.column_config.NumberColumn(min_value=0, step=1, format="%d"),
                                       "id_product": st.column_config.NumberColumn("ID", format="%d")})
    todo = ed[ed["Sell-in (pcs)"] > 0]
    st.caption(f"{len(todo)} SKU · total {int(todo['Sell-in (pcs)'].sum()):,} pcs. Baris 0 diabaikan; simpan ulang menimpa qty lama.")
    if st.button("💾 Simpan Sell-in", type="primary", disabled=todo.empty, key="bulk_save"):
        ok, errs = upsert_sellin(pd.DataFrame({"date": b_tgl, "id_outlet": b_id, "id_product": todo["id_product"].astype(int),
                                               "qty": todo["Sell-in (pcs)"].astype(int), "notes": None}), "manual", user)
        if errs:
            st.error("\n".join(errs))
        else:
            st.success(f"{ok} baris tersimpan.")
            st.rerun()
