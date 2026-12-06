"""Lõi nhận diện: tìm mặt (YuNet), tạo vector (MobileNetV2 tinh chỉnh), chống giả mạo (CNN in/phát lại).

Cả ba model chạy bằng onnxruntime hoặc OpenCV trên CPU, không cần mạng.
"""
import hashlib
import logging
import threading
import time

import cv2
import numpy as np

log = logging.getLogger('facegreet.nhan_dien')

MO_HINH = {
    'tim_mat': {
        'file': 'face_detection_yunet_2023mar.onnx',
        'sha256': '8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4',
        'url': 'https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx',
    },
    'vector': {
        'file': 'model_tinh_chinh.onnx',
        'sha256': 'd0be2cf4f57d59dc8ecc06f9d9d7328700bdb2f32b6c3a9490b31a9f2155badb',
        'url': 'https://raw.githubusercontent.com/24022404/smart-reception-face-recognition/main/backend/model_tinh_chinh.onnx',
    },
    'chong_gia': {
        'file': 'chong_gia_mao_print_replay_128.onnx',
        'sha256': '7ef69fafebdb333619c6dcdb54ba9b493ccaff5cd4ceba8f66de20a1c6692433',
        'url': 'https://raw.githubusercontent.com/hairymax/Face-AntiSpoofing/main/saved_models/AntiSpoofing_print-replay_1.5_128.onnx',
    },
}

# 5 điểm mốc chuẩn (2 mắt, mũi, 2 khóe miệng) trên ảnh 112x112, đúng như lúc tinh chỉnh model
MAU_112 = np.array([[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366],
                    [41.5493, 92.3655], [70.7299, 92.2041]], np.float32)
RONG_TOI_DA = 640
MAT_NHO_NHAT_DANG_KY = 80
NET_TOI_THIEU = 0.10
SANG_TOI_THIEU, SANG_TOI_DA = 45, 215
NHAN_GIA_MAO = {1: 'ảnh in', 2: 'màn hình'}


class LoiMoHinh(Exception):
    """Model chưa nạp được hoặc bị hỏng."""


class LoiAnh(Exception):
    """Ảnh không dùng được (kèm lời giải thích cho người dùng)."""


def sha256_file(duong_dan):
    h = hashlib.sha256()
    with open(duong_dan, 'rb') as f:
        for khoi in iter(lambda: f.read(1 << 20), b''):
            h.update(khoi)
    return h.hexdigest()


def giai_ma_anh(du_lieu: bytes):
    if not du_lieu:
        raise LoiAnh('Khung hình rỗng: camera không gửi dữ liệu.')
    anh = cv2.imdecode(np.frombuffer(du_lieu, np.uint8), cv2.IMREAD_COLOR)
    if anh is None or anh.size == 0:
        raise LoiAnh('Khung hình hỏng: không đọc được ảnh JPEG/PNG.')
    if anh.shape[0] < 64 or anh.shape[1] < 64:
        raise LoiAnh('Khung hình quá nhỏ (cần ít nhất 64x64 điểm ảnh).')
    return anh


def ma_hoa_jpeg(anh, chat_luong=85):
    ok, buf = cv2.imencode('.jpg', anh, [cv2.IMWRITE_JPEG_QUALITY, chat_luong])
    if not ok:
        raise LoiAnh('Không nén được ảnh.')
    return buf.tobytes()


