"""Chạy hệ thống:  python app.py   (hoặc  bash chay.sh)"""
import os
import socket
import sys
import webbrowser

os.environ.setdefault('TF_USE_LEGACY_KERAS', '1')
os.environ.setdefault('TF_CPP_MIN_LOG_LEVEL', '3')
os.environ.setdefault('TF_ENABLE_ONEDNN_OPTS', '0')
for luong in (sys.stdout, sys.stderr):
    if hasattr(luong, 'reconfigure'):
        luong.reconfigure(encoding='utf-8', errors='replace')   # in tiếng Việt trên Windows


def cong_dang_ban(cong):
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(('127.0.0.1', cong)) == 0


if __name__ == '__main__':
    cong = int(os.environ.get('CONG', '8000'))
    if cong_dang_ban(cong):
        print(f'Cổng {cong} đang được dùng — có thể hệ thống đã chạy ở một cửa sổ khác.')
        print('Hãy tắt cửa sổ đó (Ctrl + C) rồi chạy lại. Hoặc chạy cổng khác:  CONG=8001 bash chay.sh')
        webbrowser.open(f'http://127.0.0.1:{cong}')
        sys.exit(1)
    print('Đang nạp model, đợi một chút. Trình duyệt sẽ tự mở...', flush=True)
    import uvicorn
    uvicorn.run('backend.may_chu:app', host='127.0.0.1', port=cong, log_level='warning',
                timeout_graceful_shutdown=2)   # trang web đang mở cũng không giữ chân Ctrl + C
