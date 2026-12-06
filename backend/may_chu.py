"""Máy chủ web (FastAPI). Chỉ nghe trên máy này (127.0.0.1)."""
import asyncio
import base64
import contextlib
import csv
import datetime as dt
import hashlib
import hmac
import io
import mimetypes
import os
import secrets
import threading
import time
import webbrowser

import cv2
import numpy as np
from fastapi import Body, Depends, FastAPI, HTTPException, Request, Response, WebSocket
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import agent, face_core, ma_hoa, mo_hinh
from .cau_hinh import THU_MUC_DU_LIEU, THU_MUC_WEB
from .dich_vu import LOI, DichVu

# Windows đôi khi khai báo sai kiểu file .js trong registry
mimetypes.add_type('text/javascript', '.js')
mimetypes.add_type('text/css', '.css')

dv = DichVu(THU_MUC_DU_LIEU)
PHIEN = {}                    # mã phiên -> (vai, hết hạn)
SAI = []                      # thời điểm đăng nhập sai
VAI = {'baove': 'Bảo vệ trực', 'quanly': 'Quản lý an ninh'}
TAI_KHOAN = {'admin': ('quanly', 'admin123'), 'baove': ('baove', 'baove123')}   # tên: (vai, mật khẩu ban đầu)


def nen():
    try:
        face_core.khoi_dong()
        face_core.tim_mat_nhanh(np.zeros((240, 320, 3), np.uint8))
        dv.san_sang = True
        dia_chi = f"http://127.0.0.1:{os.environ.get('CONG', '8000')}"
        print(f'\n>>> SẴN SÀNG: {dia_chi}   (giữ cửa sổ này mở; dừng bằng Ctrl + C)\n', flush=True)
        if os.environ.get('KHONG_MO_TRINH_DUYET') != '1':
            webbrowser.open(dia_chi)
    except Exception as e:
        print('LỖI nạp model:', e)
    lan_don = 0
    while True:
        try:
            dv.kiem_tra_dinh_ky()
            if time.time() - lan_don > 3600:
                lan_don = time.time()
                dv.kho.don_anh(dv.cai_dat.d['ngay_giu_anh'])
        except Exception as e:
            print('Lỗi việc định kỳ:', e)
        time.sleep(3)


@contextlib.asynccontextmanager
async def vong_doi(app):
    if os.environ.get('KHONG_NAP_MODEL') != '1':
        threading.Thread(target=nen, daemon=True).start()
    yield


