"""API trang "Đánh giá chất lượng": chỉ đọc số đo do các lệnh trong danh_gia/ ghi ra, không có số mặc định."""
from backend import may_chu


def test_chi_quan_tri_xem_duoc(bao_ve, an_danh):
    assert bao_ve.get('/api/danh_gia').status_code == 403
    assert an_danh.get('/api/danh_gia').status_code == 401


def test_phan_chua_do_tra_ve_rong_phan_hong_bao_loi(quan_tri, tmp_path, monkeypatch):
    monkeypatch.setattr(may_chu, 'THU_MUC_KET_QUA', tmp_path)
    (tmp_path / 'nhan_dien.json').write_text('{"bo_du_lieu": {"mo_ta": "x"}}', encoding='utf-8')
    (tmp_path / 'chong_gia_mao.json').write_text('{hỏng', encoding='utf-8')
    d = quan_tri.get('/api/danh_gia').json()
    assert d['nhan_dien'] == {'bo_du_lieu': {'mo_ta': 'x'}}
    assert d['khung_bam_sau'] is None and d['bat_thuong'] is None          # chưa đo: không bịa số
    assert 'chong_gia_mao.json bị hỏng' in d['chong_gia_mao']['loi']


def test_ket_qua_that_trong_kho_doc_duoc(quan_tri):
    d = quan_tri.get('/api/danh_gia').json()
    assert set(d) == set(may_chu.PHAN_DANH_GIA)
    for ten, gia_tri in d.items():
        assert gia_tri is None or 'loi' not in gia_tri, ten
