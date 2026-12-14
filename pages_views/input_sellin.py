"""Halaman Input & Update Stok. Isi tiap bagian ada di pages_views/sellin/."""
import streamlit as st

from core.auth import current_user
from core.database import load_master_outlet, load_master_sku, load_sellin, load_sku_principle, load_stock
from pages_views.sellin.bulk import render_bulk
from pages_views.sellin.form import render_form
from pages_views.sellin.riwayat import render_riwayat
from pages_views.sellin.upload_excel import render_upload
from ui.render import card_title

user = current_user()["username"]
mo, ms, stock, sellin = load_master_outlet(), load_master_sku(), load_stock(), load_sellin()
sku_map = load_sku_principle()   # kode principle -> id_product (kosong = mode lama)
if mo.empty or ms.empty:
    st.warning("Master outlet / SKU masih kosong. Upload data stok dulu di menu Upload Stock (Admin).")
    st.stop()

with st.container(key="card-form"):
    card_title("Form Update & Input Stok Produk", "Data yang diinput langsung tersimpan otomatis ke Supabase.")
    t_form, t_excel, t_bulk = st.tabs(["✍️ Input Form", "📁 Upload Excel Sell-in", "🗂️ Input Semua SKU (per Toko)"])
    with t_form:
        render_form(mo, ms, stock, user)
    with t_excel:
        render_upload(mo, ms, sku_map, user)
    with t_bulk:
        render_bulk(mo, ms, stock, sellin, user)

render_riwayat(mo, ms, stock, sellin)
