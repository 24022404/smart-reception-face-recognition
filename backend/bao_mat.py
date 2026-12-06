"""Băm mật khẩu, phiên đăng nhập, mã CSRF và giới hạn số lần đăng nhập sai."""
import base64
import hashlib
import hmac
import secrets
import time
from datetime import datetime

SCRYPT = {'n': 2 ** 14, 'r': 8, 'p': 1}
VAI_TRO = {'quan_tri': 'Quản trị', 'bao_ve': 'Bảo vệ'}


def bam_mat_khau(mat_khau: str) -> str:
    muoi = secrets.token_bytes(16)
    bam = hashlib.scrypt(mat_khau.encode('utf-8'), salt=muoi, dklen=32, **SCRYPT)
    return 'scrypt$' + base64.b64encode(muoi).decode() + '$' + base64.b64encode(bam).decode()


def kiem_mat_khau(mat_khau: str, da_bam: str) -> bool:
    try:
        kieu, muoi, bam = da_bam.split('$')
        if kieu != 'scrypt':
            return False
        tinh = hashlib.scrypt(mat_khau.encode('utf-8'), salt=base64.b64decode(muoi), dklen=32, **SCRYPT)
        return hmac.compare_digest(tinh, base64.b64decode(bam))
    except (ValueError, TypeError):
        return False


_BAM_GIA = None


def kiem_mat_khau_gia(mat_khau: str):
    """Tốn thời gian như kiểm tra thật để không lộ tên đăng nhập có tồn tại hay không."""
    global _BAM_GIA
    if _BAM_GIA is None:
        _BAM_GIA = bam_mat_khau(secrets.token_hex(8))
    kiem_mat_khau(mat_khau, _BAM_GIA)


def _bam_ma_phien(ma: str) -> str:
    return hashlib.sha256(ma.encode()).hexdigest()


class QuanLyPhien:
    def __init__(self, csdl, cau_hinh):
        self.csdl = csdl
        self.ch = cau_hinh

    # ---------- tài khoản ----------
    def tao_tai_khoan(self, ten, mat_khau, vai_tro, ho_ten=''):
        with self.csdl.ket_noi(ghi=True) as kn:
            if kn.execute('SELECT 1 FROM tai_khoan WHERE ten_dang_nhap = ?', (ten,)).fetchone():
                return False
            kn.execute('INSERT INTO tai_khoan (ten_dang_nhap, mat_khau_bam, vai_tro, ho_ten, ngay_tao) VALUES (?, ?, ?, ?, ?)',
                       (ten, bam_mat_khau(mat_khau), vai_tro, ho_ten, datetime.now().isoformat(' ', 'seconds')))
            return True

    # ---------- giới hạn đăng nhập sai ----------
    def dat_mat_khau(self, ten, mat_khau):
        """Đổi mật khẩu và hủy mọi phiên đang mở của tài khoản. Trả False nếu không có tài khoản."""
        if len(mat_khau) < 8:
            raise ValueError('Mật khẩu cần ít nhất 8 ký tự.')
        with self.csdl.ket_noi(ghi=True) as kn:
            tk = kn.execute('SELECT id FROM tai_khoan WHERE ten_dang_nhap = ?', (ten,)).fetchone()
            if tk is None:
                return False
            kn.execute('UPDATE tai_khoan SET mat_khau_bam = ? WHERE id = ?', (bam_mat_khau(mat_khau), tk['id']))
            kn.execute('DELETE FROM phien WHERE tai_khoan_id = ?', (tk['id'],))
        return True

    def _khoa_gioi_han(self, ten, ip):
        return [f'ten:{ten.lower()}', f'ip:{ip}']

    def giay_con_bi_khoa(self, ten, ip):
        """Trả về số giây còn phải chờ nếu đã sai quá số lần cho phép, ngược lại 0."""
        cua_so = self.ch.phut_khoa_dang_nhap * 60
        tu = time.time() - cua_so
        con = 0
        with self.csdl.ket_noi() as kn:
            for khoa in self._khoa_gioi_han(ten, ip):
                hang = kn.execute('SELECT thoi_diem FROM dang_nhap_sai WHERE khoa = ? AND thoi_diem > ? ORDER BY thoi_diem',
                                  (khoa, tu)).fetchall()
                if len(hang) >= self.ch.so_lan_sai_toi_da:
                    moc = hang[-self.ch.so_lan_sai_toi_da]['thoi_diem']
                    con = max(con, int(moc + cua_so - time.time()) + 1)
        return con

    def ghi_sai(self, ten, ip):
        with self.csdl.ket_noi(ghi=True) as kn:
            for khoa in self._khoa_gioi_han(ten, ip):
                kn.execute('INSERT INTO dang_nhap_sai (khoa, thoi_diem) VALUES (?, ?)', (khoa, time.time()))
            kn.execute('DELETE FROM dang_nhap_sai WHERE thoi_diem < ?', (time.time() - 86400,))

    def xoa_sai(self, ten):
        with self.csdl.ket_noi(ghi=True) as kn:
            kn.execute('DELETE FROM dang_nhap_sai WHERE khoa = ?', (f'ten:{ten.lower()}',))

    # ---------- đăng nhập / phiên ----------
    def dang_nhap(self, ten, mat_khau):
        """Trả về (mã phiên, thông tin tài khoản) hoặc None nếu sai."""
        with self.csdl.ket_noi() as kn:
            tk = kn.execute('SELECT * FROM tai_khoan WHERE ten_dang_nhap = ?', (ten,)).fetchone()
        if tk is None:
            kiem_mat_khau_gia(mat_khau)
            return None
        if not kiem_mat_khau(mat_khau, tk['mat_khau_bam']):
            return None
        ma = secrets.token_urlsafe(32)
        csrf = secrets.token_urlsafe(24)
        with self.csdl.ket_noi(ghi=True) as kn:
            kn.execute('DELETE FROM phien WHERE het_han < ?', (time.time(),))
            kn.execute('INSERT INTO phien VALUES (?, ?, ?, ?)',
                       (_bam_ma_phien(ma), tk['id'], csrf, time.time() + self.ch.phut_phien * 60))
        return ma, self._thong_tin(tk, csrf)

    def doc_phien(self, ma):
        if not ma:
            return None
        with self.csdl.ket_noi() as kn:
            hang = kn.execute('SELECT t.*, p.csrf, p.het_han FROM phien p JOIN tai_khoan t ON t.id = p.tai_khoan_id '
                              'WHERE p.ma_bam = ?', (_bam_ma_phien(ma),)).fetchone()
        if hang is None or hang['het_han'] < time.time():
            return None
        return self._thong_tin(hang, hang['csrf'])

    def dang_xuat(self, ma):
        if ma:
            with self.csdl.ket_noi(ghi=True) as kn:
                kn.execute('DELETE FROM phien WHERE ma_bam = ?', (_bam_ma_phien(ma),))

    @staticmethod
    def _thong_tin(tk, csrf):
        return {'id': tk['id'], 'ten_dang_nhap': tk['ten_dang_nhap'], 'vai_tro': tk['vai_tro'],
                'ten_vai_tro': VAI_TRO[tk['vai_tro']], 'ho_ten': tk['ho_ten'], 'csrf': csrf}
