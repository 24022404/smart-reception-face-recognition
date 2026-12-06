"""Các luồng thêm ở vòng 2: phương án dự phòng (nhập mã, gọi bảo vệ), yêu cầu và cảnh báo cho bảo vệ,
ứng dụng một trang (chuyển màn hình không tải lại, giữ bộ lọc, bấm liên tục), khung bám mặt, trang Đánh giá."""
import re

import pytest
from playwright.sync_api import expect

from .tro_giup import chon_canh, dang_nhap, thong_bao


def mo_tab_yeu_cau(pg):
    pg.get_by_role('tab', name=re.compile('^Yêu cầu, cảnh báo')).click()


@pytest.mark.cho_phep_http('/api/cong/nhap_ma')      # mã không có có chủ đích -> 404
def test_nhap_ma_nhan_vien_bao_ve_mo_cua(trang):
    pg = trang
    dang_nhap(pg, 'baove', 'baove123', cho='**/cong')
    chon_canh(pg, 'trong')
    pg.get_by_role('button', name='Nhập mã nhân viên').click()
    hop = pg.locator('#hop-nhap-ma')
    expect(hop).to_be_visible()
    hop.get_by_role('button', name='Gửi cho bảo vệ').click()
    expect(pg.locator('#loi-nhap-ma')).to_have_text('Nhập mã nhân viên.')
    hop.get_by_label('Mã nhân viên').fill('KHONG-CO')
    hop.get_by_role('button', name='Gửi cho bảo vệ').click()
    expect(pg.locator('#loi-nhap-ma')).to_contain_text('Không có nhân viên')
    hop.get_by_label('Mã nhân viên').fill('DEMO-01')
    hop.get_by_role('button', name='Gửi cho bảo vệ').click()
    expect(hop).to_be_hidden()
    thong_bao(pg, 'Đã gửi yêu cầu')
    expect(pg.locator('#loi-chao')).to_have_text('Đã gửi yêu cầu cho bảo vệ')
    expect(pg.locator('#trang-thai-cua')).to_have_text('Cửa đóng · chờ bảo vệ xác nhận')
    expect(pg.locator('#so-yeu-cau')).to_have_text('1')
    mo_tab_yeu_cau(pg)
    muc = pg.locator('.muc-yeu-cau').first
    expect(muc).to_contain_text('Nhập mã nhân viên')
    expect(muc).to_contain_text('Lê Thu Hà')
    muc.get_by_role('button', name='Mở cửa').click()
    thong_bao(pg, 'Đã mở cửa cho Lê Thu Hà.')
    expect(pg.locator('#ds-nguoi-la')).to_contain_text('Không có yêu cầu hay cảnh báo nào')
    expect(pg.locator('#so-yeu-cau')).to_have_text('0')
    pg.get_by_role('tab', name='Đã xử lý').click()
    expect(pg.locator('#ds-nguoi-la')).to_contain_text('Đã mở cửa')
    # bảo vệ mở cửa = ghi giờ đến cho nhân viên đó, có ghi rõ ai duyệt
    r = pg.request.get('/api/cong/trang_thai')
    assert r.status == 200


def test_goi_bao_ve_va_danh_dau_da_xu_ly(trang):
    pg = trang
    dang_nhap(pg, 'baove', 'baove123', cho='**/cong')
    chon_canh(pg, 'trong')
    pg.get_by_role('button', name='Gọi bảo vệ').click()
    thong_bao(pg, re.compile(r'Đã báo bảo vệ \(yêu cầu #\d+\)\.'))
    expect(pg.locator('#loi-chao')).to_have_text('Đã gọi bảo vệ')
    mo_tab_yeu_cau(pg)
    muc = pg.locator('.muc-yeu-cau', has_text='Gọi bảo vệ').first
    expect(muc).to_be_visible()
    muc.get_by_role('button', name='Đã xử lý').click()
    thong_bao(pg, 'Đã đánh dấu xử lý')
    expect(pg.locator('.muc-yeu-cau', has_text='Gọi bảo vệ').filter(has=pg.get_by_role('button', name='Đã xử lý'))).to_have_count(0)


def test_canh_bao_di_kem_hien_cho_bao_ve(trang):
    pg = trang
    dang_nhap(pg, 'baove', 'baove123', cho='**/cong')
    chon_canh(pg, 'di_kem')          # nhân viên DEMO được mở cửa, người lạ đứng cạnh đi theo
    thong_bao(pg, 'Cảnh báo đi kèm', 'loi', timeout=30000)
    mo_tab_yeu_cau(pg)
    muc = pg.locator('.muc-yeu-cau', has_text='Cảnh báo đi kèm').first
    expect(muc).to_contain_text('người qua cửa với một lần xác thực của Lê Thu Hà')
    chon_canh(pg, 'trong')


