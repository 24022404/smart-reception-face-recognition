"""Trang quản trị: nhân viên (thêm, chụp 5 góc, sửa, bật/tắt, xóa), nhật ký (lọc, CSV), cài đặt, sao lưu và khôi phục."""
import csv
import io
import re
import zipfile

import pytest
from playwright.sync_api import expect

from .tro_giup import chon_canh, dang_nhap, thong_bao


def mo_muc(pg, ten):
    pg.get_by_role('navigation', name='Các mục quản trị').get_by_role('link', name=ten).click()


def dong_nv(pg, ma):
    return pg.locator('#bang-nv tr').filter(has=pg.locator('td.so', has_text=re.compile(f'^{re.escape(ma)}$')))


@pytest.mark.cho_phep_http('/api/nhan_vien')  # mã sai có chủ đích -> 422
def test_them_chup_5_goc_sua_tat_xoa_nhan_vien(trang):
    pg = trang
    dang_nhap(pg, 'quantri', 'quantri123')
    mo_muc(pg, 'Nhân viên')
    expect(pg.locator('#bang-nv')).to_contain_text('Lê Thu Hà')
    expect(pg.locator('#nut-xoa-demo')).to_be_visible()

    pg.get_by_role('button', name='Thêm nhân viên').click()
    hop = pg.locator('#hop-nv')
    expect(hop).to_be_visible()
    hop.get_by_role('button', name='Thêm và chụp ảnh').click()
    expect(pg.locator('#loi-nv')).to_have_text('Nhập mã nhân viên và họ tên.')
    hop.get_by_label('Mã nhân viên').fill('NV 01')                    # có khoảng trắng: máy chủ từ chối
    hop.get_by_label('Họ tên').fill('Võ Minh Khôi')
    hop.get_by_role('button', name='Thêm và chụp ảnh').click()
    expect(pg.locator('#loi-nv')).to_contain_text('Mã nhân viên')
    hop.get_by_label('Mã nhân viên').fill('NV-E2E-2')
    hop.get_by_label('Danh xưng khi chào').select_option('Anh')
    hop.get_by_label('Phòng ban').fill('Phòng thử E2E')
    hop.get_by_role('button', name='Thêm và chụp ảnh').click()
    expect(hop).to_be_hidden()

    chup = pg.locator('#hop-chup')
    expect(chup).to_be_visible()
    expect(pg.locator('#tieu-de-chup')).to_have_text('Chụp khuôn mặt: Võ Minh Khôi')
    expect(pg.locator('#trang-thai-chup')).to_have_text('Đang dùng CAMERA GIẢ (DEMO)')
    kq = pg.locator('#kq-chup')
    for i, goc in enumerate(['Nhìn thẳng', 'Quay trái', 'Quay phải', 'Ngẩng lên', 'Cúi xuống'], 1):
        expect(pg.locator('#huong-dan-goc')).to_contain_text(f'({i - 1}/5 góc đã chụp)')
        pg.locator('#nut-chup').click()
        expect(kq).to_contain_text('Đã lưu góc', timeout=15000)
        expect(pg.locator('#huong-dan-goc')).to_contain_text(f'({i}/5 góc đã chụp)')
    expect(kq).to_contain_text('Đã đủ 5 góc')
    chup.get_by_role('button', name='Xong').click()
    expect(chup).to_be_hidden()
    dong = dong_nv(pg, 'NV-E2E-2')
    expect(dong).to_contain_text('5/5')
    expect(dong.locator('img')).to_have_js_property('complete', True)

    dong.get_by_role('button', name='Sửa').click()
    expect(pg.locator('#tieu-de-hop-nv')).to_have_text('Sửa: Võ Minh Khôi')
    hop.get_by_label('Họ tên').fill('Võ Minh Khôi Nguyên')
    hop.get_by_role('button', name='Lưu thay đổi').click()
    thong_bao(pg, 'Đã lưu Võ Minh Khôi Nguyên.')
    expect(dong).to_contain_text('Võ Minh Khôi Nguyên')

    cong_tac = dong.get_by_label('Võ Minh Khôi Nguyên đang hoạt động')
    expect(cong_tac).to_be_checked()
    dong.locator('label.cong-tac').click()
    thong_bao(pg, 'đã tắt, cổng sẽ không chào')
    pg.reload()
    expect(dong_nv(pg, 'NV-E2E-2').get_by_label('Võ Minh Khôi Nguyên đang hoạt động')).not_to_be_checked()

    pg.get_by_label('Tìm theo tên, mã hoặc phòng ban').fill('Phòng thử E2E')
    expect(pg.locator('#bang-nv tr')).to_have_count(1)
    pg.get_by_label('Tìm theo tên, mã hoặc phòng ban').fill('khong-ai-co-ten-nay')
    expect(pg.locator('#bang-nv')).to_have_text('Không có nhân viên nào khớp từ khóa.')
    pg.get_by_label('Tìm theo tên, mã hoặc phòng ban').fill('')

    dong = dong_nv(pg, 'NV-E2E-2')
    dong.get_by_role('button', name='Xóa').click()
    xn = pg.locator('#hop-xac-nhan')
    expect(xn).to_contain_text('Xóa nhân viên Võ Minh Khôi Nguyên (NV-E2E-2)?')
    xn.get_by_role('button', name='Hủy').click()
    expect(dong).to_be_visible()
    dong.get_by_role('button', name='Xóa').click()
    xn.get_by_role('button', name='Xóa').click()
    thong_bao(pg, 'Đã xóa Võ Minh Khôi Nguyên.')
    expect(dong_nv(pg, 'NV-E2E-2')).to_have_count(0)