class BoNhanDien:
    def __init__(self, thu_muc_mo_hinh):
        self.thu_muc = thu_muc_mo_hinh
        self.trang_thai = 'chua_nap'
        self.loi = ''
        self._khoa_tim = threading.Lock()
        self._khoa_nap = threading.Lock()
        self._tim = self._vector = self._gia = None

    # ---------- nạp model ----------
    def nap(self):
        with self._khoa_nap:
            if self.trang_thai == 'san_sang':
                return
            self.trang_thai = 'dang_nap'
            t0 = time.time()
            try:
                import onnxruntime as ort
                duong_dan = {}
                for ten, tt in MO_HINH.items():
                    p = self.thu_muc / tt['file']
                    if not p.exists():
                        raise LoiMoHinh(f'Thiếu file model {p.name} trong thư mục {self.thu_muc}. '
                                        'Chạy lại ./chay.sh khi có mạng để tải.')
                    if sha256_file(p) != tt['sha256']:
                        raise LoiMoHinh(f'File model {p.name} bị hỏng (sai mã kiểm tra SHA-256). '
                                        'Xóa file này rồi chạy lại ./chay.sh khi có mạng để tải lại.')
                    duong_dan[ten] = p
                tuy_chon = ort.SessionOptions()
                tuy_chon.intra_op_num_threads = 2
                tuy_chon.log_severity_level = 3
                # Đọc file bằng Python rồi đưa byte cho thư viện: chạy được cả khi đường dẫn có dấu tiếng Việt
                self._tim = cv2.FaceDetectorYN.create(
                    'onnx', np.fromfile(str(duong_dan['tim_mat']), dtype=np.uint8), np.array([], np.uint8), (320, 320), 0.75)
                self._vector = ort.InferenceSession(duong_dan['vector'].read_bytes(), tuy_chon,
                                                    providers=['CPUExecutionProvider'])
                self._gia = ort.InferenceSession(duong_dan['chong_gia'].read_bytes(), tuy_chon,
                                                 providers=['CPUExecutionProvider'])
                self._ten_vao_vector = self._vector.get_inputs()[0].name
                self._ten_vao_gia = self._gia.get_inputs()[0].name
                # chạy thử một lần để kiểm tra model khớp định dạng và "làm nóng"
                self._chay_vector(np.zeros((112, 112, 3), np.uint8))
                self._chay_gia(np.zeros((128, 128, 3), np.uint8))
                self.trang_thai, self.loi = 'san_sang', ''
                log.info('Nạp model nhận diện xong trong %.1f giây', time.time() - t0)
            except LoiMoHinh as loi:
                self.trang_thai, self.loi = 'loi', str(loi)
                log.error('Không nạp được model: %s', loi)
            except Exception as loi:  # onnxruntime / OpenCV báo lỗi định dạng
                self.trang_thai = 'loi'
                self.loi = f'Model không chạy được ({type(loi).__name__}). Xóa thư mục mo_hinh rồi chạy lại ./chay.sh khi có mạng.'
                log.exception('Không nạp được model')

    def can_san_sang(self):
        if self.trang_thai != 'san_sang':
            if self.trang_thai == 'loi':
                raise LoiMoHinh(self.loi)
            raise LoiMoHinh('Model nhận diện đang nạp, đợi vài giây rồi thử lại.')

    # ---------- các bước ----------
    def _chay_vector(self, anh_rgb_112):
        x = ((anh_rgb_112.astype(np.float32) / 255 - 0.5) / 0.5).transpose(2, 0, 1)[None]
        v = self._vector.run(None, {self._ten_vao_vector: np.ascontiguousarray(x)})[0][0].astype(np.float32)
        n = float(np.linalg.norm(v))
        return v / n if n > 0 else v

    def _chay_gia(self, anh_rgb_128):
        x = anh_rgb_128.astype(np.float32).transpose(2, 0, 1)[None] / 255
        o = self._gia.run(None, {self._ten_vao_gia: np.ascontiguousarray(x)})[0][0].astype(np.float64)
        p = np.exp(o - o.max())
        return p / p.sum()

    def tim_mat(self, anh):
        """Trả về danh sách mặt: box (x, y, w, h) và 5 điểm mốc, theo tọa độ ảnh gốc."""
        H, W = anh.shape[:2]
        tl = min(1.0, RONG_TOI_DA / W)
        nho = cv2.resize(anh, (int(W * tl), int(H * tl))) if tl < 1 else anh
        with self._khoa_tim:
            self._tim.setInputSize((nho.shape[1], nho.shape[0]))
            _, kq = self._tim.detect(nho)
        mats = []
        for f in (kq if kq is not None else []):
            f = f.astype(np.float32) / tl if tl < 1 else f.astype(np.float32)
            x, y, w, h = [float(v) for v in f[:4]]
            mats.append({'box': [max(0.0, x), max(0.0, y), w, h], 'diem': f[4:14].reshape(5, 2)})
        return mats

    def _vung_chong_gia(self, anh, box, he_so=1.5):
        x, y, w, h = box
        canh = max(w, h) * he_so
        cx, cy = x + w / 2, y + h / 2
        x0, y0 = int(round(cx - canh / 2)), int(round(cy - canh / 2))
        s = int(round(canh))
        dem = max(0, -x0, -y0, x0 + s - anh.shape[1], y0 + s - anh.shape[0])
        nen = cv2.copyMakeBorder(anh, dem, dem, dem, dem, cv2.BORDER_CONSTANT, value=(0, 0, 0)) if dem else anh
        cat = nen[y0 + dem:y0 + dem + s, x0 + dem:x0 + dem + s]
        return cv2.cvtColor(cv2.resize(cat, (128, 128)), cv2.COLOR_BGR2RGB)

    def phan_tich(self, anh, so_mat_toi_da=4):
        """Phân tích từng mặt trong khung hình: vector, xác suất là người thật, chất lượng."""
        self.can_san_sang()
        mats = sorted(self.tim_mat(anh), key=lambda m: -m['box'][2] * m['box'][3])[:so_mat_toi_da]
        for m in mats:
            M, _ = cv2.estimateAffinePartial2D(m['diem'], MAU_112, method=cv2.LMEDS)
            if M is None:
                m['vector'] = None
                continue
            can = cv2.warpAffine(anh, M, (112, 112))
            m['anh_112'] = can
            m['vector'] = self._chay_vector(can[:, :, ::-1])
            p = self._chay_gia(self._vung_chong_gia(anh, m['box']))
            m['diem_that'] = float(p[0])
            m['kieu_gia'] = NHAN_GIA_MAO[int(np.argmax(p[1:])) + 1]
            m['chat_luong'] = chat_luong(can, m['box'])
        return [m for m in mats if m.get('vector') is not None]

    def phan_tich_anh_cat(self, anh):
        """Phân tích ảnh mặt đã cắt sẵn ở trình duyệt (luồng theo mặt gửi lên, mặt cần nhận diện nằm giữa ảnh).

        Trả về (mặt chính, danh sách khung các mặt khác trong ảnh). Mặt chính là mặt gần tâm ảnh nhất;
        các mặt khác là người không liên quan, sẽ bị làm mờ nếu ảnh được lưu."""
        mats = self.phan_tich(anh, so_mat_toi_da=4)
        if not mats:
            return None, []
        H, W = anh.shape[:2]

        def xa_tam(m):
            x, y, w, h = m['box']
            return (x + w / 2 - W / 2) ** 2 + (y + h / 2 - H / 2) ** 2
        mats.sort(key=xa_tam)
        return mats[0], [m['box'] for m in mats[1:]]

    def anh_mat(self, anh, box, cao=160):
        """Cắt ảnh khuôn mặt có lề để lưu làm ảnh hồ sơ / ảnh người lạ."""
        x, y, w, h = box
        le = 0.35 * max(w, h)
        x0, y0 = int(max(0, x - le)), int(max(0, y - le))
        x1, y1 = int(min(anh.shape[1], x + w + le)), int(min(anh.shape[0], y + h + le))
        cat = anh[y0:y1, x0:x1]
        if cat.size == 0:
            cat = anh
        ti_le = cao / cat.shape[0]
        return cv2.resize(cat, (max(1, int(cat.shape[1] * ti_le)), cao))


