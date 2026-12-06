"""Bài đo khung bám mặt (mục J): độ trễ và độ bám của khung vẽ trên màn hình cổng.

Cách đo (không đoán):
1. Dựng video thử 640x480, 30 hình/giây từ ảnh mặt TỔNG HỢP (mau_demo/mat, người không có thật). Mặt chạy
   theo quỹ đạo biết trước, có đoạn rất nhanh (tới ~1250 điểm ảnh/giây), có đoạn nhảy vị trí tức thì,
   có đoạn không có mặt. Mỗi khung hình mang số thứ tự mã hóa thành dải ô đen/trắng ở mép dưới.
   Vị trí mặt thật của từng khung (khung chuẩn) lấy bằng YuNet trên ảnh mẫu, rồi suy theo quỹ đạo.
2. Chạy máy chủ thật, mở Chromium với video đó làm webcam (thiết bị giả lập của Chromium), đăng nhập bảo vệ,
   mở màn hình cổng.
3. Trong trang: requestVideoFrameCallback ghi lúc từng khung video được hiển thị (đọc số thứ tự từ dải ô);
   ứng dụng ghi mỗi lần vẽ khung mặt (window.__FG_DO, chỉ bật khi đo).
4. Tính: IoU giữa khung đang hiện trên màn hình và mặt thật của khung video đang hiện, ở mỗi lần trình duyệt vẽ;
   độ trễ theo quỹ đạo tâm khung (xem phan_tich); số lần vẽ mỗi giây; phần thời gian khung còn hiện khi
   mặt đã rời khỏi hình.

Chạy:  python -m danh_gia.do_khung_bam --nhan sau --lan 3
       Bản cũ (vòng 1):  git worktree add /tmp/fg_v1 de1b89d  rồi
       python -m danh_gia.do_khung_bam --nhan truoc --lan 3 --ma-nguon /tmp/fg_v1 --duong-dan /cong.html --dang-nhap /dang-nhap.html
Kết quả: in bảng và ghi danh_gia/ket_qua/khung_bam_<nhan>.json
"""
import argparse
import json
import math
import os
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import cv2
import numpy as np

GOC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GOC))
from backend import camera_gia  # noqa: E402

RONG, CAO, FPS = 640, 480, 30
SO_BIT = 12
O_BIT = 24          # mỗi bit là một ô 24x14 điểm ảnh ở mép dưới
Y_BIT = CAO - 16


def quy_dao(i):
    """Tâm ảnh mẫu (cx, cy), tỉ lệ, có mặt hay không ở khung thứ i. Tổng 14 giây."""
    t = i / FPS
    if t < 1:
        return 320, 230, 0.8, True, 'dung_yen'
    if t < 4:                                     # lắc ngang biên độ 200, chu kỳ 1 giây: tốc độ đỉnh ~1257 px/s
        return 320 + 200 * math.sin(2 * math.pi * (t - 1)), 230, 0.8, True, 'lac_ngang_nhanh'
    if t < 6:                                     # nhảy vị trí tức thì mỗi 0,5 giây
        vt = [(180, 200), (460, 260), (200, 280), (440, 190)][int((t - 4) / 0.5) % 4]
        return vt[0], vt[1], 0.8, True, 'nhay'
    if t < 9:                                     # đi vòng tròn bán kính 120, chu kỳ 1,2 giây, đổi cỡ
        g = 2 * math.pi * (t - 6) / 1.2
        return 320 + 120 * math.cos(g), 230 + 90 * math.sin(g), 0.7 + 0.15 * math.sin(g / 2), True, 'vong_tron'
    if t < 10:
        return 0, 0, 0, False, 'khong_co_mat'
    if t < 12:                                    # đi vào từ trái, 220 px/s rồi dừng giữa
        return min(320, 100 + 220 * (t - 10)), 230, 0.8, True, 'di_vao'
    return 320 + 60 * math.sin(2 * math.pi * (t - 12) * 2), 230, 0.8, True, 'rung_nhanh'


SO_KHUNG = 14 * FPS


