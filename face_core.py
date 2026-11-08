"""
face_core.py — Phần lõi nhận diện khuôn mặt
Kết quả nghiên cứu (notebook 01, 02): ArcFace + retinaface, ngưỡng 0.55
"""
import os
os.environ['TF_USE_LEGACY_KERAS'] = '1'   # retinaface cần Keras cũ (phải đặt trước khi nạp tensorflow)
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'

import base64
import uuid
import cv2
import numpy as np
from deepface import DeepFace

# ==== CẤU HÌNH (từ kết quả notebook 02) ====
MODEL    = 'ArcFace'
DETECTOR = 'retinaface'
NGUONG   = 0.55

DIEM_MOC = ['left_eye', 'right_eye', 'nose', 'mouth_left', 'mouth_right']   # 5 điểm mốc retinaface trả về


DETECTOR_NHANH = 'yunet'    # dùng khi nhận diện liên tục: ~15 ms thay vì ~1–2 giây của retinaface
_nhanh_ok = None            # None = chưa thử, False = YuNet của deepface không chạy được -> dùng retinaface


def _chuan_bi_yunet():
    """Đưa YuNet của dự án (file đã có sẵn, nạp bằng cách đọc byte nên không vướng đường dẫn tiếng Việt)
    vào deepface, thay cho bản deepface tự tải. Sau đó DeepFace.extract_faces(detector_backend='yunet')
    vẫn căn chỉnh mặt y như cũ, chỉ là dùng bộ tìm mặt này. Dùng 1 bản YuNet riêng, không chung với luồng bám mặt."""
    os.environ.setdefault('yunet_score_threshold', '0.7')        # mặc định 0.9 hơi khắt khe với mặt hơi nghiêng
    if _yunet is None:
        _nap_yunet()                                            # đảm bảo đã có file YuNet trong dự án
    if not os.path.exists(FILE_YUNET):
        return                                                  # không có file -> để deepface tự tải như bình thường
    from deepface.modules import modeling
    from deepface.models.face_detection.YuNet import YuNetClient
    ban = YuNetClient.__new__(YuNetClient)                      # tạo mà không chạy __init__ (không tải file)
    ban.model = cv2.FaceDetectorYN.create('onnx', np.fromfile(FILE_YUNET, dtype=np.uint8), np.array([], np.uint8), (0, 0))
    if 'cached_models' not in vars(modeling):
        modeling.build_model(task='face_detector', model_name='opencv')     # để deepface tạo sẵn kho model
    modeling.cached_models['face_detector']['yunet'] = ban


def tach_mat(img, nhanh=False):
    """Tìm mọi khuôn mặt trong ảnh (ảnh BGR của OpenCV hoặc đường dẫn).
    nhanh=True: dùng YuNet (cho nhận diện liên tục); mặc định dùng retinaface (chính xác hơn, cho lúc đăng ký).
    Trả về danh sách: [{'face': ảnh mặt BGR, 'box': (x, y, w, h), 'diem': [[x, y], ...]}, ...]"""
    global _nhanh_ok
    detector = DETECTOR
    if nhanh and _nhanh_ok is not False:
        if _nhanh_ok is None:
            with _khoa_nap:
                if _nhanh_ok is None:
                    try:
                        _chuan_bi_yunet()
                    except Exception as e:
                        print('Không đưa được YuNet của dự án vào deepface -> để deepface tự tải.', e)
        detector = DETECTOR_NHANH
    try:
        res = DeepFace.extract_faces(img, detector_backend=detector, enforce_detection=False,
                                     color_face='bgr', normalize_face=False)
        if detector == DETECTOR_NHANH and _nhanh_ok is None:
            _nhanh_ok = True
            print('Nhận diện: tìm mặt bằng YuNet (nhanh)')
    except Exception as e:
        if detector != DETECTOR_NHANH:
            raise
        print('Nhận diện: YuNet không chạy được -> dùng retinaface.', e)
        _nhanh_ok = False
        return tach_mat(img)
    mats = []
    for r in res:
        if r['confidence'] > 0:                      # confidence = 0 nghĩa là không thấy mặt
            a = r['facial_area']
            diem = {k: a.get(k) for k in DIEM_MOC if a.get(k) is not None}
            mats.append({'face': r['face'].astype('uint8'),
                         'box': (a['x'], a['y'], a['w'], a['h']),
                         'diem': diem})
    return mats


# ---------- Tìm mặt NHANH (chỉ để khung bám theo mặt, không dùng để nhận diện) ----------
# retinaface chính xác nhưng chậm (~3 giây/khung trên CPU). YuNet của OpenCV chỉ ~20 ms
# nên chạy được trên mọi khung hình. File mô hình 230 KB, tự tải về lần đầu.
FILE_YUNET = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'face_detection_yunet_2023mar.onnx')
URL_YUNET  = ['https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx',
              'https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx']
_yunet = None        # None = chưa nạp, False = không dùng được (chuyển sang Haar)
_haar = None
BAM_MAT = '?'        # cách bám mặt đang dùng thật sự: 'yunet', 'haar' hoặc 'retinaface' (dự phòng)


def _nap_yunet():
    """Tải (nếu chưa có) và nạp YuNet. Lỗi gì cũng không dừng chương trình: chuyển sang Haar."""
    global _yunet, BAM_MAT
    try:
        if not os.path.exists(FILE_YUNET) or os.path.getsize(FILE_YUNET) < 100_000:
            import urllib.request
            for url in URL_YUNET:
                try:
                    print('Đang tải mô hình YuNet (230 KB) từ', url.split('/')[2], '...')
                    du_lieu = urllib.request.urlopen(url, timeout=20).read()
                    if len(du_lieu) > 100_000:                      # file thật ~230 KB
                        open(FILE_YUNET, 'wb').write(du_lieu)
                        break
                    print('  -> file tải về không đúng, thử link khác')
                except Exception as e:
                    print('  -> lỗi:', e)
        # Đọc file bằng Python rồi đưa cho OpenCV: OpenCV trên Windows không mở được
        # đường dẫn có chữ tiếng Việt (vd. "Dự án ttdn"), Python thì đọc được.
        mo_hinh = np.fromfile(FILE_YUNET, dtype=np.uint8)
        _yunet = cv2.FaceDetectorYN.create('onnx', mo_hinh, np.array([], np.uint8), (0, 0), 0.8)  # 0.8 = độ tin cậy tối thiểu
        BAM_MAT = 'yunet'
        print('Bám mặt bằng YuNet: OK')
    except Exception as e:
        _yunet = False
        print('KHÔNG dùng được YuNet:', e)
        _nap_haar()