@pytest.mark.cho_phep_http('/api/ra_vao?')  # lọc ngày ngược có chủ đích -> 422
def test_nhat_ky_loc_va_xuat_csv(trang):
    pg = trang
    dang_nhap(pg, 'quantri', 'quantri123')
    pg.goto('/cong')
    chon_canh(pg, 'nhan_vien')
    expect(pg.locator('#loi-chao')).to_have_text(re.compile('chị Hà!$'), timeout=20000)
    chon_canh(pg, 'gia_mao')
    expect(pg.locator('#loi-chao')).to_have_text('Phát hiện giả mạo: màn hình', timeout=20000)
    chon_canh(pg, 'trong')

    pg.goto('/quan-tri/nhat-ky')
    bang = pg.locator('#bang-nhat-ky')
    expect(bang).to_contain_text('Lê Thu Hà')
    expect(bang).to_contain_text('Giả mạo')
    expect(pg.locator('#so-trang')).to_have_text(re.compile(r'^Trang 1/1 · [2-9]\d* lượt$'))
    expect(pg.locator('#trang-truoc')).to_be_disabled()

    pg.get_by_label('Loại').select_option('gia_mao')
    pg.get_by_role('button', name='Lọc', exact=True).click()
    expect(bang.locator('tr')).to_have_count(1)
    expect(bang).to_contain_text('Giả mạo')
    expect(pg.locator('#nut-xuat-csv')).to_have_attribute('href', '/api/ra_vao.csv?loai=gia_mao')

    pg.get_by_label('Loại').select_option('nhan_vien')
    pg.get_by_label('Tên', exact=True).fill('Bảo')                       # DEMO-02 chưa đi qua cổng
    pg.get_by_role('button', name='Lọc', exact=True).click()
    expect(bang).to_have_text('Không có lượt ra vào nào khớp bộ lọc.')

    pg.get_by_label('Từ ngày').fill('2026-12-10')
    pg.get_by_label('Đến ngày').fill('2026-12-01')
    pg.get_by_role('button', name='Lọc', exact=True).click()
    expect(pg.locator('#loi-loc')).to_contain_text('"Từ ngày" phải trước hoặc bằng "đến ngày".')

    pg.get_by_role('button', name='Xóa lọc').click()
    expect(pg.locator('#loi-loc')).to_be_hidden()
    pg.get_by_label('Loại').select_option('nhan_vien')
    pg.get_by_role('button', name='Lọc', exact=True).click()
    expect(bang.locator('tr')).to_have_count(1)
    with pg.expect_download() as tai:
        pg.get_by_role('link', name='Xuất CSV').click()
    file = tai.value
    assert re.fullmatch(r'nhat_ky_ra_vao_\d{8}_\d{4}\.csv', file.suggested_filename), file.suggested_filename
    du_lieu = open(file.path(), 'rb').read()
    assert du_lieu.startswith(b'\xef\xbb\xbf'), 'CSV cần BOM để Excel đọc đúng tiếng Việt'
    dong = list(csv.reader(io.StringIO(du_lieu.decode('utf-8-sig'))))
    assert dong[0] == ['Thời điểm', 'Loại', 'Mã nhân viên', 'Tên', 'Độ giống', 'Điểm người thật', 'Ghi chú']
    assert len(dong) == 2 and dong[1][1:4] == ['Nhân viên', 'DEMO-01', 'Lê Thu Hà'], dong


