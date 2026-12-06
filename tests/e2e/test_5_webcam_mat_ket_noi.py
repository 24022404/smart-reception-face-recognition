"""Đường webcam thật (Chromium giả lập thiết bị camera từ file video DEMO) và mất kết nối máy chủ giữa chừng."""
import re
import sys

import cv2
import numpy as np
import pytest
from playwright.sync_api import expect

from .conftest import GOC, chay_may_chu, dung_may_chu
from .tro_giup import chon_canh, dang_nhap, thong_bao

sys.path.insert(0, str(GOC))
from backend import camera_gia  # noqa: E402


def ghi_y4m(duong, canh):
    """Video .y4m (định dạng Chromium đọc được làm webcam giả) từ khung hình DEMO, không dùng mặt thật."""
    khung = [cv2.imdecode(np.frombuffer(camera_gia.khung_jpeg(canh, i), np.uint8), cv2.IMREAD_COLOR)
             for i in range(camera_gia.so_khung(canh))]
    h, w = khung[0].shape[:2]
    with open(duong, 'wb') as f:
        f.write(f'YUV4MPEG2 W{w} H{h} F8:1 Ip A1:1 C420jpeg\n'.encode())
        for k in khung:
            f.write(b'FRAME\n' + cv2.cvtColor(k, cv2.COLOR_BGR2YUV_I420).tobytes())


@pytest.fixture(scope='module')
def may_chu(tmp_path_factory):
    """Máy chủ KHÔNG bật camera giả: trang phải dùng webcam của trình duyệt."""
    tien_trinh, dia_chi, log = chay_may_chu(tmp_path_factory.mktemp('du_lieu_webcam'), camera_gia='0')
    yield dia_chi
    dung_may_chu(tien_trinh, log)


def test_webcam_that_duoc_dung_va_chao_dung_nguoi(pw, may_chu, tmp_path):
    video = tmp_path / 'webcam_demo.y4m'
    ghi_y4m(video, 'nhan_vien')
    b = pw.chromium.launch(args=['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream',
                                f'--use-file-for-fake-video-capture={video}'])
    ctx = b.new_context(base_url=may_chu, locale='vi-VN', permissions=['camera'])
    pg = ctx.new_page()
    loi = []
    pg.on('console', lambda m: loi.append(m.text) if m.type == 'error' else None)
    dang_nhap(pg, 'baove', 'baove123', cho='**/cong')
    expect(pg.locator('#trang-thai-camera')).to_have_text('Webcam đang chạy')
    expect(pg.locator('#thanh-gia')).to_be_hidden()
    expect(pg.locator('#khung-hinh video')).to_be_visible()
    expect(pg.locator('#loi-chao')).to_have_text(re.compile('chị Hà!$'), timeout=30000)
    pg.get_by_role('button', name='Dùng camera giả').click()
    expect(pg.locator('#trang-thai-camera')).to_have_text('Đang dùng CAMERA GIẢ (DEMO)')
    expect(pg.locator('#ly-do-gia')).to_contain_text('Bạn đã chọn dùng camera giả.')
    pg.get_by_role('button', name='Thử lại webcam').click()
    expect(pg.locator('#trang-thai-camera')).to_have_text('Webcam đang chạy')
    b.close()
    assert not loi, loi


def test_khong_co_webcam_tu_dung_camera_gia_va_noi_ro(trang):
    pg = trang                                   # Chromium mặc định không có thiết bị camera
    dang_nhap(pg, 'baove', 'baove123', cho='**/cong')
    expect(pg.locator('#trang-thai-camera')).to_have_text('Đang dùng CAMERA GIẢ (DEMO)')
    expect(pg.locator('#thanh-gia')).to_contain_text('CAMERA GIẢ')
    expect(pg.locator('#ly-do-gia')).to_have_text(re.compile('webcam|camera', re.I))


