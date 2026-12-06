"""Đánh giá chống giả mạo (mục I.3): tỉ lệ chặn được ảnh in, màn hình điện thoại, video phát lại,
và tỉ lệ chặn nhầm người thật, ở ngưỡng người thật đang cài (nguong_that).

Dữ liệu (không có ảnh nào trong git):
- Người thật: ảnh LFW đã tải bởi `python -m danh_gia.do_nhan_dien` (thư mục danh_gia/du_lieu/lfw).
- Giả mạo: MÔ PHỎNG từ chính các ảnh đó, đặt vào khung hình camera 640x480:
  * ảnh in: ảnh trên giấy có lề trắng, nghiêng phối cảnh, giảm tương phản, hạt giấy, ánh sáng không đều;
  * màn hình điện thoại: ảnh trong khung viền đen của điện thoại, vân moiré, ám xanh, vệt lóa;
  * video phát lại: màn hình lớn hơn, sọc quét ngang và nhòe chuyển động.
- Cảnh "ảnh trên điện thoại" của camera giả (DEMO).
Đây là mô phỏng, KHÔNG thay được thử bằng ảnh in và điện thoại thật trước camera thật (ghi rõ trong kết quả).

Chạy:  python -m danh_gia.do_chong_gia_mao       Kết quả: danh_gia/ket_qua/chong_gia_mao.json
"""
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

GOC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GOC))
from backend import camera_gia  # noqa: E402
from backend.dich_vu import CAI_DAT  # noqa: E402
from backend.nhan_dien import BoNhanDien  # noqa: E402

THU_MUC_LFW = GOC / 'danh_gia' / 'du_lieu' / 'lfw'
KET_QUA = GOC / 'danh_gia' / 'ket_qua'
RONG, CAO = 640, 480
SO_ANH = 240


def nen(rng, anh_khac):
    """Nền phòng: một ảnh khác phóng to và làm nhòe mạnh (không còn nhận ra mặt)."""
    n = cv2.resize(anh_khac, (RONG, CAO))
    n = cv2.GaussianBlur(n, (0, 0), 25)
    return np.clip(n.astype(np.float32) * rng.uniform(0.7, 1.0), 0, 255).astype(np.uint8)


def dan(nen_, vat, goc4):
    """Dán vật (ảnh) lên nền theo 4 góc đích (phối cảnh)."""
    h, w = vat.shape[:2]
    M = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), np.float32(goc4))
    anh = cv2.warpPerspective(vat, M, (RONG, CAO))
    mat_na = cv2.warpPerspective(np.full((h, w), 255, np.uint8), M, (RONG, CAO))
    ra = nen_.copy()
    ra[mat_na > 0] = anh[mat_na > 0]
    return ra


def khung_nghieng(rng, cx, cy, w, h, do_nghieng):
    dx = rng.uniform(-do_nghieng, do_nghieng) * w
    dy = rng.uniform(-do_nghieng, do_nghieng) * h
    return [[cx - w / 2 + dx, cy - h / 2 + dy], [cx + w / 2 + dx * 0.3, cy - h / 2 - dy],
            [cx + w / 2 - dx, cy + h / 2 + dy * 0.3], [cx - w / 2 - dx * 0.3, cy + h / 2 - dy]]


def that(anh, rng, anh_khac):
    """Người thật trước camera: ảnh gốc phóng cho mặt cỡ khoảng 200 px, đặt giữa khung hình."""
    to = cv2.resize(anh, (CAO, CAO))
    ra = nen(rng, anh_khac)
    x0 = (RONG - CAO) // 2
    ra[:, x0:x0 + CAO] = to
    return ra


