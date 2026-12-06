"""Đánh giá luật hành vi bất thường (mục I.5) trên các cảnh video giả (mặt tổng hợp DEMO).

Mỗi cảnh chạy qua TOÀN BỘ đường đi thật của máy chủ: trình duyệt mô phỏng (YuNet tìm mặt, gán mã vết, cắt ảnh mặt)
-> POST /api/cong/nhan_dien -> POST /api/cong/vet -> luật đi kèm / lảng vảng -> cảnh báo trong hàng "Yêu cầu, cảnh báo".
Đồng hồ được cho chạy theo thời gian của video (4 khung mỗi giây video) để cảnh 40 giây không phải chờ 40 giây thật.
Ngưỡng là giá trị mặc định của hệ thống (lảng vảng 20 giây, đi kèm 4 giây).

Chạy:  python -m danh_gia.do_bat_thuong        Kết quả: danh_gia/ket_qua/bat_thuong.json
"""
import json
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient

GOC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GOC))
from backend import camera_gia  # noqa: E402
from backend.cau_hinh import CauHinh  # noqa: E402
from backend.dich_vu import CAI_DAT  # noqa: E402
from backend.khoi_tao import nap_nhan_vien_demo, tao_tai_khoan_demo  # noqa: E402
from backend.may_chu import tao_ung_dung  # noqa: E402

KET_QUA = GOC / 'danh_gia' / 'ket_qua'
KHUNG_MOI_GIAY_THU = 4
KY_VONG = {'di_kem': ['di_kem'], 'lang_vang': ['lang_vang']}   # các cảnh còn lại: không được có cảnh báo
TEN_LOAI = {'di_kem': 'đi kèm', 'lang_vang': 'lảng vảng'}


