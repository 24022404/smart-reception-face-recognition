"""Chạy máy chủ FaceGreet:  python app.py   (./chay.sh gọi file này sau khi cài đặt xong)

Biến môi trường: xem README, mục "Cấu hình".
"""
import logging
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

for luong in (sys.stdout, sys.stderr):
    if hasattr(luong, 'reconfigure'):
        luong.reconfigure(encoding='utf-8', errors='replace')   # in được tiếng Việt trên Windows

from backend.cau_hinh import CauHinh  # noqa: E402
from backend.khoi_tao import TAI_KHOAN_DEMO, cai_log  # noqa: E402


def cong_trong(host, cong):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        # Giống uvicorn: trên Linux/macOS cho dùng lại cổng còn kết nối cũ ở TIME_WAIT (vừa tắt máy chủ),
        # trên Windows thì đòi độc quyền để không "chia" cổng với chương trình khác đang nghe.
        if os.name == 'nt':
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, cong))
            return True
        except OSError:
            return False


def chon_cong(host, cong_muon):
    for cong in range(cong_muon, cong_muon + 20):
        if cong_trong(host, cong):
            return cong
    return None


def mat_khau_demo_con_dung(csdl, ten, mk):
    from backend.bao_mat import kiem_mat_khau
    with csdl.ket_noi() as kn:
        tk = kn.execute('SELECT mat_khau_bam FROM tai_khoan WHERE ten_dang_nhap = ?', (ten,)).fetchone()
    return tk is not None and kiem_mat_khau(mk, tk['mat_khau_bam'])


def mo_trinh_duyet_khi_san_sang(dia_chi, mo, csdl):
    for _ in range(120):
        try:
            with urllib.request.urlopen(dia_chi + '/api/suc_khoe', timeout=2) as r:
                if r.status == 200:
                    break
        except OSError:
            time.sleep(0.5)
    print('\n' + '=' * 64)
    print(f'  FaceGreet đã chạy:  {dia_chi}')
    for ten, mk, vai, _ in TAI_KHOAN_DEMO:
        if mat_khau_demo_con_dung(csdl, ten, mk):            # đã đổi mật khẩu thì không in mật khẩu cũ
            print(f'  Tài khoản demo ({ "quản trị" if vai == "quan_tri" else "bảo vệ" }):  {ten} / {mk}')
    print('  Dừng máy chủ: bấm Ctrl + C trong cửa sổ này.')
    print('=' * 64 + '\n', flush=True)
    if mo:
        try:
            webbrowser.open(dia_chi)
        except Exception:
            print('Không tự mở được trình duyệt. Hãy mở địa chỉ trên bằng tay.')


def main():
    ch = CauHinh()
    cai_log(ch)
    log = logging.getLogger('facegreet')
    cong = chon_cong(ch.host, ch.cong)
    if cong is None:
        print(f'Các cổng từ {ch.cong} đến {ch.cong + 19} đều đang bị chiếm. '
              f'Đặt cổng khác, ví dụ:  FACEGREET_CONG=9000 ./chay.sh')
        return 1
    if cong != ch.cong:
        print(f'Cổng {ch.cong} đang bị chương trình khác dùng -> chuyển sang cổng {cong}.')
    ch.cong = cong
    dia_chi = f'http://{"127.0.0.1" if ch.host in ("0.0.0.0", "127.0.0.1") else ch.host}:{cong}'
    if ch.camera_gia:
        log.info('Đang bật CAMERA GIẢ (FACEGREET_CAMERA_GIA=1): màn hình cổng dùng video mẫu DEMO thay webcam.')
    import uvicorn
    from backend.may_chu import tao_ung_dung
    app = tao_ung_dung(ch)
    mo = os.environ.get('FACEGREET_MO_TRINH_DUYET', '1') != '0'
    threading.Thread(target=mo_trinh_duyet_khi_san_sang, args=(dia_chi, mo, app.state.csdl), daemon=True).start()
    uvicorn.run(app, host=ch.host, port=cong, log_config=None, log_level='warning', timeout_graceful_shutdown=2,
                ws_ping_interval=20, ws_ping_timeout=20)
    return 0


if __name__ == '__main__':
    sys.exit(main())