def anh_in(anh, rng, anh_khac):
    giay = cv2.copyMakeBorder(anh, 28, 28, 28, 28, cv2.BORDER_CONSTANT, value=(236, 238, 240))
    g = giay.astype(np.float32)
    g = 128 + (g - 128) * rng.uniform(0.6, 0.8) + rng.uniform(5, 20)          # mực in: giảm tương phản
    xam = g.mean(axis=2, keepdims=True)
    g = xam + (g - xam) * rng.uniform(0.6, 0.85)                               # bớt bão hòa màu
    g += rng.normal(0, 5, g.shape)                                              # hạt giấy
    h, w = g.shape[:2]
    doc = np.linspace(rng.uniform(0.75, 1.0), rng.uniform(0.9, 1.1), w)[None, :, None]
    g *= doc                                                                    # ánh sáng không đều
    giay = np.clip(g, 0, 255).astype(np.uint8)
    canh = rng.uniform(250, 300)
    ra = dan(nen(rng, anh_khac), giay, khung_nghieng(rng, RONG / 2, CAO / 2, canh, canh, 0.08))
    return cv2.GaussianBlur(ra, (0, 0), 0.8)


def man_hinh(anh, rng, anh_khac, lon=False):
    man = cv2.resize(anh, (300, 300)).astype(np.float32)
    yy, xx = np.mgrid[0:300, 0:300]
    goc_v = rng.uniform(0, np.pi)
    tan = rng.uniform(0.35, 0.6)
    moire = np.sin((xx * np.cos(goc_v) + yy * np.sin(goc_v)) * tan) * rng.uniform(8, 16)
    man += moire[..., None]
    man[..., 0] *= rng.uniform(1.05, 1.18)                                     # ám xanh (kênh B)
    man[..., 2] *= rng.uniform(0.85, 0.95)
    loa = np.exp(-(((xx - rng.uniform(50, 250)) / 90) ** 2 + ((yy - rng.uniform(30, 120)) / 60) ** 2)) * rng.uniform(40, 90)
    man += loa[..., None]
    if lon:                                                                     # video: sọc quét và nhòe chuyển động
        man *= (1 + 0.12 * np.sin(yy * rng.uniform(0.15, 0.3) + rng.uniform(0, 6)))[..., None]
        k = np.zeros((1, 9), np.float32)
        k[0, :] = 1 / 9
        man = cv2.filter2D(man, -1, k)
    man = np.clip(man, 0, 255).astype(np.uint8)
    vien = 14 if not lon else 22
    dt = cv2.copyMakeBorder(man, vien * 2 if not lon else vien, vien * 2 if not lon else vien, vien, vien,
                            cv2.BORDER_CONSTANT, value=(18, 18, 20))
    h, w = dt.shape[:2]
    canh = rng.uniform(260, 300) if not lon else rng.uniform(330, 380)
    ra = dan(nen(rng, anh_khac), dt, khung_nghieng(rng, RONG / 2, CAO / 2, canh * w / h, canh, 0.06))
    return ra