def thu_nho(anh, canh_dai_nhat):
    h, w = anh.shape[:2]
    tl = canh_dai_nhat / max(h, w)
    return cv2.resize(anh, (round(w * tl), round(h * tl)), interpolation=cv2.INTER_AREA) if tl < 1 else anh


def lam_mo_mat(anh, cac_box, he_so=1.7):
    """Làm mờ mạnh các khuôn mặt không liên quan (quyền riêng tư) trước khi lưu ảnh: cả vùng đầu (rộng gấp
    he_so lần khung mặt) bị khảm thô rồi làm nhòe, không còn nhận ra người. Trả về ảnh mới."""
    ra = anh.copy()
    H, W = ra.shape[:2]
    for x, y, w, h in cac_box:
        cx, cy = x + w / 2, y + h / 2
        r = max(w, h) * he_so / 2
        x0, y0 = int(max(0, cx - r)), int(max(0, cy - r))
        x1, y1 = int(min(W, cx + r)), int(min(H, cy + r))
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        vung = ra[y0:y1, x0:x1]
        tho = cv2.resize(vung, (5, 5), interpolation=cv2.INTER_AREA)
        ra[y0:y1, x0:x1] = cv2.GaussianBlur(cv2.resize(tho, (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR),
                                            (0, 0), max(2.0, r / 6))
    return ra


def chat_luong(anh_112, box):
    xam = cv2.cvtColor(anh_112, cv2.COLOR_BGR2GRAY)
    return {'net': float(cv2.Laplacian(xam, cv2.CV_64F).var()) / 300,
            'sang': float(xam.mean()),
            'co_mat': float(min(box[2], box[3]))}


def kiem_tra_anh_dang_ky(mats, nguong_that):
    """Chọn đúng một mặt đủ tốt để đăng ký, không thì giải thích lý do."""
    if not mats:
        raise LoiAnh('Không thấy khuôn mặt nào. Đứng thẳng trước camera, đủ sáng.')
    if len(mats) > 1:
        raise LoiAnh(f'Thấy {len(mats)} khuôn mặt. Chỉ một người đứng trước camera khi đăng ký.')
    m = mats[0]
    cl = m['chat_luong']
    if cl['co_mat'] < MAT_NHO_NHAT_DANG_KY:
        raise LoiAnh(f'Mặt quá nhỏ ({int(cl["co_mat"])} điểm ảnh, cần từ {MAT_NHO_NHAT_DANG_KY}). Đứng gần camera hơn.')
    if cl['sang'] < SANG_TOI_THIEU:
        raise LoiAnh('Ảnh quá tối. Bật thêm đèn hoặc quay mặt về phía sáng.')
    if cl['sang'] > SANG_TOI_DA:
        raise LoiAnh('Ảnh quá chói. Tránh đứng ngược sáng hoặc dưới đèn quá mạnh.')
    if cl['net'] < NET_TOI_THIEU:
        raise LoiAnh('Ảnh bị mờ. Đứng yên khi chụp hoặc lau ống kính.')
    if m['diem_that'] < nguong_that:
        raise LoiAnh(f'Khuôn mặt có vẻ là {m["kieu_gia"]}, không phải người thật. Không đăng ký từ ảnh chụp lại.')
    return m
