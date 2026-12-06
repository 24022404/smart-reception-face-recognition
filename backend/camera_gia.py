"""CAMERA GIẢ (DEMO) dựng từ ảnh khuôn mặt TỔNG HỢP trong mau_demo/mat (người không có thật, sinh bởi StyleGAN).

Mỗi cảnh là danh sách đoạn; mỗi đoạn có số giây và các "nhân vật" (ảnh + kiểu chuyển động). Dữ liệu cảnh
được gửi cho trình duyệt (web/js/camera-gia.js), trình duyệt tự dựng video 30 hình/giây rồi đưa qua ĐÚNG
đường xử lý như webcam thật. Bản dựng bằng Python dưới đây dùng cùng công thức chuyển động, phục vụ kiểm
thử máy chủ, nạp nhân viên DEMO và video webcam giả lập cho Chromium."""
import functools
import math

import cv2
import numpy as np

from .cau_hinh import THU_MUC_MAU_DEMO

KHUNG_MOI_GIAY = 8          # bản Python (kiểm thử); trình duyệt dựng 30 hình/giây
RONG, CAO = 640, 480
CO_ANH = 256                # ảnh mặt mẫu vuông 256 điểm ảnh

# Người mẫu DEMO. Ảnh: mau_demo/mat/<ma>.png
NGUOI_MAU = {
    'nv01': {'ma_nv': 'DEMO-01', 'ho_ten': 'Lê Thu Hà', 'danh_xung': 'Chị', 'phong_ban': 'Kế toán (DEMO)'},
    'nv02': {'ma_nv': 'DEMO-02', 'ho_ten': 'Trần Quốc Bảo', 'danh_xung': 'Anh', 'phong_ban': 'Kỹ thuật (DEMO)'},
    'nv03': {'ma_nv': 'DEMO-03', 'ho_ten': 'Phạm Văn Đức', 'danh_xung': 'Chú', 'phong_ban': 'Hành chính (DEMO)'},
}
ANH_MAT = ('nv01', 'nv02', 'nv03', 'la01', 'moi01')
GOC_XOAY = ['thang', 'trai', 'phai', 'tren', 'duoi']


def _nv(anh, cd='di_vao', x=320, y=250, tl=1.0):
    return {'anh': anh, 'cd': cd, 'x': x, 'y': y, 'tl': tl}


# Kiểu chuyển động (cd): di_vao (tiến lại gần trong 1,2 giây, lắc nhẹ), nhanh (lắc ngang nhanh),
# lang_vang (đi qua đi lại chậm), dien_thoai (ảnh trên màn hình điện thoại cầm tay), xoay (đổi góc mặt mỗi 2 giây)
CANH = {
    'tong_hop': {'ten': 'Tổng hợp: nhân viên, người lạ, ảnh trên điện thoại', 'doan': [
        {'giay': 1.5, 'nguoi': []}, {'giay': 5, 'nguoi': [_nv('nv01')]},
        {'giay': 1.5, 'nguoi': []}, {'giay': 5, 'nguoi': [_nv('la01')]},
        {'giay': 1.5, 'nguoi': []}, {'giay': 5, 'nguoi': [_nv('nv02', 'dien_thoai')]},
        {'giay': 1.5, 'nguoi': []}, {'giay': 5, 'nguoi': [_nv('nv02')]}]},
    'nhan_vien': {'ten': 'Nhân viên DEMO đi vào', 'doan': [{'giay': 1, 'nguoi': []}, {'giay': 6, 'nguoi': [_nv('nv01')]}]},
    'nguoi_la': {'ten': 'Người lạ DEMO đi vào', 'doan': [{'giay': 1, 'nguoi': []}, {'giay': 6, 'nguoi': [_nv('la01')]}]},
    'gia_mao': {'ten': 'Giơ ảnh nhân viên trên màn hình điện thoại',
                'doan': [{'giay': 1, 'nguoi': []}, {'giay': 6, 'nguoi': [_nv('nv02', 'dien_thoai')]}]},
    'nhanh': {'ten': 'Nhân viên DEMO di chuyển nhanh (thử khung bám mặt)',
              'doan': [{'giay': 8, 'nguoi': [_nv('nv01', 'nhanh', y=240, tl=0.8)]}]},
    'di_kem': {'ten': 'Nhân viên DEMO và người lạ đi cùng (thử cảnh báo đi kèm)', 'doan': [
        {'giay': 1, 'nguoi': []},
        {'giay': 8, 'nguoi': [_nv('nv01', x=200, tl=0.8), _nv('la01', x=450, tl=0.8)]}]},
    'lang_vang': {'ten': 'Người lạ DEMO đứng lảng vảng trước cổng (thử cảnh báo)',
                  'doan': [{'giay': 40, 'nguoi': [_nv('la01', 'lang_vang', tl=0.85)]}]},
    'dang_ky': {'ten': 'Người mới DEMO xoay mặt (để thử đăng ký)',
                'doan': [{'giay': 10, 'nguoi': [_nv('moi01', 'xoay', y=230)]}]},
    'trong': {'ten': 'Không có ai', 'doan': [{'giay': 3, 'nguoi': []}]},
}