def _nap_haar():
    """Dự phòng 1: Haar cascade đi kèm OpenCV. Không có thì dự phòng 2: retinaface (chậm như bản cũ)."""
    global _haar, BAM_MAT
    duong_dan = os.path.join(getattr(cv2, 'data', None).haarcascades if hasattr(cv2, 'data') else '',
                             'haarcascade_frontalface_default.xml')
    _haar = cv2.CascadeClassifier(duong_dan) if os.path.exists(duong_dan) else None
    if _haar is not None and not _haar.empty():
        BAM_MAT = 'haar'
        print('-> Bám mặt bằng Haar cascade của OpenCV (không có 5 điểm mốc)')
    else:
        _haar = False
        BAM_MAT = 'retinaface'
        print('-> Không có Haar cascade. Bám mặt bằng retinaface (chậm, khung sẽ trễ như bản cũ)')


def tim_mat_nhanh(img):
    """Vị trí các khuôn mặt: [{'box': (x, y, w, h), 'diem': [[x, y] x 5]}, ...]"""
    if _yunet is None:
        _nap_yunet()
    H, W = img.shape[:2]
    if _yunet is False and _haar:                          # dự phòng 1: Haar cascade
        xam = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        return [{'box': tuple(int(v) for v in b), 'diem': []}
                for b in _haar.detectMultiScale(xam, 1.1, 5, minSize=(60, 60))]
    if _yunet is False:                                    # dự phòng 2: retinaface
        # giữ luôn ảnh mặt đã tách ('mat') để luồng nhận diện dùng lại, khỏi chạy retinaface lần 2
        return [{'box': m['box'], 'diem': [list(p) for p in m['diem'].values()], 'mat': m} for m in tach_mat(img)]

    _yunet.setInputSize((W, H))
    _, ket_qua = _yunet.detect(img)
    mats = []
    for f in (ket_qua if ket_qua is not None else []):
        x, y, w, h = [int(v) for v in f[:4]]
        x, y = max(0, x), max(0, y)
        w, h = min(w, W - x), min(h, H - y)
        diem = [[int(f[i]), int(f[i + 1])] for i in range(4, 14, 2)]   # 2 mắt, mũi, 2 khóe miệng
        mats.append({'box': (x, y, w, h), 'diem': diem})
    return mats


_arcface = None             # (hàm chạy model đã "đóng gói", hàm chuẩn bị ảnh) — nạp lần đầu dùng
_khoa_nap = __import__('threading').RLock()     # 2 luồng cùng nạp model lần đầu thì chỉ 1 luồng nạp


def _nap_arcface():
    """Gọi thẳng model ArcFace qua tf.function: cùng kết quả với DeepFace.represent nhưng nhanh hơn ~3 lần
    (bỏ qua các bước kiểm tra lặp lại mỗi lần gọi)."""
    global _arcface
    with _khoa_nap:
        if _arcface is not None:
            return _arcface
        try:
            import tensorflow as tf
            from deepface.modules import modeling, preprocessing
            m = modeling.build_model(task='facial_recognition', model_name=MODEL)
            chay = tf.function(lambda x: m.model(x, training=False))
            co = (m.input_shape[1], m.input_shape[0])

            def chuan_bi(face):
                img = preprocessing.resize_image(img=face, target_size=co)
                return preprocessing.normalize_input(img=img, normalization='base').astype(np.float32)
            chay(chuan_bi(np.zeros((112, 112, 3), np.uint8)))          # chạy thử 1 lần cho "nóng máy" (~3 giây)
            _arcface = (chay, chuan_bi)
        except Exception as e:
            print('Không dùng được cách nhanh cho ArcFace -> dùng DeepFace.represent.', e)
            _arcface = False
        return _arcface


def khoi_dong():
    """Nạp sẵn mọi model lúc bật server (chạy trong 1 luồng riêng), để người đầu tiên đứng trước camera
    không phải chờ model nạp. In ra thời gian để biết khi nào sẵn sàng."""
    import time
    t0 = time.time()
    _nap_arcface()
    tach_mat(np.zeros((240, 240, 3), np.uint8), nhanh=True)          # nạp YuNet cho nhận diện
    nap_chong_gia()
    print(f'Sẵn sàng nhận diện (nạp model mất {time.time() - t0:.0f} giây)')


def cat_theo_khung(img, box, diem):
    """Cắt + căn chỉnh mặt theo vị trí mà bộ bám mặt (MediaPipe / YuNet) đã tìm được, không tìm mặt lại.
    Dùng khi YuNet không thấy mặt trong vùng cắt. Căn chỉnh giống hệt deepface (xoay cho 2 mắt nằm ngang).
    diem = [[x, y], ...] với 2 điểm đầu là 2 mắt. Trả về {'face', 'box', 'diem'} hoặc None."""
    if not diem or len(diem) < 2:
        return None
    from deepface.modules import detection
    from deepface.models.Detector import FacialAreaRegion
    (ax, ay), (bx, by) = diem[0][:2], diem[1][:2]
    trai, phai = ((ax, ay), (bx, by)) if ax > bx else ((bx, by), (ax, ay))   # mắt trái của người nằm bên phải ảnh
    H, W = img.shape[:2]
    hb, wb = H // 2, W // 2                                                # deepface thêm viền đen 50% trước khi xoay
    vien = cv2.copyMakeBorder(img, hb, hb, wb, wb, cv2.BORDER_CONSTANT, value=[0, 0, 0])
    if len(diem) == 4:
        # 4 điểm = MediaPipe (2 mắt, mũi, giữa miệng). Khung của MediaPipe vuông và thấp hơn khung của YuNet
        # (cắt mất trán), vector sẽ lệch nhiều. Nên dựng lại khung kiểu YuNet từ vị trí mắt và miệng.
        mx, my = (ax + bx) / 2, (ay + by) / 2
        s = max(float(np.hypot(ax - bx, ay - by)), 0.88 * (diem[3][1] - my))   # "cỡ mặt", ít đổi khi quay ngang
        box = (mx - 1.05 * s, my - 1.24 * s, 2.1 * s, 2.9 * s)
    x, y, w, h = [int(v) for v in box]
    if w < 20 or h < 20:
        return None
    vung = FacialAreaRegion(x=x + wb, y=y + hb, w=w, h=h, confidence=1.0,
                            left_eye=(int(trai[0]) + wb, int(trai[1]) + hb),
                            right_eye=(int(phai[0]) + wb, int(phai[1]) + hb))
    kq = detection.extract_face(facial_area=vung, img=vien, align=True, expand_percentage=0,
                                width_border=wb, height_border=hb, detector_backend=DETECTOR_NHANH)
    if kq.img is None or kq.img.size == 0:
        return None
    return {'face': kq.img.astype('uint8'), 'box': (x, y, w, h), 'diem': {}}


