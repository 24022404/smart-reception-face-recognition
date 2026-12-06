"""Hàng chờ người lạ: duyệt, từ chối, đăng ký thành nhân viên, xử lý trùng, xóa ảnh quá hạn."""
from datetime import datetime, timedelta

from conftest import chay_canh

NV = {'ma_nv': 'NV900', 'ho_ten': 'Đỗ Minh Khoa', 'danh_xung': 'Anh'}


def tao_nguoi_la(client):
    chay_canh(client, 'nguoi_la')
    return client.get('/api/nguoi_la').json()['muc'][0]


def test_duyet_cho_vao(ung_dung_demo, bao_ve, quan_tri):
    nl = tao_nguoi_la(bao_ve)
    r = bao_ve.post(f'/api/nguoi_la/{nl["id"]}/cho_vao')
    assert r.status_code == 200 and r.json()['trang_thai'] == 'cho_vao' and r.json()['nguoi_xu_ly'] == 'baove'
    # bấm lần hai (bấm đúp, hoặc hai bảo vệ cùng bấm) -> báo đã xử lý, không ghi hai lần
    r2 = bao_ve.post(f'/api/nguoi_la/{nl["id"]}/cho_vao')
    assert r2.status_code == 409 and 'đã được xử lý' in r2.json()['loi']
    assert quan_tri.get('/api/ra_vao?loai=khach_duoc_duyet').json()['tong'] == 1
    assert bao_ve.get('/api/nguoi_la').json()['so_cho_duyet'] == 0
    assert bao_ve.get('/api/nguoi_la?trang_thai=cho_vao').json()['muc'][0]['id'] == nl['id']


def test_tu_choi(ung_dung_demo, bao_ve, quan_tri):
    nl = tao_nguoi_la(bao_ve)
    assert bao_ve.post(f'/api/nguoi_la/{nl["id"]}/tu_choi').json()['trang_thai'] == 'tu_choi'
    assert bao_ve.post(f'/api/nguoi_la/{nl["id"]}/cho_vao').status_code == 409
    assert quan_tri.get('/api/ra_vao?loai=tu_choi').json()['tong'] == 1


def test_nguoi_la_khong_ton_tai(bao_ve):
    assert bao_ve.post('/api/nguoi_la/999/cho_vao').status_code == 404
    assert bao_ve.get('/api/nguoi_la/999/anh').status_code == 404
    assert bao_ve.get('/api/nguoi_la?trang_thai=bay').status_code == 422


def test_dang_ky_thanh_nhan_vien_roi_duoc_chao(ung_dung_demo, bao_ve, quan_tri):
    nl = tao_nguoi_la(bao_ve)
    assert bao_ve.post(f'/api/nguoi_la/{nl["id"]}/dang_ky', json=NV).status_code == 403
    r = quan_tri.post(f'/api/nguoi_la/{nl["id"]}/dang_ky', json=NV)
    assert r.status_code == 201, r.text
    assert r.json()['goc_da_chup'] == ['thang']
    assert bao_ve.get('/api/nguoi_la?trang_thai=da_dang_ky').json()['muc'][0]['nhan_vien_id'] == r.json()['id']
    assert quan_tri.post(f'/api/nguoi_la/{nl["id"]}/dang_ky', json={**NV, 'ma_nv': 'NV901'}).status_code == 409
    # người vừa đăng ký đi qua cổng lần nữa -> được chào tên
    kq = [k['mat'][0] for k in chay_canh(bao_ve, 'nguoi_la', may='may-2') if k['mat']]
    assert [m for m in kq if m['trang_thai'] == 'nhan_ra' and m['ho_ten'] == 'Đỗ Minh Khoa']


def test_dang_ky_tu_nguoi_la_du_lieu_sai(ung_dung_demo, bao_ve, quan_tri):
    nl = tao_nguoi_la(bao_ve)
    r = quan_tri.post(f'/api/nguoi_la/{nl["id"]}/dang_ky', json={'ho_ten': 'A'})
    assert r.status_code == 422
    r = quan_tri.post(f'/api/nguoi_la/{nl["id"]}/dang_ky', json={'ma_nv': 'DEMO-01', 'ho_ten': 'A'})
    assert r.status_code == 409
    assert bao_ve.get('/api/nguoi_la').json()['so_cho_duyet'] == 1     # không đổi trạng thái khi lỗi


def test_xoa_anh_nguoi_la_qua_han(ung_dung_demo, bao_ve, quan_tri):
    nl = tao_nguoi_la(bao_ve)
    dv = ung_dung_demo.state.dv
    assert dv.don_anh_nguoi_la() == 0                      # chưa quá hạn: giữ nguyên
    cu = (datetime.now() - timedelta(days=8)).isoformat(' ', 'seconds')
    with dv.csdl.ket_noi(ghi=True) as kn:
        kn.execute('UPDATE nguoi_la SET lan_dau = ?, lan_cuoi = ? WHERE id = ?', (cu, cu, nl['id']))
    assert dv.don_anh_nguoi_la() == 1
    r = bao_ve.get(f'/api/nguoi_la/{nl["id"]}/anh')
    assert r.status_code == 410 and 'hạn lưu trữ' in r.json()['loi']
    assert bao_ve.get('/api/nguoi_la').json()['muc'][0]['co_anh'] is False
    r = quan_tri.post(f'/api/nguoi_la/{nl["id"]}/dang_ky', json=NV)
    assert r.status_code == 410
    # số ngày giữ chỉnh được ở cài đặt
    quan_tri.patch('/api/cai_dat', json={'ngay_giu_anh_nguoi_la': 30})
    assert dv.cai_dat()['ngay_giu_anh_nguoi_la'] == 30
