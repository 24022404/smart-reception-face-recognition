"""Màn hình cổng: đăng nhập bảo vệ, nhân viên được chào, người lạ vào hàng chờ, duyệt, giả mạo, quản trị đăng ký người lạ."""
import re

from playwright.sync_api import expect

from .tro_giup import chon_canh, dang_nhap, thong_bao


def test_nhan_vien_duoc_chao_theo_ten(trang):
    dang_nhap(trang, 'baove', 'baove123', cho='**/cong')
    expect(trang.locator('#trang-thai-camera')).to_have_text('Đang dùng CAMERA GIẢ (DEMO)')
    expect(trang.locator('#thanh-gia')).to_contain_text('FACEGREET_CAMERA_GIA=1')
    expect(trang.locator('#lien-ket-quan-tri')).to_be_hidden()          # bảo vệ không thấy liên kết quản trị
    chon_canh(trang, 'nhan_vien')
    expect(trang.locator('#loi-chao')).to_have_text(re.compile(r'^Chào buổi (sáng|trưa|chiều|tối), chị Hà!$'), timeout=20000)
    expect(trang.locator('#chi-tiet-chao')).to_contain_text('Lê Thu Hà')
    expect(trang.locator('#chong-gia')).to_contain_text('Người thật')
    expect(trang.locator('#trang-thai-mo-hinh')).to_have_text('Nhận diện: sẵn sàng')
    # luồng theo mặt chạy trong trình duyệt (MediaPipe trong Web Worker), không chờ máy chủ
    expect(trang.locator('#trang-thai-theo-mat')).to_have_text('Bộ theo mặt: sẵn sàng')
    expect(trang.locator('#so-do-khung')).to_contain_text('hình/giây')
    expect(trang.locator('#ket-noi')).to_have_text('Đã kết nối thời gian thực')


def test_anh_tren_dien_thoai_bi_bao_gia_mao(trang):
    dang_nhap(trang, 'baove', 'baove123', cho='**/cong')
    chon_canh(trang, 'gia_mao')
    expect(trang.locator('#loi-chao')).to_have_text('Phát hiện giả mạo: màn hình', timeout=20000)
    expect(trang.locator('.khu-chao')).to_have_class(re.compile('gia-mao'))
    thong_bao(trang, 'phát hiện giả mạo', 'loi')


def test_nguoi_la_vao_hang_cho_va_duoc_duyet(trang):
    dang_nhap(trang, 'baove', 'baove123', cho='**/cong')
    expect(trang.locator('#ds-nguoi-la')).to_contain_text('Không có ai đang chờ duyệt.')
    chon_canh(trang, 'nguoi_la')
    muc = trang.locator('.muc-nguoi-la').first
    expect(muc).to_be_visible(timeout=20000)
    expect(trang.locator('#loi-chao')).to_have_text('Xin chào, hệ thống chưa nhận ra bạn')
    expect(trang.locator('#so-cho')).to_have_text('1')
    expect(muc.locator('img')).to_have_js_property('complete', True)
    dang_ky = muc.get_by_role('button', name='Đăng ký nhân viên')
    expect(dang_ky).to_be_disabled()
    expect(dang_ky).to_have_attribute('title', 'Chỉ tài khoản quản trị được đăng ký nhân viên.')
    chon_canh(trang, 'trong')
    muc.get_by_role('button', name='Cho vào').click()
    thong_bao(trang, 'Đã cho người lạ #1 vào.')
    expect(trang.locator('#ds-nguoi-la')).to_contain_text('Không có ai đang chờ duyệt.')
    expect(trang.locator('#so-cho')).to_have_text('0')
    trang.get_by_role('tab', name='Đã xử lý').click()
    expect(trang.locator('#ds-nguoi-la')).to_contain_text('Đã cho vào')
    expect(trang.locator('#ds-nguoi-la')).to_contain_text('bởi baove')


def test_quan_tri_dang_ky_nguoi_la_thanh_nhan_vien(trang):
    dang_nhap(trang, 'quantri', 'quantri123')
    trang.get_by_role('link', name='Màn hình cổng').click()
    trang.wait_for_url('**/cong')
    chon_canh(trang, 'dang_ky')                                   # người mới DEMO chưa đăng ký
    muc = trang.locator('.muc-nguoi-la').first
    expect(muc).to_be_visible(timeout=20000)
    muc.get_by_role('button', name='Đăng ký nhân viên').click()
    hop = trang.locator('#hop-dang-ky')
    expect(hop).to_be_visible()
    hop.get_by_role('button', name='Đăng ký').click()            # để trống -> báo lỗi tại chỗ
    expect(trang.locator('#loi-dang-ky')).to_have_text('Nhập mã nhân viên và họ tên.')
    hop.get_by_label('Mã nhân viên').fill('NV-E2E-1')
    hop.get_by_label('Họ tên').fill('Đặng Thị Ngọc Ánh')
    hop.get_by_label('Danh xưng').select_option('Chị')
    hop.get_by_label('Phòng ban').fill('Lễ tân')
    hop.get_by_role('button', name='Đăng ký').click()
    expect(hop).to_be_hidden()
    thong_bao(trang, 'Đã đăng ký Đặng Thị Ngọc Ánh')
    # vẫn đứng trước camera: vài khung sau được chào bằng tên mới
    expect(trang.locator('#loi-chao')).to_have_text(re.compile(r'chị Ánh!$'), timeout=20000)
