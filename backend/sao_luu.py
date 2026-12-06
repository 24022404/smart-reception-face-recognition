"""Sao lưu và khôi phục dữ liệu nghiệp vụ (nhân viên, khuôn mặt, nhật ký, người lạ, cài đặt).

Không đưa vào bản sao lưu: tài khoản, phiên đăng nhập, file khóa mã hóa.
Khôi phục giữ nguyên tài khoản đang có và chỉ chấp nhận bản sao lưu tạo bằng cùng khóa mã hóa.
"""
import io
import json
import logging
import os
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from .dich_vu import LoiNghiepVu

log = logging.getLogger('facegreet.sao_luu')
BANG_NGHIEP_VU = ('nhan_vien', 'khuon_mat', 'nguoi_la', 'ra_vao', 'cai_dat')
BANG_GIU_LAI = ('tai_khoan', 'phien', 'dang_nhap_sai')
BANG_DEM = BANG_NGHIEP_VU + ('yeu_cau',)     # yeu_cau có từ migration 0002; bản sao lưu cũ thiếu thì migrate sẽ tạo
PHIEN_BAN_DINH_DANG = 1


def tao_sao_luu(csdl, bo_ma_hoa):
    """Trả về (tên file, nội dung zip)."""
    with tempfile.TemporaryDirectory() as tam:
        ban_sao = Path(tam) / 'facegreet.db'
        with csdl.ket_noi() as kn:
            dich = sqlite3.connect(ban_sao)
            kn.backup(dich)
            dich.close()
        dich = sqlite3.connect(ban_sao)
        for bang in BANG_GIU_LAI:
            dich.execute(f'DELETE FROM {bang}')
        dich.commit()
        dich.execute('VACUUM')
        dem = {b: dich.execute(f'SELECT COUNT(*) FROM {b}').fetchone()[0] for b in BANG_DEM}
        luoc_do = [r[0] for r in dich.execute('SELECT ten FROM schema_migrations ORDER BY ten')]
        dich.close()
        thong_tin = {'ung_dung': 'FaceGreet', 'dinh_dang': PHIEN_BAN_DINH_DANG,
                     'tao_luc': datetime.now().isoformat(' ', 'seconds'), 'khoa': bo_ma_hoa.dau_van_tay,
                     'luoc_do': luoc_do, 'so_dong': dem}
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
            z.write(ban_sao, 'facegreet.db')
            z.writestr('thong_tin.json', json.dumps(thong_tin, ensure_ascii=False, indent=2))
    ten = f'sao_luu_facegreet_{datetime.now().strftime("%Y%m%d_%H%M%S")}.zip'
    log.info('Tạo bản sao lưu %s', ten)
    return ten, buf.getvalue(), thong_tin


def khoi_phuc(csdl, bo_ma_hoa, du_lieu: bytes, thu_muc_tu_dong: Path):
    try:
        z = zipfile.ZipFile(io.BytesIO(du_lieu))
    except zipfile.BadZipFile:
        raise LoiNghiepVu('File tải lên không phải file .zip sao lưu của FaceGreet.', 422)
    with z:
        ten = set(z.namelist())
        if ten != {'facegreet.db', 'thong_tin.json'}:
            raise LoiNghiepVu('File zip không đúng cấu trúc sao lưu FaceGreet (cần facegreet.db và thong_tin.json).', 422)
        try:
            thong_tin = json.loads(z.read('thong_tin.json'))
        except (ValueError, UnicodeDecodeError):
            raise LoiNghiepVu('thong_tin.json trong bản sao lưu bị hỏng.', 422)
        if thong_tin.get('ung_dung') != 'FaceGreet' or thong_tin.get('dinh_dang') != PHIEN_BAN_DINH_DANG:
            raise LoiNghiepVu('Bản sao lưu không phải của FaceGreet hoặc khác phiên bản định dạng.', 422)
        if thong_tin.get('khoa') != bo_ma_hoa.dau_van_tay:
            raise LoiNghiepVu('Bản sao lưu được tạo bằng khóa mã hóa khác (máy khác hoặc đã đổi khóa). '
                              'Chép file du_lieu/khoa_ma_hoa.key của máy cũ sang rồi khởi động lại trước khi khôi phục.', 422)
        if z.getinfo('facegreet.db').file_size > 2 * 1024 ** 3:
            raise LoiNghiepVu('Cơ sở dữ liệu trong bản sao lưu quá lớn.', 413)
        with tempfile.TemporaryDirectory() as tam:
            moi = Path(tam) / 'facegreet.db'
            with z.open('facegreet.db') as nguon, open(moi, 'wb') as dich:
                shutil.copyfileobj(nguon, dich)
            _kiem_tra_db(moi, csdl)
            return _thay_the(csdl, moi, thu_muc_tu_dong, thong_tin)


