"""
Mã hóa ảnh và vector khuôn mặt trước khi ghi ra đĩa.
Khóa nằm NGOÀI thư mục dữ liệu: chép riêng thư mục dữ liệu đi thì không xem được.
(Ai lấy được cả máy thì vẫn đọc được. Mất file khóa thì mất dữ liệu khuôn mặt.)
"""
import os

from cryptography.fernet import Fernet

_f = None


def khoi_tao(thu_muc):
    global _f
    goc = os.path.abspath(thu_muc)
    file = os.path.join(os.path.dirname(goc), f'khoa_{os.path.basename(goc)}.key')
    if not os.path.exists(file):
        with open(file, 'wb') as f:
            f.write(Fernet.generate_key())
    with open(file, 'rb') as f:
        _f = Fernet(f.read())


def da_ma(b):
    return bytes(b[:5]) == b'gAAAA'


def ma(b):
    return _f.encrypt(bytes(b))


def giai(b):
    """Dữ liệu của bản cũ (chưa mã hóa) được trả nguyên."""
    return _f.decrypt(bytes(b)) if da_ma(b) else bytes(b)


def doc_file(duong_dan):
    with open(duong_dan, 'rb') as f:
        return giai(f.read())


def ma_hoa_du_lieu_cu(db, bang, thu_muc_anh):
    """Mã hóa nốt dữ liệu tạo bởi bản trước."""
    for r in db.execute(f'SELECT rowid, vec FROM {bang} WHERE vec IS NOT NULL').fetchall():
        if not da_ma(r[1]):
            db.execute(f'UPDATE {bang} SET vec=? WHERE rowid=?', (ma(r[1]), r[0]))
    db.commit()
    for ten in os.listdir(thu_muc_anh) if os.path.isdir(thu_muc_anh) else []:
        p = os.path.join(thu_muc_anh, ten)
        with open(p, 'rb') as f:
            b = f.read()
        if not da_ma(b):
            with open(p, 'wb') as f:
                f.write(ma(b))
