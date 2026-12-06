"""Kiểm thử end-to-end: chạy máy chủ THẬT (app.py) trên cổng trống với thư mục dữ liệu tạm,
điều khiển Chromium bằng Playwright, bấm như người dùng. Cần: pip install -r requirements-dev.txt
và  python -m playwright install chromium  (một lần)."""
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

GOC = Path(__file__).resolve().parents[2]
# Cảnh báo do trình điều khiển đồ họa phần mềm (SwiftShader) của Chromium chạy không màn hình sinh ra
# với MỌI trang WebGL (đã kiểm chứng bằng trang 5 dòng chỉ xóa màn hình), không phải lỗi của ứng dụng.
BO_QUA_CONSOLE = ('GPU stall due to ReadPixels',)


def cong_trong():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


DANG_CHAY = []      # mọi máy chủ test đã bật, để chắc chắn tắt hết khi xong phiên test


def dung_may_chu(tien_trinh, log):
    tien_trinh.terminate()
    try:
        tien_trinh.wait(10)
    except subprocess.TimeoutExpired:
        tien_trinh.kill()
        tien_trinh.wait(5)
    log.close()


@pytest.fixture(scope='session', autouse=True)
def _tat_moi_may_chu():
    yield
    for tt in DANG_CHAY:
        if tt.poll() is None:
            tt.kill()


def chay_may_chu(thu_muc, camera_gia='1', cong=None):
    cong = cong or cong_trong()
    env = {**os.environ, 'FACEGREET_DU_LIEU': str(thu_muc), 'FACEGREET_CONG': str(cong),
           'FACEGREET_MO_TRINH_DUYET': '0', 'FACEGREET_CAMERA_GIA': camera_gia, 'PYTHONUTF8': '1'}
    subprocess.run([sys.executable, '-m', 'backend.khoi_tao'], cwd=GOC, env=env, check=True, capture_output=True)
    log = open(Path(thu_muc) / 'may_chu_e2e.log', 'w', encoding='utf-8')
    tien_trinh = subprocess.Popen([sys.executable, 'app.py'], cwd=GOC, env=env, stdout=log, stderr=subprocess.STDOUT)
    DANG_CHAY.append(tien_trinh)
    dia_chi = f'http://127.0.0.1:{cong}'
    for _ in range(100):
        try:
            with urllib.request.urlopen(dia_chi + '/api/suc_khoe', timeout=1) as r:
                if b'san_sang' in r.read():
                    break
        except OSError:
            pass
        time.sleep(0.2)
    else:
        tien_trinh.kill()
        raise RuntimeError('Máy chủ không lên được, xem ' + str(Path(thu_muc) / 'may_chu_e2e.log'))
    return tien_trinh, dia_chi, log


@pytest.fixture(scope='module')
def may_chu(tmp_path_factory):
    tien_trinh, dia_chi, log = chay_may_chu(tmp_path_factory.mktemp('du_lieu_e2e'))
    yield dia_chi
    dung_may_chu(tien_trinh, log)


@pytest.fixture(scope='session')
def pw():
    with sync_playwright() as p:
        yield p


@pytest.fixture(scope='session')
def trinh_duyet(pw):
    b = pw.chromium.launch()
    yield b
    b.close()


class GhiLoi:
    def __init__(self, trang, cho_phep_http=(), cho_phep_mat_ket_noi=False):
        self.loi = []
        self.cho_phep_http = cho_phep_http
        self.cho_phep_mat_ket_noi = cho_phep_mat_ket_noi
        trang.on('console', self._console)
        trang.on('pageerror', lambda e: self.loi.append(f'pageerror: {e}'))
        trang.on('response', self._phan_hoi)

    def _console(self, m):
        if m.type not in ('error', 'warning') or any(x in m.text for x in BO_QUA_CONSOLE):
            return
        # Test cố ý tắt máy chủ: trình duyệt ghi lỗi kết nối bị từ chối cho fetch và WebSocket
        if self.cho_phep_mat_ket_noi and ('ERR_CONNECTION_REFUSED' in m.text or 'WebSocket connection' in m.text):
            return
        # Chromium luôn ghi "Failed to load resource" cho mọi phản hồi 4xx; bỏ qua chỉ khi URL đó được phép
        if m.text.startswith('Failed to load resource') and any(x in m.location.get('url', '') for x in self.cho_phep_http):
            return
        self.loi.append(f'console.{m.type}: {m.text}')

    def _phan_hoi(self, r):
        if r.status >= 400 and not any(x in r.url for x in self.cho_phep_http):
            self.loi.append(f'HTTP {r.status} {r.url}')


@pytest.fixture
def trang(trinh_duyet, may_chu, request):
    ctx = trinh_duyet.new_context(viewport={'width': 1280, 'height': 800}, locale='vi-VN', accept_downloads=True,
                                  base_url=may_chu)
    pg = ctx.new_page()
    pg.set_default_timeout(15000)
    cho_phep = request.node.get_closest_marker('cho_phep_http')
    ghi = GhiLoi(pg, cho_phep.args if cho_phep else (), bool(request.node.get_closest_marker('cho_phep_mat_ket_noi')))
    yield pg
    ctx.close()
    assert not ghi.loi, 'Lỗi console hoặc mạng:\n' + '\n'.join(ghi.loi)


def pytest_configure(config):
    config.addinivalue_line('markers', 'cho_phep_mat_ket_noi: test cố ý tắt máy chủ giữa chừng')
    config.addinivalue_line('markers', 'cho_phep_http(*mau): cho phép phản hồi HTTP lỗi có chủ đích trong test')