def _kiem_tra_db(file, csdl):
    try:
        kn = sqlite3.connect(file)
        try:
            if kn.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise LoiNghiepVu('Cơ sở dữ liệu trong bản sao lưu bị hỏng (integrity_check thất bại).', 422)
            co = {r[0] for r in kn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            thieu = set(BANG_NGHIEP_VU) - co
            if thieu or 'schema_migrations' not in co:
                raise LoiNghiepVu('Bản sao lưu thiếu bảng: ' + ', '.join(sorted(thieu | ({'schema_migrations'} - co))), 422)
            cua_no = {r[0] for r in kn.execute('SELECT ten FROM schema_migrations')}
        finally:
            kn.close()
    except sqlite3.DatabaseError:
        raise LoiNghiepVu('facegreet.db trong bản sao lưu không phải cơ sở dữ liệu SQLite hợp lệ.', 422)
    hien_tai = set(csdl.phien_ban_luoc_do())
    if not cua_no <= hien_tai:
        raise LoiNghiepVu('Bản sao lưu tạo từ phiên bản FaceGreet mới hơn bản đang chạy. Cập nhật phần mềm trước.', 422)


def _thay_the(csdl, moi, thu_muc_tu_dong, thong_tin):
    thu_muc_tu_dong.mkdir(parents=True, exist_ok=True)
    with csdl.khoa_thay_file:
        # 1) sao lưu tự động bản đang chạy, phòng khi khôi phục nhầm
        tu_dong = thu_muc_tu_dong / f'truoc_khoi_phuc_{datetime.now().strftime("%Y%m%d_%H%M%S_%f")}.db'
        with csdl.ket_noi() as kn:
            dich = sqlite3.connect(tu_dong)
            kn.backup(dich)
            dich.close()
        # 2) chép tài khoản và phiên hiện tại sang bản mới để không ai bị đăng xuất
        kn = sqlite3.connect(moi)
        try:
            kn.execute('ATTACH DATABASE ? AS cu', (str(tu_dong),))
            kn.execute('BEGIN')
            for bang in BANG_GIU_LAI:
                kn.execute(f'DELETE FROM main.{bang}')
                kn.execute(f'INSERT INTO main.{bang} SELECT * FROM cu.{bang}')
            kn.execute('COMMIT')
            kn.execute('DETACH DATABASE cu')
        finally:
            kn.close()
        # 3) thay file: xóa WAL cũ rồi đổi tên nguyên tử
        for duoi in ('-wal', '-shm'):
            p = Path(str(csdl.file) + duoi)
            if p.exists():
                p.unlink()
        tam = csdl.file.with_suffix('.khoi_phuc')
        shutil.copyfile(moi, tam)
        os.replace(tam, csdl.file)
    csdl.migrate()
    log.info('Đã khôi phục từ bản sao lưu tạo lúc %s; bản cũ lưu ở %s', thong_tin.get('tao_luc'), tu_dong)
    return {'tao_luc': thong_tin.get('tao_luc'), 'so_dong': thong_tin.get('so_dong'), 'ban_truoc': tu_dong.name}
