"""Chuẩn bị dữ liệu: chạy migration, tạo tài khoản demo, nạp nhân viên DEMO (một lần).

Chạy:  python -m backend.khoi_tao [--khong-demo]
Đổi mật khẩu một tài khoản (hỏi mật khẩu mới, không hiện khi gõ):  python -m backend.khoi_tao --dat-mat-khau quantri
Chạy lại nhiều lần không sao: việc đã làm thì bỏ qua.
"""
import argparse
import logging
import logging.handlers
import sys

from .bao_mat import QuanLyPhien
from .cau_hinh import CauHinh

TAI_KHOAN_DEMO = [('quantri', 'quantri123', 'quan_tri', 'Quản trị (DEMO)'),
                  ('baove', 'baove123', 'bao_ve', 'Bảo vệ (DEMO)')]


def cai_log(ch: CauHinh):
    ch.thu_muc_log.mkdir(parents=True, exist_ok=True)
    goc = logging.getLogger()
    if getattr(goc, '_facegreet', False):
        return
    goc.setLevel(ch.muc_log)
    dinh_dang = logging.Formatter('%(asctime)s %(levelname)s %(name)s: %(message)s', '%Y-%m-%d %H:%M:%S')
    file = logging.handlers.RotatingFileHandler(ch.thu_muc_log / 'facegreet.log', maxBytes=2_000_000,
                                                backupCount=3, encoding='utf-8')
    file.setFormatter(dinh_dang)
    man_hinh = logging.StreamHandler(sys.stdout)
    man_hinh.setFormatter(dinh_dang)
    goc.addHandler(file)
    goc.addHandler(man_hinh)
    goc._facegreet = True
    for ten in ('uvicorn.access',):
        logging.getLogger(ten).setLevel(logging.WARNING)


def tao_tai_khoan_demo(csdl, ch):
    phien = QuanLyPhien(csdl, ch)
    return [ten for ten, mk, vai, ho_ten in TAI_KHOAN_DEMO if phien.tao_tai_khoan(ten, mk, vai, ho_ten)]


def nap_nhan_vien_demo(dv):
    """Tạo 3 nhân viên DEMO từ ảnh mặt tổng hợp, đăng ký đủ 5 góc qua đúng quy trình đăng ký thật."""
    from . import camera_gia
    from .dich_vu import GOC_CHUP
    with dv.csdl.ket_noi() as kn:
        if kn.execute("SELECT 1 FROM cai_dat WHERE khoa = 'da_nap_demo'").fetchone():
            return 0
    dv.nd.nap()
    dv.nd.can_san_sang()
    so = 0
    for ma, tt in camera_gia.NGUOI_MAU.items():
        with dv.csdl.ket_noi() as kn:
            if kn.execute('SELECT 1 FROM nhan_vien WHERE ma_nv = ?', (tt['ma_nv'],)).fetchone():
                continue
        nv = dv.tao_nhan_vien(tt, la_demo=True)
        for goc in GOC_CHUP:
            dv.them_khuon_mat(nv['id'], goc, camera_gia.khung_nguoi(ma, goc))
        so += 1
    with dv.csdl.ket_noi(ghi=True) as kn:
        kn.execute("INSERT OR REPLACE INTO cai_dat VALUES ('da_nap_demo', '1')")
    return so


def dat_mat_khau(ch, ten):
    import getpass
    from .bao_mat import QuanLyPhien
    from .csdl import CoSoDuLieu
    csdl = CoSoDuLieu(ch.file_csdl, ch.giay_cho_csdl)
    csdl.migrate()
    mk = getpass.getpass(f'Mật khẩu mới cho "{ten}" (ít nhất 8 ký tự): ')
    if mk != getpass.getpass('Nhập lại mật khẩu mới: '):
        print('Hai lần nhập không khớp. Chưa đổi gì.')
        return 1
    try:
        co = QuanLyPhien(csdl, ch).dat_mat_khau(ten, mk)
    except ValueError as loi:
        print(loi, 'Chưa đổi gì.')
        return 1
    if not co:
        print(f'Không có tài khoản "{ten}".')
        return 1
    print(f'Đã đổi mật khẩu "{ten}" và đăng xuất mọi phiên của tài khoản này.')
    return 0


def main():
    p = argparse.ArgumentParser(description='Chuẩn bị cơ sở dữ liệu FaceGreet')
    p.add_argument('--khong-demo', action='store_true', help='không nạp nhân viên DEMO')
    p.add_argument('--dat-mat-khau', metavar='TEN', help='đổi mật khẩu tài khoản TEN rồi thoát')
    a = p.parse_args()
    ch = CauHinh()
    if a.dat_mat_khau:
        return dat_mat_khau(ch, a.dat_mat_khau)
    cai_log(ch)
    log = logging.getLogger('facegreet.khoi_tao')
    from .csdl import CoSoDuLieu
    from .dich_vu import DichVu
    from .ma_hoa import BoMaHoa
    from .nhan_dien import BoNhanDien, LoiMoHinh
    from .thoi_gian_thuc import TramPhat
    csdl = CoSoDuLieu(ch.file_csdl, ch.giay_cho_csdl)
    moi = csdl.migrate()
    log.info('Cơ sở dữ liệu: %s (migration mới chạy: %s)', ch.file_csdl, ', '.join(moi) or 'không có')
    tao = tao_tai_khoan_demo(csdl, ch)
    log.info('Tài khoản demo: %s', ('vừa tạo ' + ', '.join(tao)) if tao else 'đã có sẵn')
    if not a.khong_demo:
        dv = DichVu(ch, csdl, BoMaHoa(ch.file_khoa), BoNhanDien(ch.thu_muc_mo_hinh), TramPhat())
        dv.nap_lai()
        try:
            so = nap_nhan_vien_demo(dv)
            log.info('Nhân viên DEMO: %s', f'vừa nạp {so} người' if so else 'đã nạp từ trước (hoặc đã bị xóa có chủ ý)')
        except LoiMoHinh as loi:
            log.error('Không nạp được nhân viên DEMO vì model lỗi: %s', loi)
            return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
