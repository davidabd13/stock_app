-- =====================================================================
-- SETELAN TIPE PO PER TOKO  (opsional - aman dijalankan berulang)
-- Supabase > SQL Editor > New query > paste semua > Run
--
-- Tanpa tabel ini aplikasi tetap jalan memakai default per account di core/config.py:
--   HARI HARI = 'dc'   |  account lain = 'direct'
-- Isi tabel ini hanya untuk toko yang menyimpang dari default account-nya.
--   direct = PO langsung ke toko  -> dihitung dengan sell-in + penyesuaian (tipe 1)
--   dc     = PO ke DC             -> tanpa penyesuaian (aturan tipe 2 menyusul)
-- =====================================================================
create table if not exists public.outlet_tipe (
    id_outlet  varchar(100) primary key,
    tipe_po    varchar(10)  not null check (tipe_po in ('direct', 'dc')),
    updated_at timestamptz  not null default now()
);

alter table public.outlet_tipe enable row level security;   -- tanpa policy = key publik terkunci
grant all on public.outlet_tipe to service_role;

-- Contoh isi (hapus tanda -- untuk memakai):
-- insert into public.outlet_tipe (id_outlet, tipe_po) values ('OT-04272', 'direct')
-- on conflict (id_outlet) do update set tipe_po = excluded.tipe_po, updated_at = now();

-- Cek hasil: tipe tiap toko = setelan di tabel ini, jika tidak ada = default account (config.py)
-- select * from public.outlet_tipe order by id_outlet;

-- Bila aplikasi belum mengenali tabel baru:
-- notify pgrst, 'reload schema';
