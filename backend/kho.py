"""Cơ sở dữ liệu vụ việc, nhật ký ra vào, lịch sử thao tác (SQLite)."""
import datetime as dt
import json
import os
import sqlite3
import threading
import uuid

import numpy as np

from . import ma_hoa


def bay_gio():
    return dt.datetime.now()


def iso(t):
    return t.isoformat(timespec='seconds')


class Kho:
    def __init__(self, file_db, thu_muc_anh):
        self.thu_muc_anh = thu_muc_anh
        os.makedirs(thu_muc_anh, exist_ok=True)
        self.khoa = threading.RLock()
        self.db = sqlite3.connect(file_db, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS vu_viec (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                loai TEXT, muc TEXT, trang_thai TEXT DEFAULT 'cho',   -- cho | xong
                tao TEXT, cap_nhat TEXT, so_lan INTEGER DEFAULT 1,
                nguoi_id INTEGER, ho_ten TEXT DEFAULT '', boi_canh TEXT DEFAULT '{}',
                danh_gia TEXT DEFAULT '', de_xuat TEXT DEFAULT '[]', nguon TEXT DEFAULT 'luat',
                chuyen_cap INTEGER DEFAULT 0, anh TEXT, anh_mat TEXT, vec BLOB,
                quyet_dinh TEXT DEFAULT '', ghi_chu TEXT DEFAULT '', nguoi_xu_ly TEXT DEFAULT '', luc_xu_ly TEXT);
            CREATE TABLE IF NOT EXISTS ra_vao (
                id INTEGER PRIMARY KEY AUTOINCREMENT, thoi_gian TEXT, nguoi_id INTEGER, ho_ten TEXT, loai_nguoi TEXT);
            CREATE TABLE IF NOT EXISTS thao_tac (
                id INTEGER PRIMARY KEY AUTOINCREMENT, thoi_gian TEXT, ai TEXT, viec TEXT);
            CREATE TABLE IF NOT EXISTS dem (ngay TEXT, ten TEXT, so REAL, PRIMARY KEY (ngay, ten));
            CREATE TABLE IF NOT EXISTS ve (
                id INTEGER PRIMARY KEY AUTOINCREMENT, ma TEXT UNIQUE, ho_ten TEXT, can_ho TEXT, het_han TEXT,
                nguoi_tao TEXT, tao TEXT, huy INTEGER DEFAULT 0);
        """)
        for bang in ('vu_viec', 'ra_vao'):                    # bản cũ chưa có cột điểm ra vào
            if 'diem' not in [c[1] for c in self.db.execute(f'PRAGMA table_info({bang})')]:
                self.db.execute(f'ALTER TABLE {bang} ADD COLUMN diem INTEGER DEFAULT 1')
        self.db.commit()
        ma_hoa.ma_hoa_du_lieu_cu(self.db, 'vu_viec', thu_muc_anh)

    def _chay(self, sql, ts=()):
        with self.khoa:
            cur = self.db.execute(sql, ts)
            self.db.commit()
            return cur

    def _doc(self, sql, ts=()):
        with self.khoa:
            return self.db.execute(sql, ts).fetchall()

    # ---------- ảnh ----------
    def luu_anh(self, jpg_bytes):
        ma = uuid.uuid4().hex
        with open(self.duong_dan(ma), 'wb') as f:
            f.write(ma_hoa.ma(jpg_bytes))
        return ma

    def duong_dan(self, ma):
        return os.path.join(self.thu_muc_anh, f'{ma}.jpg')

    def xoa_file(self, ma):
        if ma and os.path.exists(self.duong_dan(ma)):
            os.remove(self.duong_dan(ma))

    # ---------- vụ việc ----------
    @staticmethod
    def _doi(r):
        d = dict(r)
        d.pop('vec', None)
        d['boi_canh'] = json.loads(d['boi_canh'] or '{}')
        d['de_xuat'] = json.loads(d['de_xuat'] or '[]')
        return d

    def tim_de_gop(self, loai, nguoi_id, vec, phut, nguong, diem=1):
        """Vụ việc cùng loại, cùng đối tượng, mới cập nhật trong `phut` phút."""
        moc = iso(bay_gio() - dt.timedelta(minutes=phut))
        for r in self._doc('SELECT * FROM vu_viec WHERE loai = ? AND cap_nhat >= ? AND diem = ? ORDER BY id DESC',
                          (loai, moc, diem)):
            if nguoi_id is not None:
                if r['nguoi_id'] == nguoi_id:
                    return self._doi(r)
            elif r['nguoi_id'] is None:
                if vec is None:
                    return self._doi(r)
                if r['vec'] and 1 - float(np.frombuffer(ma_hoa.giai(r['vec']), np.float32) @ vec) < nguong:
                    return self._doi(r)
        return None

    def lich_su_mat(self, vec, nguong, tru=None):
        """Các vụ việc trước đây có khuôn mặt giống (trí nhớ về người chưa đăng ký)."""
        kq = []
        for r in self._doc('SELECT * FROM vu_viec WHERE vec IS NOT NULL ORDER BY id DESC LIMIT 2000'):
            if r['id'] != tru and 1 - float(np.frombuffer(ma_hoa.giai(r['vec']), np.float32) @ vec) < nguong:
                kq.append(self._doi(r))
        return kq

    def lich_su_nguoi(self, nguoi_id):
        return [self._doi(r) for r in
                self._doc('SELECT * FROM vu_viec WHERE nguoi_id = ? ORDER BY id DESC LIMIT 20', (nguoi_id,))]

    def them_vu(self, **o):
        o.setdefault('tao', iso(bay_gio()))
        o.setdefault('cap_nhat', o['tao'])
        for k in ('boi_canh', 'de_xuat'):
            if k in o:
                o[k] = json.dumps(o[k], ensure_ascii=False)
        if o.get('vec') is not None:
            o['vec'] = ma_hoa.ma(np.asarray(o['vec'], np.float32).tobytes())
        cot = list(o)
        return self._chay(f"INSERT INTO vu_viec ({','.join(cot)}) VALUES ({','.join('?' * len(cot))})",
                          [o[k] for k in cot]).lastrowid

    def sua_vu(self, vid, **o):
        for k in ('boi_canh', 'de_xuat'):
            if k in o:
                o[k] = json.dumps(o[k], ensure_ascii=False)
        self._chay(f"UPDATE vu_viec SET {','.join(f'{k}=?' for k in o)} WHERE id=?", [*o.values(), vid])

    def vu(self, vid):
        r = self._doc('SELECT * FROM vu_viec WHERE id=?', (vid,))
        return self._doi(r[0]) if r else None

    def vec_vu(self, vid):
        r = self._doc('SELECT vec FROM vu_viec WHERE id=?', (vid,))
        return np.frombuffer(ma_hoa.giai(r[0]['vec']), np.float32) if r and r[0]['vec'] else None

    def ds_vu(self, trang_thai=None, ngay=None, gioi_han=200):
        dk, ts = [], []
        if trang_thai:
            dk.append('trang_thai=?'); ts.append(trang_thai)
        if ngay:
            dk.append('substr(tao,1,10)=?'); ts.append(ngay)
        sql = 'SELECT * FROM vu_viec ' + ('WHERE ' + ' AND '.join(dk) if dk else '') + ' ORDER BY id DESC LIMIT ?'
        return [self._doi(r) for r in self._doc(sql, ts + [gioi_han])]

    # ---------- ra vào, thao tác, bộ đếm ----------
    def ghi_ra_vao(self, n, diem=1, cach_giay=600):
        moc = iso(bay_gio() - dt.timedelta(seconds=cach_giay))
        with self.khoa:
            cot = 'ho_ten' if n['id'] is None else 'nguoi_id'
            if self._doc(f'SELECT 1 FROM ra_vao WHERE {cot}=? AND diem=? AND thoi_gian>?',
                         (n['ho_ten' if n['id'] is None else 'id'], diem, moc)):
                return False
            self._chay('INSERT INTO ra_vao (thoi_gian,nguoi_id,ho_ten,loai_nguoi,diem) VALUES (?,?,?,?,?)',
                       (iso(bay_gio()), n['id'], n['ho_ten'], n['loai'], diem))
            return True

    # ---------- vé khách (QR) ----------
    def tao_ve(self, ma, ho_ten, can_ho, het_han, nguoi_tao):
        return self._chay('INSERT INTO ve (ma,ho_ten,can_ho,het_han,nguoi_tao,tao) VALUES (?,?,?,?,?,?)',
                          (ma, ho_ten, can_ho, het_han, nguoi_tao, iso(bay_gio()))).lastrowid

    def ds_ve(self):
        return [dict(r) for r in self._doc('SELECT * FROM ve ORDER BY id DESC LIMIT 200')]

    def ve_theo_ma(self, ma):
        r = self._doc('SELECT * FROM ve WHERE ma=?', (ma,))
        return dict(r[0]) if r else None

    def huy_ve(self, vid):
        self._chay('UPDATE ve SET huy=1 WHERE id=?', (vid,))

    def co_ve_con_han(self):
        return bool(self._doc('SELECT 1 FROM ve WHERE huy=0 AND het_han>=?', (bay_gio().date().isoformat(),)))

    def ds_ra_vao(self, ngay, gioi_han=500):
        return [dict(r) for r in self._doc(
            'SELECT * FROM ra_vao WHERE substr(thoi_gian,1,10)=? ORDER BY id DESC LIMIT ?', (ngay, gioi_han))]

    def ghi_thao_tac(self, ai, viec):
        self._chay('INSERT INTO thao_tac (thoi_gian,ai,viec) VALUES (?,?,?)', (iso(bay_gio()), ai, viec))

    def ds_thao_tac(self, gioi_han=100):
        return [dict(r) for r in self._doc('SELECT * FROM thao_tac ORDER BY id DESC LIMIT ?', (gioi_han,))]

    def thao_tac_cua_vu(self, vid):
        return [dict(r) for r in self._doc('SELECT * FROM thao_tac WHERE viec LIKE ? OR viec LIKE ? ORDER BY id',
                                           (f'Vụ #{vid}:%', f'Vụ #{vid} %'))]

    def ra_vao_cua(self, nguoi_id, gioi_han=30):
        return [dict(r) for r in self._doc('SELECT * FROM ra_vao WHERE nguoi_id=? ORDER BY id DESC LIMIT ?',
                                           (nguoi_id, gioi_han))]

    def theo_ngay(self, so_ngay=7):
        """Số lượt vào và số vụ việc của từng ngày gần đây."""
        kq = []
        for i in range(so_ngay - 1, -1, -1):
            ngay = (bay_gio().date() - dt.timedelta(days=i)).isoformat()
            vao = self._doc('SELECT COUNT(*) FROM ra_vao WHERE substr(thoi_gian,1,10)=?', (ngay,))[0][0]
            vu = self._doc('SELECT COUNT(*) FROM vu_viec WHERE substr(tao,1,10)=? AND boi_canh NOT LIKE ?',
                           (ngay, '%"mo_phong"%'))[0][0]
            kq.append({'ngay': ngay, 'vao': vao, 'vu': vu})
        return kq

    def diem_nong(self, so_ngay=7):
        """Số vụ việc theo điểm ra vào và khung 3 giờ trong những ngày gần đây (không tính mô phỏng)."""
        moc = (bay_gio().date() - dt.timedelta(days=so_ngay - 1)).isoformat()
        bang = {1: [0] * 8, 2: [0] * 8}
        for r in self._doc('SELECT tao, diem, boi_canh FROM vu_viec WHERE substr(tao,1,10)>=?', (moc,)):
            if not json.loads(r['boi_canh'] or '{}').get('mo_phong'):
                bang[r['diem']][int(r['tao'][11:13]) // 3] += 1
        return [bang[1], bang[2]]

    def dem(self, ten, so=1):
        self._chay('INSERT INTO dem VALUES (?,?,?) ON CONFLICT(ngay,ten) DO UPDATE SET so=so+excluded.so',
                   (bay_gio().date().isoformat(), ten, so))

    def so_dem(self, ngay):
        return {r['ten']: r['so'] for r in self._doc('SELECT * FROM dem WHERE ngay=?', (ngay,))}

    def don_anh(self, so_ngay):
        """Xóa ảnh + vector khuôn mặt trong các vụ việc cũ hơn `so_ngay` ngày (0 = xóa hết ngay)."""
        moc = '9999' if so_ngay <= 0 else iso(bay_gio() - dt.timedelta(days=so_ngay))
        cu = self._doc('SELECT id,anh,anh_mat FROM vu_viec WHERE cap_nhat<? AND '
                       '(anh IS NOT NULL OR anh_mat IS NOT NULL OR vec IS NOT NULL)', (moc,))
        for r in cu:
            self.xoa_file(r['anh']); self.xoa_file(r['anh_mat'])
            self._chay('UPDATE vu_viec SET anh=NULL, anh_mat=NULL, vec=NULL WHERE id=?', (r['id'],))
        return len(cu)