@pytest.mark.cho_phep_mat_ket_noi
def test_mat_ket_noi_may_chu_roi_tu_noi_lai(trinh_duyet, tmp_path):
    from .conftest import GhiLoi, cong_trong
    thu_muc = tmp_path / 'du_lieu'
    thu_muc.mkdir()
    cong = cong_trong()
    tt, dia_chi, log = chay_may_chu(thu_muc, cong=cong)
    ctx = trinh_duyet.new_context(base_url=dia_chi, locale='vi-VN')
    pg = ctx.new_page()
    ghi = GhiLoi(pg, cho_phep_mat_ket_noi=True)
    try:
        dang_nhap(pg, 'baove', 'baove123', cho='**/cong')
        expect(pg.locator('#ket-noi')).to_have_text('Đã kết nối thời gian thực')
        expect(pg.locator('#trang-thai-theo-mat')).to_have_text('Bộ theo mặt: sẵn sàng', timeout=15000)
        dung_may_chu(tt, log)
        expect(pg.locator('#ket-noi')).to_have_text(re.compile('^Mất kết nối máy chủ'), timeout=15000)
        # Vòng 2: hình và khung bám mặt chạy trong trình duyệt nên vẫn chạy khi mất máy chủ;
        # chỉ phần nhận diện tên báo mất kết nối (khi có mặt trong hình, cảnh tổng hợp có mặt sau 1,5 giây).
        expect(pg.locator('#trang-thai-mo-hinh')).to_have_text(re.compile('^Mất kết nối tới máy chủ'), timeout=15000)
        expect(pg.locator('#trang-thai-theo-mat')).to_have_text('Bộ theo mặt: sẵn sàng')
        expect(pg.locator('#trang-thai-camera')).to_have_text('Đang dùng CAMERA GIẢ (DEMO)')
        expect(pg.locator('#lop-mat-camera')).to_be_hidden()
        tt, _, log = chay_may_chu(thu_muc, cong=cong)          # cùng cổng, cùng dữ liệu
        expect(pg.locator('#ket-noi')).to_have_text('Đã kết nối thời gian thực', timeout=40000)
        expect(pg.locator('#trang-thai-mo-hinh')).to_have_text('Nhận diện: sẵn sàng', timeout=20000)
    finally:
        ctx.close()
        if tt.poll() is None:
            dung_may_chu(tt, log)
    assert not ghi.loi, ghi.loi


def test_tu_choi_nguoi_la_va_tab_ban_phim(trang):
    pg = trang
    dang_nhap(pg, 'baove', 'baove123', cho='**/cong')
    chon_canh(pg, 'nguoi_la')
    muc = pg.locator('.muc-nguoi-la').first
    expect(muc).to_be_visible(timeout=20000)
    chon_canh(pg, 'trong')
    muc.get_by_role('button', name='Từ chối').click()
    thong_bao(pg, 'Đã từ chối người lạ #1.')
    expect(pg.locator('#ds-nguoi-la')).to_contain_text('Không có ai đang chờ duyệt.')
    pg.locator('#tab-cho').focus()
    pg.keyboard.press('ArrowRight')                              # 3 tab: Người lạ, Yêu cầu và cảnh báo, Đã xử lý
    expect(pg.locator('#tab-yeu-cau')).to_be_focused()
    expect(pg.locator('#tab-yeu-cau')).to_have_attribute('aria-selected', 'true')
    pg.keyboard.press('ArrowRight')
    expect(pg.locator('#tab-da-xu-ly')).to_be_focused()
    expect(pg.locator('#tab-da-xu-ly')).to_have_attribute('aria-selected', 'true')
    expect(pg.locator('#ds-nguoi-la')).to_contain_text('Đã từ chối')
    pg.keyboard.press('ArrowLeft')
    pg.keyboard.press('ArrowLeft')
    expect(pg.locator('#tab-cho')).to_have_attribute('aria-selected', 'true')
