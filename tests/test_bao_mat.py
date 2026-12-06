"""Đăng nhập, phiên, CSRF, giới hạn đăng nhập sai."""
import pytest
from fastapi.testclient import TestClient

from backend.bao_mat import bam_mat_khau, kiem_mat_khau
from conftest import DIA_CHI, dang_nhap


def test_bam_mat_khau_khong_luu_ro_va_kiem_dung():
    b = bam_mat_khau('mat-khau-1')
    assert 'mat-khau-1' not in b and b.startswith('scrypt$')
    assert kiem_mat_khau('mat-khau-1', b)
    assert not kiem_mat_khau('mat-khau-2', b)
    assert bam_mat_khau('mat-khau-1') != b          # muối ngẫu nhiên
    assert not kiem_mat_khau('x', 'chuoi-hong')


def test_mat_khau_trong_csdl_da_bam(ung_dung):
    with ung_dung.state.csdl.ket_noi() as kn:
        for r in kn.execute('SELECT mat_khau_bam FROM tai_khoan'):
            assert r[0].startswith('scrypt$') and 'baove123' not in r[0] and 'quantri123' not in r[0]


def test_dang_nhap_dung_dat_cookie_httponly(an_danh):
    r = an_danh.post('/api/dang_nhap', json={'ten_dang_nhap': 'quantri', 'mat_khau': 'quantri123'})
    assert r.status_code == 200
    assert r.json()['vai_tro'] == 'quan_tri' and r.json()['csrf']
    cookie = r.headers['set-cookie']
    assert 'fg_phien=' in cookie and 'HttpOnly' in cookie and 'SameSite=strict' in cookie
    assert an_danh.get('/api/phien/kiem_tra').json()['phien']['ten_dang_nhap'] == 'quantri'


def test_dang_nhap_sai(an_danh):
    r = an_danh.post('/api/dang_nhap', json={'ten_dang_nhap': 'quantri', 'mat_khau': 'sai'})
    assert r.status_code == 401 and r.json()['loi'] == 'Sai tên đăng nhập hoặc mật khẩu.'
    r = an_danh.post('/api/dang_nhap', json={'ten_dang_nhap': 'khong-co', 'mat_khau': 'x'})
    assert r.status_code == 401 and r.json()['loi'] == 'Sai tên đăng nhập hoặc mật khẩu.'


def test_dang_nhap_du_lieu_sai(an_danh):
    r = an_danh.post('/api/dang_nhap', json={'ten_dang_nhap': '', 'mat_khau': 'x'})
    assert r.status_code == 422 and 'Tên đăng nhập' in r.json()['loi']
    r = an_danh.post('/api/dang_nhap', content=b'khong phai json', headers={'Content-Type': 'application/json'})
    assert r.status_code == 422 and 'JSON' in r.json()['loi']
    r = an_danh.post('/api/dang_nhap', json={'ten_dang_nhap': 'a', 'mat_khau': 'b', 'thua': 1})
    assert r.status_code == 422


def test_dang_nhap_sai_nhieu_lan_bi_khoa(an_danh, ung_dung):
    for _ in range(5):
        assert an_danh.post('/api/dang_nhap', json={'ten_dang_nhap': 'baove', 'mat_khau': 'sai'}).status_code == 401
    r = an_danh.post('/api/dang_nhap', json={'ten_dang_nhap': 'baove', 'mat_khau': 'baove123'})
    assert r.status_code == 429
    assert 'Thử lại sau' in r.json()['loi'] and r.json()['giay_cho'] > 0
    # khóa theo cả địa chỉ IP: đổi tên khác từ cùng máy cũng bị chặn
    r = an_danh.post('/api/dang_nhap', json={'ten_dang_nhap': 'quantri', 'mat_khau': 'quantri123'})
    assert r.status_code == 429


def test_dang_nhap_dung_xoa_dem_sai(an_danh):
    for _ in range(3):
        an_danh.post('/api/dang_nhap', json={'ten_dang_nhap': 'baove', 'mat_khau': 'sai'})
    assert an_danh.post('/api/dang_nhap', json={'ten_dang_nhap': 'baove', 'mat_khau': 'baove123'}).status_code == 200


def test_chua_dang_nhap_bi_401(an_danh):
    r = an_danh.get('/api/thong_ke')
    assert r.status_code == 401 and 'đăng nhập' in r.json()['loi']


def test_thieu_csrf_bi_403(ung_dung):
    c = dang_nhap(ung_dung, 'quantri', 'quantri123')
    del c.headers['X-CSRF-Token']
    r = c.post('/api/nhan_vien', json={'ma_nv': 'A1', 'ho_ten': 'Nguyễn A'})
    assert r.status_code == 403 and 'CSRF' in r.json()['loi']
    c.headers['X-CSRF-Token'] = 'sai'
    assert c.post('/api/nhan_vien', json={'ma_nv': 'A1', 'ho_ten': 'Nguyễn A'}).status_code == 403


def test_yeu_cau_tu_trang_khac_bi_chan(quan_tri):
    r = quan_tri.post('/api/nhan_vien', json={'ma_nv': 'A1', 'ho_ten': 'Nguyễn A'},
                      headers={'Origin': 'http://trang-xau.example'})
    assert r.status_code == 403 and 'sai nguồn' in r.json()['loi']


def test_dang_xuat_huy_phien(ung_dung):
    c = dang_nhap(ung_dung, 'baove', 'baove123')
    cookie = c.cookies.get('fg_phien')
    assert c.post('/api/dang_xuat').status_code == 200
    assert c.get('/api/phien/kiem_tra').json()['phien'] is None
    assert c.get('/api/nguoi_la').status_code == 401
    # dùng lại cookie cũ cũng không được
    c2 = TestClient(ung_dung, base_url=DIA_CHI, cookies={'fg_phien': cookie})
    assert c2.get('/api/phien/kiem_tra').json()['phien'] is None
    assert c2.get('/api/nguoi_la').status_code == 401


def test_tieu_de_bao_mat(an_danh):
    r = an_danh.get('/')
    assert "default-src 'self'" in r.headers['content-security-policy']
    assert r.headers['x-frame-options'] == 'DENY'


def test_kiem_tra_phien_cong_khai(an_danh, ung_dung):
    assert an_danh.get('/api/phien/kiem_tra').json() == {'phien': None}
    c = dang_nhap(ung_dung, 'baove', 'baove123')
    assert c.get('/api/phien/kiem_tra').json()['phien']['vai_tro'] == 'bao_ve'


def test_dat_mat_khau_huy_phien_cu(ung_dung):
    c = dang_nhap(ung_dung, 'baove', 'baove123')
    ql = ung_dung.state.phien
    with pytest.raises(ValueError):
        ql.dat_mat_khau('baove', 'ngan')
    assert ql.dat_mat_khau('khong-co', 'mat-khau-dai-du') is False
    assert ql.dat_mat_khau('baove', 'mat-khau-moi-123') is True
    assert c.get('/api/nguoi_la').status_code == 401                 # phiên cũ bị hủy
    an = TestClient(ung_dung, base_url=DIA_CHI)
    assert an.post('/api/dang_nhap', json={'ten_dang_nhap': 'baove', 'mat_khau': 'baove123'}).status_code == 401
    assert an.post('/api/dang_nhap', json={'ten_dang_nhap': 'baove', 'mat_khau': 'mat-khau-moi-123'}).status_code == 200
