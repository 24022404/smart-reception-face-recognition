"""Màn hình cổng: nhận diện qua nhiều khung, chào theo giờ, ghi giờ đến, người lạ vào hàng chờ, giả mạo."""
from datetime import datetime

import pytest

from backend import dich_vu
from conftest import chay_canh, khung

JPEG = {'Content-Type': 'image/jpeg'}


def mat_cuoi(kq):
    return [k['mat'][0] for k in kq if k['mat']]


def test_nhan_vien_duoc_chao_va_ghi_mot_lan(ung_dung_demo, bao_ve, quan_tri):
    kq = mat_cuoi(chay_canh(bao_ve, 'nhan_vien'))
    assert kq[0]['trang_thai'] == 'dang_xac_minh'
    nhan = [m for m in kq if m['trang_thai'] == 'nhan_ra']
    assert nhan, kq
    assert nhan[0]['ho_ten'] == 'Lê Thu Hà' and nhan[0]['loi_chao'].endswith('chị Hà!')
    assert nhan[0]['loi_chao'].startswith('Chào buổi ')
    assert nhan[0]['do_giong'] > 0.5
    # đi qua lần nữa (vết mặt mới, máy cổng khác): vẫn chào nhưng không ghi thêm vì trong thời gian chống lặp
    lan2 = [m for m in mat_cuoi(chay_canh(bao_ve, 'nhan_vien', may='may-2')) if m['trang_thai'] == 'nhan_ra']
    assert lan2 and lan2[0]['da_ghi'] is False
    nk = quan_tri.get('/api/ra_vao?loai=nhan_vien').json()
    assert nk['tong'] == 1 and nk['muc'][0]['ten_hien_thi'] == 'Lê Thu Hà'
    assert nk['muc'][0]['thoi_diem'][:10] == datetime.now().strftime('%Y-%m-%d')
    tk = quan_tri.get('/api/thong_ke').json()
    assert tk['den_hom_nay'] == 1 and tk['gio_den_hom_nay'][0]['ho_ten'] == 'Lê Thu Hà'


def test_nhan_vien_bi_tat_thi_khong_duoc_chao(ung_dung_demo, bao_ve, quan_tri):
    nv = [n for n in quan_tri.get('/api/nhan_vien').json()['muc'] if n['ma_nv'] == 'DEMO-01'][0]
    quan_tri.patch(f'/api/nhan_vien/{nv["id"]}', json={'dang_hoat_dong': False})
    kq = mat_cuoi(chay_canh(bao_ve, 'nhan_vien'))
    assert not [m for m in kq if m['trang_thai'] == 'nhan_ra']
    assert [m for m in kq if m['trang_thai'] == 'nguoi_la']


def test_nguoi_la_vao_hang_cho_mot_lan(ung_dung_demo, bao_ve):
    kq = mat_cuoi(chay_canh(bao_ve, 'nguoi_la'))
    la = [m for m in kq if m['trang_thai'] == 'nguoi_la']
    assert la and 'bảo vệ' in la[0]['thong_bao']
    chay_canh(bao_ve, 'nguoi_la', may='may-2')
    hc = bao_ve.get('/api/nguoi_la').json()
    assert hc['so_cho_duyet'] == 1 and hc['muc'][0]['so_lan_thay'] >= 2 and hc['muc'][0]['co_anh']
    anh = bao_ve.get(f'/api/nguoi_la/{hc["muc"][0]["id"]}/anh')
    assert anh.status_code == 200 and anh.content[:2] == b'\xff\xd8'


def test_anh_tren_man_hinh_bi_bao_gia_mao(ung_dung_demo, bao_ve, quan_tri):
    kq = mat_cuoi(chay_canh(bao_ve, 'gia_mao'))
    assert not [m for m in kq if m['trang_thai'] == 'nhan_ra'], 'ảnh nhân viên trên điện thoại không được chào'
    gm = [m for m in kq if m['trang_thai'] == 'gia_mao']
    assert gm and 'màn hình' in gm[0]['thong_bao']
    nk = quan_tri.get('/api/ra_vao?loai=gia_mao').json()
    assert nk['tong'] == 1
    assert bao_ve.get('/api/nguoi_la').json()['so_cho_duyet'] == 0


def test_khung_trong_khong_co_mat(ung_dung_demo, bao_ve):
    kq = chay_canh(bao_ve, 'trong', so=3)
    assert all(k['mat'] == [] for k in kq) and kq[0]['kich_thuoc'] == [640, 480]


@pytest.mark.parametrize('noi_dung,ma,chua', [
    (b'', 400, 'rỗng'), (b'abc', 400, 'hỏng'), (b'\xff\xd8\xff\xe0' + b'0' * 100, 400, 'hỏng'),
])
def test_khung_hinh_hong(bao_ve, noi_dung, ma, chua):
    r = bao_ve.post('/api/cong/khung', content=noi_dung, headers=JPEG)
    assert r.status_code == ma and chua in r.json()['loi']


def test_khung_hinh_qua_lon(bao_ve):
    r = bao_ve.post('/api/cong/khung', content=b'0' * (1536 * 1024 + 1), headers=JPEG)
    assert r.status_code == 413 and 'quá lớn' in r.json()['loi']


def test_ma_may_cong_sai(bao_ve):
    r = bao_ve.post('/api/cong/khung?may=../x', content=khung('trong', 0), headers=JPEG)
    assert r.status_code == 422


def test_mat_camera_duoc_bao(ung_dung, bao_ve, monkeypatch):
    bao_ve.post('/api/cong/khung?may=cua-1', content=khung('trong', 0), headers=JPEG)
    tt = bao_ve.get('/api/cong/trang_thai').json()['cong']
    assert tt[0]['may'].endswith('cua-1') and not tt[0]['mat_camera']
    monkeypatch.setattr(dich_vu, 'GIAY_MAT_CAMERA', 0)
    tt = bao_ve.get('/api/cong/trang_thai').json()['cong']
    assert tt[0]['mat_camera']


@pytest.mark.parametrize('gio,buoi', [(7, 'buổi sáng'), (12, 'buổi trưa'), (15, 'buổi chiều'), (20, 'buổi tối'),
                                      (2, 'buổi tối')])
def test_loi_chao_theo_gio(gio, buoi):
    nv = {'ho_ten': 'Trần Quốc Bảo', 'danh_xung': 'Anh'}
    assert dich_vu.loi_chao(nv, datetime(2026, 1, 1, gio)) == f'Chào {buoi}, anh Bảo!'
    assert dich_vu.loi_chao({'ho_ten': 'Trần Quốc Bảo', 'danh_xung': ''}, datetime(2026, 1, 1, gio)) == \
        f'Chào {buoi}, Trần Quốc Bảo!'
