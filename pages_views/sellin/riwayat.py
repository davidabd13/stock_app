"""Kartu riwayat stok, export, dan hapus data sell-in."""
import pandas as pd
import streamlit as st

from core.calculations import KEY, aggregate_pairs, assign_sellin, compute_metrics
from core.config import HARI_BERJALAN_DEFAULT, STATUS_KUNING
from core.database import delete_sellin
from core.exports import summary_table, to_excel
from core.service import load_flow
from ui.filters import mtd_range
from ui.render import card_title, table


def render_riwayat(mo: pd.DataFrame, ms: pd.DataFrame, stock: pd.DataFrame, sellin: pd.DataFrame):
    flow = load_flow()
    with st.container(key="card-hist"):
        h1, h2 = st.columns([3, 1.4], vertical_alignment="center")
        with h1:
            card_title("Riwayat Catatan Stok & Sinkronisasi Supabase", "Stok awal = snapshot sebelumnya · Keluar = Awal + Tambah − Akhir")
        q = h2.text_input("Cari", placeholder="Cari Toko atau Produk...", label_visibility="collapsed", key="h_q")
        only_si = st.checkbox("Hanya baris yang ada sell-in", key="h_only")
        if flow.empty:
            st.info("Belum ada data.")
        else:
            lo, hi = mtd_range(flow)
            pairs_all = compute_metrics(aggregate_pairs(flow, lo, hi), HARI_BERJALAN_DEFAULT)[KEY + ["status_po"]]
            v = flow.merge(pairs_all, on=KEY, how="left")
            if only_si:
                v = v[v["sell_in"] > 0]
            if q:
                v = v[v["outlet"].str.contains(q, case=False, na=False) | v["product"].str.contains(q, case=False, na=False)]
            v = v.sort_values(["date", "account", "outlet"], ascending=[False, True, True]).head(300).copy()
            v["tgl"] = v["date"].dt.strftime("%d/%m/%Y")
            v["awal"] = v["stok_awal"].fillna(v["total_stock"])
            v["total"] = v["awal"] + v["sell_in"]
            v["status_po"] = v["status_po"].fillna(STATUS_KUNING)
            table(v, [("tgl", "TANGGAL", "text"), ("account", "ACCOUNT", "account"), ("outlet", "TOKO", "text"),
                      ("product", "PRODUK", "text"), ("awal", "AWAL", "int"), ("sell_in", "TAMBAH", "int", "blue"),
                      ("total", "TOTAL", "int", "bold"), ("total_stock", "AKHIR", "int"), ("total_keluar", "KELUAR", "int", "red"),
                      ("status_po", "STATUS PO", "status")], max_rows=300,
                  note="300 baris terbaru. Status PO berdasarkan DSI periode MTD.")

            pairs_x = compute_metrics(aggregate_pairs(flow, flow["date"].min(), flow["date"].max()), HARI_BERJALAN_DEFAULT)
            a = assign_sellin(sellin, stock) if not sellin.empty else pd.DataFrame()
            sheets = {"Stok Terupdate": summary_table(pairs_x)}
            if not a.empty:
                a = a.merge(mo[["id_outlet", "outlet", "account"]], on="id_outlet", how="left").merge(ms, on="id_product", how="left")
                sheets["Riwayat Sell-in"] = pd.DataFrame({
                    "Tanggal": a["date"].dt.strftime("%d/%m/%Y"), "Account": a["account"], "Toko": a["outlet"],
                    "Produk": a["product"], "Sell-in": a["qty"], "Sumber": a["source"], "Oleh": a["created_by"]})
            st.download_button("📥 Export Riwayat + Stok Terupdate (.xlsx)", to_excel(sheets), "SellIn_Stok_Terupdate.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary", key="hist_dl")

            with st.expander("🗑️ Kelola / hapus data sell-in"):
                if sellin.empty:
                    st.caption("Belum ada sell-in.")
                else:
                    s = sellin.merge(mo[["id_outlet", "outlet", "account"]], on="id_outlet", how="left").merge(ms, on="id_product", how="left")
                    s = s.sort_values("date", ascending=False).head(200)
                    grid = pd.DataFrame({"Hapus": False, "id": s["id"], "Tanggal": s["date"].dt.strftime("%d/%m/%Y"),
                                         "Account": s["account"], "Toko": s["outlet"], "Produk": s["product"], "Sell-in": s["qty"],
                                         "Sumber": s["source"]})
                    ed = st.data_editor(grid, hide_index=True, key="del_ed", height=300,
                                        disabled=[c for c in grid.columns if c != "Hapus"], column_config={"id": None})
                    sel = ed[ed["Hapus"]]
                    if st.button(f"Hapus {len(sel)} baris terpilih", disabled=sel.empty, key="del_btn"):
                        delete_sellin(sel["id"].tolist())
                        st.rerun()
