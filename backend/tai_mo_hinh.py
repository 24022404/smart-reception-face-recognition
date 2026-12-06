"""Kiểm tra và tải các model ONNX còn thiếu hoặc hỏng.  python -m backend.tai_mo_hinh

Trả mã 0 nếu đủ model, 1 nếu thiếu mà không tải được (thường do không có mạng)."""
import os
import sys
import urllib.request

from .cau_hinh import CauHinh
from .nhan_dien import MO_HINH, sha256_file


def main():
    for luong in (sys.stdout, sys.stderr):
        if hasattr(luong, 'reconfigure'):
            luong.reconfigure(encoding='utf-8', errors='replace')
    thu_muc = CauHinh().thu_muc_mo_hinh
    thu_muc.mkdir(parents=True, exist_ok=True)
    thieu = []
    for ten, tt in MO_HINH.items():
        p = thu_muc / tt['file']
        if p.exists() and sha256_file(p) == tt['sha256']:
            continue
        ly_do = 'bị hỏng' if p.exists() else 'chưa có'
        print(f'Model {tt["file"]} {ly_do} -> đang tải (CẦN MẠNG INTERNET) từ {tt["url"].split("/")[2]} ...', flush=True)
        tam = p.with_suffix('.tai')
        try:
            with urllib.request.urlopen(tt['url'], timeout=60) as r, open(tam, 'wb') as f:
                while True:
                    khoi = r.read(1 << 16)
                    if not khoi:
                        break
                    f.write(khoi)
            if sha256_file(tam) != tt['sha256']:
                raise ValueError('file tải về sai mã kiểm tra SHA-256')
            os.replace(tam, p)
            print(f'  -> đã tải {tt["file"]}')
        except Exception as loi:
            if tam.exists():
                tam.unlink()
            print(f'  -> KHÔNG tải được: {loi}')
            thieu.append(tt['file'])
    if thieu:
        print('\nThiếu model: ' + ', '.join(thieu))
        print('Hãy kết nối mạng rồi chạy lại ./chay.sh, hoặc chép các file này vào thư mục ' + str(thu_muc))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
