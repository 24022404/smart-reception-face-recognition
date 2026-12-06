"""Đăng nhập sai nhiều lần bị tạm khóa (máy chủ riêng vì khóa theo cả địa chỉ IP)."""
import pytest
from playwright.sync_api import expect


@pytest.mark.cho_phep_http('/api/dang_nhap')
def test_sai_5_lan_bi_khoa(trang):
    pg = trang
    pg.goto('/dang-nhap.html')
    for _ in range(5):
        pg.get_by_label('Tên đăng nhập').fill('baove')
        pg.get_by_label('Mật khẩu', exact=True).fill('doan-mo')
        pg.get_by_role('button', name='Đăng nhập', exact=True).click()
        expect(pg.locator('#thong-diep')).to_have_text('Sai tên đăng nhập hoặc mật khẩu.')
        expect(pg.get_by_label('Mật khẩu', exact=True)).to_have_value('')
    # lần thứ 6, kể cả đúng mật khẩu, vẫn bị chặn
    pg.get_by_label('Mật khẩu', exact=True).fill('baove123')
    pg.get_by_role('button', name='Đăng nhập', exact=True).click()
    expect(pg.locator('#thong-diep')).to_have_text('Đăng nhập sai quá 5 lần. Thử lại sau 15 phút.')
    nut = pg.get_by_role('button', name='Đăng nhập', exact=True)
    expect(nut).to_be_disabled()
    expect(nut).to_have_attribute('title', 'Tạm khóa do đăng nhập sai nhiều lần. Thử lại sau 15 phút.')
    assert pg.request.post('/api/dang_nhap', data={'ten_dang_nhap': 'quantri', 'mat_khau': 'quantri123'},
                           headers={'Origin': pg.url.split('/dang-nhap')[0]}).status == 429   # khóa theo IP
