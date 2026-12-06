"""Kết nối SQLite và chạy migration.

Mỗi thao tác mở một kết nối riêng (rẻ với SQLite) để nhiều luồng dùng an toàn
và để khôi phục sao lưu có thể thay file cơ sở dữ liệu.
"""
import contextlib
import logging
import sqlite3
import threading
from pathlib import Path

log = logging.getLogger('facegreet.csdl')
THU_MUC_MIGRATION = Path(__file__).resolve().parent / 'migrations'


class CsdlBan(Exception):
    """Cơ sở dữ liệu đang bị khóa bởi tiến trình khác quá thời gian chờ."""


class CoSoDuLieu:
    def __init__(self, file, giay_cho=3.0):
        self.file = Path(file)
        self.giay_cho = giay_cho
        self.khoa_thay_file = threading.RLock()

    def _mo(self):
        ket_noi = sqlite3.connect(self.file, timeout=self.giay_cho, isolation_level=None)
        ket_noi.row_factory = sqlite3.Row
        ket_noi.execute('PRAGMA foreign_keys = ON')
        ket_noi.execute(f'PRAGMA busy_timeout = {int(self.giay_cho * 1000)}')
        return ket_noi

    @contextlib.contextmanager
    def ket_noi(self, ghi=False):
        """ghi=True: bọc trong giao dịch BEGIN IMMEDIATE, tự commit hoặc rollback."""
        with self.khoa_thay_file:
            ket_noi = self._mo()
            try:
                if ghi:
                    ket_noi.execute('BEGIN IMMEDIATE')
                yield ket_noi
                if ghi:
                    ket_noi.execute('COMMIT')
            except sqlite3.OperationalError as loi:
                if ghi and ket_noi.in_transaction:
                    ket_noi.execute('ROLLBACK')
                if 'locked' in str(loi) or 'busy' in str(loi):
                    log.warning('Cơ sở dữ liệu bận: %s', loi)
                    raise CsdlBan(str(loi)) from loi
                raise
            except BaseException:
                if ghi and ket_noi.in_transaction:
                    ket_noi.execute('ROLLBACK')
                raise
            finally:
                ket_noi.close()

    def migrate(self):
        """Chạy các file migrations/NNNN_*.sql chưa chạy. Trả về danh sách file vừa chạy."""
        self.file.parent.mkdir(parents=True, exist_ok=True)
        da_chay = []
        with self.ket_noi() as kn:
            kn.execute('PRAGMA journal_mode = WAL')
            kn.execute('CREATE TABLE IF NOT EXISTS schema_migrations (ten TEXT PRIMARY KEY, thoi_diem TEXT NOT NULL)')
            co_roi = {r['ten'] for r in kn.execute('SELECT ten FROM schema_migrations')}
            for file in sorted(THU_MUC_MIGRATION.glob('*.sql')):
                if file.name in co_roi:
                    continue
                sql = file.read_text(encoding='utf-8')
                kn.execute('BEGIN IMMEDIATE')
                try:
                    for cau in _tach_cau_lenh(sql):
                        kn.execute(cau)
                    kn.execute("INSERT INTO schema_migrations VALUES (?, datetime('now', 'localtime'))", (file.name,))
                    kn.execute('COMMIT')
                except Exception:
                    kn.execute('ROLLBACK')
                    raise
                da_chay.append(file.name)
                log.info('Đã chạy migration %s', file.name)
        return da_chay

    def phien_ban_luoc_do(self):
        with self.ket_noi() as kn:
            return [r['ten'] for r in kn.execute('SELECT ten FROM schema_migrations ORDER BY ten')]


def _tach_cau_lenh(sql):
    """Tách script thành từng câu lệnh hoàn chỉnh (giữ được giao dịch quanh cả file)."""
    cau, ket_qua = '', []
    for dong in sql.splitlines(keepends=True):
        cau += dong
        if sqlite3.complete_statement(cau):
            if cau.strip():
                ket_qua.append(cau)
            cau = ''
    if cau.strip() and not all(d.strip().startswith('--') or not d.strip() for d in cau.splitlines()):
        raise ValueError('Migration có câu lệnh chưa kết thúc bằng dấu chấm phẩy')
    return ket_qua
