"""Tampilan form login (pengecekan user ada di core/auth.py)."""
import streamlit as st

from core.auth import current_user, has_users, login
from ui.render import html


def login_screen() -> bool:
    """Tampilkan form login. Return True bila sudah login."""
    if current_user():
        return True

    html("login_header.html")
    _, mid, _ = st.columns([1, 1.4, 1])
    with mid:
        if not has_users():
            st.error("Belum ada user di secrets. Isi bagian [users.*] di .streamlit/secrets.toml.")
            return False
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            ok = st.form_submit_button("Masuk", type="primary")
        if ok:
            if login(username.strip(), password):
                st.rerun()
            st.error("Username atau password salah.")
    return False