def vi_tri(nv, tt):
    """Tâm (cx, cy), tỉ lệ và tên ảnh của nhân vật sau tt giây trong đoạn. Trùng công thức với camera-gia.js."""
    cd, x, y, tl, anh = nv['cd'], nv['x'], nv['y'], nv['tl'], nv['anh']
    if cd == 'di_vao':
        tien = min(1.0, tt / 1.2)
        return x + 14 * math.sin(tt * 1.7), y - 20 * tien, tl * (0.65 + 0.35 * tien), anh
    if cd == 'nhanh':
        return x + 200 * math.sin(2 * math.pi * tt / 1.6), y + 30 * math.sin(2 * math.pi * tt / 0.9), tl, anh
    if cd == 'lang_vang':
        return x + 60 * math.sin(2 * math.pi * tt / 8), y, tl, anh
    if cd == 'xoay':
        return x, y, tl, f'{anh}_{GOC_XOAY[int(tt // 2) % len(GOC_XOAY)]}'
    if cd == 'dien_thoai':
        return 320 + 10 * math.sin(tt * 1.3), 240, 1.0, f'dt_{anh}'
    raise ValueError(cd)


@functools.lru_cache(maxsize=8)
def _anh_mat(ma):
    p = THU_MUC_MAU_DEMO / 'mat' / f'{ma}.png'
    anh = cv2.imdecode(np.fromfile(str(p), dtype=np.uint8), cv2.IMREAD_COLOR)
    if anh is None:
        raise FileNotFoundError(f'Thiếu ảnh mẫu {p}')
    return cv2.resize(anh, (CO_ANH, CO_ANH))


