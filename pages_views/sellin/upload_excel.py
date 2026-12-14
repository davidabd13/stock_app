"""Tab 'Upload Excel Sell-in': unduh template, validasi, lalu simpan."""
from datetime import date

import pandas as pd
import streamlit as st

from core.database import upsert_sellin
from core.exports import sellin_template
from core.validators import clean_sellin, read_any


def render_upload(mo: pd.DataFrame, ms: pd.DataFrame, sku_map: pd.DataFrame, user: str):
    st.markdown("**Langkah:** 1) unduh template → 2) isi nama toko (dropdown / ketik; ID outlet terisi otomatis) & kode SKU → 3) upload → 4) cek validasi → 5) simpan.")
    st.download_button("⬇️ Unduh Template Sell-in (+ Master Outlet & SKU)", sellin_template(mo, ms, sku_map), "Template_SellIn.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="dl_tpl")
    up = st.file_uploader("Upload file sell-in (.xlsx / .csv)", type=["xlsx", "csv"], key="si_up")
    if up:
        try:
            valid, rejected, warns = clean_sellin(read_any(up, "Template_SellIn"), mo, ms, sku_map)
        except Exception as e:  # noqa: BLE001
            valid, rejected, warns = None, None, [f"Gagal membaca file: {e}"]
        if valid is None:
            st.error(warns[0])
        else:
            for w in warns:
                st.warning(w)
            if not valid.empty:   # tanggal di luar kewajaran = kemungkinan salah format
                _d = pd.to_datetime(valid["date"])
                _odd = (_d > pd.Timestamp(date.today())) | (_d < pd.Timestamp(date.today()) - pd.Timedelta(days=31))
                if _odd.any():
                    st.warning(f"{int(_odd.sum())} baris bertanggal lebih dari 31 hari lalu atau di masa depan "
                               f"({_d[_odd].min():%d/%m/%Y} – {_d[_odd].max():%d/%m/%Y}). Pastikan tanggalnya benar sebelum disimpan.")
            m1, m2 = st.columns(2)
            m1.metric("Baris valid", len(valid))
            m2.metric("Baris ditolak", len(rejected))
            if not rejected.empty:
                st.error("Baris berikut ditolak (periksa penulisan nama toko / kode SKU):")
                st.dataframe(rejected, hide_index=True)
            if not valid.empty:
                pv = valid.merge(mo[["id_outlet", "outlet"]], on="id_outlet").merge(ms, on="id_product")
                pv["date"] = pv["date"].dt.strftime("%d/%m/%Y")
                st.dataframe(pv[["date", "outlet", "product", "qty", "notes"]], hide_index=True, height=260)
                if st.button("🚀 Simpan ke Database", type="primary", key="si_save_x"):
                    ok, errs = upsert_sellin(valid, "excel", user)
                    if errs:
                        st.error("\n".join(errs))
                    else:
                        st.success(f"{ok} baris tersimpan.")
                        st.rerun()