def khung_mat_mau():
    """Khung mặt (so với tâm ảnh mẫu, ở tỉ lệ 1) đo bằng YuNet trên chính ảnh mẫu."""
    tim = cv2.FaceDetectorYN.create('onnx', np.fromfile(str(GOC / 'mo_hinh/face_detection_yunet_2023mar.onnx'), np.uint8),
                                    np.array([], np.uint8), (RONG, CAO), 0.6)
    anh = camera_gia._dan(camera_gia._nen().copy(), 'nv01', 320, 240, 1.0)
    _, kq = tim.detect(anh)
    x, y, w, h = kq[0][:4]
    return (float(x) - 320, float(y) - 240, float(w), float(h))


def ve_bit(anh, so):
    cv2.rectangle(anh, (0, Y_BIT - 4), (SO_BIT * O_BIT + 8, CAO), (128, 128, 128), -1)
    for b in range(SO_BIT):
        mau = 255 if (so >> b) & 1 else 0
        cv2.rectangle(anh, (4 + b * O_BIT, Y_BIT), (4 + b * O_BIT + O_BIT - 4, Y_BIT + 12), (mau, mau, mau), -1)


def tao_video(duong):
    dx, dy, dw, dh = khung_mat_mau()
    chuan = []
    with open(duong, 'wb') as f:
        f.write(f'YUV4MPEG2 W{RONG} H{CAO} F{FPS}:1 Ip A1:1 C420jpeg\n'.encode())
        for i in range(SO_KHUNG):
            cx, cy, tl, co, doan = quy_dao(i)
            anh = camera_gia._nen().copy()
            if co:
                anh = camera_gia._dan(anh, 'nv01', cx, cy, tl)
                chuan.append({'box': [cx + dx * tl, cy + dy * tl, dw * tl, dh * tl], 'doan': doan})
            else:
                chuan.append({'box': None, 'doan': doan})
            ve_bit(anh, i)
            f.write(b'FRAME\n' + cv2.cvtColor(anh, cv2.COLOR_BGR2YUV_I420).tobytes())
    return chuan


JS_BAT_DAU = """([soBit, oBit, yBit]) => {
  window.__FG_DO = [];
  window.__FG_KHUNG_VIDEO = [];
  const c = document.createElement('canvas'); c.width = 640; c.height = 480;
  const g = c.getContext('2d', { willReadFrequently: true });
  const docSo = (v) => {
    g.drawImage(v, 0, 0, 640, 480);
    const d = g.getImageData(0, yBit + 2, soBit * oBit + 8, 8).data;
    let so = 0;
    for (let b = 0; b < soBit; b++) {
      const x = 4 + b * oBit + (oBit - 4) / 2;
      const i = (4 * (soBit * oBit + 8)) * 4 + 4 * Math.round(x);
      if (d[i] > 128) so |= (1 << b);
    }
    return so;
  };
  const v = document.querySelector('video');
  const moiKhung = (bay, md) => {
    window.__FG_KHUNG_VIDEO.push({ t: md.expectedDisplayTime, so: docSo(v) });
    v.requestVideoFrameCallback(moiKhung);
  };
  v.requestVideoFrameCallback(moiKhung);
  window.__FG_RAF = [];
  const raf = (t) => { window.__FG_RAF.push(t); requestAnimationFrame(raf); };
  requestAnimationFrame(raf);
}"""


def iou(a, b):
    if not a or not b:
        return 0.0
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    giao = max(0, x2 - x1) * max(0, y2 - y1)
    hop = a[2] * a[3] + b[2] * b[3] - giao
    return giao / hop if hop > 0 else 0.0


