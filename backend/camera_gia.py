"""CAMERA GIẢ (DEMO): dựng khung hình 640x480 từ ảnh khuôn mặt TỔNG HỢP trong mau_demo/mat
(người không có thật, sinh bởi StyleGAN). Dùng để thử hệ thống khi không có webcam và không dùng mặt thật.

Mỗi cảnh là một chuỗi khung hình lặp lại, tạo xác định (cùng số thứ tự -> cùng ảnh)."""
import functools
import math

import cv2
import numpy as np

from .cau_hinh import THU_MUC_MAU_DEMO

KHUNG_MOI_GIAY = 8
RONG, CAO = 640, 480

# Người mẫu DEMO. Ảnh: mau_demo/mat/<ma>.png
NGUOI_MAU = {
    'nv01': {'ma_nv': 'DEMO-01', 'ho_ten': 'Lê Thu Hà', 'danh_xung': 'Chị', 'phong_ban': 'Kế toán (DEMO)'},
    'nv02': {'ma_nv': 'DEMO-02', 'ho_ten': 'Trần Quốc Bảo', 'danh_xung': 'Anh', 'phong_ban': 'Kỹ thuật (DEMO)'},
    'nv03': {'ma_nv': 'DEMO-03', 'ho_ten': 'Phạm Văn Đức', 'danh_xung': 'Chú', 'phong_ban': 'Hành chính (DEMO)'},
}

# Mỗi đoạn: (kiểu, mã ảnh, số giây). Kiểu: 'trong' (không người), 'nguoi', 'man_hinh' (ảnh trên điện thoại), 'xoay'
CANH = {
    'tong_hop': {'ten': 'Tổng hợp: nhân viên, người lạ, ảnh trên điện thoại',
                 'doan': [('trong', None, 1.5), ('nguoi', 'nv01', 5), ('trong', None, 1.5), ('nguoi', 'la01', 5),
                          ('trong', None, 1.5), ('man_hinh', 'nv02', 5), ('trong', None, 1.5), ('nguoi', 'nv02', 5)]},
    'nhan_vien': {'ten': 'Nhân viên DEMO đi vào', 'doan': [('trong', None, 1), ('nguoi', 'nv01', 6)]},
    'nguoi_la': {'ten': 'Người lạ DEMO đi vào', 'doan': [('trong', None, 1), ('nguoi', 'la01', 6)]},
    'gia_mao': {'ten': 'Giơ ảnh nhân viên trên màn hình điện thoại', 'doan': [('trong', None, 1), ('man_hinh', 'nv02', 6)]},
    'dang_ky': {'ten': 'Người mới DEMO xoay mặt (để thử đăng ký)', 'doan': [('xoay', 'moi01', 10)]},
    'trong': {'ten': 'Không có ai', 'doan': [('trong', None, 3)]},
}


@functools.lru_cache(maxsize=8)
def _anh_mat(ma):
    p = THU_MUC_MAU_DEMO / 'mat' / f'{ma}.png'
    anh = cv2.imdecode(np.fromfile(str(p), dtype=np.uint8), cv2.IMREAD_COLOR)
    if anh is None:
        raise FileNotFoundError(f'Thiếu ảnh mẫu {p}')
    return anh


