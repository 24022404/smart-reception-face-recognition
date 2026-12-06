"""Nhân viên: kiểm tra dữ liệu, thêm, sửa, xóa, bật/tắt, đăng ký 5 góc bằng model thật."""
import cv2
import numpy as np
import pytest

from backend import camera_gia
from backend.dich_vu import GOC_CHUP

NV = {'ma_nv': 'NV001', 'ho_ten': 'Nguyễn Thị Mai', 'danh_xung': 'Chị', 'phong_ban': 'Nhân sự'}
JPEG = {'Content-Type': 'image/jpeg'}


def test_them_sua_xoa(quan_tri):
    r = quan_tri.post('/api/nhan_vien', json=NV)
    assert r.status_code == 201
    nv = r.json()
    assert nv['ho_ten'] == 'Nguyễn Thị Mai' and nv['dang_hoat_dong'] and nv['goc_da_chup'] == []
    r = quan_tri.patch(f'/api/nhan_vien/{nv["id"]}', json={'ho_ten': '  Nguyễn   Thị Mai Anh ', 'dang_hoat_dong': False})
    assert r.status_code == 200 and r.json()['ho_ten'] == 'Nguyễn Thị Mai Anh' and not r.json()['dang_hoat_dong']
    assert quan_tri.get('/api/nhan_vien?tim=mai anh').json()['muc'][0]['id'] == nv['id']
    assert quan_tri.get('/api/nhan_vien?tim=khong-ai').json()['muc'] == []
    assert quan_tri.delete(f'/api/nhan_vien/{nv["id"]}').status_code == 200
    assert nv['id'] not in [n['id'] for n in quan_tri.get('/api/nhan_vien').json()['muc']]
    r = quan_tri.patch(f'/api/nhan_vien/{nv["id"]}', json={'ho_ten': 'Không còn'})
    assert r.status_code == 404 and 'Không tìm thấy nhân viên' in r.json()['loi']


@pytest.mark.parametrize('du_lieu,chua', [
    ({'ho_ten': 'A'}, 'Thiếu mã nhân viên'),
    ({'ma_nv': 'X1'}, 'Thiếu họ tên'),
    ({'ma_nv': 'X1', 'ho_ten': '   '}, 'Họ tên không được để trống'),
    ({'ma_nv': 'X 1', 'ho_ten': 'A'}, 'Mã nhân viên chỉ gồm'),
    ({'ma_nv': 'X1', 'ho_ten': 'A' * 81}, 'Họ tên quá dài'),
    ({'ma_nv': 'X1', 'ho_ten': 123}, 'Họ tên phải là chữ'),
    ({'ma_nv': 'X1', 'ho_ten': 'A', 'dang_hoat_dong': 'co'}, 'đúng hoặc sai'),
    ({'ma_nv': 'X1', 'ho_ten': 'A', 'luong': 1}, 'không được phép'),
])
def test_du_lieu_sai_bi_tu_choi(quan_tri, du_lieu, chua):
    r = quan_tri.post('/api/nhan_vien', json=du_lieu)
    assert r.status_code == 422, r.text
    assert chua in r.json()['loi']


def test_trung_ma_nhan_vien(quan_tri):
    assert quan_tri.post('/api/nhan_vien', json=NV).status_code == 201
    r = quan_tri.post('/api/nhan_vien', json={**NV, 'ma_nv': 'nv001'})
    assert r.status_code == 409 and 'đã có người dùng' in r.json()['loi']
    b = quan_tri.post('/api/nhan_vien', json={**NV, 'ma_nv': 'NV002'}).json()
    assert quan_tri.patch(f'/api/nhan_vien/{b["id"]}', json={'ma_nv': 'NV001'}).status_code == 409


def test_sua_rong_va_id_sai(quan_tri):
    nv = quan_tri.post('/api/nhan_vien', json=NV).json()
    assert quan_tri.patch(f'/api/nhan_vien/{nv["id"]}', json={}).status_code == 422
    assert quan_tri.patch('/api/nhan_vien/9999', json={'ho_ten': 'B'}).status_code == 404
    assert quan_tri.patch('/api/nhan_vien/abc', json={'ho_ten': 'B'}).status_code == 422
    r = quan_tri.get('/api/khong_ton_tai')
    assert r.status_code == 404 and r.headers['content-type'].startswith('application/json'), r.text


def test_dang_ky_du_5_goc_roi_duoc_nhan_ra(quan_tri):
    nv = quan_tri.post('/api/nhan_vien', json=NV).json()
    for goc in GOC_CHUP:
        r = quan_tri.put(f'/api/nhan_vien/{nv["id"]}/khuon_mat/{goc}', content=camera_gia.khung_goc(goc), headers=JPEG)
        assert r.status_code == 200, r.text
    assert r.json()['goc_da_chup'] == list(GOC_CHUP)
    anh = quan_tri.get(f'/api/nhan_vien/{nv["id"]}/anh')
    assert anh.status_code == 200 and anh.headers['content-type'] == 'image/jpeg'
    # dữ liệu khuôn mặt trong CSDL đã mã hóa (không phải mảng float thô, không phải JPEG thô)
    with quan_tri.app.state.csdl.ket_noi() as kn:
        for r in kn.execute('SELECT vector_ma_hoa, anh_ma_hoa FROM khuon_mat'):
            assert bytes(r[0]).startswith(b'gAAAA') and bytes(r[1]).startswith(b'gAAAA')
            assert not bytes(r[1]).startswith(b'\xff\xd8')
    # chụp lại một góc thì thay ảnh cũ
    r = quan_tri.put(f'/api/nhan_vien/{nv["id"]}/khuon_mat/thang', content=camera_gia.khung_goc('thang'), headers=JPEG)
    assert r.status_code == 200 and len(r.json()['goc_da_chup']) == 5
    assert quan_tri.delete(f'/api/nhan_vien/{nv["id"]}/khuon_mat/tren').json()['goc_da_chup'] == ['thang', 'trai', 'phai', 'duoi']
    assert quan_tri.delete(f'/api/nhan_vien/{nv["id"]}/khuon_mat/tren').status_code == 404