def tao_vector(face):
    """Biến 1 ảnh khuôn mặt (đã tách) thành vector, chuẩn hóa độ dài = 1."""
    af = _nap_arcface()
    if af:
        chay, chuan_bi = af
        v = chay(chuan_bi(face)).numpy()[0].astype(np.float32)
    else:
        v = DeepFace.represent(face, model_name=MODEL, detector_backend='skip', enforce_detection=False)
        v = np.array(v[0]['embedding'], dtype=np.float32)
    return v / np.linalg.norm(v)


# ---------- Các chỉ số phụ cho chế độ thông số ----------

def chat_luong(face, diem):
    """3 chỉ số từ 0 đến 1: góc mặt (nhìn thẳng = 1), độ nét, độ tương phản.
    diem = điểm mốc của retinaface (dict) hoặc của bộ bám mặt (danh sách [mắt, mắt, mũi, ...])."""
    xam = cv2.cvtColor(cv2.resize(face, (112, 112)), cv2.COLOR_BGR2GRAY)
    do_net = min(1.0, float(cv2.Laplacian(xam, cv2.CV_64F).var()) / 300)
    tuong_phan = min(1.0, float(xam.std()) / 64)
    goc_mat = None
    if isinstance(diem, (list, tuple)) and len(diem) >= 3:      # điểm của bộ bám mặt: [mắt, mắt, mũi, ...]
        diem = {'left_eye': diem[0], 'right_eye': diem[1], 'nose': diem[2]}
    if all(k in diem for k in ('left_eye', 'right_eye', 'nose')):
        (x1, _), (x2, _), (xm, _) = diem['left_eye'], diem['right_eye'], diem['nose']
        nua = abs(x1 - x2) / 2
        if nua > 0:
            goc_mat = max(0.0, 1 - abs(xm - (x1 + x2) / 2) / nua)   # mũi càng lệch khỏi giữa hai mắt càng nghiêng
    return {'goc_mat': None if goc_mat is None else round(goc_mat, 2),
            'do_net': round(do_net, 2), 'tuong_phan': round(tuong_phan, 2)}


# =====================================================================
#  CHỐNG GIẢ MẠO: phân biệt mặt người thật với ảnh in / ảnh trên màn hình điện thoại
#  Dùng model MiniFASNet có sẵn trong deepface (2 model nhỏ, ảnh 80x80, ~25 ms trên CPU).
#  Model nhìn cả vùng xung quanh mặt (viền ảnh, viền điện thoại, ánh phản chiếu...) nên phải đưa vào
#  cả khung hình, không phải chỉ ảnh mặt đã cắt.
# =====================================================================
_bo_chong_gia = None          # None = chưa nạp, False = không nạp được
_khoa_chong_gia = __import__('threading').Lock()


def nap_chong_gia():
    """Nạp model 1 lần (app.py gọi sẵn lúc khởi động để mặt đầu tiên không phải chờ)."""
    global _bo_chong_gia
    with _khoa_chong_gia:
        if _bo_chong_gia is not None:
            return _bo_chong_gia
        try:
            import tensorflow as tf
            from deepface.modules import modeling
            from deepface.models.spoofing.FasNetUtils import crop
            m = modeling.build_model(task='spoofing', model_name='Fasnet')       # lần đầu tự tải model (~4.5 MB)
            # Gói model thành "đồ thị" của TensorFlow: nhanh hơn ~10 lần so với gọi thẳng
            f1 = tf.function(lambda x: tf.nn.softmax(m.first_model(x, training=False)))
            f2 = tf.function(lambda x: tf.nn.softmax(m.second_model(x, training=False)))
            thu = np.zeros((1, 80, 80, 3), np.float32)
            f1(thu); f2(thu)                                                     # chạy thử 1 lần cho "nóng máy"
            _bo_chong_gia = (crop, f1, f2)
            print('Chống giả mạo: OK (MiniFASNet)')
        except Exception as e:
            print('Chống giả mạo: không nạp được model ->', e)
            _bo_chong_gia = False
        return _bo_chong_gia


def diem_mat_that(frame, box):
    """Từ 0 đến 1: khả năng khuôn mặt ở vị trí `box` (x, y, w, h trên cả khung hình) là người thật.
    Trả về None nếu không chạy được model (khi đó coi như tắt chống giả mạo)."""
    bo = nap_chong_gia()
    if not bo:
        return None
    crop, f1, f2 = bo
    x, y, w, h = [int(v) for v in box]
    if w < 20 or h < 20:
        return None
    a = crop(frame, (x, y, w, h), 2.7, 80, 80).astype(np.float32)[None]      # vùng rộng 2,7 lần mặt
    b = crop(frame, (x, y, w, h), 4.0, 80, 80).astype(np.float32)[None]      # vùng rộng 4 lần mặt
    p = (f1(a).numpy() + f2(b).numpy())[0] / 2                               # [giả kiểu 1, THẬT, giả kiểu 2]
    return float(p[1])


