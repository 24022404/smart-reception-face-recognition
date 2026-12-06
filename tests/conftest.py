"""Cấu hình chung cho pytest: mỗi test dùng thư mục dữ liệu tạm riêng, model THẬT (không giả lập)."""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

GOC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GOC))

from backend import camera_gia  # noqa: E402
from backend.cau_hinh import CauHinh  # noqa: E402
from backend.khoi_tao import nap_nhan_vien_demo, tao_tai_khoan_demo  # noqa: E402
from backend.may_chu import tao_ung_dung  # noqa: E402

DIA_CHI = 'http://testserver'


def tao_cau_hinh(tmp_path, **them):
    ch = CauHinh()
    ch.thu_muc_du_lieu = tmp_path / 'du_lieu'
    ch.thu_muc_mo_hinh = GOC / 'mo_hinh'
    ch.giay_cho_csdl = 0.3
    for k, v in them.items():
        setattr(ch, k, v)
    return ch


@pytest.fixture
def ung_dung(tmp_path):
    ch = tao_cau_hinh(tmp_path)
    app = tao_ung_dung(ch, nap_mo_hinh=False)
    app.state.nhan_dien.nap()
    assert app.state.nhan_dien.trang_thai == 'san_sang', app.state.nhan_dien.loi
    tao_tai_khoan_demo(app.state.csdl, ch)
    return app


@pytest.fixture
def ung_dung_demo(ung_dung):
    assert nap_nhan_vien_demo(ung_dung.state.dv) == 3
    return ung_dung


def dang_nhap(app, ten, mat_khau):
    c = TestClient(app, base_url=DIA_CHI)
    r = c.post('/api/dang_nhap', json={'ten_dang_nhap': ten, 'mat_khau': mat_khau})
    assert r.status_code == 200, r.text
    c.headers['X-CSRF-Token'] = r.json()['csrf']
    return c


@pytest.fixture
def quan_tri(ung_dung):
    return dang_nhap(ung_dung, 'quantri', 'quantri123')


@pytest.fixture
def bao_ve(ung_dung):
    return dang_nhap(ung_dung, 'baove', 'baove123')


@pytest.fixture
def an_danh(ung_dung):
    return TestClient(ung_dung, base_url=DIA_CHI)


def khung(canh, i):
    return camera_gia.khung_jpeg(canh, i)


def chay_canh(client, canh, tu=0, so=None, buoc=1, may='thu'):
    """Gửi lần lượt các khung của một cảnh, trả về danh sách kết quả."""
    so = so or camera_gia.so_khung(canh)
    ket_qua = []
    for i in range(tu, tu + so, buoc):
        r = client.post(f'/api/cong/khung?may={may}', content=khung(canh, i), headers={'Content-Type': 'image/jpeg'})
        assert r.status_code == 200, r.text
        ket_qua.append(r.json())
    return ket_qua