app = FastAPI(title='Trợ lý trực cổng', lifespan=vong_doi, docs_url=None, redoc_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1', 'localhost', 'testserver'])


@app.middleware('http')
async def bao_ve(request: Request, call_next):
    nguon = request.headers.get('origin')
    if request.method not in ('GET', 'HEAD') and nguon and nguon.split('//')[-1] != request.headers.get('host'):
        return Response('Sai nguồn', 403)
    r = await call_next(request)
    r.headers['Cache-Control'] = 'no-store'
    r.headers['X-Content-Type-Options'] = 'nosniff'
    return r


def loi(chu, ma=400):
    raise HTTPException(ma, chu)


# ---------- đăng nhập ----------
def bam(mk, muoi):
    return hashlib.pbkdf2_hmac('sha256', mk.encode(), bytes.fromhex(muoi), 200_000).hex()


def dat_mat_khau(ten, mk):
    muoi = secrets.token_hex(16)
    dv.cai_dat.rieng[ten] = {'muoi': muoi, 'bam': bam(mk, muoi)}


def tao_tai_khoan_mac_dinh():
    moi = [t for t in TAI_KHOAN if t not in dv.cai_dat.rieng]
    for ten in moi:
        dat_mat_khau(ten, TAI_KHOAN[ten][1])
    dv.cai_dat.rieng = {k: v for k, v in dv.cai_dat.rieng.items() if k in TAI_KHOAN}
    if moi:
        dv.cai_dat.luu()


def con_mac_dinh(ten):
    r = dv.cai_dat.rieng[ten]
    return hmac.compare_digest(bam(TAI_KHOAN[ten][1], r['muoi']), r['bam'])


tao_tai_khoan_mac_dinh()
MAC_DINH_CON = {t: con_mac_dinh(t) for t in TAI_KHOAN}


def vai_cua(ma):
    p = PHIEN.get(ma or '')
    return p[0] if p and p[1] > time.time() else None


def dang_nhap_roi(request: Request):
    return vai_cua(request.cookies.get('phien')) or loi('Cần đăng nhập', 401)


def la_quan_ly(vai=Depends(dang_nhap_roi)):
    return vai if vai == 'quanly' else loi('Chỉ quản lý an ninh được làm việc này', 403)


@app.get('/api/phien')
def phien(request: Request):
    vai = vai_cua(request.cookies.get('phien'))
    # gợi ý tài khoản chỉ hiện khi mật khẩu còn là mặc định
    goi_y = [{'ten': t, 'mat_khau': mk, 'ten_vai': VAI[v]} for t, (v, mk) in TAI_KHOAN.items() if MAC_DINH_CON[t]]
    return {'vai': vai, 'ten_vai': VAI.get(vai), 'goi_y': goi_y}


@app.post('/api/dang_nhap')
def dang_nhap(res: Response, d: dict = Body(...)):
    SAI[:] = [t for t in SAI if time.time() - t < 60]
    if len(SAI) >= 5:
        loi('Sai quá nhiều lần, đợi 1 phút', 429)
    ten = str(d.get('ten', '')).strip().lower()
    r = dv.cai_dat.rieng.get(ten)
    if not r or not hmac.compare_digest(bam(str(d.get('mat_khau', '')), r['muoi']), r['bam']):
        SAI.append(time.time())
        loi('Sai tên đăng nhập hoặc mật khẩu', 401)
    vai = TAI_KHOAN[ten][0]
    ma = secrets.token_urlsafe(32)
    PHIEN[ma] = (vai, time.time() + 12 * 3600)
    res.set_cookie('phien', ma, httponly=True, samesite='strict', max_age=12 * 3600)
    dv.kho.ghi_thao_tac(vai, 'Đăng nhập')
    return {}


@app.post('/api/dang_xuat')
def dang_xuat(request: Request, res: Response):
    PHIEN.pop(request.cookies.get('phien', ''), None)
    res.delete_cookie('phien')
    return {}


@app.post('/api/mat_khau')
def mat_khau(d: dict = Body(...), vai=Depends(la_quan_ly)):
    ten, mk = str(d.get('ten', '')), str(d.get('mat_khau', ''))
    if ten not in TAI_KHOAN:
        loi('Không có tài khoản này')
    if len(mk) < 6:
        loi('Mật khẩu ít nhất 6 ký tự')
    dat_mat_khau(ten, mk)
    MAC_DINH_CON[ten] = con_mac_dinh(ten)
    dv.cai_dat.luu()
    dv.kho.ghi_thao_tac(vai, f'Đổi mật khẩu tài khoản {ten}')
    return {}


# ---------- màn hình cổng (không cần đăng nhập, chỉ mở được trên máy này) ----------
def giai_ma_anh(chu):
    try:
        b = base64.b64decode(str(chu).split(',', 1)[-1], validate=True)
        assert len(b) < 8_000_000
        img = cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_COLOR)
        assert img is not None
    except Exception:
        loi('Ảnh không đọc được')
    if max(img.shape[:2]) > 1600:
        t = 1600 / max(img.shape[:2])
        img = cv2.resize(img, None, fx=t, fy=t)
    return img


def can_san_sang():
    if not dv.san_sang:
        loi('Đang nạp model, đợi một chút…', 503)


def so_diem(so):
    try:
        so = int(so)
    except (TypeError, ValueError):
        so = 0
    return so if so in dv.diem else loi('Không có điểm ra vào này')


@app.get('/api/cong')
def cong(diem: int = 1):
    c = dv.cai_dat.d
    so = so_diem(diem)
    return {'ten': dv.ten_diem(so), 'giong_noi': c['giong_noi'], 'san_sang': dv.san_sang, 'khan_cap': dv.khan_cap,
            'tam_dung': time.time() < dv.tam_dung_den, 'so_nguoi': dv.danh_ba.so_nguoi(), 'cua_mo': dv.cua_mo(so)}


