"""Konfigurasi & aturan bisnis. Ubah angka threshold di sini, tidak perlu menyentuh logika lain."""

APP_TITLE = "Stock Dashboard & Analysis"
HARI_BERJALAN_DEFAULT = 12     # pembagi SPD
DSI_CAP = 999                  # DSI untuk barang ada stok tapi tidak bergerak (SPD = 0)

# 22 kolom wajib file Upload Stock (urutan sama dengan CSV raw_oos)
REQUIRED_COLUMNS = [
    "week", "periode", "date", "user", "jabatan", "area", "area_fix",
    "dc_mm", "channel", "account", "id_outlet", "outlet", "ket_prioritas",
    "id_product", "product", "stock_pajang", "stock_gudang", "total_stock",
    "stock_kosong", "index_oos", "oos_reason", "skam",
]
INT_COLUMNS = ["periode", "id_product", "stock_pajang", "stock_gudang", "total_stock", "index_oos"]
TEXT_COLUMNS = [c for c in REQUIRED_COLUMNS if c not in INT_COLUMNS + ["date"]]

MASTER_OUTLET_COLUMNS = ["id_outlet", "outlet", "account", "channel", "area", "area_fix",
                         "ket_prioritas", "user", "jabatan", "skam"]

SELLIN_COLUMNS = ["date", "id_outlet", "id_product", "qty", "notes"]

# ---- Status PO ------------------------------------------------------------
STATUS_HIJAU = "Hijau - Push PO"
STATUS_KUNING = "Kuning - Normal"
STATUS_MERAH = "Merah - Manage PO"
STATUS_COLORS = {STATUS_HIJAU: "#10B981", STATUS_KUNING: "#F59E0B", STATUS_MERAH: "#EF4444"}

# (batas_hijau, batas_atas_kuning):
#   DSI < hijau -> Hijau | hijau <= DSI <= batas_atas -> Kuning | DSI > batas_atas -> Merah
# Status dihitung dari DSI yang dibulatkan 1 desimal (sama dengan angka yang tampil di layar),
# jadi tidak ada celah untuk nilai desimal (mis. 20,4) dan tidak ada kasus "20,0 hari" berstatus Merah.
DSI_RULES = {
    "HARI HARI": (20, 30),   # <20 Hijau, 20-30 Kuning, >30 Merah
    "TIP TOP": (14, 20),     # <14 Hijau, 14-20 Kuning, >20 Merah
    "NAGA": (14, 20),
}
DEFAULT_RULE = (14, 20)   # account di luar daftar di atas

# ---- Tipe PO per toko -----------------------------------------------------
# direct : PO langsung ke toko -> dihitung dengan sell-in + PENYESUAIAN (lihat calculations.py)
# dc     : PO ke DC (tidak ada sell-in per toko) -> aturan khusus menyusul; sementara tanpa penyesuaian
TIPE_DIRECT = "direct"
TIPE_DC = "dc"
TIPE_DEFAULT = TIPE_DIRECT
TIPE_PER_ACCOUNT = {"HARI HARI": TIPE_DC}   # default per account; bisa ditimpa per toko lewat tabel outlet_tipe

# Penyesuaian tipe 1: kenaikan stok TANPA sell-in membatalkan penurunan stok (yang sempat dihitung
# sebagai penjualan) sampai maksimal sekian hari ke belakang, selama tidak ada sell-in di antaranya.
JENDELA_ADJUST_HARI = 7
