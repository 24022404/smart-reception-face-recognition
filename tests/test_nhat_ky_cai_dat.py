"""Nhật ký ra vào (lọc, phân trang, CSV), thống kê, cài đặt ngưỡng."""
from datetime import datetime, timedelta

import pytest


def them_ra_vao(dv, so, ngay_truoc=0, ten='Nhân viên', loai='nhan_vien'):
    t = (datetime.now() - timedelta(days=ngay_truoc)).isoformat(' ', 'seconds')
    with dv.csdl.ket_noi(ghi=True) as kn:
        for i in range(so):
            kn.execute('INSERT INTO ra_vao (thoi_diem, loai, ten_hien_thi) VALUES (?, ?, ?)', (t, loai, f'{ten} {i}'))


def test_loc_va_phan_trang(ung_dung, quan_tri):
    dv = ung_dung.state.dv
    them_ra_vao(dv, 120)
    them_ra_vao(dv, 3, ngay_truoc=10, ten='Cũ')
    them_ra_vao(dv, 2, loai='gia_mao', ten='Không xác định')
    r = quan_tri.get('/api/ra_vao').json()
    assert r['tong'] == 125 and len(r['muc']) == 50
    assert len(quan_tri.get('/api/ra_vao?trang=3').json()['muc']) == 25
    hom_nay = datetime.now().strftime('%Y-%m-%d')
    assert quan_tri.get(f'/api/ra_vao?tu={hom_nay}').json()['tong'] == 122
    assert quan_tri.get('/api/ra_vao?loai=gia_mao').json()['tong'] == 2
    assert quan_tri.get('/api/ra_vao?tim=Cũ').json()['tong'] == 3
    assert quan_tri.get('/api/ra_vao?tim=khong-co-ai').json() == {'tong': 0, 'trang': 1, 'co_trang': 50, 'muc': []}


@pytest.mark.parametrize('truy_van,chua', [
    ('tu=2026-13-01', 'không hợp lệ'), ('den=hom-qua', 'không hợp lệ'), ('tu=2026-05-02&den=2026-05-01', 'phải trước'),
    ('loai=bay', 'Loại lọc'), ('trang=0', 'Trang'), ('trang=abc', 'Trang'),
])
def test_loc_sai(quan_tri, truy_van, chua):
    r = quan_tri.get('/api/ra_vao?' + truy_van)
    assert r.status_code == 422 and chua in r.json()['loi']


def test_xuat_csv(ung_dung, quan_tri):
    dv = ung_dung.state.dv
    them_ra_vao(dv, 2, ten='Nguyễn Văn Ánh')
    them_ra_vao(dv, 1, ten='=HYPERLINK("http://x")')
    r = quan_tri.get('/api/ra_vao.csv')
    assert r.status_code == 200 and r.headers['content-type'].startswith('text/csv')
    assert 'attachment; filename="nhat_ky_ra_vao_' in r.headers['content-disposition']
    van_ban = r.content.decode('utf-8')
    assert van_ban.startswith('﻿Thời điểm,Loại,Mã nhân viên,Tên')
    assert 'Nguyễn Văn Ánh 0' in van_ban
    assert "'=HYPERLINK" in van_ban                    # chặn chèn công thức Excel
    assert len(van_ban.strip().splitlines()) == 4
    assert quan_tri.get('/api/ra_vao.csv?tim=Ánh').content.decode('utf-8').count('\n') == 3


def test_thong_ke(ung_dung_demo, quan_tri):
    tk = quan_tri.get('/api/thong_ke').json()
    assert tk['so_nhan_vien'] == 3 and tk['so_dang_hoat_dong'] == 3 and tk['so_chua_du_anh'] == 0
    assert len(tk['luot_7_ngay']) == 7 and len(tk['luot_theo_gio']) == 24
    assert tk['luot_7_ngay'][-1]['ngay'] == datetime.now().strftime('%Y-%m-%d')


def test_cai_dat(quan_tri, ung_dung):
    muc = {m['khoa']: m for m in quan_tri.get('/api/cai_dat').json()['muc']}
    assert muc['nguong_nhan_dien']['gia_tri'] == 0.57
    r = quan_tri.patch('/api/cai_dat', json={'nguong_nhan_dien': 0.5, 'so_khung_xac_nhan': 4})
    assert r.status_code == 200
    assert ung_dung.state.dv.cai_dat()['nguong_nhan_dien'] == 0.5
    # đọc lại từ CSDL (khởi động lại vẫn giữ)
    ung_dung.state.dv.nap_cai_dat()
    assert ung_dung.state.dv.cai_dat()['so_khung_xac_nhan'] == 4


@pytest.mark.parametrize('du_lieu,chua', [
    ({'nguong_nhan_dien': 0.95}, 'khoảng 0.3 đến 0.8'), ({'so_khung_xac_nhan': 2.5}, 'số nguyên'),
    ({'nguong_that': 'cao'}, 'phải là số'), ({'abc': 1}, 'không được phép'), ({}, 'Không có cài đặt'),
    ({'so_khung_xac_nhan': True}, 'phải là số'),
])
def test_cai_dat_sai(quan_tri, du_lieu, chua):
    r = quan_tri.patch('/api/cai_dat', json=du_lieu)
    assert r.status_code == 422 and chua in r.json()['loi'], r.text