@app.post('/api/cong/khung')
def khung(d: dict = Body(...)):
    can_san_sang()
    so = so_diem(d.get('diem', 1))
    if time.time() < dv.tam_dung_den:
        dv.diem[so].luc_khung_cuoi = time.time()
        dv.diem[so].truc_tiep = None
        return {'mat': [], 'tam_dung': True}
    mat = dv.xu_ly_khung(giai_ma_anh(d.get('anh')), so)
    ve = dv.diem[so].ve
    ve_chu = '' if not ve or time.time() > ve[0] else (
        f"Xin chào {ve[1]['ho_ten']}" if ve[1] else 'Vé không hợp lệ ở cửa này')
    return {'mat': mat, 'khan_cap': dv.khan_cap, 'cua_mo': dv.cua_mo(so),
            've': {'chu': ve_chu, 'hop_le': bool(ve and ve[1])} if ve_chu else None}


@app.post('/api/cong/dung')
def cong_dung(diem: int = 1):
    """Người trực chủ động tắt camera: không báo mất tín hiệu."""
    d = dv.diem[so_diem(diem)]
    d.luc_khung_cuoi = d.truc_tiep = None
    return {}


@app.post('/api/tam_dung')
def tam_dung(d: dict = Body(...), vai=Depends(la_quan_ly)):
    """Trang đăng ký đang mở -> cổng tạm ngừng, tránh báo "người lạ" cho người đang được đăng ký."""
    dv.tam_dung_den = time.time() + 90 if d.get('bat') else 0
    if not d.get('bat'):
        dv.quen_mat_dang_theo()
    return {}


@app.post('/api/cua/{so}/mo')
def mo_cua(so: int, vai=Depends(dang_nhap_roi)):
    """Phương án dự phòng: người trực tự mở cửa khi nhận diện thất bại."""
    so = so_diem(so)
    dv.mo_cua(so, 10)
    dv.kho.ghi_thao_tac(vai, f'Mở cửa thủ công: {dv.ten_diem(so)}')
    return {}


# ---------- vé khách (QR) ----------
@app.get('/api/ve')
def ds_ve(vai=Depends(dang_nhap_roi)):
    return dv.kho.ds_ve()


@app.post('/api/ve')
def tao_ve(d: dict = Body(...), vai=Depends(dang_nhap_roi)):
    ten, can = str(d.get('ho_ten', '')).strip()[:80], str(d.get('can_ho', '')).strip()[:80]
    if not ten or not can:
        loi('Cần họ tên khách và căn hộ tiếp')
    try:
        ngay = max(0, min(30, int(d.get('so_ngay') or 0)))
    except (TypeError, ValueError):
        loi('Số ngày không hợp lệ')
    vid = dv.kho.tao_ve(secrets.token_hex(8), ten, can, (dt.date.today() + dt.timedelta(days=ngay)).isoformat(), vai)
    dv.kho.ghi_thao_tac(vai, f'Tạo vé khách #{vid}')
    return {'id': vid}


@app.get('/api/ve/{vid}/qr')
def anh_qr(vid: int, vai=Depends(dang_nhap_roi)):
    ve = next((v for v in dv.kho.ds_ve() if v['id'] == vid), None) or loi('Không thấy vé', 404)
    qr = cv2.QRCodeEncoder.create().encode('VE:' + ve['ma'])
    qr = cv2.copyMakeBorder(qr, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255)
    qr = cv2.resize(qr, None, fx=10, fy=10, interpolation=cv2.INTER_NEAREST)
    return Response(cv2.imencode('.png', qr)[1].tobytes(), media_type='image/png')


@app.delete('/api/ve/{vid}')
def huy_ve(vid: int, vai=Depends(dang_nhap_roi)):
    dv.kho.huy_ve(vid)
    dv.kho.ghi_thao_tac(vai, f'Hủy vé khách #{vid}')
    return {}


