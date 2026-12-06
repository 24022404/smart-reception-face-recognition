"""Quyền được kiểm tra ở backend: ẩn nút trên giao diện là chưa đủ."""
import pytest

CHI_QUAN_TRI = [
    ('get', '/api/nhan_vien'), ('post', '/api/nhan_vien'), ('patch', '/api/nhan_vien/1'),
    ('delete', '/api/nhan_vien/1'), ('get', '/api/nhan_vien/1/anh'), ('put', '/api/nhan_vien/1/khuon_mat/thang'),
    ('delete', '/api/nhan_vien/1/khuon_mat/thang'), ('delete', '/api/du_lieu_demo'), ('get', '/api/ra_vao'),
    ('get', '/api/ra_vao.csv'), ('get', '/api/thong_ke'), ('get', '/api/cai_dat'), ('patch', '/api/cai_dat'),
    ('get', '/api/sao_luu'), ('post', '/api/khoi_phuc'), ('post', '/api/nguoi_la/1/dang_ky'),
]
CA_HAI = [('post', '/api/cong/nhan_dien?vet=1'), ('post', '/api/cong/vet'), ('post', '/api/cong/nhap_ma'),
          ('post', '/api/cong/goi_bao_ve'), ('get', '/api/cong/trang_thai'), ('get', '/api/nguoi_la'),
          ('get', '/api/nguoi_la/1/anh'), ('post', '/api/nguoi_la/1/cho_vao'), ('post', '/api/nguoi_la/1/tu_choi'),
          ('get', '/api/yeu_cau'), ('get', '/api/yeu_cau/1/anh'), ('post', '/api/yeu_cau/1/mo_cua'),
          ('get', '/api/camera_gia'), ('get', '/api/camera_gia/anh/nv01'),
          ('post', '/api/dang_xuat')]


@pytest.mark.parametrize('phuong_thuc,duong', CHI_QUAN_TRI + CA_HAI)
def test_an_danh_bi_401(an_danh, phuong_thuc, duong):
    r = getattr(an_danh, phuong_thuc)(duong)
    assert r.status_code == 401, (duong, r.status_code, r.text)


@pytest.mark.parametrize('phuong_thuc,duong', CHI_QUAN_TRI)
def test_bao_ve_khong_vao_duoc_chuc_nang_quan_tri(bao_ve, phuong_thuc, duong):
    kw = {'json': {'ma_nv': 'X1', 'ho_ten': 'Thử'}} if phuong_thuc in ('post', 'patch') and 'khoi_phuc' not in duong else {}
    r = getattr(bao_ve, phuong_thuc)(duong, **kw)
    assert r.status_code == 403, (duong, r.status_code, r.text)
    assert r.json()['loi'] == 'Việc này cần tài khoản quản trị. Đăng xuất rồi đăng nhập bằng tài khoản quản trị.'


def test_bao_ve_dung_duoc_chuc_nang_cong(bao_ve):
    assert bao_ve.get('/api/nguoi_la').status_code == 200
    assert bao_ve.get('/api/cong/trang_thai').status_code == 200
    assert bao_ve.get('/api/camera_gia').status_code == 200


def test_trang_can_dang_nhap_chuyen_huong(an_danh):
    # ứng dụng một trang: máy chủ vẫn chặn trước khi gửi trang cần đăng nhập
    for duong in ('/cong', '/quan-tri', '/quan-tri/nhat-ky'):
        r = an_danh.get(duong, follow_redirects=False)
        assert r.status_code == 303 and r.headers['location'] == f'/dang-nhap?tiep={duong}', duong


def test_duong_dan_cu_chuyen_sang_duong_dan_moi(an_danh):
    # dấu trang, lối tắt của bản trước (/cong.html…) vẫn dùng được
    for cu, moi in (('/cong.html', '/cong'), ('/quan-tri.html', '/quan-tri'), ('/dang-nhap.html?tiep=/cong', '/dang-nhap?tiep=/cong'),
                    ('/index.html', '/')):
        r = an_danh.get(cu, follow_redirects=False)
        assert r.status_code == 301 and r.headers['location'] == moi, cu


def test_bao_ve_mo_trang_quan_tri_bi_403(bao_ve):
    # máy chủ trả mã 403 kèm khung ứng dụng; nội dung "Không đủ quyền" do trang dựng (kiểm ở e2e test_3)
    for duong in ('/quan-tri', '/quan-tri/sao-luu'):
        r = bao_ve.get(duong)
        assert r.status_code == 403 and 'id="ung-dung"' in r.text, duong
    assert bao_ve.get('/cong').status_code == 200


def test_trang_cong_khai_va_duong_dan_la(an_danh):
    assert an_danh.get('/').status_code == 200
    assert an_danh.get('/dang-nhap').status_code == 200
    for duong in ('/khong-co', '/khong-co.html', '/quan-tri/khong-co-muc-nay'):
        r = an_danh.get(duong, follow_redirects=False)
        assert r.status_code == 404 and 'id="ung-dung"' in r.text, duong     # trang tự hiện "Không tìm thấy trang"
    r = an_danh.get('/js/khong-co.js')
    assert r.status_code == 404 and r.json()['loi'] == 'Không tìm thấy địa chỉ này.'
    assert an_danh.get('/../backend/cau_hinh.py').status_code == 404
    assert an_danh.get('/%2e%2e/backend/cau_hinh.py').status_code == 404
    r = an_danh.get('/api/khong-co')
    assert r.status_code == 404 and r.json()['loi'] == 'Không tìm thấy địa chỉ này.'