def main():
    t0 = time.time()
    anh_lfw = sorted(THU_MUC_LFW.glob('*/*.jpg'))
    if len(anh_lfw) < 50:
        raise SystemExit('Chưa có ảnh LFW. Chạy trước: python -m danh_gia.do_nhan_dien (cần mạng lần đầu).')
    rng = np.random.default_rng(7)
    # mỗi người một ảnh để không lặp mặt
    mot_anh = {}
    for p in anh_lfw:
        mot_anh.setdefault(p.parent.name, p)
    chon = list(mot_anh.values())
    rng.shuffle(chon)
    chon = chon[:SO_ANH]
    bo = BoNhanDien(GOC / 'mo_hinh')
    bo.nap()
    bo.can_san_sang()
    nguong = CAI_DAT['nguong_that'][1]
    doc = lambda p: cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_COLOR)  # noqa: E731

    loai = [('that', 'Người thật (ảnh camera gốc)', that),
            ('anh_in', 'Ảnh in (mô phỏng)', anh_in),
            ('man_hinh', 'Màn hình điện thoại (mô phỏng)', man_hinh),
            ('phat_lai', 'Video phát lại trên màn hình lớn (mô phỏng)', lambda a, r, k: man_hinh(a, r, k, lon=True))]
    ket_qua = []
    for ma, ten, ham in loai:
        diem, khong_thay = [], 0
        for i, p in enumerate(chon):
            anh = ham(doc(p), rng, doc(chon[(i + 7) % len(chon)]))
            mats = bo.phan_tich(anh, so_mat_toi_da=1)
            if not mats:
                khong_thay += 1
                continue
            diem.append(mats[0]['diem_that'])
            if i == 0:
                cv2.imwrite(f'/tmp/chong_gia_mao_{ma}.jpg', anh)    # xem thử bằng mắt, không đưa vào git
        diem = np.array(diem)
        chan = float(np.mean(diem < nguong)) if len(diem) else None
        ket_qua.append({'ma': ma, 'ten': ten, 'so_mau': int(len(diem)), 'khong_thay_mat': khong_thay,
                        'ti_le_chan': round(chan, 4) if chan is not None else None,
                        'diem_that_trung_vi': round(float(np.median(diem)), 3) if len(diem) else None})
        print(ket_qua[-1], flush=True)
    # cảnh DEMO của camera giả: mặt tổng hợp trên điện thoại
    canh = 'gia_mao'
    diem = []
    for i in range(camera_gia.so_khung(canh)):
        khung = camera_gia.dung_khung(canh, i / camera_gia.KHUNG_MOI_GIAY)
        for m in bo.phan_tich(khung, so_mat_toi_da=4):
            diem.append(m['diem_that'])
    diem = np.array(diem)
    ket_qua.append({'ma': 'demo_dien_thoai', 'ten': 'Cảnh DEMO "ảnh trên điện thoại" của camera giả (mặt tổng hợp)',
                    'so_mau': int(len(diem)), 'khong_thay_mat': 0,
                    'ti_le_chan': round(float(np.mean(diem < nguong)), 4) if len(diem) else None,
                    'diem_that_trung_vi': round(float(np.median(diem)), 3) if len(diem) else None})
    print(ket_qua[-1])
    kq = {'thoi_diem': time.strftime('%Y-%m-%d %H:%M'), 'lenh': 'python -m danh_gia.do_chong_gia_mao',
          'nguong': nguong,
          'mo_ta': f'Model chống giả mạo (CNN ảnh in / phát lại, 128x128) chạy trên vùng quanh mặt rộng 1,5 lần khung mặt. '
                   f'Bị chặn nghĩa là điểm người thật dưới ngưỡng {nguong:.2f}. {len(chon)} ảnh LFW của {len(chon)} người khác nhau.',
          'ket_qua': ket_qua,
          'ghi_chu': [
              'Dòng "Người thật": tỉ lệ bị chặn là tỉ lệ CHẶN NHẦM người thật (càng thấp càng tốt). Các dòng còn lại: càng cao càng tốt.',
              'Ảnh in, màn hình và video phát lại ở đây là ảnh MÔ PHỎNG bằng xử lý ảnh, không phải chụp ảnh in hay điện thoại thật trước camera. Số liệu thật cần thử trực tiếp với webcam (chưa làm được trong môi trường đám mây này).',
              'Hệ thống không chỉ dựa vào một khung: kết luận cần nhiều khung liên tiếp cùng kết quả (cài đặt "Số khung xác nhận"), và ca không chắc chắn được chuyển cho bảo vệ duyệt.',
              'File model chống giả mạo (hairymax, print-replay 1.5_128) lấy từ kho mã nguồn không ghi giấy phép: cần hỏi tác giả trước khi dùng thương mại.',
          ]}
    KET_QUA.mkdir(parents=True, exist_ok=True)
    (KET_QUA / 'chong_gia_mao.json').write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'Xong trong {time.time() - t0:.0f} giây.')


if __name__ == '__main__':
    main()
