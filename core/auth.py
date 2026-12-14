"""Login sederhana berbasis st.secrets (tanpa password di dalam kode)."""
import hmac

import streamlit as st


def _users() -> dict:
    try:
        return dict(st.secrets["users"])
    except Exception:
        return {}


def _verify(username: str, password: str):
    user = _users().get(username)
    if not user:
        return None
    if hmac.compare_digest(str(user.get("password", "")), password):
        return {"username": username, "name": user.get("name", username), "role": user.get("role", "user")}
    return None


def current_user() -> dict | None:
    return st.session_state.get("user")


def is_admin() -> bool:
    u = current_user()
    return bool(u and u.get("role") == "admin")


def has_users() -> bool:
    return bool(_users())


def login(username: str, password: str) -> bool:
    """Simpan user ke session bila username & password cocok."""
    user = _verify(username, password)
    if user:
        st.session_state["user"] = user
    return bool(user)


def logout():
    st.session_state.pop("user", None)
    st.cache_data.clear()
    st.rerun()