def test_dang_ky_anh_khong_dung_duoc(quan_tri):
    nv = quan_tri.post('/api/nhan_vien', json=NV).json()
    url = f'/api/nhan_vien/{nv["id"]}/khuon_mat/thang'
    r = quan_tri.put(url, content=camera_gia.khung_jpeg('trong', 0), headers=JPEG)
    assert r.status_code == 422 and 'Không thấy khuôn mặt' in r.json()['loi']
    r = quan_tri.put(url, content=b'day-khong-phai-anh', headers=JPEG)
    assert r.status_code == 422 and 'Khung hình hỏng' in r.json()['loi']
    r = quan_tri.put(url, content=b'', headers=JPEG)
    assert r.status_code == 422 and 'rỗng' in r.json()['loi']
    r = quan_tri.put(f'/api/nhan_vien/{nv["id"]}/khuon_mat/nghieng', content=camera_gia.khung_goc('thang'), headers=JPEG)
    assert r.status_code == 422 and 'Góc chụp không hợp lệ' in r.json()['loi']
    # ảnh trên màn hình điện thoại -> bị chống giả mạo chặn
    r = quan_tri.put(url, content=camera_gia.khung_jpeg('gia_mao', 20), headers=JPEG)
    assert r.status_code == 422 and 'không phải người thật' in r.json()['loi']
    # mặt quá nhỏ
    r = quan_tri.put(url, content=camera_gia.khung_nguoi('moi01', 'thang', 0.45), headers=JPEG)
    assert r.status_code == 422 and 'Mặt quá nhỏ' in r.json()['loi']
    # ảnh quá tối
    anh = cv2.imdecode(np.frombuffer(camera_gia.khung_goc('thang'), np.uint8), cv2.IMREAD_COLOR)
    toi = cv2.imencode('.jpg', (anh * 0.15).astype(np.uint8))[1].tobytes()
    r = quan_tri.put(url, content=toi, headers=JPEG)
    assert r.status_code == 422 and 'quá tối' in r.json()['loi']


def test_hai_nguoi_trong_khung(quan_tri):
    nv = quan_tri.post('/api/nhan_vien', json=NV).json()
    a = cv2.imdecode(np.frombuffer(camera_gia.khung_nguoi('moi01', 'thang', 0.8), np.uint8), cv2.IMREAD_COLOR)
    b = cv2.imdecode(np.frombuffer(camera_gia.khung_nguoi('la01', 'thang', 0.8), np.uint8), cv2.IMREAD_COLOR)
    ghep = np.hstack([a[:, 120:440], b[:, 120:440]])
    r = quan_tri.put(f'/api/nhan_vien/{nv["id"]}/khuon_mat/thang', content=cv2.imencode('.jpg', ghep)[1].tobytes(),
                     headers=JPEG)
    assert r.status_code == 422 and 'Thấy 2 khuôn mặt' in r.json()['loi']


def test_goc_sau_la_nguoi_khac_bi_chan(quan_tri):
    nv = quan_tri.post('/api/nhan_vien', json=NV).json()
    assert quan_tri.put(f'/api/nhan_vien/{nv["id"]}/khuon_mat/thang', content=camera_gia.khung_goc('thang'),
                        headers=JPEG).status_code == 200
    r = quan_tri.put(f'/api/nhan_vien/{nv["id"]}/khuon_mat/trai', content=camera_gia.khung_nguoi('la01', 'trai'),
                     headers=JPEG)
    assert r.status_code == 422 and 'không giống ảnh góc' in r.json()['loi']


def test_khong_dang_ky_mot_nguoi_hai_lan(ung_dung_demo, quan_tri):
    nv = quan_tri.post('/api/nhan_vien', json=NV).json()
    r = quan_tri.put(f'/api/nhan_vien/{nv["id"]}/khuon_mat/thang', content=camera_gia.khung_nguoi('nv01'), headers=JPEG)
    assert r.status_code == 409 and 'Lê Thu Hà' in r.json()['loi']


def test_xoa_du_lieu_demo(ung_dung_demo, quan_tri):
    quan_tri.post('/api/nhan_vien', json=NV)
    assert quan_tri.delete('/api/du_lieu_demo').json() == {'da_xoa': 3}
    con = quan_tri.get('/api/nhan_vien').json()['muc']
    assert [n['ma_nv'] for n in con] == ['NV001']