# ---------- Kiểm tra ảnh trước khi lưu làm ảnh đăng ký ----------
# Ảnh đăng ký xấu (mờ, tối, mặt bé) làm hệ thống nhận diện kém về sau, nên không nhận ngay từ đầu.
MAT_NHO_NHAT = 70            # mặt phải rộng ít nhất 70 điểm ảnh
NET_TOI_THIEU = 0.12         # độ nét (giống "Sharpness" trên màn chào); dưới mức này là ảnh mờ
SANG_TOI_THIEU, SANG_TOI_DA = 45, 215     # độ sáng trung bình của mặt (0 = đen, 255 = trắng)


def kiem_tra_anh(mat):
    """Trả về mã lỗi nếu ảnh mặt chưa đủ tốt để đăng ký ('mat_nho', 'anh_mo', 'anh_toi', 'anh_choi'), ổn thì None."""
    x, y, w, h = mat['box']
    if min(w, h) < MAT_NHO_NHAT:
        return 'mat_nho'
    xam = cv2.cvtColor(cv2.resize(mat['face'], (112, 112)), cv2.COLOR_BGR2GRAY)
    if float(cv2.Laplacian(xam, cv2.CV_64F).var()) / 300 < NET_TOI_THIEU:
        return 'anh_mo'
    sang = float(xam.mean())
    if sang < SANG_TOI_THIEU:
        return 'anh_toi'
    if sang > SANG_TOI_DA:
        return 'anh_choi'
    return None


def anh_nho(face, cao=96):
    """Ảnh mặt thu nhỏ dạng base64 để trang web hiện ra (không lưu lại ở đâu)."""
    h, w = face.shape[:2]
    nho = cv2.resize(face, (max(1, int(w * cao / h)), cao))
    _, jpg = cv2.imencode('.jpg', nho, [cv2.IMWRITE_JPEG_QUALITY, 80])
    return 'data:image/jpeg;base64,' + base64.b64encode(jpg.tobytes()).decode()


# =====================================================================
#  DANH BẠ: người đã đăng ký (Nhân viên / Khách) + ảnh mặt, lưu trong SQLite
#  Bảng `nguoi`: thông tin hồ sơ.  Bảng `anh`: mỗi ảnh 1 dòng (mã ảnh, của ai, vector).
# =====================================================================
LOAI_NGUOI = ('nhan_vien', 'khach')
TRUONG = ('loai', 'ma_nv', 'ho_ten', 'danh_xung', 'phong_ban', 'chuc_vu',   # các ô trong hồ sơ
          'don_vi', 'gap_ai', 'het_han', 'trang_thai', 'ghi_chu', 'dong_y')