class TrinhDuyetMoPhong:
    """Thay cho luồng theo mặt của trình duyệt: tìm mặt, gán mã vết theo độ chồng khung, cắt ảnh mặt rộng gấp 2."""

    def __init__(self):
        self.tim = cv2.FaceDetectorYN.create('onnx', np.fromfile(str(GOC / 'mo_hinh/face_detection_yunet_2023mar.onnx'), np.uint8),
                                             np.array([], np.uint8), (640, 480), 0.7)
        self.vet, self.ma_tiep = [], 1

    @staticmethod
    def iou(a, b):
        x1, y1 = max(a[0], b[0]), max(a[1], b[1])
        x2, y2 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
        giao = max(0, x2 - x1) * max(0, y2 - y1)
        hop = a[2] * a[3] + b[2] * b[3] - giao
        return giao / hop if hop > 0 else 0.0

    def theo_doi(self, anh):
        self.tim.setInputSize((anh.shape[1], anh.shape[0]))
        _, kq = self.tim.detect(anh)
        moi = []
        for f in (kq if kq is not None else []):
            b = tuple(float(v) for v in f[:4])
            tot, chon = 0.2, None
            for ma, cu in self.vet:
                s = self.iou(b, cu)
                if s > tot and ma not in [m for m, _ in moi]:
                    tot, chon = s, ma
            if chon is None:
                chon, self.ma_tiep = self.ma_tiep, self.ma_tiep + 1
            moi.append((chon, b))
        self.vet = moi
        return moi

    @staticmethod
    def cat(anh, box):
        x, y, w, h = box
        canh = max(w, h) * 2
        x0, y0, s = int(round(x + w / 2 - canh / 2)), int(round(y + h / 2 - canh / 2)), int(round(canh))
        dem = max(0, -x0, -y0, x0 + s - anh.shape[1], y0 + s - anh.shape[0])
        nen = cv2.copyMakeBorder(anh, dem, dem, dem, dem, cv2.BORDER_CONSTANT, value=(0, 0, 0)) if dem else anh
        c = nen[y0 + dem:y0 + dem + s, x0 + dem:x0 + dem + s]
        if s > 256:
            c = cv2.resize(c, (256, 256), interpolation=cv2.INTER_AREA)
        return cv2.imencode('.jpg', c, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()


def chay_mot_canh(canh, thu_muc):
    ch = CauHinh()
    ch.thu_muc_du_lieu = Path(thu_muc) / canh
    ch.thu_muc_mo_hinh = GOC / 'mo_hinh'
    app = tao_ung_dung(ch, nap_mo_hinh=False)
    app.state.nhan_dien.nap()
    app.state.nhan_dien.can_san_sang()
    tao_tai_khoan_demo(app.state.csdl, ch)
    nap_nhan_vien_demo(app.state.dv)
    with TestClient(app, base_url='http://testserver') as c:
        r = c.post('/api/dang_nhap', json={'ten_dang_nhap': 'baove', 'mat_khau': 'baove123'})
        c.headers['X-CSRF-Token'] = r.json()['csrf']
        td = TrinhDuyetMoPhong()
        goc_tg = time.time
        gio = [1_000_000.0]
        time.time = lambda: gio[0]
        canh_bao, mo_cua = [], False
        try:
            buoc = max(1, camera_gia.KHUNG_MOI_GIAY // KHUNG_MOI_GIAY_THU)
            for i in range(0, camera_gia.so_khung(canh), buoc):
                t_video = i / camera_gia.KHUNG_MOI_GIAY
                gio[0] = 1_000_000.0 + t_video
                anh = cv2.imdecode(np.frombuffer(camera_gia.khung_jpeg(canh, i), np.uint8), cv2.IMREAD_COLOR)
                vet = td.theo_doi(anh)
                for ma, b in vet:
                    kq = c.post(f'/api/cong/nhan_dien?may=danh-gia&vet={ma}', content=td.cat(anh, b),
                                headers={'Content-Type': 'image/jpeg'}).json()
                    if kq.get('cua') == 'mo':
                        mo_cua = True
                r = c.post('/api/cong/vet', json={'may': 'danh-gia', 'vet': [ma for ma, _ in vet]}).json()
                canh_bao += [(t_video, cb['loai']) for cb in r['canh_bao']]
        finally:
            time.time = goc_tg
    return canh_bao, mo_cua


def main():
    t0 = time.time()
    ds = []
    with tempfile.TemporaryDirectory(prefix='danh_gia_bat_thuong_') as tam:
        for canh in [c['ma'] for c in camera_gia.danh_sach_canh()]:
            cb, mo_cua = chay_mot_canh(canh, tam)
            ky_vong = KY_VONG.get(canh, [])
            thuc = [loai for _, loai in cb]
            ds.append({'ma': canh, 'ten': camera_gia.CANH[canh]['ten'], 'giay_video': camera_gia.so_giay(canh),
                       'ky_vong': [TEN_LOAI[x] for x in ky_vong], 'canh_bao': [TEN_LOAI.get(x, x) for x in thuc],
                       'dung': thuc == ky_vong, 'giay_canh_bao': cb[0][0] if cb else None, 'cua_da_mo': mo_cua})
            print(ds[-1], flush=True)
    dung = sum(1 for d in ds if d['dung'])
    kq = {'thoi_diem': time.strftime('%Y-%m-%d %H:%M'), 'lenh': 'python -m danh_gia.do_bat_thuong',
          'cau_hinh': {'giay_lang_vang': CAI_DAT['giay_lang_vang'][1], 'giay_di_kem': CAI_DAT['giay_di_kem'][1]},
          'canh': ds, 'so_canh_dung': dung, 'so_canh': len(ds),
          'ghi_chu': [
              f'{dung}/{len(ds)} cảnh cho đúng cảnh báo mong đợi (có cảnh báo khi cần, không cảnh báo nhầm ở cảnh bình thường).',
              'Cảnh là video giả dựng từ mặt tổng hợp, quỹ đạo đơn giản. Chưa thử với người thật đi qua cổng: người đứng chờ bạn, người đi ngang sát nhau có thể gây cảnh báo nhầm; bảo vệ là người quyết định cuối.',
              'Đi kèm chỉ xét được khi cửa mở nhờ nhận diện (cảnh có nhân viên DEMO đã đăng ký). Thời điểm cảnh báo đi kèm là lúc hết cửa sổ xét sau khi cửa mở.',
          ]}
    KET_QUA.mkdir(parents=True, exist_ok=True)
    (KET_QUA / 'bat_thuong.json').write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'{dung}/{len(ds)} cảnh đúng. Xong trong {time.time() - t0:.0f} giây.')


if __name__ == '__main__':
    main()
