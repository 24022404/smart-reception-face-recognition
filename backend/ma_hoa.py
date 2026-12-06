"""Mã hóa dữ liệu khuôn mặt (vector và ảnh) bằng Fernet (AES-128-CBC + HMAC-SHA256).

Khóa nằm trong file khoa_ma_hoa.key cạnh cơ sở dữ liệu, được tạo ở lần chạy đầu.
Mất file khóa thì không đọc lại được dữ liệu khuôn mặt (họ tên, nhật ký vẫn đọc được).
"""
import hashlib
import os

import numpy as np
from cryptography.fernet import Fernet, InvalidToken


class LoiGiaiMa(Exception):
    pass


class BoMaHoa:
    def __init__(self, file_khoa):
        file_khoa.parent.mkdir(parents=True, exist_ok=True)
        if not file_khoa.exists():
            khoa = Fernet.generate_key()
            tam = file_khoa.with_suffix('.tam')
            tam.write_bytes(khoa)
            os.replace(tam, file_khoa)
        self.khoa = file_khoa.read_bytes().strip()
        self._f = Fernet(self.khoa)

    @property
    def dau_van_tay(self):
        """Mã nhận dạng khóa (không lộ khóa), dùng để kiểm tra bản sao lưu có cùng khóa không."""
        return hashlib.sha256(self.khoa).hexdigest()[:16]

    def ma(self, du_lieu: bytes) -> bytes:
        return self._f.encrypt(du_lieu)

    def giai(self, du_lieu: bytes) -> bytes:
        try:
            return self._f.decrypt(bytes(du_lieu))
        except InvalidToken as loi:
            raise LoiGiaiMa('Không giải mã được dữ liệu khuôn mặt: sai khóa mã hóa') from loi

    def ma_vector(self, v: np.ndarray) -> bytes:
        return self.ma(np.asarray(v, dtype=np.float32).tobytes())

    def giai_vector(self, du_lieu: bytes) -> np.ndarray:
        return np.frombuffer(self.giai(du_lieu), dtype=np.float32)