def phan_tich(chuan, khung_video, ve, raf):
    """khung_video: [{t, so}] lúc hiển thị; ve: [{t, mat:[box...]}]; raf: thời điểm trình duyệt vẽ."""
    # bỏ khung đọc sai số (ngoài phạm vi) và giữ thứ tự thời gian
    kv = [k for k in khung_video if 0 <= k['so'] < SO_KHUNG]
    kv.sort(key=lambda k: k['t'])
    # Mốc của lần vẽ là lúc lệnh vẽ chạy (trong requestAnimationFrame); hình vẽ lên màn hình ở lần làm tươi
    # kế tiếp. Mốc của khung video (expectedDisplayTime) là lúc khung đó lên màn hình. Để so cùng một mốc
    # "lúc hiện trên màn hình", cộng thêm một chu kỳ làm tươi vào mốc vẽ (áp dụng như nhau cho bản cũ và mới).
    chu_ky = statistics.median(b - a for a, b in zip(raf, raf[1:])) if len(raf) > 10 else 1000 / 60
    ve = sorted(({'t': v['t'] + chu_ky, 'mat': v['mat']} for v in ve), key=lambda k: k['t'])
    if len(kv) < 30 or not ve:
        raise SystemExit(f'Không đủ dữ liệu để tính: {len(kv)} khung video, {len(ve)} lần vẽ.')
    t0, t1 = kv[0]['t'], kv[-1]['t']

    def khung_tai(t):
        lo, hi = 0, len(kv) - 1
        if t < kv[0]['t']:
            return None
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if kv[mid]['t'] <= t:
                lo = mid
            else:
                hi = mid - 1
        return kv[lo]['so']

    def ve_tai(t):
        lo, hi, kq = 0, len(ve) - 1, None
        while lo <= hi:
            mid = (lo + hi) // 2
            if ve[mid]['t'] <= t:
                kq, lo = ve[mid], mid + 1
            else:
                hi = mid - 1
        return kq

    theo_doan = {}
    mau_raf = [t for t in raf if t0 + 500 <= t <= t1]
    for t in mau_raf:
        so = khung_tai(t)
        if so is None:
            continue
        gt = chuan[so]
        v = ve_tai(t)
        boxes = v['mat'] if v else []
        d = theo_doan.setdefault(gt['doan'], {'iou': [], 'roi_mat': 0, 'mau': 0, 'con_khung_khi_khong_mat': 0})
        d['mau'] += 1
        if gt['box']:
            tot = max((iou(b, gt['box']) for b in boxes), default=0.0)
            d['iou'].append(tot)
            if tot < 0.3:
                d['roi_mat'] += 1
        elif boxes:
            d['con_khung_khi_khong_mat'] += 1

    # Độ trễ, đo theo QUỸ ĐẠO TÂM khung (không theo IoU, vì bộ phát hiện ở trình duyệt và YuNet định nghĩa
    # khung mặt hơi khác nhau: lệch cố định này không phải độ trễ).
    # 1) Lệch cố định = trung vị (tâm khung vẽ - tâm mặt thật) ở đoạn đứng yên.
    # 2) Với mỗi lần vẽ trong đoạn chuyển động nhanh, tìm L trong [-100, 400] ms sao cho tâm khung (đã trừ lệch)
    #    gần nhất với tâm mặt thật của khung video hiển thị lúc (t - L). L là độ trễ của lần vẽ đó.
    #    L âm nghĩa là khung đi trước mặt (do dự đoán chuyển động).
    # 3) Ngoài ra ước một độ trễ chung cho cả đoạn: L làm sai số trung bình nhỏ nhất (đối chiếu chéo quỹ đạo).
    def tam(b):
        return (b[0] + b[2] / 2, b[1] + b[3] / 2)

    lech_x, lech_y = [], []
    for v in ve:
        if not v['mat']:
            continue
        so = khung_tai(v['t'])
        if so is None or chuan[so]['doan'] != 'dung_yen' or not chuan[so]['box']:
            continue
        g = tam(chuan[so]['box'])
        b = max(v['mat'], key=lambda m: iou(m, chuan[so]['box']))
        c = tam(b)
        lech_x.append(c[0] - g[0])
        lech_y.append(c[1] - g[1])
    lx = statistics.median(lech_x) if lech_x else 0.0
    ly = statistics.median(lech_y) if lech_y else 0.0
    CAC_L = list(range(-100, 401, 4))
    mau_chuyen_dong = []
    for v in ve:
        if not v['mat'] or not (t0 + 500 <= v['t'] <= t1):
            continue
        so = khung_tai(v['t'])
        if so is None or chuan[so]['doan'] not in ('lac_ngang_nhanh', 'vong_tron', 'rung_nhanh'):
            continue
        sai = []
        for L in CAC_L:
            so_l = khung_tai(v['t'] - L)
            g = chuan[so_l]['box'] if so_l is not None else None
            if not g or chuan[so_l]['doan'] not in ('lac_ngang_nhanh', 'vong_tron', 'rung_nhanh'):
                sai.append(None)
                continue
            gx, gy = tam(g)
            sai.append(min(math.hypot(tam(m)[0] - lx - gx, tam(m)[1] - ly - gy) for m in v['mat']))
        if sai[CAC_L.index(0)] is not None:
            mau_chuyen_dong.append(sai)
    tre = []
    for sai in mau_chuyen_dong:
        hop_le = [(e, L) for e, L in zip(sai, CAC_L) if e is not None]
        if hop_le:
            tre.append(min(hop_le)[1])
    tre_chung, sai_tai_0 = None, None
    if mau_chuyen_dong:
        tb = []
        for j, L in enumerate(CAC_L):
            cot = [s[j] for s in mau_chuyen_dong if s[j] is not None]
            tb.append((statistics.mean(cot), L) if len(cot) > 0.8 * len(mau_chuyen_dong) else (float('inf'), L))
        tre_chung = min(tb)[1]
        sai_tai_0 = statistics.mean(s[CAC_L.index(0)] for s in mau_chuyen_dong)

    giay = (t1 - t0) / 1000
    so_ve_co_khung = sum(1 for v in ve if v['mat'] and t0 <= v['t'] <= t1)
    tong_iou = [x for d in theo_doan.values() for x in d['iou']]
    kq = {
        'so_khung_video_hien': len(kv),
        'hinh_moi_giay_video': round(len(kv) / giay, 1),
        'lan_ve_khung_moi_giay': round(so_ve_co_khung / giay, 1),
        'lan_trinh_duyet_ve_moi_giay': round(len(mau_raf) / max(0.001, (mau_raf[-1] - mau_raf[0]) / 1000), 1) if len(mau_raf) > 1 else 0,
        'iou_trung_binh': round(statistics.mean(tong_iou), 3) if tong_iou else 0,
        'ti_le_khung_roi_mat': round(sum(d['roi_mat'] for d in theo_doan.values()) / max(1, len(tong_iou)), 3),
        'do_tre_ms_trung_vi': round(statistics.median(tre), 1) if tre else None,
        'do_tre_ms_doi_chieu_quy_dao': tre_chung,
        'sai_lech_tam_px_khi_chuyen_dong': round(sai_tai_0, 1) if sai_tai_0 is not None else None,
        'lech_co_dinh_px': [round(lx, 1), round(ly, 1)],
        'chu_ky_lam_tuoi_ms': round(chu_ky, 2),
        'do_tre_ms_p90': round(sorted(tre)[int(0.9 * (len(tre) - 1))], 1) if tre else None,
        'so_mau_do_tre': len(tre),
        'theo_doan': {k: {'iou_tb': round(statistics.mean(d['iou']), 3) if d['iou'] else None,
                          'ti_le_roi_mat': round(d['roi_mat'] / len(d['iou']), 3) if d['iou'] else None,
                          'ti_le_con_khung_khi_khong_mat': round(d['con_khung_khi_khong_mat'] / d['mau'], 3)
                          if not d['iou'] else None,
                          'so_mau': d['mau']} for k, d in theo_doan.items()},
    }
    return kq


