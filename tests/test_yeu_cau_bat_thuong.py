"""Chính sách mở cửa (B5), phương án dự phòng khi nhận diện thất bại, luật hành vi bất thường (I.5)."""
import pytest

from backend.bat_thuong import LuatBatThuong
from conftest import chay_canh


# ---------------- luật bất thường: kiểm bằng chuỗi vết có thời gian giả lập ----------------
def phat(luat, chuoi):
    """chuoi: [(giây, [mã vết đang thấy])] -> mọi cảnh báo sinh ra kèm giây."""
    ra = []
    for t, vet in chuoi:
        ra += [(t, c) for c in luat.cap_nhat(vet, t)]
    return ra


def test_lang_vang_bao_mot_lan_sau_n_giay():
    luat = LuatBatThuong(giay_lang_vang=10, giay_di_kem=4)
    cb = phat(luat, [(t * 0.5, [7]) for t in range(0, 40)])
    assert [(t, c['loai']) for t, c in cb] == [(10.0, 'lang_vang')]
    assert '10 giây' in cb[0][1]['noi_dung']


def test_lang_vang_dem_lai_khi_roi_di_lau():
    luat = LuatBatThuong(giay_lang_vang=10, giay_di_kem=4)
    chuoi = [(t * 0.5, [7]) for t in range(0, 16)] + [(t * 0.5, [7]) for t in range(30, 46)]   # 0-7.5s, nghỉ, 15-22.5s
    assert phat(luat, chuoi) == []


def test_nhan_vien_dung_lau_khong_bi_bao_lang_vang():
    luat = LuatBatThuong(giay_lang_vang=10, giay_di_kem=4)
    luat.cap_nhat([3], 0)
    luat.xac_thuc(3, 'Lê Thu Hà', 0.5)
    assert phat(luat, [(t * 0.5, [3]) for t in range(1, 40)]) == []


def test_di_kem_hai_nguoi_mot_lan_xac_thuc():
    luat = LuatBatThuong(giay_lang_vang=60, giay_di_kem=4)
    luat.cap_nhat([1, 2], 0)
    luat.xac_thuc(1, 'Lê Thu Hà', 1.0)
    cb = phat(luat, [(t, [1, 2]) for t in (1.5, 2, 3, 4, 5, 5.5)])
    assert [(t, c['loai']) for t, c in cb] == [(5.5, 'di_kem')]       # kết luận khi hết khoảng 4 giây
    assert '2 người qua cửa với một lần xác thực của Lê Thu Hà' in cb[0][1]['noi_dung']


def test_hai_nhan_vien_cung_xac_thuc_khong_phai_di_kem():
    luat = LuatBatThuong(giay_lang_vang=60, giay_di_kem=4)
    luat.cap_nhat([1, 2], 0)
    luat.xac_thuc(1, 'Lê Thu Hà', 1.0)
    luat.xac_thuc(2, 'Trần Quốc Bảo', 2.0)
    assert phat(luat, [(t, [1, 2]) for t in (3, 5, 6.5)]) == []


def test_nguoi_da_roi_di_truoc_khi_cua_mo_khong_tinh_di_kem():
    # cảnh "tong_hop": người giơ điện thoại rời khỏi hình 2,5 giây trước khi nhân viên tới và cửa mở
    luat = LuatBatThuong(giay_lang_vang=60, giay_di_kem=4)
    phat(luat, [(t * 0.5, [5]) for t in range(0, 10)])          # vết 5 thấy tới giây 4,5
    luat.cap_nhat([6], 7.0)
    luat.xac_thuc(6, 'Trần Quốc Bảo', 7.0)
    assert phat(luat, [(t, [6]) for t in (8, 9, 10, 11.5)]) == []


def test_nguoi_den_sau_khoang_thoi_gian_khong_tinh_di_kem():
    luat = LuatBatThuong(giay_lang_vang=60, giay_di_kem=4)
    luat.cap_nhat([1], 0)
    luat.xac_thuc(1, 'Lê Thu Hà', 0.5)
    assert phat(luat, [(1, [1]), (3, []), (6, [9]), (7, [9])]) == []


