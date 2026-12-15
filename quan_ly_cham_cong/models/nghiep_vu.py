"""Các phép kiểm tra thuần Python, dùng chung cho model và kiểm thử."""

def khoang_ngay_hop_le(tu_ngay, den_ngay):
    return bool(tu_ngay and (not den_ngay or den_ngay >= tu_ngay))

def tinh_phut(gio_vao, gio_ra, bat_dau, ket_thuc):
    if not bat_dau or not ket_thuc:
        return (0.0, 0.0, 0.0, 0.0)
    vao = (gio_vao - bat_dau).total_seconds() / 60 if gio_vao else 0
    ra = (gio_ra - ket_thuc).total_seconds() / 60 if gio_ra else 0
    return tuple(round(x, 2) for x in (max(-vao, 0), max(vao, 0), max(-ra, 0), max(ra, 0)))


def cung_ngay_lam_viec(goc, vao, ra, ten_mui_gio='Asia/Ho_Chi_Minh'):
    import pytz
    if not all((goc, vao, ra)):
        return False
    tz = pytz.timezone(ten_mui_gio)
    def ngay(dt):
        return (dt if dt.tzinfo else pytz.utc.localize(dt)).astimezone(tz).date()
    return ngay(goc) == ngay(vao) == ngay(ra)