def cong_trong():
    import socket
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


GHI_CHU = [
    'Độ trễ so theo mốc "lúc hiện trên màn hình": mốc khung video là expectedDisplayTime, mốc lần vẽ cộng thêm một chu kỳ làm tươi (16,7 ms). Sai số của cách đo khoảng ±1 chu kỳ làm tươi.',
    'Bản mới dự đoán vị trí mặt tới đúng lúc khung video hiện ra (Kalman vận tốc không đổi), nên khung có thể đi trước mặt một chút (độ trễ âm).',
    'IoU của bản mới không lên tới 1 kể cả khi mặt đứng yên (khoảng 0,69) vì bộ phát hiện ở trình duyệt (BlazeFace) vẽ khung mặt to và thấp hơn YuNet dùng làm chuẩn; lệch cố định này không phải trễ và được trừ ra khi tính độ trễ.',
    'Đo trên Chromium không màn hình trong máy ảo Linux trên đám mây (không GPU). Chưa đo trên Windows và webcam thật.',
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--nhan', required=True, help='tên lần đo, ví dụ truoc / sau')
    ap.add_argument('--duong-dan', default='/cong', help='đường dẫn màn hình cổng')
    ap.add_argument('--dang-nhap', default='/dang-nhap')
    ap.add_argument('--giay', type=float, default=15.0)
    ap.add_argument('--lan', type=int, default=1, help='số lần đo (lấy trung vị các chỉ số chính)')
    ap.add_argument('--ma-nguon', default=str(GOC), help='thư mục mã nguồn chạy máy chủ (để đo bản cũ, ví dụ một git worktree)')
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright

    tam = Path(tempfile.mkdtemp(prefix='do_khung_'))
    video = tam / 'thu_nhanh.y4m'
    chuan = tao_video(video)
    cong = cong_trong()
    env = {**os.environ, 'FACEGREET_DU_LIEU': str(tam / 'du_lieu'), 'FACEGREET_CONG': str(cong),
           'FACEGREET_MO_TRINH_DUYET': '0', 'FACEGREET_CAMERA_GIA': '0', 'PYTHONUTF8': '1'}
    subprocess.run([sys.executable, '-m', 'backend.khoi_tao'], cwd=a.ma_nguon, env=env, check=True, capture_output=True)
    log = open(tam / 'may_chu.log', 'w', encoding='utf-8')
    may = subprocess.Popen([sys.executable, 'app.py'], cwd=a.ma_nguon, env=env, stdout=log, stderr=subprocess.STDOUT)
    dia_chi = f'http://127.0.0.1:{cong}'
    try:
        for _ in range(150):
            try:
                with urllib.request.urlopen(dia_chi + '/api/suc_khoe', timeout=1) as r:
                    if b'san_sang' in r.read():
                        break
            except OSError:
                pass
            time.sleep(0.2)
        cac_lan = []
        with sync_playwright() as p:
            for lan in range(a.lan):
                b = p.chromium.launch(args=['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream',
                                            f'--use-file-for-fake-video-capture={video}'])
                ctx = b.new_context(base_url=dia_chi, locale='vi-VN', permissions=['camera'],
                                    viewport={'width': 1280, 'height': 800})
                pg = ctx.new_page()
                pg.goto(a.dang_nhap)
                pg.get_by_label('Tên đăng nhập').fill('baove')
                pg.get_by_label('Mật khẩu', exact=True).fill('baove123')
                pg.get_by_role('button', name='Đăng nhập', exact=True).click()
                pg.wait_for_timeout(1500)
                if a.duong_dan not in pg.url:
                    pg.goto(a.duong_dan)
                pg.wait_for_selector('#khung-hinh video', timeout=20000)
                pg.wait_for_timeout(4000)        # model, máy chủ, bộ phát hiện mặt khởi động xong
                pg.evaluate(JS_BAT_DAU, [SO_BIT, O_BIT, Y_BIT])
                pg.wait_for_timeout(int(a.giay * 1000))
                du_lieu = pg.evaluate('({kv: window.__FG_KHUNG_VIDEO, ve: window.__FG_DO, raf: window.__FG_RAF})')
                b.close()
                (tam / f'tho_{a.nhan}_{lan + 1}.json').write_text(json.dumps({'chuan': chuan, **du_lieu}))
                kq = phan_tich(chuan, du_lieu['kv'], du_lieu['ve'], du_lieu['raf'])
                cac_lan.append(kq)
                print(f'Lần {lan + 1}: {json.dumps({k: v for k, v in kq.items() if k != "theo_doan"}, ensure_ascii=False)}')
    finally:
        may.terminate()
        may.wait(10)
        log.close()
    chinh = ['hinh_moi_giay_video', 'lan_ve_khung_moi_giay', 'iou_trung_binh', 'ti_le_khung_roi_mat',
             'do_tre_ms_trung_vi', 'do_tre_ms_p90', 'do_tre_ms_doi_chieu_quy_dao', 'sai_lech_tam_px_khi_chuyen_dong']
    tong = {k: statistics.median([c[k] for c in cac_lan if c[k] is not None]) if any(c[k] is not None for c in cac_lan)
            else None for k in chinh}
    ket_qua = {'nhan': a.nhan, 'thoi_diem': time.strftime('%Y-%m-%d %H:%M:%S'), 'so_lan': a.lan,
               'trung_vi': tong, 'cac_lan': cac_lan,
               'ghi_chu': GHI_CHU,
               'moi_truong': 'Chromium không màn hình (Playwright), máy ảo Linux trên đám mây, webcam giả lập từ file video'}
    ra = GOC / 'danh_gia' / 'ket_qua'
    ra.mkdir(parents=True, exist_ok=True)
    (ra / f'khung_bam_{a.nhan}.json').write_text(json.dumps(ket_qua, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(ket_qua['trung_vi'], ensure_ascii=False, indent=1))
    for k, d in cac_lan[len(cac_lan) // 2]['theo_doan'].items():
        print(f'  {k:18s} {d}')


if __name__ == '__main__':
    main()
