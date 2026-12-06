"""Đường lỗi hệ thống: model hỏng hoặc thiếu, cơ sở dữ liệu bị khóa, migration, WebSocket."""
import shutil
import sqlite3

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.csdl import CoSoDuLieu
from backend.khoi_tao import tao_tai_khoan_demo
from backend.may_chu import tao_ung_dung
from backend.nhan_dien import MO_HINH
from conftest import DIA_CHI, GOC, chay_canh, dang_nhap, khung, tao_cau_hinh

JPEG = {'Content-Type': 'image/jpeg'}


def ung_dung_voi_mo_hinh(tmp_path, sua):
    thu_muc = tmp_path / 'mo_hinh'
    shutil.copytree(GOC / 'mo_hinh', thu_muc)
    sua(thu_muc)
    ch = tao_cau_hinh(tmp_path, thu_muc_mo_hinh=thu_muc)
    app = tao_ung_dung(ch, nap_mo_hinh=False)
    app.state.nhan_dien.nap()
    tao_tai_khoan_demo(app.state.csdl, ch)
    return app


def test_model_hong(tmp_path):
    def lam_hong(t):
        (t / MO_HINH['vector']['file']).write_bytes(b'khong phai onnx')
    app = ung_dung_voi_mo_hinh(tmp_path, lam_hong)
    assert app.state.nhan_dien.trang_thai == 'loi'
    c = dang_nhap(app, 'baove', 'baove123')
    r = c.post('/api/cong/khung', content=khung('nhan_vien', 20), headers=JPEG)
    assert r.status_code == 503 and 'bị hỏng' in r.json()['loi'] and 'model_tinh_chinh.onnx' in r.json()['loi']
    sk = TestClient(app, base_url=DIA_CHI).get('/api/suc_khoe').json()
    assert sk['mo_hinh']['trang_thai'] == 'loi' and sk['mo_hinh']['loi']
    # các chức năng không cần model vẫn chạy
    assert c.get('/api/nguoi_la').status_code == 200


def test_model_thieu_file(tmp_path):
    app = ung_dung_voi_mo_hinh(tmp_path, lambda t: (t / MO_HINH['chong_gia']['file']).unlink())
    c = dang_nhap(app, 'quantri', 'quantri123')
    nv = c.post('/api/nhan_vien', json={'ma_nv': 'A1', 'ho_ten': 'Lý An'}).json()
    r = c.put(f'/api/nhan_vien/{nv["id"]}/khuon_mat/thang', content=khung('dang_ky', 8), headers=JPEG)
    assert r.status_code == 503 and 'Thiếu file model' in r.json()['loi'] and './chay.sh' in r.json()['loi']


def test_model_dang_nap(tmp_path):
    ch = tao_cau_hinh(tmp_path)
    app = tao_ung_dung(ch, nap_mo_hinh=False)          # chưa gọi nap()
    tao_tai_khoan_demo(app.state.csdl, ch)
    c = dang_nhap(app, 'baove', 'baove123')
    r = c.post('/api/cong/khung', content=khung('trong', 0), headers=JPEG)
    assert r.status_code == 503 and 'đang nạp' in r.json()['loi']


def test_csdl_bi_khoa(ung_dung, quan_tri):
    khoa = sqlite3.connect(ung_dung.state.csdl.file, timeout=0)
    khoa.execute('BEGIN EXCLUSIVE')
    try:
        r = quan_tri.post('/api/nhan_vien', json={'ma_nv': 'B1', 'ho_ten': 'Hồ Bình'})
        assert r.status_code == 503 and 'đang bận' in r.json()['loi']
    finally:
        khoa.rollback()
        khoa.close()
    assert quan_tri.post('/api/nhan_vien', json={'ma_nv': 'B1', 'ho_ten': 'Hồ Bình'}).status_code == 201


def test_csdl_bi_khoa_khi_dang_nhap(ung_dung, an_danh):
    khoa = sqlite3.connect(ung_dung.state.csdl.file, timeout=0)
    khoa.execute('BEGIN EXCLUSIVE')
    try:
        r = an_danh.post('/api/dang_nhap', json={'ten_dang_nhap': 'quantri', 'mat_khau': 'quantri123'})
        assert r.status_code == 503
    finally:
        khoa.rollback()
        khoa.close()


def test_migration_chay_mot_lan(tmp_path):
    csdl = CoSoDuLieu(tmp_path / 'a.db')
    assert csdl.migrate() == ['0001_khoi_tao.sql']
    assert csdl.migrate() == []
    assert csdl.phien_ban_luoc_do() == ['0001_khoi_tao.sql']
    with csdl.ket_noi() as kn:
        bang = {r[0] for r in kn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        assert {'tai_khoan', 'phien', 'nhan_vien', 'khuon_mat', 'nguoi_la', 'ra_vao', 'cai_dat'} <= bang
        assert kn.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'


def test_migration_loi_thi_khong_ghi_nua_voi(tmp_path, monkeypatch):
    from backend import csdl as mod
    thu_muc = tmp_path / 'mig'
    thu_muc.mkdir()
    (thu_muc / '0001_a.sql').write_text('CREATE TABLE a (x INTEGER);', encoding='utf-8')
    (thu_muc / '0002_b.sql').write_text('CREATE TABLE b (x INTEGER);\nCREATE TABLE a (y INTEGER);', encoding='utf-8')
    monkeypatch.setattr(mod, 'THU_MUC_MIGRATION', thu_muc)
    c = CoSoDuLieu(tmp_path / 'b.db')
    with pytest.raises(sqlite3.OperationalError):
        c.migrate()
    with c.ket_noi() as kn:
        bang = {r[0] for r in kn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert 'a' in bang and 'b' not in bang          # 0002 lỗi -> cả file được hoàn tác
    assert c.phien_ban_luoc_do() == ['0001_a.sql']


def test_websocket_can_dang_nhap(an_danh):
    with pytest.raises(WebSocketDisconnect) as e:
        with an_danh.websocket_connect('/ws') as ws:
            ws.receive_text()
    assert e.value.code == 4401


def test_websocket_tu_trang_khac_bi_chan(bao_ve):
    with pytest.raises(WebSocketDisconnect) as e:
        with bao_ve.websocket_connect('/ws', headers={'Origin': 'http://trang-xau.example'}) as ws:
            ws.receive_text()
    assert e.value.code == 4403


def test_websocket_nhan_su_kien_nguoi_la(ung_dung_demo, bao_ve):
    with bao_ve.websocket_connect('/ws') as ws:
        assert ws.receive_json()['loai'] == 'xin_chao'
        ws.send_text('ping')
        assert ws.receive_text() == 'pong'
        chay_canh(bao_ve, 'nguoi_la')
        su_kien = ws.receive_json()
        assert su_kien['loai'] == 'nguoi_la' and su_kien['du_lieu']['trang_thai'] == 'cho_duyet'


def test_camera_gia(bao_ve):
    ds = bao_ve.get('/api/camera_gia').json()
    assert {c['ma'] for c in ds['canh']} >= {'tong_hop', 'nhan_vien', 'nguoi_la', 'gia_mao', 'dang_ky'}
    r = bao_ve.get('/api/camera_gia/tong_hop/3')
    assert r.status_code == 200 and r.content[:2] == b'\xff\xd8'
    assert bao_ve.get('/api/camera_gia/khong_co/0').status_code == 404
    assert bao_ve.get('/api/camera_gia/tong_hop/-1').status_code == 404
