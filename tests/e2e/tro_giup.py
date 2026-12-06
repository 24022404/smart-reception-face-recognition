"""Thao tác dùng chung cho các test end-to-end."""


def dang_nhap(pg, ten, mat_khau, cho='**/quan-tri.html'):
    pg.goto('/dang-nhap.html')
    pg.get_by_label('Tên đăng nhập').fill(ten)
    pg.get_by_label('Mật khẩu', exact=True).fill(mat_khau)
    pg.get_by_role('button', name='Đăng nhập', exact=True).click()
    pg.wait_for_url(cho)


def chon_canh(pg, ten_canh):
    pg.locator('#chon-canh').select_option(ten_canh)


def thong_bao(pg, chu, loai='tot', timeout=15000):
    """Chờ một thông báo (toast) loại `loai` có chứa `chu` hiện ra (có thể có nhiều thông báo cùng lúc)."""
    from playwright.sync_api import expect
    expect(pg.locator(f'.thong-bao.{loai}', has_text=chu).first).to_be_visible(timeout=timeout)