@functools.lru_cache(maxsize=1)
def _nen():
    """Nền: sảnh văn phòng sáng màu, khung cửa."""
    nen = np.zeros((CAO, RONG, 3), np.uint8)
    for y in range(CAO):
        nen[y] = (236 - y // 12, 228 - y // 14, 220 - y // 16)
    cv2.rectangle(nen, (120, 30), (520, 470), (205, 196, 188), 6)
    cv2.rectangle(nen, (0, 400), (RONG, CAO), (190, 184, 178), -1)
    return nen


@functools.lru_cache(maxsize=1)
def _mat_na():
    """Viền mờ dần hình elip quanh khuôn mặt (kênh trong suốt của ảnh nhân vật)."""
    s = CO_ANH
    mask = np.zeros((s, s), np.float32)
    cv2.ellipse(mask, (s // 2, s // 2), (int(s * 0.46), int(s * 0.5)), 0, 0, 360, 1.0, -1)
    return cv2.GaussianBlur(mask, (0, 0), s * 0.05)


def _xoay(anh, goc):
    """Mô phỏng quay đầu bằng biến đổi phối cảnh nhẹ (ảnh mẫu chỉ có một góc nhìn thật)."""
    s = CO_ANH
    a = np.float32([[0, 0], [s, 0], [s, s], [0, s]])
    k = 0.10 * s
    b = {'thang': a,
         'trai': np.float32([[0, k / 2], [s - k, 0], [s - k, s], [0, s - k / 2]]),
         'phai': np.float32([[k, 0], [s, k / 2], [s, s - k / 2], [k, s]]),
         'tren': np.float32([[k / 2, 0], [s - k / 2, 0], [s, s - k], [0, s - k]]),
         'duoi': np.float32([[0, k], [s, k], [s - k / 2, s], [k / 2, s]])}[goc]
    return cv2.warpPerspective(anh, cv2.getPerspectiveTransform(a, b), (s, s), borderMode=cv2.BORDER_REPLICATE)


def _dien_thoai(anh):
    """Ảnh khuôn mặt hiển thị trên màn hình điện thoại cầm tay: viền đen, lưới điểm ảnh, vân moiré. 300x400."""
    nen = np.full((400, 300, 3), 18, np.uint8)
    trong = cv2.resize(anh, (260, 340))
    h, w = trong.shape[:2]
    nho = cv2.resize(cv2.resize(trong, (w // 3, h // 3), interpolation=cv2.INTER_AREA), (w, h),
                     interpolation=cv2.INTER_NEAREST).astype(np.int32)
    yy, xx = np.mgrid[0:h, 0:w]
    for c in range(3):
        nho[:, :, c] = np.where(xx % 3 == c, nho[:, :, c], nho[:, :, c] - 40)
    nho += (np.sin(xx * 0.35 + yy * 0.12) * 25).astype(np.int32)[:, :, None]
    nen[30:30 + h, 20:20 + w] = np.clip(nho, 0, 255).astype(np.uint8)
    return nen


@functools.lru_cache(maxsize=32)
def nhan_vat(ten):
    """Ảnh nhân vật BGRA: 'nv01', 'moi01_trai' (đã xoay), 'dt_nv02' (trên màn hình điện thoại)."""
    if ten.startswith('dt_') and ten[3:] in ANH_MAT:
        bgr = _dien_thoai(_anh_mat(ten[3:]))
        return np.dstack([bgr, np.full(bgr.shape[:2], 255, np.uint8)])
    goc = 'thang'
    ma = ten
    if '_' in ten:
        ma, goc = ten.split('_', 1)
    if ma not in ANH_MAT or goc not in GOC_XOAY:
        raise KeyError(ten)
    bgr = _xoay(_anh_mat(ma), goc) if goc != 'thang' else _anh_mat(ma)
    return np.dstack([bgr, (_mat_na() * 255).astype(np.uint8)])


def anh_nhan_vat_png(ten):
    ok, buf = cv2.imencode('.png', nhan_vat(ten))
    return buf.tobytes()


def _dan(nen, ten, cx, cy, ti_le):
    """Dán ảnh nhân vật (có kênh trong suốt) vào nền, tâm (cx, cy)."""
    nv = nhan_vat(ten)
    h0, w0 = nv.shape[:2]
    w, h = max(8, int(w0 * ti_le)), max(8, int(h0 * ti_le))
    nv = cv2.resize(nv, (w, h))
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    x1, y1 = max(0, x0), max(0, y0)
    x2, y2 = min(RONG, x0 + w), min(CAO, y0 + h)
    if x2 <= x1 or y2 <= y1:
        return nen
    vung = nen[y1:y2, x1:x2].astype(np.float32)
    phan = nv[y1 - y0:y2 - y0, x1 - x0:x2 - x0].astype(np.float32)
    m = phan[:, :, 3:] / 255
    nen[y1:y2, x1:x2] = (phan[:, :, :3] * m + vung * (1 - m)).astype(np.uint8)
    return nen


def so_giay(canh):
    return sum(d['giay'] for d in CANH[canh]['doan'])


def so_khung(canh):
    return int(so_giay(canh) * KHUNG_MOI_GIAY)


def dung_khung(canh, t):
    """Khung hình BGR của cảnh ở giây thứ t (lặp lại khi hết cảnh)."""
    t = t % so_giay(canh)
    bat_dau = 0.0
    for doan in CANH[canh]['doan']:
        if t < bat_dau + doan['giay']:
            break
        bat_dau += doan['giay']
    anh = _nen().copy()
    for nv in doan['nguoi']:
        cx, cy, tl, ten = vi_tri(nv, t - bat_dau)
        anh = _dan(anh, ten, cx, cy, tl)
    return anh


@functools.lru_cache(maxsize=512)
def khung_jpeg(canh, i):
    if canh not in CANH:
        raise KeyError(canh)
    ok, buf = cv2.imencode('.jpg', dung_khung(canh, i / KHUNG_MOI_GIAY), [cv2.IMWRITE_JPEG_QUALITY, 88])
    return buf.tobytes()


def danh_sach_canh():
    return [{'ma': k, 'ten': v['ten'], 'doan': v['doan']} for k, v in CANH.items()]


def khung_goc(goc):
    """Khung hình của người mới ở một góc (để nạp dữ liệu DEMO và kiểm thử)."""
    return khung_jpeg('dang_ky', GOC_XOAY.index(goc) * 2 * KHUNG_MOI_GIAY + KHUNG_MOI_GIAY)


def khung_nguoi(ma, goc='thang', ti_le=1.0):
    ten = ma if goc == 'thang' else f'{ma}_{goc}'
    anh = _dan(_nen().copy(), ten, 320, 230, ti_le)
    ok, buf = cv2.imencode('.jpg', anh, [cv2.IMWRITE_JPEG_QUALITY, 90])
    return buf.tobytes()
