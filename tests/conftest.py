"""Cấu hình chung cho pytest: mỗi test dùng thư mục dữ liệu tạm riêng, model THẬT (không giả lập)."""
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

GOC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GOC))

from backend import camera_gia  # noqa: E402
from backend.cau_hinh import CauHinh  # noqa: E402
from backend.khoi_tao import nap_nhan_vien_demo, tao_tai_khoan_demo  # noqa: E402
from backend.may_chu import tao_ung_dung  # noqa: E402

DIA_CHI = 'http://testserver'


def tao_cau_hinh(tmp_path, **them):
    ch = CauHinh()
    ch.thu_muc_du_lieu = tmp_path / 'du_lieu'
    ch.thu_muc_mo_hinh = GOC / 'mo_hinh'
    ch.giay_cho_csdl = 0.3
    for k, v in them.items():
        setattr(ch, k, v)
    return ch


@pytest.fixture
def ung_dung(tmp_path):
    ch = tao_cau_hinh(tmp_path)
    app = tao_ung_dung(ch, nap_mo_hinh=False)
    app.state.nhan_dien.nap()
    assert app.state.nhan_dien.trang_thai == 'san_sang', app.state.nhan_dien.loi
    tao_tai_khoan_demo(app.state.csdl, ch)
    return app


@pytest.fixture
def ung_dung_demo(ung_dung):
    assert nap_nhan_vien_demo(ung_dung.state.dv) == 3
    return ung_dung


def dang_nhap(app, ten, mat_khau):
    c = TestClient(app, base_url=DIA_CHI)
    r = c.post('/api/dang_nhap', json={'ten_dang_nhap': ten, 'mat_khau': mat_khau})
    assert r.status_code == 200, r.text
    c.headers['X-CSRF-Token'] = r.json()['csrf']
    return c


@pytest.fixture
def quan_tri(ung_dung):
    return dang_nhap(ung_dung, 'quantri', 'quantri123')


@pytest.fixture
def bao_ve(ung_dung):
    return dang_nhap(ung_dung, 'baove', 'baove123')


@pytest.fixture
def an_danh(ung_dung):
    return TestClient(ung_dung, base_url=DIA_CHI)


def khung(canh, i):
    return camera_gia.khung_jpeg(canh, i)


class MoPhongTrinhDuyet:
    """Mô phỏng luồng theo mặt của trình duyệt trong kiểm thử máy chủ: tìm mặt trên khung hình (YuNet thay cho
    MediaPipe), gán mã vết theo độ chồng khung, cắt ảnh mặt rộng gấp 2 lần khung (giống camera-gia/cong.js)
    rồi gửi lên luồng nhận diện của máy chủ."""
    _tim = None

    def __init__(self):
        self.vet = []           # [(mã, box)]
        self.ma_tiep = 1

    @classmethod
    def tim(cls, anh):
        if cls._tim is None:
            cls._tim = cv2.FaceDetectorYN.create(
                'onnx', np.fromfile(str(GOC / 'mo_hinh/face_detection_yunet_2023mar.onnx'), np.uint8),
                np.array([], np.uint8), (640, 480), 0.7)
        cls._tim.setInputSize((anh.shape[1], anh.shape[0]))
        _, kq = cls._tim.detect(anh)
        return [tuple(float(v) for v in f[:4]) for f in (kq if kq is not None else [])]

    def gan_vet(self, cac_box):
        moi = []
        for b in cac_box:
            tot, chon = 0.2, None
            for ma, cu in self.vet:
                s = iou(b, cu)
                if s > tot and ma not in [m for m, _ in moi]:
                    tot, chon = s, ma
            if chon is None:
                chon, self.ma_tiep = self.ma_tiep, self.ma_tiep + 1
            moi.append((chon, b))
        self.vet = moi
        return moi


def iou(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    giao = max(0, x2 - x1) * max(0, y2 - y1)
    hop = a[2] * a[3] + b[2] * b[3] - giao
    return giao / hop if hop > 0 else 0.0


def cat_mat(anh, box, he_so=2.0, toi_da=256):
    """Cắt vùng vuông quanh mặt (giống trình duyệt), thu nhỏ tối đa `toi_da` điểm ảnh, nén JPEG."""
    x, y, w, h = box
    canh = max(w, h) * he_so
    cx, cy = x + w / 2, y + h / 2
    x0, y0, s = int(round(cx - canh / 2)), int(round(cy - canh / 2)), int(round(canh))
    dem = max(0, -x0, -y0, x0 + s - anh.shape[1], y0 + s - anh.shape[0])
    nen = cv2.copyMakeBorder(anh, dem, dem, dem, dem, cv2.BORDER_CONSTANT, value=(0, 0, 0)) if dem else anh
    cat = nen[y0 + dem:y0 + dem + s, x0 + dem:x0 + dem + s]
    if s > toi_da:
        cat = cv2.resize(cat, (toi_da, toi_da), interpolation=cv2.INTER_AREA)
    return cv2.imencode('.jpg', cat, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()


def chay_canh(client, canh, tu=0, so=None, buoc=1, may='thu', bao_vet=False):
    """Phát lần lượt các khung của một cảnh qua trình duyệt mô phỏng. Mỗi phần tử kết quả:
    {'mat': [kết quả nhận diện từng vết], 'vet': [(mã, box)], 'canh_bao': [...]}"""
    so = so or camera_gia.so_khung(canh)
    tb = MoPhongTrinhDuyet()
    ket_qua = []
    for i in range(tu, tu + so, buoc):
        anh = cv2.imdecode(np.frombuffer(khung(canh, i), np.uint8), cv2.IMREAD_COLOR)
        vet = tb.gan_vet(tb.tim(anh))
        mat = []
        for ma, b in vet:
            r = client.post(f'/api/cong/nhan_dien?may={may}&vet={ma}', content=cat_mat(anh, b),
                            headers={'Content-Type': 'image/jpeg'})
            assert r.status_code == 200, r.text
            mat.append(r.json())
        canh_bao = []
        if bao_vet:
            r = client.post('/api/cong/vet', json={'may': may, 'vet': [ma for ma, _ in vet]})
            assert r.status_code == 200, r.text
            canh_bao = r.json()['canh_bao']
        ket_qua.append({'mat': mat, 'vet': vet, 'canh_bao': canh_bao})
    return ket_qua
