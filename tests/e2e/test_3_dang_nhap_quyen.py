"""Trang mở đầu, đăng nhập, đăng xuất, truy cập trái quyền (kiểm tra cả ở backend, không chỉ giao diện)."""
import re

import pytest
from playwright.sync_api import expect

from .tro_giup import dang_nhap, thong_bao


def test_trang_mo_dau_tai_canh_3d_va_nut_mo_cong(trang):
    pg = trang
    pg.goto('/')
    expect(pg.get_by_role('heading', level=1)).to_be_visible()
    expect(pg.locator('#hero-canh')).to_have_class(re.compile('co-3d'), timeout=20000)
    nut = pg.get_by_role('button', name='Tạm dừng chuyển động')
    nut.click()
    expect(pg.get_by_role('button', name='Tiếp tục chuyển động')).to_have_attribute('aria-pressed', 'true')
    pg.locator('.hero').get_by_role('link', name='Mở màn hình cổng').click()
    pg.wait_for_url(re.compile(r'/dang-nhap\.html\?tiep=(/|%2F)cong\.html'))   # chưa đăng nhập -> trang đăng nhập
    dang_nhap_tai_cho(pg, 'baove', 'baove123')
    pg.wait_for_url('**/cong.html')


def dang_nhap_tai_cho(pg, ten, mk):
    pg.get_by_label('Tên đăng nhập').fill(ten)
    pg.get_by_label('Mật khẩu', exact=True).fill(mk)
    pg.get_by_role('button', name='Đăng nhập', exact=True).click()


def test_giam_chuyen_dong_dung_anh_tinh_khong_tai_three(trinh_duyet, may_chu):
    ctx = trinh_duyet.new_context(base_url=may_chu, reduced_motion='reduce', locale='vi-VN')
    pg = ctx.new_page()
    yeu_cau = []
    pg.on('request', lambda r: yeu_cau.append(r.url))
    pg.goto('/')
    expect(pg.locator('#trang-thai-3d')).to_have_text('Đang hiện ảnh tĩnh vì thiết bị bật giảm chuyển động.')
    pg.wait_for_timeout(2500)
    expect(pg.locator('#hero-canh')).not_to_have_class(re.compile('co-3d'))
    assert not [u for u in yeu_cau if 'three' in u or 'canh-3d' in u], yeu_cau
    ctx.close()


@pytest.mark.cho_phep_http('/api/dang_nhap')   # đăng nhập sai có chủ đích -> 401
def test_dang_nhap_sai_bao_loi_va_hien_mat_khau(trang):
    pg = trang
    pg.goto('/dang-nhap.html')
    pg.get_by_role('button', name='Đăng nhập', exact=True).click()
    expect(pg.locator('#thong-diep')).to_have_text('Nhập đủ tên đăng nhập và mật khẩu.')
    pg.get_by_label('Tên đăng nhập').fill('quantri')
    pg.get_by_label('Mật khẩu', exact=True).fill('sai-mat-khau')
    pg.get_by_role('button', name='Hiện mật khẩu').click()
    expect(pg.get_by_label('Mật khẩu', exact=True)).to_have_attribute('type', 'text')
    pg.get_by_role('button', name='Đăng nhập', exact=True).click()
    expect(pg.locator('#thong-diep')).to_have_text('Sai tên đăng nhập hoặc mật khẩu.')
    expect(pg.get_by_label('Mật khẩu', exact=True)).to_have_value('')
    cookie = [c for c in pg.context.cookies() if c['name'] == 'fg_phien']
    assert not cookie


def test_cookie_phien_httponly_va_dang_xuat(trang):
    pg = trang
    dang_nhap(pg, 'quantri', 'quantri123')
    c = next(c for c in pg.context.cookies() if c['name'] == 'fg_phien')
    assert c['httpOnly'] and c['sameSite'] == 'Strict'
    assert pg.evaluate('document.cookie').find('fg_phien') == -1
    pg.get_by_role('button', name='Đăng xuất').click()
    pg.wait_for_url('**/dang-nhap.html?da_dang_xuat=1')
    expect(pg.locator('#thong-diep')).to_have_text('Bạn đã đăng xuất.')
    pg.goto('/quan-tri.html')                                        # phiên đã hủy -> về đăng nhập
    pg.wait_for_url(re.compile(r'/dang-nhap\.html\?tiep='))
    r = pg.request.get('/api/nhan_vien')
    assert r.status == 401


@pytest.mark.cho_phep_http('/quan-tri.html', '/api/nhan_vien', '/api/cai_dat', '/api/nguoi_la/1/dang_ky')
def test_bao_ve_bi_chan_o_backend(trang):
    pg = trang
    dang_nhap(pg, 'baove', 'baove123', cho='**/cong.html')
    r = pg.goto('/quan-tri.html')
    assert r.status == 403
    expect(pg.get_by_role('heading', name='Không đủ quyền')).to_be_visible()
    csrf = pg.request.get('/api/phien/kiem_tra').json()['phien']['csrf']
    # gọi thẳng API (bỏ qua giao diện): backend vẫn từ chối
    assert pg.request.get('/api/nhan_vien').status == 403
    r = pg.request.patch('/api/cai_dat', data={'nguong_nhan_dien': 0.4},
                         headers={'X-CSRF-Token': csrf, 'Origin': pg.url.split('/quan-tri')[0]})
    assert r.status == 403 and 'quản trị' in r.json()['loi']
    r = pg.request.post('/api/nguoi_la/1/dang_ky', data={'ma_nv': 'X1', 'ho_ten': 'A'},
                        headers={'X-CSRF-Token': csrf, 'Origin': pg.url.split('/quan-tri')[0]})
    assert r.status == 403
    pg.get_by_role('link', name='Mở màn hình cổng').click()
    pg.wait_for_url('**/cong.html')
    expect(pg.locator('#lien-ket-quan-tri')).to_be_hidden()


@pytest.mark.cho_phep_http('/api/nhan_vien')
def test_thieu_csrf_bi_tu_choi(trang):
    pg = trang
    dang_nhap(pg, 'quantri', 'quantri123')
    goc = pg.url.split('/quan-tri')[0]
    r = pg.request.post('/api/nhan_vien', data={'ma_nv': 'CSRF1', 'ho_ten': 'Thử CSRF'}, headers={'Origin': goc})
    assert r.status == 403 and 'CSRF' in r.json()['loi']
    thong_bao_khong_co = pg.locator('.thong-bao.loi')
    expect(thong_bao_khong_co).to_have_count(0)


@pytest.mark.cho_phep_http('/khong-co-trang-nay')
def test_trang_khong_ton_tai_hien_404_tieng_viet(trang):
    pg = trang
    r = pg.goto('/khong-co-trang-nay')
    assert r.status == 404
    pg.get_by_role('link', name='Về trang chủ').click()
    pg.wait_for_url(re.compile(r'/$'))


def test_da_dang_nhap_vao_trang_dang_nhap_tu_chuyen(trang):
    pg = trang
    dang_nhap(pg, 'baove', 'baove123', cho='**/cong.html')
    pg.goto('/dang-nhap.html')
    pg.wait_for_url('**/cong.html')