# ---------------- qua API, với video giả ----------------
def test_canh_di_kem_sinh_canh_bao(ung_dung_demo, bao_ve):
    # luật lảng vảng tính theo giờ thật: máy chậm phát cảnh lâu hơn 20 giây thì báo lảng vảng lẫn vào.
    # Test này chỉ kiểm luật đi kèm (lảng vảng có test riêng), nên đặt ngưỡng lảng vảng rất cao.
    ung_dung_demo.state.dv.sua_cai_dat({'giay_di_kem': 1, 'giay_lang_vang': 600})
    kq = chay_canh(bao_ve, 'di_kem', bao_vet=True, may='cong-a')
    cb = [c for k in kq for c in k['canh_bao']]
    assert [c['loai'] for c in cb] == ['di_kem'], cb
    assert 'Lê Thu Hà' in cb[0]['noi_dung'] and cb[0]['trang_thai'] == 'cho_xu_ly' and cb[0]['may'] == 'cong-a'
    ds = bao_ve.get('/api/yeu_cau').json()
    assert ds['so_cho_xu_ly'] >= 1 and ds['muc'][0]['loai'] == 'di_kem'


def test_canh_lang_vang_sinh_canh_bao(ung_dung_demo, bao_ve, monkeypatch):
    import time as tg
    ung_dung_demo.state.dv.sua_cai_dat({'giay_lang_vang': 5})
    gio = [1000.0]
    monkeypatch.setattr(tg, 'time', lambda: gio[0])
    ket_qua = []
    for i in range(0, 8 * 8, 4):          # 8 giây video, mỗi lần nhảy 0,5 giây
        gio[0] += 0.5
        ket_qua += chay_canh(bao_ve, 'lang_vang', tu=i, so=1, bao_vet=True, may='cong-b')
    cb = [c for k in ket_qua for c in k['canh_bao']]
    assert [c['loai'] for c in cb] == ['lang_vang'], cb
    assert 'Người lạ' in cb[0]['noi_dung']


def test_xu_ly_canh_bao(ung_dung_demo, bao_ve):
    # luật lảng vảng tính theo giờ thật: máy chậm phát cảnh lâu hơn 20 giây thì báo lảng vảng lẫn vào.
    # Test này chỉ kiểm luật đi kèm (lảng vảng có test riêng), nên đặt ngưỡng lảng vảng rất cao.
    ung_dung_demo.state.dv.sua_cai_dat({'giay_di_kem': 1, 'giay_lang_vang': 600})
    chay_canh(bao_ve, 'di_kem', bao_vet=True)
    yc = bao_ve.get('/api/yeu_cau').json()['muc'][0]
    assert bao_ve.post(f'/api/yeu_cau/{yc["id"]}/mo_cua').status_code == 422      # cảnh báo không "mở cửa"
    r = bao_ve.post(f'/api/yeu_cau/{yc["id"]}/da_xu_ly')
    assert r.status_code == 200 and r.json()['trang_thai'] == 'da_xu_ly' and r.json()['nguoi_xu_ly'] == 'baove'
    r = bao_ve.post(f'/api/yeu_cau/{yc["id"]}/da_xu_ly')
    assert r.status_code == 409 and 'đã được xử lý' in r.json()['loi']
    assert bao_ve.get('/api/yeu_cau?trang_thai=da_xu_ly_het').json()['muc'][0]['id'] == yc['id']
    assert bao_ve.get('/api/yeu_cau?trang_thai=linh_tinh').status_code == 422
    assert bao_ve.post('/api/yeu_cau/999/da_xu_ly').status_code == 404
    assert bao_ve.post(f'/api/yeu_cau/{yc["id"]}/xoa').status_code == 404


# ---------------- chính sách mở cửa ----------------
def test_do_giong_du_cao_thi_tu_mo_cua(ung_dung_demo, bao_ve, quan_tri):
    kq = [m for k in chay_canh(bao_ve, 'nhan_vien') for m in k['mat'] if m['trang_thai'] == 'nhan_ra']
    assert kq[0]['cua'] == 'mo' and kq[0]['do_giong'] >= 0.55
    assert quan_tri.get('/api/ra_vao?loai=nhan_vien').json()['tong'] == 1
    assert bao_ve.get('/api/yeu_cau').json()['so_cho_xu_ly'] == 0