# ---------- tổng quan ----------
@app.get('/api/truc_tiep')
def truc_tiep(vai=Depends(dang_nhap_roi)):
    return [dv.xem_truc_tiep(so) for so in dv.diem]


@app.get('/api/tong_hop')
def tong_hop(vai=Depends(dang_nhap_roi)):
    hom_nay = dt.date.today().isoformat()
    return {'san_sang': dv.san_sang, 'so_nguoi': dv.danh_ba.so_nguoi(), 'ten_diem': {so: dv.ten_diem(so) for so in dv.diem},
            'vao': len(dv.kho.ds_ra_vao(hom_nay, 100000)), 'vu': sum(not v['boi_canh'].get('mo_phong') for v in dv.kho.ds_vu(ngay=hom_nay, gioi_han=100000)),
            'cho': len(dv.kho.ds_vu('cho')), 'vua_vao': dv.kho.ds_ra_vao(hom_nay, 8),
            'theo_ngay': dv.kho.theo_ngay(7), 'ten_loai': agent.TEN_LOAI}


# ---------- vụ việc ----------
@app.get('/api/vu')
def ds_vu(trang_thai: str = '', ngay: str = '', vai=Depends(dang_nhap_roi)):
    return {'vu': dv.kho.ds_vu(trang_thai or None, ngay or None),
            'ten_loai': agent.TEN_LOAI, 'ten_hanh_dong': agent.HANH_DONG, 'khan_cap': dv.khan_cap,
            'ten_diem': {so: dv.ten_diem(so) for so in dv.diem}}


@app.get('/api/vu/{vid}')
def mot_vu(vid: int, vai=Depends(dang_nhap_roi)):
    v = dv.kho.vu(vid) or loi('Không thấy', 404)
    v['cho_phep'] = dv.hanh_dong_cho_phep(v, vai)
    vec = dv.kho.vec_vu(vid)
    truoc = dv.kho.lich_su_nguoi(v['nguoi_id']) if v['nguoi_id'] else (
        dv.kho.lich_su_mat(vec, face_core.NGUONG) if vec is not None else [])
    v['lich_su'] = [{k: t[k] for k in ('id', 'loai', 'tao', 'quyet_dinh', 'ghi_chu')} for t in truoc if t['id'] != vid][:8]
    ten = {'quanly': 'Quản lý', 'baove': 'Bảo vệ', 'hệ thống': 'Hệ thống'}
    db = [{'luc': v['tao'], 'ai': 'Hệ thống', 'viec': 'Phát hiện và tạo vụ việc'}]
    if v['so_lan'] > 1:
        db.append({'luc': v['cap_nhat'], 'ai': 'Hệ thống', 'viec': f"Ghi nhận lại, tổng {v['so_lan']} lần (gộp vào vụ này)"})
    db += [{'luc': t['thoi_gian'], 'ai': ten.get(t['ai'], t['ai']), 'viec': t['viec'].split(': ', 1)[-1].replace(f'Vụ #{vid} ', '')}
           for t in dv.kho.thao_tac_cua_vu(vid)]
    v['dien_bien'] = sorted(db, key=lambda x: x['luc'])
    return v


@app.get('/api/vu/{vid}/bien_ban')
def bien_ban(vid: int, vai=Depends(dang_nhap_roi)):
    v = mot_vu(vid, vai)
    dong = ['BIÊN BẢN SỰ CỐ AN NINH', '', f"Số vụ: {v['id']}", f"Loại: {agent.TEN_LOAI[v['loai']]}",
            f"Địa điểm: {dv.ten_diem(v['diem'])}", f"Thời điểm phát hiện: {v['tao'].replace('T', ' ')}",
            f"Mức độ: { {'cao': 'Cao', 'vua': 'Vừa', 'thap': 'Thấp'}[v['muc']] }", f"Đối tượng: {v['ho_ten'] or 'chưa xác định'}",
            f"Số lần ghi nhận: {v['so_lan']}", '', 'Đánh giá của trợ lý:', v['danh_gia'], '', 'Diễn biến:']
    dong += [f"- {d['luc'].replace('T', ' ')}  {d['ai']}: {d['viec']}" for d in v['dien_bien']]
    dong += ['', f"Kết quả: {agent.HANH_DONG.get(v['quyet_dinh'], 'Đang chờ xử lý')}", f"Ghi chú: {v['ghi_chu']}", '',
             'Người lập (ký tên):']
    return Response('﻿' + '\r\n'.join(dong), media_type='text/plain; charset=utf-8',
                    headers={'Content-Disposition': f'attachment; filename="bien_ban_vu_{vid}.txt"'})


