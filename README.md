# Stock Dashboard & Analysis (Streamlit + Supabase)

## Struktur
```
app.py                    entry point + navigasi + login
core/                     logika (tanpa HTML)
  config.py               threshold DSI, kolom wajib, status
  auth.py                 cek user & sesi login (user dari st.secrets)
  database.py             semua akses Supabase (+ pagination)
  calculations.py         Total Keluar, SPD, DSI, Status PO
  validators.py           validasi file upload stok & sell-in
  exports.py              Excel berwarna + template sell-in
  service.py              loader ter-cache
  snapshot.py             baris stok dari input 'Stok Akhir'
  ppt_export.py           Export PPT Dashboard
  formatting.py           format angka gaya Indonesia
pages_views/              5 halaman (dashboard, input_sellin, report, mtd, upload_stock)
  sellin/                 isi halaman input_sellin (form, upload_excel, bulk, riwayat)
ui/
  templates/*.html        markup HTML (Jinja2)
  static/style.css        CSS
  render.py, filters.py   jembatan ke Streamlit
  login.py                form login
sql/schema.sql            query Postgres/Supabase
sql/sku_principle.sql     master kode SKU principle
sql/outlet_tipe.sql       (opsional) setelan tipe PO per toko
tests/                    tes logika penyesuaian tipe 1 + tes buka semua halaman dengan data tiruan
                          (pip install -r requirements-dev.txt, lalu python -m pytest)
.streamlit/               config.toml + secrets.toml.example
```

## Langkah mulai
1. Supabase → SQL Editor → jalankan `sql/schema.sql`.
2. Salin `.streamlit/secrets.toml.example` → `.streamlit/secrets.toml`, isi URL, **service_role key**, dan user/password.
3. `pip install -r requirements.txt`
4. `streamlit run app.py`
5. Login admin → menu **Upload Stock** → upload CSV raw_oos.
6. Supabase → SQL Editor → jalankan `sql/sku_principle.sql` (master kode SKU principle → id_product). Cek 3 query di bagian bawah file itu.
7. Mulai input sell-in di menu **Input Sell-in**. Template sell-in memakai **nama toko** (`outlet`, dropdown/bisa diketik) dan `kode_sku` (kode principle); kolom `id_outlet` terisi otomatis dari nama toko, dan sistem menerjemahkan `kode_sku` ke `id_product` saat upload. Bila ada nama toko kembar, isi `id_outlet` manual.
8. (Opsional) Supabase → SQL Editor → jalankan `sql/outlet_tipe.sql` bila ada toko yang tipe PO-nya menyimpang dari default account (default di `core/config.py`: HARI HARI = `dc`, lainnya = `direct`).
9. Di tampilan mobile, menu pindah halaman tersedia sebagai dropdown di bawah header.

## Rumus
- Keluar mentah (per interval dua snapshot stok) = Stok sebelumnya + Sell-in − Stok berikutnya (min 0)
- **Penyesuaian tipe 1 (PO direct to store)**: stok naik melebihi sell-in dan tanpa sell-in di snapshot itu dianggap barang terselip yang ketemu → membatalkan penurunan stok sebelumnya (terbaru dulu), maksimal `JENDELA_ADJUST_HARI` (7) hari ke belakang dan berhenti di snapshot yang ada sell-in-nya. Sisa kenaikan yang tidak terpakai tetap dikecualikan (kolom "naik tanpa sell-in"). Toko tipe `dc` (Hari Hari) belum memakai penyesuaian; aturan tipe 2 menyusul.
- Total Keluar = Keluar mentah setelah penyesuaian (angka mentah & penyesuaian ada di export Excel)
- SPD = Total Keluar / 12 hari (bisa diubah di filter)
- DSI = Stok Akhir / SPD (stok 0 → 0; ada stok tapi SPD 0 → 999)
- Status: HARI HARI <20 Hijau, 20–30 Kuning, >30 Merah · TIP TOP & NAGA <14 Hijau, 14–20 Kuning, >20 Merah (DSI dibulatkan 1 desimal; ubah di core/config.py)