def test_do_giong_thap_thi_cho_bao_ve_duyet(ung_dung_demo, bao_ve, quan_tri):
    assert quan_tri.patch('/api/cai_dat', json={'nguong_tu_mo_cua': 0.95}).status_code == 200
    kq = [m for k in chay_canh(bao_ve, 'nhan_vien') for m in k['mat'] if m['trang_thai'] == 'nhan_ra']
    assert kq and kq[0]['cua'] == 'cho_bao_ve' and kq[0]['loi_chao'].endswith('chị Hà!')
    assert 'Bảo vệ sẽ xác nhận' in kq[0]['thong_bao']
    assert quan_tri.get('/api/ra_vao?loai=nhan_vien').json()['tong'] == 0          # chưa mở cửa thì chưa ghi giờ đến
    yc = bao_ve.get('/api/yeu_cau').json()['muc'][0]
    assert yc['loai'] == 'tin_cay_thap' and yc['ten_hien_thi'] == 'Lê Thu Hà' and yc['co_anh']
    assert bao_ve.get(f'/api/yeu_cau/{yc["id"]}/anh').content[:2] == b'\xff\xd8'
    assert bao_ve.post(f'/api/yeu_cau/{yc["id"]}/da_xu_ly').status_code == 422
    r = bao_ve.post(f'/api/yeu_cau/{yc["id"]}/mo_cua')
    assert r.status_code == 200 and r.json()['trang_thai'] == 'da_mo_cua'
    nk = quan_tri.get('/api/ra_vao?loai=nhan_vien').json()
    assert nk['tong'] == 1 and 'Bảo vệ baove duyệt mở cửa' in nk['muc'][0]['ghi_chu']


def test_nhap_ma_nhan_vien_khi_nhan_dien_that_bai(ung_dung_demo, bao_ve, quan_tri):
    r = bao_ve.post('/api/cong/nhap_ma', json={'may': 'cong-chinh', 'ma_nv': 'DEMO-02'})
    assert r.status_code == 201 and r.json()['loai'] == 'nhap_ma' and r.json()['ten_hien_thi'] == 'Trần Quốc Bảo'
    assert quan_tri.get('/api/ra_vao?loai=nhan_vien').json()['tong'] == 0          # nhập mã KHÔNG tự mở cửa
    assert bao_ve.post(f'/api/yeu_cau/{r.json()["id"]}/tu_choi').json()['trang_thai'] == 'tu_choi'
    assert quan_tri.get('/api/ra_vao?loai=nhan_vien').json()['tong'] == 0


@pytest.mark.parametrize('than,ma,chua', [
    ({'may': 'cong-chinh', 'ma_nv': 'KHONG-CO'}, 404, 'Không có nhân viên mã'),
    ({'may': 'cong-chinh', 'ma_nv': ''}, 422, 'Mã nhân viên'),
    ({'may': 'cong chinh', 'ma_nv': 'DEMO-01'}, 422, 'Mã máy cổng'),
    ({'ma_nv': 'DEMO-01'}, 422, 'Thiếu mã máy cổng'),
])
def test_nhap_ma_du_lieu_sai(ung_dung_demo, bao_ve, than, ma, chua):
    r = bao_ve.post('/api/cong/nhap_ma', json=than)
    assert r.status_code == ma and chua in r.json()['loi'], r.json()


def test_nhap_ma_nhan_vien_bi_tat(ung_dung_demo, bao_ve, quan_tri):
    nv = [n for n in quan_tri.get('/api/nhan_vien').json()['muc'] if n['ma_nv'] == 'DEMO-01'][0]
    quan_tri.patch(f'/api/nhan_vien/{nv["id"]}', json={'dang_hoat_dong': False})
    r = bao_ve.post('/api/cong/nhap_ma', json={'may': 'cong-chinh', 'ma_nv': 'demo-01'})
    assert r.status_code == 409 and 'Gọi bảo vệ' in r.json()['loi']


def test_goi_bao_ve(ung_dung_demo, bao_ve):
    with bao_ve.websocket_connect('/ws') as ws:
        assert ws.receive_json()['loai'] == 'xin_chao'
        r = bao_ve.post('/api/cong/goi_bao_ve', json={'may': 'cong-chinh'})
        assert r.status_code == 201 and r.json()['loai'] == 'goi_bao_ve'
        sk = ws.receive_json()
        assert sk['loai'] == 'yeu_cau' and sk['du_lieu']['id'] == r.json()['id']
    assert bao_ve.post(f'/api/yeu_cau/{r.json()["id"]}/da_xu_ly').status_code == 200


def test_vet_du_lieu_sai(bao_ve):
    assert bao_ve.post('/api/cong/vet', json={'may': 'a', 'vet': 'x'}).status_code == 422
    assert bao_ve.post('/api/cong/vet', json={'may': 'a', 'vet': list(range(21))}).status_code == 422
    assert bao_ve.post('/api/cong/vet', json={'may': 'a', 'vet': [1.5]}).status_code == 422
