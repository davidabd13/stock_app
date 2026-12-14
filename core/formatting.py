"""Format angka gaya Indonesia, dipakai bersama oleh halaman, template, dan PPT."""


def angka(v) -> str:
    """1234567.8 -> '1.234.568'"""
    return f"{int(round(float(v))):,}".replace(",", ".")