def test_cai_dat_kiem_tra_va_luu(trang):
    pg = trang
    dang_nhap(pg, 'quantri', 'quantri123')
    mo_muc(pg, 'Cài đặt')
    o = pg.get_by_label('Ngưỡng khoảng cách nhận diện')
    expect(o).to_have_value('0.57')
    o.fill('0.95')
    pg.get_by_role('button', name='Lưu cài đặt').click()
    expect(pg.locator('#loi-cai-dat')).to_contain_text('từ 0.3 đến 0.8')
    expect(o).to_have_attribute('aria-invalid', 'true')
    o.fill('0.5')
    pg.get_by_role('button', name='Lưu cài đặt').click()
    thong_bao(pg, 'Đã lưu cài đặt.')
    pg.reload()
    expect(pg.get_by_label('Ngưỡng khoảng cách nhận diện')).to_have_value('0.5')
    pg.get_by_role('button', name='Điền giá trị mặc định').click()
    expect(pg.get_by_label('Ngưỡng khoảng cách nhận diện')).to_have_value('0.57')
    pg.get_by_role('button', name='Lưu cài đặt').click()
    thong_bao(pg, 'Đã lưu cài đặt.')


@pytest.mark.cho_phep_http('/api/khoi_phuc')  # gửi file hỏng có chủ đích -> 4xx
def test_sao_luu_xoa_demo_roi_khoi_phuc(trang, tmp_path):
    pg = trang
    dang_nhap(pg, 'quantri', 'quantri123')
    mo_muc(pg, 'Sao lưu')
    expect(pg.locator('#nut-khoi-phuc')).to_be_disabled()
    expect(pg.locator('#nut-khoi-phuc')).to_have_attribute('title', 'Chọn file sao lưu trước')
    with pg.expect_download() as tai:
        pg.get_by_role('button', name='Tải bản sao lưu (.zip)').click()
    ban = tmp_path / tai.value.suggested_filename
    tai.value.save_as(ban)
    assert ban.name.endswith('.zip')
    with zipfile.ZipFile(ban) as z:
        assert {'facegreet.db', 'thong_tin.json'} <= set(z.namelist())
    thong_bao(pg, 'Đã tạo bản sao lưu.')

    mo_muc(pg, 'Nhân viên')
    expect(pg.locator('#bang-nv')).to_contain_text('DEMO-03')
    pg.get_by_role('button', name='Xóa dữ liệu DEMO').click()
    pg.locator('#hop-xac-nhan').get_by_role('button', name='Xóa dữ liệu DEMO').click()
    thong_bao(pg, 'Đã xóa 3 nhân viên DEMO.')
    expect(pg.locator('#bang-nv')).to_contain_text('Chưa có nhân viên.')
    expect(pg.locator('#nut-xoa-demo')).to_be_hidden()

    # file không phải bản sao lưu -> báo lỗi rõ, không mất dữ liệu
    mo_muc(pg, 'Sao lưu')
    hong = tmp_path / 'khong_phai.zip'
    hong.write_bytes(b'day khong phai file zip')
    pg.get_by_label('Chọn file .zip sao lưu').set_input_files(hong)
    pg.get_by_role('button', name='Khôi phục').click()
    pg.locator('#hop-xac-nhan').get_by_role('button', name='Khôi phục').click()
    expect(pg.locator('#kq-khoi-phuc')).to_contain_text('Không khôi phục được:')
    expect(pg.locator('#hop-xac-nhan')).to_be_hidden()

    pg.get_by_label('Chọn file .zip sao lưu').set_input_files(ban)
    pg.get_by_role('button', name='Khôi phục').click()
    pg.locator('#hop-xac-nhan').get_by_role('button', name='Khôi phục').click()
    expect(pg.locator('#kq-khoi-phuc')).to_contain_text('Đã khôi phục bản sao lưu', timeout=20000)
    expect(pg.locator('#kq-khoi-phuc')).to_contain_text('3 nhân viên')
    mo_muc(pg, 'Nhân viên')
    expect(pg.locator('#bang-nv')).to_contain_text('Lê Thu Hà')
    expect(pg.locator('#bang-nv')).to_contain_text('DEMO-03')
    # tài khoản không nằm trong bản sao lưu: phiên đăng nhập hiện tại vẫn dùng được
    expect(pg.locator('#nguoi-dung')).to_contain_text('Quản trị (DEMO)')