# ---------- mô hình số ----------
@app.get('/api/mo_phong')
def ds_kich_ban(vai=Depends(dang_nhap_roi)):
    return {'kich_ban': {k: v[0] for k, v in mo_hinh.KICH_BAN.items()}, 'trong_so': mo_hinh.TRONG_SO,
            'ten_loai': agent.TEN_LOAI, 'ten_diem': {so: dv.ten_diem(so) for so in dv.diem}}


@app.post('/api/mo_phong')
def chay_mo_phong(d: dict = Body(...), vai=Depends(dang_nhap_roi)):
    ma = d.get('kich_ban')
    if ma not in mo_hinh.KICH_BAN:
        loi('Không có kịch bản này')
    try:
        return mo_hinh.chay_kich_ban(ma, d.get('trong_so'))
    except (TypeError, ValueError, AttributeError):
        loi('Trọng số không hợp lệ')


@app.post('/api/mo_phong/canh_bao')
def gui_canh_bao(d: dict = Body(...), vai=Depends(dang_nhap_roi)):
    """Người trực chủ động đưa cảnh báo của mô phỏng vào hàng đợi để tập xử lý."""
    ma, loai = d.get('kich_ban'), d.get('loai')
    if ma not in mo_hinh.KICH_BAN:
        loi('Không có kịch bản này')
    kq = mo_hinh.chay_kich_ban(ma)
    if not any(loai in b['canh_bao'] for b in kq['buoc']):
        loi('Kịch bản này không sinh cảnh báo đó')
    vid = dv.bao_su_kien(loai, None, None, diem=kq['diem'], mo_phong=True)
    dv.kho.ghi_thao_tac(vai, f'Vụ #{vid} được tạo từ mô phỏng')
    return {'id': vid}


@app.post('/api/vu/{vid}/hieu')
def hieu(vid: int, d: dict = Body(...), vai=Depends(dang_nhap_roi)):
    v = dv.kho.vu(vid) or loi('Không thấy', 404)
    cau = str(d.get('cau', '')).strip()[:300] or loi('Hãy nhập câu trả lời')
    return agent.hieu_cau_tra_loi(dv.cai_dat.d, cau, set(dv.hanh_dong_cho_phep(v, vai)))


@app.post('/api/vu/{vid}/thuc_hien')
def thuc_hien(vid: int, d: dict = Body(...), vai=Depends(dang_nhap_roi)):
    e = dv.thuc_hien(vid, str(d.get('hanh_dong')), vai, d)
    if e:
        loi(e)
    return {}


@app.get('/api/anh_su_kien/{ma}')
def anh_su_kien(ma: str, vai=Depends(dang_nhap_roi)):
    if not ma.isalnum() or not os.path.exists(dv.kho.duong_dan(ma)):
        loi('Ảnh đã xóa', 404)
    return Response(ma_hoa.doc_file(dv.kho.duong_dan(ma)), media_type='image/jpeg')


@app.post('/api/khan_cap')
def khan_cap(d: dict = Body(...), vai=Depends(dang_nhap_roi)):
    dv.khan_cap = bool(d.get('bat'))
    dv.kho.ghi_thao_tac(vai, 'BẬT chế độ khẩn cấp' if dv.khan_cap else 'Tắt chế độ khẩn cấp')
    dv.doi()
    return {}


@app.get('/api/ra_vao')
def ra_vao(ngay: str = '', vai=Depends(dang_nhap_roi)):
    return dv.kho.ds_ra_vao(ngay or dt.date.today().isoformat())


