"""
face_core.py — Phần lõi nhận diện khuôn mặt (kế thừa từ bản FaceGreet)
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

from . import ma_hoa

# ==== CẤU HÌNH (từ kết quả notebook 02) ====
MODEL    = 'ArcFace'
DETECTOR = 'retinaface'

# Model tạo vector: 'tinh_chinh' = model đã tinh chỉnh ở notebook 01 (cần file model_tinh_chinh.onnx cạnh file này),
# 'arcface' = ArcFace của deepface (bản trước). Đặt biến môi trường MO_HINH=arcface để quay lại bản cũ.
FILE_TINH_CHINH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'model_tinh_chinh.onnx')
MO_HINH = os.environ.get('MO_HINH') or ('tinh_chinh' if os.path.exists(FILE_TINH_CHINH) else 'arcface')
# Ngưỡng = khoảng cách (1 - cosin) tối đa để coi là cùng người. Mỗi model một ngưỡng.
# 'tinh_chinh': 0.57 chọn ở Bước 12 của notebook 01 (người lạ bị nhận nhầm khoảng 0.5%, ảnh sạch nhận đúng 97.8%).
NGUONG_THEO_MO_HINH = {'arcface': 0.55, 'tinh_chinh': 0.57}
NGUONG = float(os.environ.get('NGUONG') or NGUONG_THEO_MO_HINH[MO_HINH])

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


_khoa_yunet = __import__('threading').Lock()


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

    # Tìm trên ảnh thu nhỏ (rộng tối đa 640) cho nhanh, rồi nhân tọa độ về cỡ ảnh gốc
    tl = min(1.0, 640 / W)
    nho = cv2.resize(img, (int(W * tl), int(H * tl))) if tl < 1 else img
    with _khoa_yunet:                                      # 2 điểm ra vào có thể gọi cùng lúc
        _yunet.setInputSize((nho.shape[1], nho.shape[0]))
        _, ket_qua = _yunet.detect(nho)
    if ket_qua is not None and tl < 1:
        ket_qua = ket_qua.copy(); ket_qua[:, :14] /= tl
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


MAU_112 = np.array([[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366],
                    [41.5493, 92.3655], [70.7299, 92.2041]], np.float32)      # 5 điểm mốc chuẩn của ArcFace trên ảnh 112x112
_tc = None                  # (phiên chạy ONNX, bộ tìm mặt để căn chỉnh) của model tinh chỉnh
_khoa_can = __import__('threading').Lock()


def _nap_tinh_chinh():
    global _tc
    with _khoa_nap:
        if _tc is None:
            import onnxruntime as ort
            tuy_chon = ort.SessionOptions()
            tuy_chon.intra_op_num_threads = min(4, os.cpu_count() or 2)
            phien = ort.InferenceSession(np.fromfile(FILE_TINH_CHINH, dtype=np.uint8).tobytes(), tuy_chon,
                                         providers=['CPUExecutionProvider'])      # đọc bằng Python: đường dẫn tiếng Việt vẫn mở được
            if _yunet is None:
                _nap_yunet()
            mo_hinh = np.fromfile(FILE_YUNET, dtype=np.uint8)
            tim = cv2.FaceDetectorYN.create('onnx', mo_hinh, np.array([], np.uint8), (0, 0), 0.5)
            _tc = (phien, tim)
        return _tc


def can_chinh_112(face):
    """Ảnh mặt đã tách (BGR) -> ảnh 112x112 (RGB) căn chỉnh theo 5 điểm mốc, đúng cách lúc tinh chỉnh model.
    Không tìm được điểm mốc thì cắt giữa ảnh (giống notebook 01)."""
    _, tim = _nap_tinh_chinh()
    h, w = face.shape[:2]
    le = int(0.4 * max(h, w))
    nen = cv2.copyMakeBorder(face, le, le, le, le, cv2.BORDER_CONSTANT, value=[0, 0, 0])   # thêm viền để YuNet thấy cả khuôn mặt
    with _khoa_can:
        tim.setInputSize((nen.shape[1], nen.shape[0]))
        _, f = tim.detect(nen)
    if f is not None and len(f):
        f = max(f, key=lambda r: r[2] * r[3])
        M, _ = cv2.estimateAffinePartial2D(f[4:14].reshape(5, 2).astype(np.float32), MAU_112, method=cv2.LMEDS)
        if M is not None:
            return cv2.warpAffine(nen, M, (112, 112))[:, :, ::-1]
    s = int(min(h, w) * 0.62)
    y0, x0 = (h - s) // 2, (w - s) // 2
    return cv2.resize(face[y0:y0 + s, x0:x0 + s], (112, 112))[:, :, ::-1]


def khoi_dong():
    """Nạp sẵn mọi model lúc bật server (chạy trong 1 luồng riêng), để người đầu tiên đứng trước camera
    không phải chờ model nạp. In ra thời gian để biết khi nào sẵn sàng."""
    import time
    t0 = time.time()
    if MO_HINH == 'tinh_chinh':
        _nap_tinh_chinh()
        tao_vector(np.zeros((160, 160, 3), np.uint8))
    else:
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
    if MO_HINH == 'tinh_chinh':
        phien = _nap_tinh_chinh()[0]
        x = ((can_chinh_112(face).astype(np.float32) / 255 - 0.5) / 0.5).transpose(2, 0, 1)[None]
        v = phien.run(None, {'anh': np.ascontiguousarray(x)})[0][0].astype(np.float32)
        return v / np.linalg.norm(v)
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
LOAI_NGUOI = ('nhan_vien', 'nha_thau', 'khach')
TRUONG = ('loai', 'ma_nv', 'ho_ten', 'danh_xung', 'phong_ban', 'chuc_vu',   # các ô trong hồ sơ
          'don_vi', 'gap_ai', 'het_han', 'trang_thai', 'ghi_chu', 'dong_y')


class DanhBa:
    """Danh sách người đã đăng ký và các vector khuôn mặt của họ."""

    def __init__(self, file_db, thu_muc_anh):
        import sqlite3, threading
        self.thu_muc_anh = thu_muc_anh
        self._khoa = threading.Lock()
        self.db = sqlite3.connect(file_db, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS nguoi (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                loai TEXT NOT NULL DEFAULT 'nhan_vien',   -- nhan_vien | nha_thau | khach
                ma_nv TEXT, ho_ten TEXT NOT NULL, danh_xung TEXT DEFAULT '',
                phong_ban TEXT DEFAULT '', chuc_vu TEXT DEFAULT '',
                don_vi TEXT DEFAULT '', gap_ai TEXT DEFAULT '', het_han TEXT DEFAULT '',
                trang_thai TEXT DEFAULT 'dang_lam',       -- dang_lam | da_nghi | cam
                ghi_chu TEXT DEFAULT '', dong_y INTEGER DEFAULT 0, ngay_tao TEXT);
            CREATE TABLE IF NOT EXISTS anh (
                ma TEXT PRIMARY KEY, nguoi_id INTEGER NOT NULL, vec BLOB NOT NULL, ngay_tao TEXT);
        """)
        self.db.commit()
        ma_hoa.ma_hoa_du_lieu_cu(self.db, 'anh', thu_muc_anh)
        self.vua_doi = self._doi_mo_hinh()
        self._nap()

    def _doi_mo_hinh(self):
        """Vector của 2 model khác nhau không so với nhau được. Nếu danh bạ do model khác tạo ra thì
        tính lại vector từ ảnh đã lưu. Trả về (model cũ, model mới) nếu có đổi, không thì None."""
        self.db.execute('CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)')
        r = self.db.execute("SELECT v FROM meta WHERE k = 'mo_hinh'").fetchone()
        cu = r[0] if r else 'arcface'                    # danh bạ của bản trước chưa ghi tên model = do ArcFace tạo
        if cu == MO_HINH:
            self.db.execute("INSERT OR REPLACE INTO meta VALUES ('mo_hinh', ?)", (MO_HINH,))
            self.db.commit()
            return None
        hang = self.db.execute('SELECT ma FROM anh').fetchall()
        if hang:
            print(f'Đổi model {cu} -> {MO_HINH}: tính lại vector cho {len(hang)} ảnh đã đăng ký ...')
        hong = []
        for h in hang:
            try:
                jpg = ma_hoa.doc_file(self.duong_dan_anh(h['ma']))
                v = tao_vector(cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR))
            except Exception as e:
                hong.append(h['ma']); print('  không tính lại được ảnh', h['ma'], e)
                v = np.zeros(512, np.float32)            # vector 0 -> không khớp với ai (an toàn), nên đăng ký lại ảnh này
            self.db.execute('UPDATE anh SET vec = ? WHERE ma = ?', (ma_hoa.ma(v.astype(np.float32).tobytes()), h['ma']))
        self.db.execute("INSERT OR REPLACE INTO meta VALUES ('mo_hinh', ?)", (MO_HINH,))
        self.db.commit()
        return (cu, MO_HINH)

    # ---------- đọc toàn bộ vào bộ nhớ (để so khớp nhanh) ----------
    def _nap(self):
        self.nguoi = {r['id']: dict(r) for r in self.db.execute('SELECT * FROM nguoi')}
        hang = self.db.execute('SELECT ma, nguoi_id, vec FROM anh ORDER BY ngay_tao, rowid').fetchall()
        self.ma = [r['ma'] for r in hang]
        self.chu = [r['nguoi_id'] for r in hang]                       # ảnh thứ i là của người nào
        self.vec = [np.frombuffer(ma_hoa.giai(r['vec']), dtype=np.float32) for r in hang]
        # Ghép sẵn mọi vector thành 1 ma trận: so 1 khuôn mặt với hàng chục nghìn ảnh chỉ mất vài ms
        self._M = np.stack(self.vec) if self.vec else np.zeros((0, 512), np.float32)
        self._chu = np.array(self.chu, dtype=np.int64)

    # ---------- người còn được chào không ----------
    @staticmethod
    def con_hieu_luc(n):
        """Bị cấm, nhân viên đã nghỉ, nhà thầu / khách quá hạn -> không còn hiệu lực."""
        if n['trang_thai'] == 'cam':
            return False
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
            mats = tach_mat(img, nhanh=True)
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
        mats = tach_mat(img, nhanh=True)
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
        ten = uuid.uuid4().hex[:12]
        self.db.execute('INSERT INTO anh (ma, nguoi_id, vec, ngay_tao) VALUES (?, ?, ?, ?)',
                        (ten, nid, ma_hoa.ma(np.asarray(vec, np.float32).tobytes()), _bay_gio()))
        os.makedirs(self.thu_muc_anh, exist_ok=True)
        _, jpg = cv2.imencode('.jpg', face, [cv2.IMWRITE_JPEG_QUALITY, 90])
        with open(self.duong_dan_anh(ten), 'wb') as f:    # ghi bằng Python: chịu được đường dẫn tiếng Việt
            f.write(ma_hoa.ma(jpg.tobytes()))
        return ten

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
        """Nhận diện 1 khuôn mặt trong MỌI hồ sơ (kể cả bị cấm / hết hạn để còn cảnh báo).
        Trả về (id người gần nhất hoặc None, khoảng cách, vector)."""
        v = tao_vector(face)
        nid, d = self.nguoi_giong_nhat(v)
        return nid, 1.0 if d is None else d, v


def _bay_gio():
    import datetime
    return datetime.datetime.now().isoformat(timespec='seconds')

def _hom_nay():
    import datetime
    return datetime.date.today().isoformat()