@pytest.mark.cho_phep_http('/khuon_mat/thang')   # chụp nhầm người có chủ đích -> 422
def test_xoa_mot_goc_chup_nham_nguoi_bi_tu_choi_roi_chup_lai(trang):
    pg = trang
    dang_nhap(pg, 'quantri', 'quantri123')
    mo_muc(pg, 'Nhân viên')
    dong = dong_nv(pg, 'DEMO-01')
    expect(dong).to_contain_text('5/5')
    dong.get_by_role('button', name='Chụp ảnh').click()
    chup = pg.locator('#hop-chup')
    expect(pg.locator('#trang-thai-chup')).to_have_text('Đang dùng CAMERA GIẢ (DEMO)')
    chup.get_by_role('button', name='Xóa ảnh góc Nhìn thẳng').click()
    thong_bao(pg, 'Đã xóa ảnh góc "Nhìn thẳng".')
    expect(pg.locator('#huong-dan-goc')).to_contain_text('(4/5 góc đã chụp)')
    pg.get_by_label('Cảnh mẫu').select_option('dang_ky')          # người khác đứng trước camera
    pg.wait_for_timeout(600)
    pg.locator('#nut-chup').click()
    expect(pg.locator('#kq-chup')).to_contain_text('Góc "Nhìn thẳng":', timeout=15000)
    expect(pg.locator('#kq-chup')).to_have_class(re.compile('loi'))
    expect(pg.locator('#huong-dan-goc')).to_contain_text('(4/5 góc đã chụp)')
    pg.get_by_label('Cảnh mẫu').select_option('nhan_vien')        # đúng người: khung trống 1 giây rồi bước lại gần
    pg.wait_for_timeout(2600)
    pg.locator('#nut-chup').click()
    expect(pg.locator('#kq-chup')).to_contain_text('Đã lưu góc "Nhìn thẳng".', timeout=15000)
    chup.get_by_role('button', name='Xong').click()
    expect(dong).to_contain_text('5/5')


def test_tong_quan_hien_so_lieu_va_tai_lai(trang):
    pg = trang
    dang_nhap(pg, 'quantri', 'quantri123')
    o = pg.locator('#o-so-lieu')
    expect(o).to_contain_text('Nhân viên đang hoạt động')
    expect(o.locator('.the.so-lieu')).to_have_count(7)    # thêm thẻ "Yêu cầu, cảnh báo chờ xử lý" (vòng 2)
    expect(pg.locator('#thiet-bi')).to_contain_text('Model nhận diện: sẵn sàng')
    pg.get_by_role('button', name='Tải lại').click()
    expect(o).to_have_attribute('aria-busy', 'false')
    expect(pg.get_by_role('img', name=re.compile('^Lượt nhân viên đến 7 ngày gần nhất'))).to_be_visible()


def test_bam_dup_chi_gui_mot_lan(trang):
    pg = trang
    dang_nhap(pg, 'quantri', 'quantri123')
    mo_muc(pg, 'Nhân viên')
    pg.get_by_role('button', name='Thêm nhân viên').click()
    hop = pg.locator('#hop-nv')
    hop.get_by_label('Mã nhân viên').fill('NV-DUP-1')
    hop.get_by_label('Họ tên').fill('Thử Bấm Đúp')
    so_post = []
    pg.on('request', lambda r: so_post.append(r.url) if r.method == 'POST' and r.url.endswith('/api/nhan_vien') else None)
    hop.get_by_role('button', name='Thêm và chụp ảnh').dblclick()
    expect(pg.locator('#hop-chup')).to_be_visible()
    pg.locator('#hop-chup').get_by_role('button', name='Xong').click()
    assert len(so_post) == 1, so_post
    expect(dong_nv(pg, 'NV-DUP-1')).to_have_count(1)