# ---------- quản lý ----------
@app.get('/api/tong_quan')
def tong_quan(ngay: str = '', vai=Depends(la_quan_ly)):
    return dv.tong_quan(ngay or dt.date.today().isoformat())


@app.get('/api/bao_cao')
def bao_cao(ngay: str = '', vai=Depends(la_quan_ly)):
    return dv.bao_cao_ca(ngay or dt.date.today().isoformat())


@app.get('/api/xuat_csv')
def xuat_csv(ngay: str = '', vai=Depends(la_quan_ly)):
    ngay = ngay or dt.date.today().isoformat()
    ra = io.StringIO()
    w = csv.writer(ra)
    w.writerow(['Thời gian', 'Điểm', 'Loại', 'Họ tên', 'Mức', 'Số lần', 'Quyết định', 'Người xử lý', 'Ghi chú'])
    an = lambda s: "'" + s if str(s)[:1] in '=+-@' else s       # chống chèn công thức vào Excel
    for r in dv.kho.ds_ra_vao(ngay, 100000):
        w.writerow([r['thoi_gian'], an(dv.ten_diem(r['diem'])), 'Vào hợp lệ', an(r['ho_ten']), '', 1, '', '', ''])
    for v in dv.kho.ds_vu(ngay=ngay, gioi_han=100000):
        w.writerow([v['tao'], an(dv.ten_diem(v['diem'])), agent.TEN_LOAI[v['loai']], an(v['ho_ten']), v['muc'], v['so_lan'],
                    agent.HANH_DONG.get(v['quyet_dinh'], ''), v['nguoi_xu_ly'], an(v['ghi_chu'])])
    return Response('﻿' + ra.getvalue(), media_type='text/csv; charset=utf-8',
                    headers={'Content-Disposition': f'attachment; filename="nhat_ky.csv"'})


@app.get('/api/nguoi')
def ds_nguoi(vai=Depends(la_quan_ly)):
    return dv.danh_ba.danh_sach()


def anh_dau_vao(d):
    ds = d.get('anh') or []
    if not isinstance(ds, list) or not ds:
        loi('Cần ít nhất 1 ảnh')
    return [giai_ma_anh(a) for a in ds[:8]]


def chu_loi(ma, ct):
    if ma == 'sai_so_mat':
        return f'Ảnh phải có đúng 1 khuôn mặt (đang thấy {ct})'
    if ma == 'trung_nguoi':
        return f"Khuôn mặt giống hồ sơ đã có: {ct['ho_ten']}"
    if ma == 'giong_nguoi_khac':
        return f"Khuôn mặt trong ảnh giống {ct['ten']} hơn là {ct['ten2']}"
    return LOI.get(ma, ma)


def them_nhieu(nid, cac_anh):
    bo_qua = []
    for i, img in enumerate(cac_anh, 1):
        ma, ct, _ = dv.danh_ba.them_anh(nid, img)
        if ma:
            bo_qua.append(f'Ảnh {i}: {chu_loi(ma, ct)}')
    return bo_qua


@app.post('/api/nguoi')
def tao_nguoi(d: dict = Body(...), vai=Depends(la_quan_ly)):
    can_san_sang()
    cac = anh_dau_vao(d)
    with dv.khoa:
        bo_qua, nid, dau = [], None, 0
        for i, img in enumerate(cac):              # ảnh đầu tiên đạt yêu cầu dùng để tạo hồ sơ
            ma, ct, nid = dv.danh_ba.tao_nguoi(d.get('ho_so') or {}, img=img)
            if not ma:
                dau = i
                break
            if ma not in ('sai_so_mat', 'mat_nho', 'anh_mo', 'anh_toi', 'anh_choi'):
                loi(chu_loi(ma, ct))
            bo_qua.append(f'Ảnh {i + 1}: {chu_loi(ma, ct)}')
        if nid is None:
            loi('; '.join(bo_qua))
        bo_qua += them_nhieu(nid, cac[dau + 1:])
        dv.quen_mat_dang_theo()
    dv.kho.ghi_thao_tac(vai, f'Đăng ký người #{nid}')
    dv.doi()
    return {'id': nid, 'bo_qua': bo_qua}