def test_chuyen_man_hinh_khong_tai_lai_va_giu_bo_loc(trang):
    pg = trang
    dang_nhap(pg, 'quantri', 'quantri123')
    pg.evaluate('window.__chua_tai_lai = true')
    nav = pg.get_by_role('navigation', name='Các mục quản trị')
    nav.get_by_role('link', name='Nhật ký').click()
    pg.wait_for_url('**/quan-tri/nhat-ky')
    pg.get_by_label('Loại').select_option('gia_mao')
    pg.get_by_label('Tên', exact=True).fill('Hà')
    pg.get_by_role('button', name='Lọc', exact=True).click()
    nav.get_by_role('link', name='Nhân viên').click()
    pg.wait_for_url('**/quan-tri/nhan-vien')
    expect(pg.get_by_role('heading', name='Nhân viên', level=1)).to_be_visible()
    pg.get_by_role('link', name='Màn hình cổng').click()
    pg.wait_for_url('**/cong')
    expect(pg.locator('#loi-chao')).to_be_visible()
    pg.go_back()
    pg.wait_for_url('**/quan-tri/nhan-vien')
    pg.go_back()
    pg.wait_for_url('**/quan-tri/nhat-ky')
    expect(pg.get_by_label('Loại')).to_have_value('gia_mao')                # bộ lọc còn nguyên khi quay lại
    expect(pg.get_by_label('Tên', exact=True)).to_have_value('Hà')
    assert pg.evaluate('window.__chua_tai_lai === true'), 'trang đã bị tải lại'
    expect(pg).to_have_title(re.compile('^Nhật ký'))


def test_bam_lien_tuc_khong_treo_hop_thoai(trang):
    pg = trang
    dang_nhap(pg, 'quantri', 'quantri123')
    nav = pg.get_by_role('navigation', name='Các mục quản trị')
    for _ in range(3):
        for ten in ('Nhân viên', 'Nhật ký', 'Cài đặt', 'Sao lưu', 'Đánh giá', 'Tổng quan'):
            nav.get_by_role('link', name=ten).click(no_wait_after=True)
    expect(nav.get_by_role('link', name='Tổng quan')).to_have_attribute('aria-current', 'page')
    expect(pg.locator('#muc-tong-quan')).to_be_visible()
    expect(pg.locator('.muc:not(.an)')).to_have_count(1)
    # mở hộp thoại rồi bấm "lùi" của trình duyệt ngay: hộp thoại không được treo lại
    nav.get_by_role('link', name='Nhân viên').click()
    pg.get_by_role('button', name='Thêm nhân viên').click()
    expect(pg.locator('#hop-nv')).to_be_visible()
    pg.go_back()
    expect(pg.locator('dialog[open]')).to_have_count(0)
    # chuyển qua lại giữa hai màn hình liên tục: chỉ còn đúng một màn hình
    for _ in range(4):
        pg.get_by_role('link', name='Màn hình cổng').click(no_wait_after=True)
        pg.go_back(wait_until='commit')
    pg.wait_for_timeout(800)
    expect(pg.locator('#ung-dung > .trang')).to_have_count(1)


def test_khung_bam_mat_ve_moi_khung_hinh(trang):
    pg = trang
    dang_nhap(pg, 'baove', 'baove123', cho='**/cong')
    expect(pg.locator('#trang-thai-theo-mat')).to_have_text('Bộ theo mặt: sẵn sàng', timeout=20000)
    chon_canh(pg, 'nhanh')
    pg.wait_for_timeout(1500)
    pg.evaluate('window.__FG_DO = []')
    pg.wait_for_timeout(2000)
    ve = pg.evaluate('window.__FG_DO')
    co_khung = [v for v in ve if v['mat']]
    # khung vẽ lại theo nhịp màn hình (khoảng 60 lần/giây ở trình duyệt thử), không chờ máy chủ trả lời
    assert len(co_khung) >= 50, f'chỉ {len(co_khung)} lần vẽ có khung trong 2 giây'
    xs = [v['mat'][0][0] for v in co_khung]
    assert max(xs) - min(xs) > 150, 'khung không đi theo mặt đang chạy ngang'


def test_trang_danh_gia_chat_luong(trang):
    pg = trang
    dang_nhap(pg, 'quantri', 'quantri123')
    pg.get_by_role('navigation', name='Các mục quản trị').get_by_role('link', name='Đánh giá').click()
    o = pg.locator('#o-danh-gia')
    for tieu_de in ('1. Độ chính xác nhận diện', '2. Khung bám mặt', '3. Chống giả mạo', '4. Nhận diện bền', '5. Hành vi bất thường'):
        expect(o.get_by_role('heading', name=tieu_de)).to_be_visible()
    expect(o).to_contain_text('SFace')
    expect(o).to_contain_text('Tinh chỉnh')
    roc = o.get_by_role('img', name=re.compile('^Đường ROC'))
    expect(roc).to_be_visible()
    expect(roc.locator('path.duong')).to_have_count(2)
    hop = roc.bounding_box()
    pg.mouse.move(hop['x'] + hop['width'] * 0.5, hop['y'] + hop['height'] * 0.4)
    expect(o.locator('.chu-thich-do-thi')).to_contain_text('nhận đúng')
    pg.get_by_role('button', name='Tải lại').click()
    expect(o).to_have_attribute('aria-busy', 'false')
