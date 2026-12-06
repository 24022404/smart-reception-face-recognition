"""Cấu hình đọc từ biến môi trường. Mọi biến đều có tiền tố FACEGREET_ và có giá trị mặc định."""
import os
from dataclasses import dataclass, field
from pathlib import Path

GOC = Path(__file__).resolve().parent.parent


def _so(ten, mac_dinh, thap=None, cao=None):
    gia_tri = os.environ.get(ten, '').strip()
    if not gia_tri:
        return mac_dinh
    try:
        so = type(mac_dinh)(gia_tri)
    except ValueError:
        raise SystemExit(f'Biến môi trường {ten}="{gia_tri}" không hợp lệ: cần một số.')
    if (thap is not None and so < thap) or (cao is not None and so > cao):
        raise SystemExit(f'Biến môi trường {ten}={so} nằm ngoài khoảng cho phép [{thap}, {cao}].')
    return so


def _co(ten, mac_dinh):
    gia_tri = os.environ.get(ten, '').strip().lower()
    if not gia_tri:
        return mac_dinh
    return gia_tri in ('1', 'true', 'yes', 'co', 'bat')


@dataclass
class CauHinh:
    host: str = field(default_factory=lambda: os.environ.get('FACEGREET_HOST', '127.0.0.1'))
    cong: int = field(default_factory=lambda: _so('FACEGREET_CONG', 8000, 1, 65535))
    thu_muc_du_lieu: Path = field(default_factory=lambda: Path(os.environ.get('FACEGREET_DU_LIEU', GOC / 'du_lieu')))
    thu_muc_mo_hinh: Path = field(default_factory=lambda: Path(os.environ.get('FACEGREET_MO_HINH', GOC / 'mo_hinh')))
    camera_gia: bool = field(default_factory=lambda: _co('FACEGREET_CAMERA_GIA', False))
    ngay_giu_anh_nguoi_la: int = field(default_factory=lambda: _so('FACEGREET_NGAY_GIU_ANH', 7, 1, 365))
    khung_toi_da_kb: int = field(default_factory=lambda: _so('FACEGREET_KHUNG_TOI_DA_KB', 1536, 64, 10240))
    sao_luu_toi_da_mb: int = field(default_factory=lambda: _so('FACEGREET_SAO_LUU_TOI_DA_MB', 200, 1, 4096))
    phut_phien: int = field(default_factory=lambda: _so('FACEGREET_PHUT_PHIEN', 480, 5, 10080))
    so_lan_sai_toi_da: int = field(default_factory=lambda: _so('FACEGREET_SO_LAN_SAI', 5, 1, 100))
    phut_khoa_dang_nhap: int = field(default_factory=lambda: _so('FACEGREET_PHUT_KHOA', 15, 1, 1440))
    giay_cho_csdl: float = field(default_factory=lambda: _so('FACEGREET_GIAY_CHO_CSDL', 3.0, 0.05, 60.0))
    muc_log: str = field(default_factory=lambda: os.environ.get('FACEGREET_LOG', 'INFO').upper())

    @property
    def file_csdl(self):
        return self.thu_muc_du_lieu / 'facegreet.db'

    @property
    def file_khoa(self):
        return self.thu_muc_du_lieu / 'khoa_ma_hoa.key'

    @property
    def thu_muc_log(self):
        return self.thu_muc_du_lieu / 'log'

    @property
    def thu_muc_sao_luu_tu_dong(self):
        return self.thu_muc_du_lieu / 'sao_luu_tu_dong'


THU_MUC_WEB = GOC / 'web'
THU_MUC_MAU_DEMO = GOC / 'mau_demo'