@app.post('/api/nguoi/{nid}/anh')
def them_anh(nid: int, d: dict = Body(...), vai=Depends(la_quan_ly)):
    can_san_sang()
    cac = anh_dau_vao(d)
    with dv.khoa:
        bo_qua = them_nhieu(nid, cac)
    dv.kho.ghi_thao_tac(vai, f'Thêm ảnh cho người #{nid}')
    dv.doi()
    return {'bo_qua': bo_qua}


@app.put('/api/nguoi/{nid}')
def sua_nguoi(nid: int, d: dict = Body(...), vai=Depends(la_quan_ly)):
    with dv.khoa:
        e = dv.danh_ba.sua_nguoi(nid, d)
        dv.quen_mat_dang_theo()
    if e:
        loi(LOI.get(e, e))
    dv.kho.ghi_thao_tac(vai, f'Sửa hồ sơ #{nid}')
    dv.doi()
    return {}


@app.delete('/api/nguoi/{nid}')
def xoa_nguoi(nid: int, vai=Depends(la_quan_ly)):
    with dv.khoa:
        dv.danh_ba.xoa_nguoi(nid)
        dv.quen_mat_dang_theo()
    dv.kho.ghi_thao_tac(vai, f'Xóa người #{nid} và toàn bộ ảnh')
    dv.doi()
    return {}


@app.get('/api/anh/{ma}')
def anh_dang_ky(ma: str, vai=Depends(la_quan_ly)):
    p = dv.danh_ba.duong_dan_anh(ma)
    if not ma.isalnum() or not os.path.exists(p):
        loi('Không thấy ảnh', 404)
    return Response(ma_hoa.doc_file(p), media_type='image/jpeg')


@app.get('/api/nguoi/{nid}/lich_su')
def lich_su_nguoi(nid: int, vai=Depends(la_quan_ly)):
    return {'vao': dv.kho.ra_vao_cua(nid), 'ten_loai': agent.TEN_LOAI, 'ten_hanh_dong': agent.HANH_DONG,
            'vu': [{k: v[k] for k in ('id', 'loai', 'tao', 'quyet_dinh')} for v in dv.kho.lich_su_nguoi(nid)]}


@app.get('/api/xung_dot')
def xung_dot(vai=Depends(la_quan_ly)):
    return dv.xung_dot()


@app.get('/api/cai_dat')
def xem_cai_dat(vai=Depends(la_quan_ly)):
    return dv.cai_dat.cong_khai()


@app.put('/api/cai_dat')
def sua_cai_dat(d: dict = Body(...), vai=Depends(la_quan_ly)):
    try:
        dv.cai_dat.sua(d)
    except (TypeError, ValueError):
        loi('Giá trị không hợp lệ')
    dv.kho.ghi_thao_tac(vai, 'Đổi cài đặt')
    dv.doi()
    return {}


@app.post('/api/xoa_anh_su_kien')
def xoa_het_anh(vai=Depends(la_quan_ly)):
    so = dv.kho.don_anh(0)
    dv.kho.ghi_thao_tac(vai, f'Xóa ảnh khuôn mặt của {so} vụ việc')
    dv.doi()
    return {'so': so}


@app.get('/api/thao_tac')
def thao_tac(vai=Depends(la_quan_ly)):
    return dv.kho.ds_thao_tac()


@app.websocket('/ws')
async def ws(s: WebSocket):
    nguon = s.headers.get('origin', '')
    if not vai_cua(s.cookies.get('phien')) or nguon.split('//')[-1] != s.headers.get('host'):
        await s.close(1008)
        return
    await s.accept()
    cu = -1
    try:
        while vai_cua(s.cookies.get('phien')):
            if dv.phien_ban != cu:
                cu = dv.phien_ban
                await s.send_json({'phien_ban': cu})
            await asyncio.sleep(1)
        await s.close()
    except Exception:
        pass


app.mount('/', StaticFiles(directory=THU_MUC_WEB, html=True), name='web')
