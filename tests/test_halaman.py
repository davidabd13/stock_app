"""Buka semua halaman dengan Supabase tiruan (tanpa koneksi & tanpa secrets).  Jalankan: python -m pytest"""
import os
import sys
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import core.database as db  # noqa: E402
from core.config import REQUIRED_COLUMNS  # noqa: E402

HALAMAN = ["dashboard", "input_sellin", "report", "mtd", "upload_stock"]


class FakeQuery:
    """Meniru rantai query supabase-py yang dipakai aplikasi."""

    def __init__(self, client, table):
        self.client, self.table, self.rows = client, table, list(client.tables.get(table, []))

    def select(self, *_):
        return self

    def order(self, col, desc=False):
        self.rows.sort(key=lambda r: r[col], reverse=desc)
        return self

    def range(self, a, b):
        self.rows = self.rows[a:b + 1]
        return self

    def limit(self, n):
        self.batas = n
        return self

    def eq(self, col, v):
        self.rows = [r for r in self.rows if r[col] == v]
        return self

    def gte(self, col, v):
        self.rows = [r for r in self.rows if r[col] >= v]
        return self

    def lte(self, col, v):
        self.rows = [r for r in self.rows if r[col] <= v]
        return self

    def upsert(self, recs, on_conflict=None):
        self.client.upserts.append((self.table, recs))
        return self

    def execute(self):
        self.data = self.rows[:getattr(self, "batas", None)]
        return self


class FakeClient:
    def __init__(self):
        stok = []
        # account BARU sengaja tidak ada di config: harus tetap muncul di semua filter
        for acc, oid in [("NAGA", "OT-1"), ("HARI HARI", "OT-2"), ("BARU", "OT-3")]:
            for pid in (1, 2):
                for tgl, qty in [("2026-11-01", 100), ("2026-11-02", 60), ("2026-11-03", 90), ("2026-11-04", 70)]:
                    r = dict.fromkeys(REQUIRED_COLUMNS, "x")
                    r.update(date=tgl, account=acc, id_outlet=oid, outlet=f"Toko {oid}", id_product=pid,
                             product=f"Produk {pid}", periode=1, total_stock=qty, stock_pajang=qty, stock_gudang=0)
                    stok.append(r)
        self.upserts = []
        self.tables = {
            "raw_stock_oos": stok,
            "master_outlet": list({r["id_outlet"]: r for r in stok}.values()),
            "master_sku": [{"id_product": p, "product": f"Produk {p}"} for p in (1, 2)],
            "sell_in": [{"id": 1, "date": "2026-11-04", "id_outlet": "OT-1", "id_product": 1, "qty": 10, "notes": None,
                         "source": "manual", "created_by": "tes", "created_at": "2026-11-04"}],
        }

    def table(self, name):
        return FakeQuery(self, name)


@pytest.fixture
def client(monkeypatch):
    c = FakeClient()
    monkeypatch.setattr(db, "get_client", lambda: c)
    monkeypatch.chdir(ROOT)
    st.cache_data.clear()
    yield c
    st.cache_data.clear()


def buka(halaman, role="admin"):
    at = AppTest.from_file(os.path.join(ROOT, "pages_views", f"{halaman}.py"), default_timeout=60)
    at.session_state["user"] = {"username": "tes", "name": "Tes", "role": role}
    return at.run()


def tombol(at, label):
    return next(b for b in at.button if b.label == label)


@pytest.mark.parametrize("halaman", HALAMAN)
def test_halaman_terbuka_tanpa_error(client, halaman):
    at = buka(halaman)
    assert not at.exception, at.exception[0].message


def test_detail_harian_membawa_kolom_penyesuaian(client, monkeypatch):
    import core.exports as ex
    sheets, asli = {}, ex.to_excel
    monkeypatch.setattr(ex, "to_excel", lambda s: sheets.update(s) or asli(s))
    assert not buka("dashboard").exception
    d = sheets["Detail Harian"]
    assert {"Keluar Mentah", "Penyesuaian", "Stok Keluar"} <= set(d.columns)
    assert (d["Keluar Mentah"] - d["Penyesuaian"] == d["Stok Keluar"]).all()
    assert d["Penyesuaian"].sum() > 0


def test_upload_stock_ditolak_untuk_non_admin(client):
    at = buka("upload_stock", role="user")
    assert at.error and not at.button


def test_filter_account_upload_stock_mengikuti_data(client):
    opsi = next(s for s in buka("upload_stock").selectbox if s.label == "Account").options
    assert opsi == ["Semua", "BARU", "HARI HARI", "NAGA"]


def test_lihat_data_stok_terfilter(client):
    at = buka("upload_stock")
    next(s for s in at.selectbox if s.label == "Account").select("NAGA")
    at.date_input(key="v_rng").set_value((pd.Timestamp("2026-11-02").date(), pd.Timestamp("2026-11-03").date()))
    tombol(at, "🔄 Tampilkan Data").click().run()
    assert not at.exception
    assert len(at.dataframe[0].value) == 4 and set(at.dataframe[0].value["account"]) == {"NAGA"}


def test_form_sellin_menyimpan_sellin_dan_stok(client):
    at = buka("input_sellin")
    at.number_input(key="f_tambah").set_value(5)
    at.number_input(key="f_akhir").set_value(80)
    tombol(at, "💾 Simpan ke Supabase").click().run()
    assert not at.exception
    data = {t: r for t, r in client.upserts}
    assert data["sell_in"][0]["qty"] == 5 and data["sell_in"][0]["created_by"] == "tes"
    assert data["raw_stock_oos"][0]["total_stock"] == 80
    assert at.session_state["f_tambah"] == 0 and at.session_state["f_akhir"] is None   # form ter-reset


def test_tombol_reset_form(client):
    at = buka("input_sellin")
    at.number_input(key="f_tambah").set_value(5).run()
    tombol(at, "Reset").click().run()
    assert at.number_input(key="f_tambah").value == 0 and not client.upserts


def test_login_lalu_dashboard(client):
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=60)
    at.secrets["users"] = {"admin": {"name": "Admin", "password": "rahasia-tes", "role": "admin"}}
    at.run()
    at.text_input[0].input("admin")
    at.text_input[1].input("salah")
    tombol(at, "Masuk").click().run()
    assert at.error[0].value == "Username atau password salah."
    at.text_input[1].input("rahasia-tes")
    tombol(at, "Masuk").click().run()
    assert not at.exception and at.session_state["user"]["role"] == "admin"