@functools.lru_cache(maxsize=1)
def _nen():
    """Nền: sảnh văn phòng sáng màu, khung cửa."""
    nen = np.zeros((CAO, RONG, 3), np.uint8)
    for y in range(CAO):
        nen[y] = (236 - y // 12, 228 - y // 14, 220 - y // 16)
    cv2.rectangle(nen, (120, 30), (520, 470), (205, 196, 188), 6)
    cv2.rectangle(nen, (0, 400), (RONG, CAO), (190, 184, 178), -1)
    return nen


def so_khung(canh):
    return int(sum(d[2] for d in CANH[canh]['doan']) * KHUNG_MOI_GIAY)


def _dan(nen, anh, cx, cy, ti_le):
    """Dán ảnh mặt vào nền với viền mờ dần (hình elip)."""
    s = max(8, int(256 * ti_le))
    mat = cv2.resize(anh, (s, s))
    mask = np.zeros((s, s), np.float32)
    cv2.ellipse(mask, (s // 2, s // 2), (int(s * 0.46), int(s * 0.5)), 0, 0, 360, 1.0, -1)
    mask = cv2.GaussianBlur(mask, (0, 0), s * 0.05)[:, :, None]
    x0, y0 = int(cx - s / 2), int(cy - s / 2)
    x1, y1 = max(0, x0), max(0, y0)
    x2, y2 = min(RONG, x0 + s), min(CAO, y0 + s)
    if x2 <= x1 or y2 <= y1:
        return nen
    vung = nen[y1:y2, x1:x2].astype(np.float32)
    m = mask[y1 - y0:y2 - y0, x1 - x0:x2 - x0]
    a = mat[y1 - y0:y2 - y0, x1 - x0:x2 - x0].astype(np.float32)
    nen[y1:y2, x1:x2] = (a * m + vung * (1 - m)).astype(np.uint8)
    return nen


def _man_hinh(anh, t):
    """Ảnh khuôn mặt hiển thị trên màn hình điện thoại cầm tay: viền đen, lưới điểm ảnh, vân moiré."""
    nen = _nen().copy()
    dx = int(10 * math.sin(t * 1.3))
    cv2.rectangle(nen, (170 + dx, 40), (470 + dx, 440), (18, 18, 18), -1)
    trong = cv2.resize(anh, (260, 340))
    h, w = trong.shape[:2]
    nho = cv2.resize(cv2.resize(trong, (w // 3, h // 3), interpolation=cv2.INTER_AREA), (w, h),
                     interpolation=cv2.INTER_NEAREST).astype(np.int32)
    yy, xx = np.mgrid[0:h, 0:w]
    for c in range(3):
        nho[:, :, c] = np.where(xx % 3 == c, nho[:, :, c], nho[:, :, c] - 40)
    nho += (np.sin(xx * 0.35 + yy * 0.12) * 25).astype(np.int32)[:, :, None]
    nen[70:70 + h, 190 + dx:190 + dx + w] = np.clip(nho, 0, 255).astype(np.uint8)
    return nen


GOC_XOAY = ['thang', 'trai', 'phai', 'tren', 'duoi']


def _xoay(anh, goc):
    """Mô phỏng quay đầu bằng biến đổi phối cảnh nhẹ (ảnh mẫu chỉ có một góc nhìn thật)."""
    s = 256
    a = np.float32([[0, 0], [s, 0], [s, s], [0, s]])
    k = 0.10 * s
    b = {'thang': a,
         'trai': np.float32([[0, k / 2], [s - k, 0], [s - k, s], [0, s - k / 2]]),
         'phai': np.float32([[k, 0], [s, k / 2], [s, s - k / 2], [k, s]]),
         'tren': np.float32([[k / 2, 0], [s - k / 2, 0], [s, s - k], [0, s - k]]),
         'duoi': np.float32([[0, k], [s, k], [s - k / 2, s], [k / 2, s]])}[goc]
    return cv2.warpPerspective(anh, cv2.getPerspectiveTransform(a, b), (s, s), borderMode=cv2.BORDER_REPLICATE)


@functools.lru_cache(maxsize=256)
def khung_jpeg(canh, i):
    if canh not in CANH:
        raise KeyError(canh)
    tong = so_khung(canh)
    i = i % tong
    t = i / KHUNG_MOI_GIAY
    bat_dau = 0.0
    for kieu, ma, giay in CANH[canh]['doan']:
        if t < bat_dau + giay:
            break
        bat_dau += giay
    tt = t - bat_dau
    if kieu == 'trong':
        anh = _nen().copy()
    elif kieu == 'man_hinh':
        anh = _man_hinh(_anh_mat(ma), tt)
    elif kieu == 'xoay':
        goc = GOC_XOAY[int(tt // 2) % len(GOC_XOAY)]
        anh = _dan(_nen().copy(), _xoay(_anh_mat(ma), goc), 320, 230, 1.0)
    else:
        tien = min(1.0, tt / 1.2)                         # đi lại gần trong 1,2 giây đầu
        ti_le = 0.65 + 0.35 * tien
        anh = _dan(_nen().copy(), _anh_mat(ma), 320 + 14 * math.sin(tt * 1.7), 250 - 20 * tien, ti_le)
    ok, buf = cv2.imencode('.jpg', anh, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return buf.tobytes()


def danh_sach_canh():
    return [{'ma': k, 'ten': v['ten'], 'so_khung': so_khung(k), 'khung_moi_giay': KHUNG_MOI_GIAY} for k, v in CANH.items()]


def khung_goc(goc):
    """Khung hình của người mới ở một góc (để nạp dữ liệu DEMO và kiểm thử)."""
    return khung_jpeg('dang_ky', GOC_XOAY.index(goc) * 2 * KHUNG_MOI_GIAY + KHUNG_MOI_GIAY)


def khung_nguoi(ma, goc='thang', ti_le=1.0):
    anh = _dan(_nen().copy(), _xoay(_anh_mat(ma), goc), 320, 230, ti_le)
    ok, buf = cv2.imencode('.jpg', anh, [cv2.IMWRITE_JPEG_QUALITY, 90])
    return buf.tobytes()
