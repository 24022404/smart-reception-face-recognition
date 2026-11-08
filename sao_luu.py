"""
sao_luu.py — Sao lưu / khôi phục toàn bộ dữ liệu vào 1 file .zip

Trong file zip:
  sao_luu.json      thông tin bản sao lưu (ngày tạo, số người, số ảnh)
  du_lieu.db        hồ sơ, vector khuôn mặt, nhật ký ra vào
  cai_dat.json      mật khẩu (đã mã hóa), ngôn ngữ, lời chào, tên công ty...
  anh_dang_ky/      ảnh khuôn mặt đã đăng ký
  anh_nguoi_la/     ảnh chụp người lạ / nghi giả mạo
"""
import datetime
import json
import os
import shutil
import sqlite3
import tempfile
import zipfile

TEN_UNG_DUNG = 'FaceGreet'
PHIEN_BAN = 1
THU_MUC_TRONG_ZIP = ('anh_dang_ky', 'anh_nguoi_la')


def tao(dich, file_db, thu_muc_anh, thu_muc_anh_la, cai_dat):
    """Ghi bản sao lưu ra file zip `dich`. Trả về thông tin {'ngay', 'so_nguoi', 'so_anh', ...}."""
    with tempfile.TemporaryDirectory() as tam:
        # Chép cơ sở dữ liệu bằng hàm backup của SQLite: an toàn kể cả khi hệ thống đang ghi nhật ký
        ban_db = os.path.join(tam, 'du_lieu.db')
        nguon, dich_db = sqlite3.connect(file_db), sqlite3.connect(ban_db)
        with dich_db:
            nguon.backup(dich_db)
        so_nguoi = dich_db.execute('SELECT COUNT(*) FROM nguoi').fetchone()[0]
        so_anh = dich_db.execute('SELECT COUNT(*) FROM anh').fetchone()[0]
        so_su_kien = dich_db.execute('SELECT COUNT(*) FROM nhat_ky').fetchone()[0]
        nguon.close(); dich_db.close()

        thong_tin = {'ung_dung': TEN_UNG_DUNG, 'phien_ban': PHIEN_BAN,
                     'ngay': datetime.datetime.now().isoformat(timespec='seconds'),
                     'so_nguoi': so_nguoi, 'so_anh': so_anh, 'so_su_kien': so_su_kien}
        with zipfile.ZipFile(dich, 'w') as z:
            z.writestr('sao_luu.json', json.dumps(thong_tin, ensure_ascii=False, indent=2), zipfile.ZIP_DEFLATED)
            z.write(ban_db, 'du_lieu.db', zipfile.ZIP_DEFLATED)
            z.writestr('cai_dat.json', json.dumps(cai_dat, ensure_ascii=False, indent=2), zipfile.ZIP_DEFLATED)
            for ten, thu_muc in zip(THU_MUC_TRONG_ZIP, (thu_muc_anh, thu_muc_anh_la)):
                if os.path.isdir(thu_muc):
                    for f in sorted(os.listdir(thu_muc)):
                        p = os.path.join(thu_muc, f)
                        if os.path.isfile(p):
                            z.write(p, f'{ten}/{f}', zipfile.ZIP_STORED)     # ảnh jpg đã nén sẵn, không nén thêm
    return thong_tin


def kiem_tra(file_zip):
    """Đọc thử file người dùng gửi lên. Trả về (mã lỗi hoặc None, thông tin bản sao lưu)."""
    if not zipfile.is_zipfile(file_zip):
        return 'sai_file_sao_luu', None
    with zipfile.ZipFile(file_zip) as z:
        ten_cac_file = z.namelist()
        if 'sao_luu.json' not in ten_cac_file or 'du_lieu.db' not in ten_cac_file:
            return 'sai_file_sao_luu', None
        try:
            thong_tin = json.loads(z.read('sao_luu.json').decode('utf-8'))
        except Exception:
            return 'sai_file_sao_luu', None
        if thong_tin.get('ung_dung') != TEN_UNG_DUNG:
            return 'sai_file_sao_luu', None
        if thong_tin.get('phien_ban', 0) > PHIEN_BAN:
            return 'sao_luu_moi_hon', None
        for ten in ten_cac_file:                       # chặn file có đường dẫn lạ (../, ổ đĩa khác...)
            if ten.endswith('/'):
                continue
            phan = ten.split('/')
            hop_le = (ten in ('sao_luu.json', 'du_lieu.db', 'cai_dat.json') or
                      (len(phan) == 2 and phan[0] in THU_MUC_TRONG_ZIP and phan[1] and
                       phan[1] not in ('.', '..') and '\\' not in phan[1] and ':' not in phan[1]))
            if not hop_le:
                return 'sai_file_sao_luu', None
    return None, thong_tin


def giai_nen(file_zip, thu_muc_tam):
    """Giải nén vào thư mục tạm và kiểm tra cơ sở dữ liệu mở được.
    Trả về (mã lỗi hoặc None, cai_dat trong bản sao lưu)."""
    with zipfile.ZipFile(file_zip) as z:
        z.extractall(thu_muc_tam)
    try:
        db = sqlite3.connect(os.path.join(thu_muc_tam, 'du_lieu.db'))
        bang = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        db.close()
    except sqlite3.DatabaseError:
        return 'sai_file_sao_luu', None
    if not {'nguoi', 'anh', 'nhat_ky'} <= bang:
        return 'sai_file_sao_luu', None
    cai_dat = {}
    p = os.path.join(thu_muc_tam, 'cai_dat.json')
    if os.path.exists(p):
        with open(p, encoding='utf-8') as f:
            cai_dat = json.load(f)
    return None, cai_dat


def thay_du_lieu(thu_muc_tam, file_db, thu_muc_anh, thu_muc_anh_la):
    """Thay dữ liệu đang dùng bằng dữ liệu đã giải nén (phải đóng cơ sở dữ liệu trước khi gọi)."""
    shutil.copyfile(os.path.join(thu_muc_tam, 'du_lieu.db'), file_db)
    for ten, thu_muc in zip(THU_MUC_TRONG_ZIP, (thu_muc_anh, thu_muc_anh_la)):
        if os.path.isdir(thu_muc):
            shutil.rmtree(thu_muc)
        moi = os.path.join(thu_muc_tam, ten)
        if os.path.isdir(moi):
            shutil.copytree(moi, thu_muc)
        else:
            os.makedirs(thu_muc, exist_ok=True)