class DanhBa:
    """Danh sách người đã đăng ký và các vector khuôn mặt của họ."""

    def __init__(self, file_db, thu_muc_anh, file_cu=None, thu_muc_anh_la=None):
        import sqlite3, threading
        self.thu_muc_anh = thu_muc_anh
        self.thu_muc_anh_la = thu_muc_anh_la or os.path.join(os.path.dirname(thu_muc_anh), 'anh_nguoi_la')
        self._khoa = threading.Lock()
        self.db = sqlite3.connect(file_db, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS nguoi (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                loai TEXT NOT NULL DEFAULT 'nhan_vien',   -- nhan_vien | khach
                ma_nv TEXT, ho_ten TEXT NOT NULL, danh_xung TEXT DEFAULT '',
                phong_ban TEXT DEFAULT '', chuc_vu TEXT DEFAULT '',          -- nhân viên
                don_vi TEXT DEFAULT '', gap_ai TEXT DEFAULT '', het_han TEXT DEFAULT '',   -- khách
                trang_thai TEXT DEFAULT 'dang_lam',       -- dang_lam | da_nghi (nhân viên)
                ghi_chu TEXT DEFAULT '', dong_y INTEGER DEFAULT 0, ngay_tao TEXT);
            CREATE TABLE IF NOT EXISTS anh (
                ma TEXT PRIMARY KEY, nguoi_id INTEGER NOT NULL, vec BLOB NOT NULL, ngay_tao TEXT);
            -- Nhật ký ra vào: chào 1 người (loai = 'chao'), gặp người lạ ('la'), nghi giả mạo bằng ảnh ('gia')
            CREATE TABLE IF NOT EXISTS nhat_ky (
                id INTEGER PRIMARY KEY AUTOINCREMENT, loai TEXT NOT NULL, thoi_gian TEXT NOT NULL,
                nguoi_id INTEGER, ho_ten TEXT DEFAULT '', loai_nguoi TEXT DEFAULT '',   -- giữ tên lúc đó, phòng khi người bị xóa
                khoang_cach REAL, ma_anh TEXT);                                       -- ảnh chụp người lạ
            CREATE INDEX IF NOT EXISTS nk_thoi_gian ON nhat_ky (thoi_gian);
        """)
        self.db.commit()
        if file_cu and os.path.exists(file_cu) and not self.db.execute('SELECT 1 FROM nguoi').fetchone():
            self._chuyen_tu_file_cu(file_cu)
        self._nap()

    # ---------- đọc toàn bộ vào bộ nhớ (để so khớp nhanh) ----------
    def _nap(self):
        self.nguoi = {r['id']: dict(r) for r in self.db.execute('SELECT * FROM nguoi')}
        hang = self.db.execute('SELECT ma, nguoi_id, vec FROM anh ORDER BY ngay_tao, rowid').fetchall()
        self.ma = [r['ma'] for r in hang]
        self.chu = [r['nguoi_id'] for r in hang]                       # ảnh thứ i là của người nào
        self.vec = [np.frombuffer(r['vec'], dtype=np.float32) for r in hang]
        # Ghép sẵn mọi vector thành 1 ma trận: so 1 khuôn mặt với hàng chục nghìn ảnh chỉ mất vài ms
        self._M = np.stack(self.vec) if self.vec else np.zeros((0, 512), np.float32)
        self._chu = np.array(self.chu, dtype=np.int64)
        self._hieu_luc = None                                           # (ngày, chỉ số ảnh còn hiệu lực)
        self._ban_do = None

    def _chuyen_tu_file_cu(self, file_cu):
        """Lần đầu chạy bản mới: chuyển danh_ba.npz cũ (chỉ có tên) sang SQLite. Mỗi tên thành 1 nhân viên."""
        d = np.load(file_cu)
        ten = [str(t) for t in d['ten']]
        ma = [str(m) for m in d['ma']] if 'ma' in d.files else [uuid.uuid4().hex[:12] for _ in ten]
        id_theo_ten = {}
        bay_gio = _bay_gio()
        for i, t in enumerate(ten):
            if t not in id_theo_ten:
                cur = self.db.execute(
                    "INSERT INTO nguoi (loai, ma_nv, ho_ten, trang_thai, dong_y, ngay_tao) VALUES ('nhan_vien', ?, ?, 'dang_lam', 0, ?)",
                    (f'NV{len(id_theo_ten) + 1:03d}', t, bay_gio))
                id_theo_ten[t] = cur.lastrowid
            self.db.execute('INSERT INTO anh (ma, nguoi_id, vec, ngay_tao) VALUES (?, ?, ?, ?)',
                            (ma[i], id_theo_ten[t], np.asarray(d['vec'][i], np.float32).tobytes(), bay_gio))
        self.db.commit()
        d.close()
        os.replace(file_cu, file_cu + '.cu')          # giữ lại bản cũ phòng khi cần
        print(f'Đã chuyển {len(id_theo_ten)} người, {len(ten)} ảnh từ {os.path.basename(file_cu)} sang cơ sở dữ liệu mới')

    # ---------- người còn được chào không ----------
    @staticmethod
    def con_hieu_luc(n):
        """Nhân viên đã nghỉ, hoặc khách đã quá ngày hết hạn -> không chào nữa."""
        if n['loai'] == 'nhan_vien':
            return n['trang_thai'] != 'da_nghi'
        return not n['het_han'] or n['het_han'] >= _hom_nay()

    # ---------- kiểm tra dữ liệu nhập ----------
    def _kiem_tra(self, info, id_bo_qua=None):
        """Trả về mã lỗi (chuỗi) hoặc None nếu hợp lệ."""
        if info.get('loai') not in LOAI_NGUOI:
            return 'sai_loai'
        if not info.get('ho_ten', '').strip():
            return 'thieu_ten'
        if info['loai'] == 'nhan_vien':
            ma_nv = info.get('ma_nv', '').strip()
            if not ma_nv:
                return 'thieu_ma_nv'
            trung = self.db.execute("SELECT id FROM nguoi WHERE loai = 'nhan_vien' AND lower(ma_nv) = lower(?) AND id != ?",
                                    (ma_nv, id_bo_qua or -1)).fetchone()
            if trung:
                return 'trung_ma_nv'
        het_han = info.get('het_han', '')
        if het_han:
            try:
                import datetime
                datetime.date.fromisoformat(het_han)
            except ValueError:
                return 'sai_ngay'
        return None

    @staticmethod
    def _lam_sach(info):
        """Chỉ giữ các ô hợp lệ, cắt khoảng trắng thừa."""
        kq = {}
        for k in TRUONG:
            if k in info:
                v = info[k]
                kq[k] = (1 if v else 0) if k == 'dong_y' else str(v or '').strip()[:200]
        if kq.get('loai') == 'khach':
            kq['ma_nv'] = ''
        return kq

    # ---------- thêm / sửa / xóa ----------
    def tao_nguoi(self, info, img=None, face=None, bo_qua_trung=False):
        """Tạo người mới KÈM ảnh đầu tiên (chụp không được thì không tạo).
        img  = khung hình camera (sẽ tìm mặt trong đó), hoặc
        face = ảnh mặt đã tách sẵn (ví dụ ảnh chụp người lạ trong nhật ký).
        Nếu mặt này đã giống một người có sẵn thì dừng lại hỏi (trừ khi bo_qua_trung=True).
        Trả về (mã lỗi hoặc None, chi tiết, id người mới). Chi tiết = số mặt thấy được,
        hoặc người bị trùng {'id', 'ho_ten', 'ma_nv', 'khoang_cach'}."""
        info = self._lam_sach(info)
        loi = self._kiem_tra(info)
        if loi:
            return loi, None, None
        if not info.get('dong_y'):
            return 'chua_dong_y', None, None
        if face is None:
            mats = tach_mat(img)
            if len(mats) != 1:
                return 'sai_so_mat', len(mats), None
            loi = kiem_tra_anh(mats[0])
            if loi:
                return loi, None, None
            face = mats[0]['face']
        vec = tao_vector(face)
        if not bo_qua_trung:
            nid_trung, d = self.nguoi_giong_nhat(vec)
            if nid_trung is not None and d < NGUONG:
                n = self.nguoi[nid_trung]
                return 'trung_nguoi', {'id': nid_trung, 'ho_ten': n['ho_ten'], 'ma_nv': n['ma_nv'],
                                       'loai': n['loai'], 'khoang_cach': round(d, 3)}, None
        with self._khoa:
            cot = [k for k in TRUONG if k in info] + ['ngay_tao']
            cur = self.db.execute(f"INSERT INTO nguoi ({', '.join(cot)}) VALUES ({', '.join('?' * len(cot))})",
                                  [info[k] for k in cot[:-1]] + [_bay_gio()])
            nid = cur.lastrowid
            self._ghi_anh(nid, vec, face)
            self.db.commit()
            self._nap()
        return None, 1, nid

    def them_anh(self, nid, img):
        """Thêm 1 ảnh cho người đã có. Trả về (mã lỗi hoặc None, chi tiết, mã ảnh mới).
        Không thêm nếu ảnh xấu, hoặc nếu mặt trong ảnh là của một NGƯỜI KHÁC đã đăng ký mà không giống
        người này (ví dụ người khác đứng nhầm vào camera lúc chụp)."""
        if nid not in self.nguoi:
            return 'khong_thay_nguoi', None, None
        mats = tach_mat(img)
        if len(mats) != 1:
            return 'sai_so_mat', len(mats), None
        loi = kiem_tra_anh(mats[0])
        if loi:
            return loi, None, None
        vec = tao_vector(mats[0]['face'])
        khac, d_khac = self.nguoi_giong_nhat(vec, tru=nid)
        _, d_minh = self.nguoi_giong_nhat(vec, chi=nid)
        # chặn khi mặt giống người khác mà KHÔNG giống người này (người này mới có 0 ảnh thì cũng chặn)
        if khac is not None and d_khac < NGUONG and (d_minh is None or d_minh >= NGUONG):
            return 'giong_nguoi_khac', {'ten': self.nguoi[khac]['ho_ten'], 'ten2': self.nguoi[nid]['ho_ten']}, None
        with self._khoa:
            ma = self._ghi_anh(nid, vec, mats[0]['face'])
            self.db.commit()
            self._nap()
        return None, 1, ma

    def _ghi_anh(self, nid, vec, face):
        ma = uuid.uuid4().hex[:12]
        self.db.execute('INSERT INTO anh (ma, nguoi_id, vec, ngay_tao) VALUES (?, ?, ?, ?)',
                        (ma, nid, np.asarray(vec, np.float32).tobytes(), _bay_gio()))
        os.makedirs(self.thu_muc_anh, exist_ok=True)
        _, jpg = cv2.imencode('.jpg', face, [cv2.IMWRITE_JPEG_QUALITY, 90])
        with open(self.duong_dan_anh(ma), 'wb') as f:    # ghi bằng Python: chịu được đường dẫn tiếng Việt
            f.write(jpg.tobytes())
        return ma

    def sua_nguoi(self, nid, info):
        """Sửa hồ sơ. Trả về mã lỗi hoặc None."""
        if nid not in self.nguoi:
            return 'khong_thay_nguoi'
        moi = {**self.nguoi[nid], **self._lam_sach(info)}
        loi = self._kiem_tra(moi, id_bo_qua=nid)
        if loi:
            return loi
        with self._khoa:
            cot = list(TRUONG)
            self.db.execute(f"UPDATE nguoi SET {', '.join(f'{k} = ?' for k in cot)} WHERE id = ?",
                            [moi[k] for k in cot] + [nid])
            self.db.commit()
            self._nap()
        return None

    def xoa_nguoi(self, nid):
        with self._khoa:
            for (ma,) in self.db.execute('SELECT ma FROM anh WHERE nguoi_id = ?', (nid,)).fetchall():
                self._xoa_file_anh(ma)
            self.db.execute('DELETE FROM anh WHERE nguoi_id = ?', (nid,))
            self.db.execute('DELETE FROM nguoi WHERE id = ?', (nid,))
            self.db.commit()
            self._nap()

    def xoa_anh(self, ma):
        """Xóa 1 ảnh. Trả về id người có ảnh đó, None nếu không thấy."""
        hang = self.db.execute('SELECT nguoi_id FROM anh WHERE ma = ?', (ma,)).fetchone()
        if not hang:
            return None
        with self._khoa:
            self.db.execute('DELETE FROM anh WHERE ma = ?', (ma,))
            self.db.commit()
            self._xoa_file_anh(ma)
            self._nap()
        return hang['nguoi_id']

    # ---------- ảnh mặt đã đăng ký ----------
    def duong_dan_anh(self, ma):
        return os.path.join(self.thu_muc_anh, f'{ma}.jpg')

    def _xoa_file_anh(self, ma):
        p = self.duong_dan_anh(ma)
        if os.path.exists(p):
            os.remove(p)

    # ---------- đọc ra cho trang quản lý ----------
    def ho_so(self, nid):
        n = dict(self.nguoi[nid])
        n['anh'] = [{'ma': m, 'co_anh': os.path.exists(self.duong_dan_anh(m))} for m, c in zip(self.ma, self.chu) if c == nid]
        n['con_hieu_luc'] = self.con_hieu_luc(n)
        return n

    def danh_sach(self):
        """Mọi người, sắp theo tên."""
        return sorted((self.ho_so(i) for i in self.nguoi), key=lambda n: n['ho_ten'].lower())

    def so_nguoi(self):
        return len(self.nguoi)

    def so_anh(self):
        return len(self.ma)

    # ---------- nhận diện ----------
    def _chi_so_hieu_luc(self):
        """Vị trí các ảnh của người còn được chào (tính lại khi danh bạ đổi hoặc sang ngày mới)."""
        hom_nay = _hom_nay()
        if self._hieu_luc is None or self._hieu_luc[0] != hom_nay:
            con = {c for c, n in self.nguoi.items() if self.con_hieu_luc(n)}
            self._hieu_luc = (hom_nay, np.array([i for i, c in enumerate(self.chu) if c in con], dtype=np.int64))
        return self._hieu_luc[1]

    @staticmethod
    def _xep_theo_nguoi(dist, chu, so=3):
        """Từ khoảng cách tới từng ảnh -> `so` người gần nhất [(id, khoảng cách ảnh gần nhất của người đó), ...]."""
        kq, da_co = [], set()
        for i in np.argsort(dist):
            c = int(chu[i])
            if c not in da_co:
                da_co.add(c); kq.append((c, float(dist[i])))
                if len(kq) == so:
                    break
        return kq

    def nguoi_giong_nhat(self, vec, tru=None, chi=None):
        """Người có ảnh gần `vec` nhất (tính cả người đã nghỉ / hết hạn). Trả về (id, khoảng cách) hoặc (None, None).
        tru = bỏ qua người này; chi = chỉ xét người này."""
        if not len(self._chu):
            return None, None
        dist = 1 - self._M @ np.asarray(vec, np.float32)
        loc = np.ones(len(self._chu), bool)
        if tru is not None:
            loc &= self._chu != tru
        if chi is not None:
            loc &= self._chu == chi
        if not loc.any():
            return None, None
        dist = np.where(loc, dist, np.inf)
        k = int(np.argmin(dist))
        return int(self._chu[k]), float(dist[k])

    def phan_tich(self, face):
        """Nhận diện 1 khuôn mặt. Trả về người (None nếu người lạ), khoảng cách,
        3 ứng viên gần nhất và vị trí trên bản đồ."""
        v = tao_vector(face)
        chi_so = self._chi_so_hieu_luc()
        if not len(chi_so):
            return {'nguoi': None, 'khoang_cach': 1.0, 'ung_vien': [], 'xy': None}
        dist = (1 - self._M @ v)[chi_so]                               # khoảng cách cosine tới mọi ảnh còn hiệu lực
        ung_vien = self._xep_theo_nguoi(dist, self._chu[chi_so])        # mỗi người lấy ảnh gần nhất
        nid, d = ung_vien[0]
        return {'nguoi': self.nguoi[nid] if d < NGUONG else None, 'khoang_cach': d,
                'ung_vien': [[self.nguoi[i]['ho_ten'], round(x, 3)] for i, x in ung_vien],
                'xy': self.chieu_len_ban_do(v)}

    # ---------- Bản đồ khuôn mặt: ép vector 512 chiều xuống 2 chiều (PCA) ----------
    def _tinh_ban_do(self):
        chi_so = self._chi_so_hieu_luc()
        if self._ban_do is None and len(chi_so) >= 2:
            if len(chi_so) > 2000:                             # đông người: lấy mẫu 2000 ảnh là đủ để vẽ bản đồ
                chi_so = chi_so[np.linspace(0, len(chi_so) - 1, 2000).astype(int)]
            X = self._M[chi_so]
            tb = X.mean(axis=0)
            _, _, Vt = np.linalg.svd(X - tb, full_matrices=False)
            truc = Vt[:2]                                      # 2 hướng biến thiên nhiều nhất
            P = (X - tb) @ truc.T
            thap, cao = P.min(axis=0), P.max(axis=0)
            le = (cao - thap) * 0.25 + 1e-6                    # chừa lề để khuôn mặt lạ không tràn ra ngoài
            self._ban_do = (tb, truc, thap - le, cao + le)
        return self._ban_do

    def chieu_len_ban_do(self, v):
        bd = self._tinh_ban_do()
        if bd is None:
            return None
        tb, truc, thap, cao = bd
        p = ((v - tb) @ truc.T - thap) / (cao - thap)
        return [round(float(np.clip(p[0], 0, 1)), 3), round(float(np.clip(p[1], 0, 1)), 3)]

    def diem_ban_do(self, toi_da=1500):
        """Vị trí các ảnh đã đăng ký (của người còn hiệu lực) trên bản đồ: [{'ten', 'x', 'y'}, ...]
        Công ty đông người thì chỉ lấy tối đa `toi_da` điểm (vẽ nhiều hơn màn chào sẽ chậm)."""
        if self._tinh_ban_do() is None:
            return []
        chi_so = self._chi_so_hieu_luc()
        if len(chi_so) > toi_da:
            chi_so = chi_so[np.linspace(0, len(chi_so) - 1, toi_da).astype(int)]
        return [{'ten': self.nguoi[self.chu[i]]['ho_ten'], 'x': xy[0], 'y': xy[1]}
                for i, xy in ((i, self.chieu_len_ban_do(self.vec[i])) for i in chi_so)]


# =====================================================================
#  NHẬT KÝ RA VÀO (thêm vào DanhBa vì dùng chung cơ sở dữ liệu)
# =====================================================================
def _ghi_su_kien(self, loai, nguoi=None, khoang_cach=None, face=None, cach_toi_thieu=600, luu_anh=True):
    """Ghi 1 sự kiện. loai = 'chao' (người quen), 'la' (người lạ, kèm ảnh chụp) hoặc 'gia' (nghi giả mạo, kèm ảnh).
    Với 'gia', `nguoi` là người mà ảnh giả trông giống: chỉ lưu tên, không gắn vào hồ sơ người đó.
    Người quen đã được ghi trong `cach_toi_thieu` giây gần đây thì không ghi lại (như máy chấm công).
    Trả về True nếu đã ghi."""
    import datetime
    bay_gio = datetime.datetime.now()
    with self._khoa:
        if loai == 'chao':
            cu = self.db.execute("SELECT thoi_gian FROM nhat_ky WHERE loai = 'chao' AND nguoi_id = ? ORDER BY id DESC LIMIT 1",
                                 (nguoi['id'],)).fetchone()
            if cu and (bay_gio - datetime.datetime.fromisoformat(cu[0])).total_seconds() < cach_toi_thieu:
                return False
        ma_anh = None
        if face is not None and luu_anh:
            ma_anh = uuid.uuid4().hex[:12]
            os.makedirs(self.thu_muc_anh_la, exist_ok=True)
            _, jpg = cv2.imencode('.jpg', face, [cv2.IMWRITE_JPEG_QUALITY, 95])   # nét, vì có thể dùng để đăng ký
            with open(os.path.join(self.thu_muc_anh_la, f'{ma_anh}.jpg'), 'wb') as f:
                f.write(jpg.tobytes())
        self.db.execute('INSERT INTO nhat_ky (loai, thoi_gian, nguoi_id, ho_ten, loai_nguoi, khoang_cach, ma_anh) VALUES (?, ?, ?, ?, ?, ?, ?)',
                        (loai, bay_gio.isoformat(timespec='seconds'), nguoi['id'] if nguoi and loai != 'gia' else None,
                         nguoi['ho_ten'] if nguoi else '', nguoi['loai'] if nguoi else '',
                         None if khoang_cach is None else round(float(khoang_cach), 3), ma_anh))
        self.db.commit()
    return True


def _nhat_ky(self, ngay=None, nguoi_id=None, loai=None, gioi_han=500):
    """Các sự kiện mới nhất trước. ngay = 'YYYY-MM-DD'; loai = 'nhan_vien' | 'khach' | 'la' | 'gia'."""
    dk, ts = [], []
    if ngay:
        dk.append('substr(k.thoi_gian, 1, 10) = ?'); ts.append(ngay)
    if nguoi_id:
        dk.append('k.nguoi_id = ?'); ts.append(nguoi_id)
    if loai in ('la', 'gia'):
        dk.append('k.loai = ?'); ts.append(loai)
    elif loai in LOAI_NGUOI:
        dk.append("k.loai = 'chao' AND k.loai_nguoi = ?"); ts.append(loai)
    sql = ('SELECT k.*, n.ma_nv, n.phong_ban, n.don_vi, n.danh_xung, (n.id IS NOT NULL) AS con_ho_so '
           'FROM nhat_ky k LEFT JOIN nguoi n ON n.id = k.nguoi_id '
           + ('WHERE ' + ' AND '.join(dk) if dk else '') + ' ORDER BY k.id DESC LIMIT ?')
    with self._khoa:
        hang = self.db.execute(sql, ts + [gioi_han]).fetchall()
    kq = []
    for r in hang:
        r = dict(r)
        anh = [m for m, c in zip(self.ma, self.chu) if c == r['nguoi_id']] if r['nguoi_id'] else []
        r['anh_dai_dien'] = next((m for m in anh if os.path.exists(self.duong_dan_anh(m))), None)
        kq.append(r)
    return kq


def _tom_tat_ngay(self, ngay=None):
    """Số liệu 1 ngày cho trang Tổng quan: nhân viên đã đến / chưa đến, khách, người lạ, lượt theo giờ."""
    ngay = ngay or _hom_nay()
    with self._khoa:
        hang = self.db.execute('SELECT loai, nguoi_id, loai_nguoi, thoi_gian FROM nhat_ky WHERE substr(thoi_gian, 1, 10) = ? ORDER BY id',
                               (ngay,)).fetchall()
    gio_den = {}                                    # nhân viên -> giờ đến sớm nhất trong ngày
    khach, so_la, so_gia, theo_gio = set(), 0, 0, [0] * 24
    for r in hang:
        theo_gio[int(r['thoi_gian'][11:13])] += 1
        if r['loai'] == 'la':
            so_la += 1
        elif r['loai'] == 'gia':                    # nghi giả mạo: không tính là đã đến
            so_gia += 1
        elif r['loai_nguoi'] == 'khach':
            khach.add(r['nguoi_id'])
        else:
            gio_den.setdefault(r['nguoi_id'], r['thoi_gian'][11:16])
    nv = [n for n in self.nguoi.values() if n['loai'] == 'nhan_vien' and self.con_hieu_luc(n)]
    ten = lambda n: {'id': n['id'], 'ho_ten': n['ho_ten'], 'phong_ban': n['phong_ban'], 'ma_nv': n['ma_nv']}
    return {
        'ngay': ngay,
        'so_nhan_vien': len(nv),
        'da_den': sorted(({**ten(n), 'gio_den': gio_den[n['id']]} for n in nv if n['id'] in gio_den), key=lambda x: x['gio_den']),
        'chua_den': sorted((ten(n) for n in nv if n['id'] not in gio_den), key=lambda x: x['ho_ten'].lower()),
        'so_khach': len(khach), 'so_la': so_la, 'so_gia': so_gia, 'so_luot': len(hang), 'theo_gio': theo_gio,
    }


def _duong_dan_anh_la(self, ma):
    return os.path.join(self.thu_muc_anh_la, f'{ma}.jpg')


def _doc_anh_la(self, ma):
    """Ảnh mặt người lạ đã lưu (để đăng ký thành người quen). None nếu không còn."""
    p = self.duong_dan_anh_la(ma)
    if not os.path.exists(p):
        return None
    return cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_COLOR)    # đọc kiểu này chịu được đường dẫn tiếng Việt


def _lien_ket_anh_la(self, ma, nguoi):
    """Người lạ trong ảnh `ma` vừa được đăng ký -> nối các dòng nhật ký đó với hồ sơ mới."""
    with self._khoa:
        self.db.execute('UPDATE nhat_ky SET nguoi_id = ?, ho_ten = ?, loai_nguoi = ? WHERE ma_anh = ?',
                        (nguoi['id'], nguoi['ho_ten'], nguoi['loai'], ma))
        self.db.commit()


def _xoa_anh_la(self, ma):
    """Xóa 1 ảnh người lạ (dòng nhật ký vẫn giữ, chỉ mất ảnh). Trả về True nếu có ảnh đó."""
    with self._khoa:
        co = self.db.execute('UPDATE nhat_ky SET ma_anh = NULL WHERE ma_anh = ?', (ma,)).rowcount
        self.db.commit()
    p = self.duong_dan_anh_la(ma)
    if os.path.exists(p):
        os.remove(p)
        co = co or 1
    return bool(co)


def _don_anh_la(self, so_ngay):
    """Xóa ảnh người lạ cũ hơn `so_ngay` ngày (0 = xóa hết). Trả về số ảnh đã xóa."""
    import datetime
    moc = ('9999' if so_ngay <= 0 else                                # 0 ngày = xóa hết, kể cả ảnh vừa chụp
           (datetime.datetime.now() - datetime.timedelta(days=so_ngay)).isoformat(timespec='seconds'))
    with self._khoa:
        cu = [r[0] for r in self.db.execute('SELECT ma_anh FROM nhat_ky WHERE ma_anh IS NOT NULL AND thoi_gian < ?', (moc,))]
        con = {r[0] for r in self.db.execute('SELECT ma_anh FROM nhat_ky WHERE ma_anh IS NOT NULL AND thoi_gian >= ?', (moc,))}
        self.db.execute('UPDATE nhat_ky SET ma_anh = NULL WHERE ma_anh IS NOT NULL AND thoi_gian < ?', (moc,))
        self.db.commit()
    da_xoa = 0
    if os.path.isdir(self.thu_muc_anh_la):
        for ten in os.listdir(self.thu_muc_anh_la):                  # cả file lẻ không còn dòng nhật ký nào trỏ tới
            ma = os.path.splitext(ten)[0]
            if ma not in con:
                os.remove(os.path.join(self.thu_muc_anh_la, ten))
                da_xoa += 1
    return da_xoa


DanhBa.doc_anh_la = _doc_anh_la
DanhBa.lien_ket_anh_la = _lien_ket_anh_la
DanhBa.xoa_anh_la = _xoa_anh_la
DanhBa.don_anh_la = _don_anh_la
DanhBa.ghi_su_kien = _ghi_su_kien
DanhBa.nhat_ky = _nhat_ky
DanhBa.tom_tat_ngay = _tom_tat_ngay
DanhBa.duong_dan_anh_la = _duong_dan_anh_la


def _bay_gio():
    import datetime
    return datetime.datetime.now().isoformat(timespec='seconds')

def _hom_nay():
    import datetime
    return datetime.date.today().isoformat()