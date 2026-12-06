"""Máy chủ web FastAPI: API, WebSocket, phục vụ trang tĩnh. Quyền được kiểm tra ở đây, không dựa vào giao diện."""
import asyncio
import contextlib
import json
import logging
import re
import secrets
import threading
import time
from datetime import datetime
from typing import Optional, Union
from urllib.parse import quote, urlsplit

import mimetypes

from fastapi import Depends, FastAPI, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import camera_gia, sao_luu
from .bao_mat import VAI_TRO, QuanLyPhien
from .cau_hinh import THU_MUC_WEB, CauHinh
from .csdl import CoSoDuLieu, CsdlBan
from .dich_vu import GOC_CHUP, DichVu, LoiNghiepVu
from .ma_hoa import BoMaHoa, LoiGiaiMa
from .nhan_dien import BoNhanDien, LoiMoHinh
from .xu_ly_nen import BoQua, HangDoiMoiNhat
from .thoi_gian_thuc import TramPhat

log = logging.getLogger('facegreet.may_chu')
# Windows đôi khi khai báo sai kiểu file .js/.css trong registry -> trình duyệt từ chối chạy module
mimetypes.add_type('text/javascript', '.js')
mimetypes.add_type('text/javascript', '.mjs')
mimetypes.add_type('application/wasm', '.wasm')
mimetypes.add_type('text/css', '.css')
mimetypes.add_type('font/woff2', '.woff2')
mimetypes.add_type('image/svg+xml', '.svg')
PHIEN_BAN = '2.0.0'
COOKIE = 'fg_phien'
# Ứng dụng một trang: mọi đường dẫn màn hình trả cùng index.html, trình duyệt tự dựng màn hình.
# Quyền vẫn kiểm ở máy chủ: chưa đăng nhập thì chuyển tới /dang-nhap, sai vai trò thì mã 403 (trang hiện báo lỗi).
TUYEN_SPA = [(re.compile(r'^/$'), None), (re.compile(r'^/dang-nhap$'), None),
             (re.compile(r'^/cong$'), ('quan_tri', 'bao_ve')),
             (re.compile(r'^/quan-tri(?:/(?:tong-quan|nhan-vien|nhat-ky|cai-dat|sao-luu|danh-gia))?$'), ('quan_tri',))]
DUONG_CU = {'/index.html': '/', '/dang-nhap.html': '/dang-nhap', '/cong.html': '/cong', '/quan-tri.html': '/quan-tri'}


THU_MUC_KET_QUA = THU_MUC_WEB.parent / 'danh_gia' / 'ket_qua'
PHAN_DANH_GIA = ('nhan_dien', 'ben_vung', 'khung_bam_truoc', 'khung_bam_sau', 'chong_gia_mao', 'bat_thuong')


def doc_ket_qua_danh_gia():
    ra = {}
    for ten in PHAN_DANH_GIA:
        f = THU_MUC_KET_QUA / f'{ten}.json'
        try:
            ra[ten] = json.loads(f.read_text(encoding='utf-8'))
        except FileNotFoundError:
            ra[ten] = None
        except (OSError, ValueError) as e:
            log.error('Không đọc được %s: %s', f, e)
            ra[ten] = {'loi': f'File {f.name} bị hỏng, chạy lại lệnh đo để tạo lại.'}
    return ra


class Loi(Exception):
    def __init__(self, thong_bao, ma=400, them=None):
        self.thong_bao, self.ma, self.them = thong_bao, ma, them or {}


class VaoDangNhap(BaseModel):
    model_config = ConfigDict(extra='forbid')
    ten_dang_nhap: str = Field(min_length=1, max_length=64)
    mat_khau: str = Field(min_length=1, max_length=256)


class VaoNhanVien(BaseModel):
    model_config = ConfigDict(extra='forbid')
    ma_nv: str = Field(max_length=20)
    ho_ten: str = Field(max_length=80)
    danh_xung: str = Field(default='', max_length=20)
    phong_ban: str = Field(default='', max_length=60)
    dang_hoat_dong: bool = True


class SuaNhanVien(BaseModel):
    model_config = ConfigDict(extra='forbid')
    ma_nv: Optional[str] = Field(default=None, max_length=20)
    ho_ten: Optional[str] = Field(default=None, max_length=80)
    danh_xung: Optional[str] = Field(default=None, max_length=20)
    phong_ban: Optional[str] = Field(default=None, max_length=60)
    dang_hoat_dong: Optional[bool] = None


class SuaCaiDat(BaseModel):
    model_config = ConfigDict(extra='forbid')
    nguong_nhan_dien: Optional[Union[StrictInt, StrictFloat]] = None
    nguong_that: Optional[Union[StrictInt, StrictFloat]] = None
    so_khung_xac_nhan: Optional[Union[StrictInt, StrictFloat]] = None
    phut_chong_lap: Optional[Union[StrictInt, StrictFloat]] = None
    ngay_giu_anh_nguoi_la: Optional[Union[StrictInt, StrictFloat]] = None
    nguong_tu_mo_cua: Optional[Union[StrictInt, StrictFloat]] = None
    giay_lang_vang: Optional[Union[StrictInt, StrictFloat]] = None
    giay_di_kem: Optional[Union[StrictInt, StrictFloat]] = None


MA_MAY = r'^[A-Za-z0-9_-]{1,40}$'


class VaoVet(BaseModel):
    model_config = ConfigDict(extra='forbid')
    may: str = Field(pattern=MA_MAY)
    vet: list[StrictInt] = Field(max_length=20)


class VaoNhapMa(BaseModel):
    model_config = ConfigDict(extra='forbid')
    may: str = Field(pattern=MA_MAY)
    ma_nv: str = Field(min_length=1, max_length=20)


class VaoGoiBaoVe(BaseModel):
    model_config = ConfigDict(extra='forbid')
    may: str = Field(pattern=MA_MAY)


TEN_TRUONG = {'ten_dang_nhap': 'Tên đăng nhập', 'mat_khau': 'Mật khẩu', 'ma_nv': 'Mã nhân viên', 'ho_ten': 'Họ tên',
              'danh_xung': 'Danh xưng', 'phong_ban': 'Phòng ban', 'dang_hoat_dong': 'Trạng thái hoạt động',
              'nguong_nhan_dien': 'Ngưỡng nhận diện', 'nguong_that': 'Ngưỡng người thật',
              'so_khung_xac_nhan': 'Số khung xác nhận', 'phut_chong_lap': 'Số phút chống lặp',
              'ngay_giu_anh_nguoi_la': 'Số ngày giữ ảnh', 'trang': 'Trang', 'may': 'Mã máy cổng',
              'nguong_tu_mo_cua': 'Ngưỡng tự mở cửa', 'giay_lang_vang': 'Số giây lảng vảng',
              'giay_di_kem': 'Số giây xét đi kèm', 'vet': 'Danh sách vết mặt'}


def _dich_loi_kiem_tra(loi):
    cau = []
    for e in loi.errors():
        vi_tri = [str(x) for x in e.get('loc', ()) if x not in ('body', 'query', 'path')]
        truong = TEN_TRUONG.get(vi_tri[-1], vi_tri[-1]) if vi_tri else 'Dữ liệu'
        kieu = e.get('type', '')
        if kieu == 'missing':
            cau.append(f'Thiếu {truong.lower()}.')
        elif kieu == 'extra_forbidden':
            cau.append(f'Trường "{vi_tri[-1]}" không được phép.')
        elif kieu in ('string_too_long',):
            cau.append(f'{truong} quá dài (tối đa {e["ctx"]["max_length"]} ký tự).')
        elif kieu in ('string_too_short',):
            cau.append(f'{truong} không được để trống.')
        elif kieu.startswith(('int', 'float')):
            cau.append(f'{truong} phải là số.')
        elif kieu.startswith('bool'):
            cau.append(f'{truong} phải là đúng hoặc sai.')
        elif kieu.startswith('string'):
            cau.append(f'{truong} phải là chữ.')
        elif kieu == 'json_invalid':
            cau.append('Dữ liệu gửi lên không phải JSON hợp lệ.')
        elif kieu in ('model_attributes_type', 'dict_type'):
            cau.append('Dữ liệu gửi lên phải là một đối tượng JSON.')
        elif kieu == 'string_pattern_mismatch':
            cau.append(f'{truong} chỉ gồm chữ, số, dấu - và _ (tối đa 40 ký tự).')
        elif kieu == 'too_long':
            cau.append(f'{truong} có quá nhiều phần tử.')
        elif kieu == 'list_type':
            cau.append(f'{truong} phải là một danh sách.')
        elif kieu == 'literal_error':
            cau.append(f'{truong} không hợp lệ.')
        else:
            cau.append(f'{truong} không hợp lệ.')
    return ' '.join(dict.fromkeys(cau)) or 'Dữ liệu gửi lên không hợp lệ.'


def tao_ung_dung(ch: CauHinh = None, nap_mo_hinh=True):
    ch = ch or CauHinh()
    csdl = CoSoDuLieu(ch.file_csdl, ch.giay_cho_csdl)
    csdl.migrate()
    bo_ma_hoa = BoMaHoa(ch.file_khoa)
    bo_nhan_dien = BoNhanDien(ch.thu_muc_mo_hinh)
    tram = TramPhat()
    dv = DichVu(ch, csdl, bo_ma_hoa, bo_nhan_dien, tram)
    dv.nap_lai()
    phien = QuanLyPhien(csdl, ch)
    hang_doi = HangDoiMoiNhat()
    dung = threading.Event()

    def viec_dinh_ky():
        while True:
            try:
                dv.don_anh_nguoi_la()
            except Exception:
                log.exception('Lỗi khi dọn ảnh người lạ')
            if dung.wait(3600):
                return

    @contextlib.asynccontextmanager
    async def vong_doi(app):
        tram.gan_vong_lap(asyncio.get_running_loop())
        if nap_mo_hinh:
            threading.Thread(target=bo_nhan_dien.nap, name='nap-mo-hinh', daemon=True).start()
        threading.Thread(target=viec_dinh_ky, name='dinh-ky', daemon=True).start()
        yield
        dung.set()
        hang_doi.dung()

    app = FastAPI(title='FaceGreet', version=PHIEN_BAN, lifespan=vong_doi, docs_url=None, redoc_url=None,
                  openapi_url='/api/openapi.json')
    app.state.ch, app.state.csdl, app.state.dv, app.state.phien = ch, csdl, dv, phien
    app.state.nhan_dien, app.state.ma_hoa, app.state.tram = bo_nhan_dien, bo_ma_hoa, tram
    app.state.hang_doi = hang_doi

    # ---------------- lỗi -> JSON tiếng Việt ----------------
    def tra_loi(ma, thong_bao, **them):
        return JSONResponse({'loi': thong_bao, **them}, status_code=ma)

    @app.exception_handler(Loi)
    async def _loi(request, e):
        return tra_loi(e.ma, e.thong_bao, **e.them)

    @app.exception_handler(LoiNghiepVu)
    async def _loi_nv(request, e):
        return tra_loi(e.ma, e.thong_bao)

    @app.exception_handler(CsdlBan)
    async def _ban(request, e):
        return tra_loi(503, 'Cơ sở dữ liệu đang bận (bị chương trình khác khóa). Thử lại sau vài giây.')

    @app.exception_handler(LoiMoHinh)
    async def _mo_hinh(request, e):
        return tra_loi(503, str(e), mo_hinh=bo_nhan_dien.trang_thai)

    @app.exception_handler(LoiGiaiMa)
    async def _giai_ma(request, e):
        log.error('Lỗi giải mã: %s', e)
        return tra_loi(500, 'Không đọc được dữ liệu khuôn mặt: khóa mã hóa không khớp với dữ liệu. '
                            'Kiểm tra file du_lieu/khoa_ma_hoa.key.')

    @app.exception_handler(RequestValidationError)
    async def _kiem_tra(request, e):
        return tra_loi(422, _dich_loi_kiem_tra(e))

    @app.exception_handler(StarletteHTTPException)
    async def _http(request, e):
        if e.status_code == 404:
            duong = request.url.path
            cuoi = duong.rsplit('/', 1)[-1]
            if duong.startswith('/api/') or ('.' in cuoi and not cuoi.endswith('.html')):
                return tra_loi(404, 'Không tìm thấy địa chỉ này.')    # file tĩnh, API: trả JSON
            # địa chỉ trang không có: trả khung ứng dụng với mã 404, trang tự hiện thông báo không tìm thấy
            return FileResponse(THU_MUC_WEB / 'index.html', status_code=404)
        if e.status_code == 405:
            return tra_loi(405, 'Phương thức không được hỗ trợ cho địa chỉ này.')
        return tra_loi(e.status_code, str(e.detail))

    @app.exception_handler(Exception)
    async def _khac(request, e):
        log.exception('Lỗi không lường trước ở %s %s', request.method, request.url.path)
        return tra_loi(500, 'Lỗi máy chủ không lường trước. Chi tiết đã ghi vào du_lieu/log/facegreet.log.')

    # ---------------- lớp bảo vệ chung ----------------
    @app.middleware('http')
    async def bao_ve(request: Request, call_next):
        duong = request.url.path
        if request.method not in ('GET', 'HEAD', 'OPTIONS'):
            nguon = request.headers.get('origin')
            if nguon and urlsplit(nguon).netloc != request.headers.get('host'):
                return tra_loi(403, 'Yêu cầu bị chặn: gửi từ trang web khác (sai nguồn).')
        try:
            r = await call_next(request)
        except CsdlBan:
            r = tra_loi(503, 'Cơ sở dữ liệu đang bận (bị chương trình khác khóa). Thử lại sau vài giây.')
        if duong.startswith(('/api/', '/js/', '/css/', '/views/')) or '.' not in duong.rsplit('/', 1)[-1] or duong.endswith('.html'):
            r.headers['Cache-Control'] = 'no-store'
        r.headers['X-Content-Type-Options'] = 'nosniff'
        r.headers['X-Frame-Options'] = 'DENY'
        r.headers['Referrer-Policy'] = 'same-origin'
        r.headers['Permissions-Policy'] = 'camera=(self), microphone=(), geolocation=()'
        r.headers['Content-Security-Policy'] = (
            "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'self'; "
            "script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; "
            "frame-ancestors 'none'; form-action 'self'")
        return r

    async def doc_than(request: Request, toi_da: int, mo_ta: str):
        khai = request.headers.get('content-length')
        if khai and khai.isdigit() and int(khai) > toi_da:
            raise Loi(f'{mo_ta} quá lớn ({int(khai) // 1024} KB). Tối đa {toi_da // 1024} KB.', 413)
        buf = bytearray()
        async for khoi in request.stream():
            buf += khoi
            if len(buf) > toi_da:
                raise Loi(f'{mo_ta} quá lớn. Tối đa {toi_da // 1024} KB.', 413)
        return bytes(buf)

    # ---------------- phiên và quyền ----------------
    def nguoi_dung(request: Request):
        nd = phien.doc_phien(request.cookies.get(COOKIE))
        if nd is None:
            raise Loi('Chưa đăng nhập hoặc phiên đã hết hạn. Hãy đăng nhập lại.', 401)
        if request.method not in ('GET', 'HEAD', 'OPTIONS'):
            if not secrets.compare_digest(request.headers.get('x-csrf-token', ''), nd['csrf']):
                raise Loi('Thiếu hoặc sai mã chống giả mạo yêu cầu (CSRF). Tải lại trang rồi thử lại.', 403)
        return nd

    def can_vai(*vai):
        def kiem(nd=Depends(nguoi_dung)):
            if nd['vai_tro'] not in vai:
                ten = ' hoặc '.join(VAI_TRO[v].lower() for v in vai)
                raise Loi(f'Việc này cần tài khoản {ten}. Đăng xuất rồi đăng nhập bằng tài khoản {ten}.', 403)
            return nd
        return kiem

    quan_tri = can_vai('quan_tri')
    ca_hai = can_vai('quan_tri', 'bao_ve')

    # ---------------- công khai ----------------
    @app.get('/api/suc_khoe')
    def suc_khoe():
        return {'trang_thai': 'ok', 'phien_ban': PHIEN_BAN, 'camera_gia': ch.camera_gia,
                'mo_hinh': {'trang_thai': bo_nhan_dien.trang_thai, 'loi': bo_nhan_dien.loi}}

    @app.post('/api/dang_nhap')
    def dang_nhap(vao: VaoDangNhap, request: Request, response: Response):
        ip = request.client.host if request.client else '?'
        ten = vao.ten_dang_nhap.strip()
        con = phien.giay_con_bi_khoa(ten, ip)
        if con:
            raise Loi(f'Đăng nhập sai quá {ch.so_lan_sai_toi_da} lần. Thử lại sau {max(1, round(con / 60))} phút.',
                      429, {'giay_cho': con})
        kq = phien.dang_nhap(ten, vao.mat_khau)
        if kq is None:
            phien.ghi_sai(ten, ip)
            log.warning('Đăng nhập sai: %s từ %s', ten, ip)
            raise Loi('Sai tên đăng nhập hoặc mật khẩu.', 401)
        ma, nd = kq
        phien.xoa_sai(ten)
        response.set_cookie(COOKIE, ma, httponly=True, samesite='strict', max_age=ch.phut_phien * 60, path='/')
        log.info('Đăng nhập: %s (%s)', nd['ten_dang_nhap'], nd['vai_tro'])
        return nd

    @app.post('/api/dang_xuat')
    def dang_xuat(request: Request, response: Response, nd=Depends(nguoi_dung)):
        phien.dang_xuat(request.cookies.get(COOKIE))
        response.delete_cookie(COOKIE, path='/')
        return {'ok': True}

    @app.get('/api/phien/kiem_tra')
    def kiem_tra_phien(request: Request):
        """Công khai: cho trang đăng nhập biết đã đăng nhập chưa mà không sinh lỗi 401."""
        return {'phien': phien.doc_phien(request.cookies.get(COOKIE))}

    # ---------------- cổng ----------------
    def kiem_may(may):
        if not (1 <= len(may) <= 40) or not all(c.isalnum() or c in '-_' for c in may):
            raise Loi('Mã máy cổng chỉ gồm chữ, số, dấu - và _ (tối đa 40 ký tự).', 422)

    @app.post('/api/cong/nhan_dien')
    async def nhan_dien(request: Request, may: str = 'cong-chinh', vet: int = Query(ge=0, le=2 ** 31), nd=Depends(ca_hai)):
        """Luồng nhận diện: nhận ẢNH MẶT ĐÃ CẮT của một vết, trả tên và độ tin cậy cho vết đó."""
        kiem_may(may)
        du_lieu = await doc_than(request, ch.khung_toi_da_kb * 1024, 'Ảnh mặt')
        tuong_lai = hang_doi.gui(f'{nd["ten_dang_nhap"]}:{may}', dv.nhan_dien_vet,
                                 f'{nd["ten_dang_nhap"]}:{may}', vet, du_lieu)
        try:
            return await asyncio.wrap_future(tuong_lai)
        except BoQua:
            return {'vet': vet, 'trang_thai': 'bo_qua'}

    @app.post('/api/cong/vet')
    def bao_vet(vao: VaoVet, nd=Depends(ca_hai)):
        return dv.cap_nhat_vet(f'{nd["ten_dang_nhap"]}:{vao.may}', vao.vet)

    @app.post('/api/cong/nhap_ma', status_code=201)
    def nhap_ma(vao: VaoNhapMa, nd=Depends(ca_hai)):
        return dv.nhap_ma_nhan_vien(f'{nd["ten_dang_nhap"]}:{vao.may}', vao.ma_nv)

    @app.post('/api/cong/goi_bao_ve', status_code=201)
    def goi_bao_ve(vao: VaoGoiBaoVe, nd=Depends(ca_hai)):
        return dv.goi_bao_ve(f'{nd["ten_dang_nhap"]}:{vao.may}')

    # ---------------- yêu cầu mở cửa và cảnh báo ----------------
    @app.get('/api/yeu_cau')
    def ds_yeu_cau(trang_thai: str = 'cho_xu_ly', nd=Depends(ca_hai)):
        return dv.ds_yeu_cau(trang_thai)

    @app.get('/api/yeu_cau/{yid}/anh')
    def anh_yeu_cau(yid: int, nd=Depends(ca_hai)):
        return Response(dv.anh_yeu_cau(yid), media_type='image/jpeg', headers={'Cache-Control': 'private, no-store'})

    @app.post('/api/yeu_cau/{yid}/{hanh_dong}')
    def xu_ly_yeu_cau(yid: int, hanh_dong: str, nd=Depends(ca_hai)):
        if hanh_dong not in ('mo_cua', 'tu_choi', 'da_xu_ly'):
            raise Loi('Hành động không hợp lệ (mo_cua, tu_choi hoặc da_xu_ly).', 404)
        return dv.xu_ly_yeu_cau(yid, hanh_dong, nd['ten_dang_nhap'])

    @app.get('/api/cong/trang_thai')
    def trang_thai_cong(nd=Depends(ca_hai)):
        return {'cong': dv.trang_thai_cong(), 'mo_hinh': {'trang_thai': bo_nhan_dien.trang_thai, 'loi': bo_nhan_dien.loi}}

    # ---------------- người lạ ----------------
    @app.get('/api/nguoi_la')
    def danh_sach_nguoi_la(trang_thai: str = 'cho_duyet', nd=Depends(ca_hai)):
        return dv.hang_cho(trang_thai)

    @app.get('/api/nguoi_la/{nid}/anh')
    def anh_nguoi_la(nid: int, nd=Depends(ca_hai)):
        return Response(dv.anh_nguoi_la(nid), media_type='image/jpeg', headers={'Cache-Control': 'private, no-store'})

    @app.post('/api/nguoi_la/{nid}/cho_vao')
    def cho_vao(nid: int, nd=Depends(ca_hai)):
        return dv.xu_ly_nguoi_la(nid, 'cho_vao', nd['ten_dang_nhap'])

    @app.post('/api/nguoi_la/{nid}/tu_choi')
    def tu_choi(nid: int, nd=Depends(ca_hai)):
        return dv.xu_ly_nguoi_la(nid, 'tu_choi', nd['ten_dang_nhap'])

    @app.post('/api/nguoi_la/{nid}/dang_ky', status_code=201)
    def dang_ky_nguoi_la(nid: int, vao: VaoNhanVien, nd=Depends(quan_tri)):
        return dv.dang_ky_tu_nguoi_la(nid, vao.model_dump(), nd['ten_dang_nhap'])

    # ---------------- nhân viên ----------------
    @app.get('/api/nhan_vien')
    def ds_nhan_vien(tim: str = '', nd=Depends(quan_tri)):
        return {'muc': dv.danh_sach_nhan_vien(tim[:80]), 'goc': GOC_CHUP}

    @app.post('/api/nhan_vien', status_code=201)
    def tao_nv(vao: VaoNhanVien, nd=Depends(quan_tri)):
        return dv.tao_nhan_vien(vao.model_dump())

    @app.patch('/api/nhan_vien/{nid}')
    def sua_nv(nid: int, vao: SuaNhanVien, nd=Depends(quan_tri)):
        return dv.sua_nhan_vien(nid, vao.model_dump(exclude_none=True))

    @app.delete('/api/nhan_vien/{nid}')
    def xoa_nv(nid: int, nd=Depends(quan_tri)):
        return dv.xoa_nhan_vien(nid)

    @app.get('/api/nhan_vien/{nid}/anh')
    def anh_nv(nid: int, nd=Depends(quan_tri)):
        return Response(dv.anh_nhan_vien(nid), media_type='image/jpeg', headers={'Cache-Control': 'private, no-store'})

    @app.put('/api/nhan_vien/{nid}/khuon_mat/{goc}')
    async def them_mat(nid: int, goc: str, request: Request, nd=Depends(quan_tri)):
        du_lieu = await doc_than(request, ch.khung_toi_da_kb * 1024, 'Ảnh chụp')
        return await asyncio.to_thread(dv.them_khuon_mat, nid, goc, du_lieu)

    @app.delete('/api/nhan_vien/{nid}/khuon_mat/{goc}')
    def xoa_mat(nid: int, goc: str, nd=Depends(quan_tri)):
        return dv.xoa_khuon_mat(nid, goc)

    @app.delete('/api/du_lieu_demo')
    def xoa_demo(nd=Depends(quan_tri)):
        return {'da_xoa': dv.xoa_du_lieu_demo()}

    # ---------------- nhật ký, thống kê ----------------
    @app.get('/api/ra_vao')
    def ra_vao(tu: str = '', den: str = '', loai: str = '', tim: str = '', trang: int = Query(1, ge=1, le=100000),
               nd=Depends(quan_tri)):
        return dv.nhat_ky(tu, den, loai, tim[:80], trang)

    @app.get('/api/ra_vao.csv')
    def ra_vao_csv(tu: str = '', den: str = '', loai: str = '', tim: str = '', nd=Depends(quan_tri)):
        noi_dung = dv.xuat_csv(tu, den, loai, tim[:80])
        ten = f'nhat_ky_ra_vao_{datetime.now().strftime("%Y%m%d_%H%M")}.csv'
        return Response(noi_dung.encode('utf-8'), media_type='text/csv; charset=utf-8',
                        headers={'Content-Disposition': f'attachment; filename="{ten}"'})

    @app.get('/api/thong_ke')
    def thong_ke(nd=Depends(quan_tri)):
        return dv.thong_ke()

    @app.get('/api/danh_gia')
    def danh_gia(nd=Depends(quan_tri)):
        """Số đo chất lượng do các lệnh trong danh_gia/ ghi ra (không tính lại ở đây, không có số mặc định)."""
        return doc_ket_qua_danh_gia()

    # ---------------- cài đặt ----------------
    @app.get('/api/cai_dat')
    def lay_cai_dat(nd=Depends(quan_tri)):
        return {'muc': dv.mo_ta_cai_dat()}

    @app.patch('/api/cai_dat')
    def sua_cai_dat(vao: SuaCaiDat, nd=Depends(quan_tri)):
        moi = vao.model_dump(exclude_none=True)
        if not moi:
            raise Loi('Không có cài đặt nào để lưu.', 422)
        dv.sua_cai_dat(moi)
        log.info('%s đổi cài đặt: %s', nd['ten_dang_nhap'], moi)
        return {'muc': dv.mo_ta_cai_dat()}

    # ---------------- sao lưu ----------------
    @app.get('/api/sao_luu')
    def tai_sao_luu(nd=Depends(quan_tri)):
        ten, du_lieu, _ = sao_luu.tao_sao_luu(csdl, bo_ma_hoa)
        return Response(du_lieu, media_type='application/zip',
                        headers={'Content-Disposition': f'attachment; filename="{ten}"'})

    @app.post('/api/khoi_phuc')
    async def khoi_phuc(request: Request, nd=Depends(quan_tri)):
        du_lieu = await doc_than(request, ch.sao_luu_toi_da_mb * 1024 * 1024, 'File sao lưu')
        kq = await asyncio.to_thread(sao_luu.khoi_phuc, csdl, bo_ma_hoa, du_lieu, ch.thu_muc_sao_luu_tu_dong)
        dv.nap_lai()
        log.info('%s đã khôi phục dữ liệu', nd['ten_dang_nhap'])
        tram.phat('khoi_phuc', {})
        return kq

    # ---------------- camera giả ----------------
    @app.get('/api/camera_gia')
    def ds_canh(nd=Depends(ca_hai)):
        return {'bat_buoc': ch.camera_gia, 'canh': camera_gia.danh_sach_canh()}

    @app.get('/api/camera_gia/anh/{ten}')
    def anh_mau(ten: str, nd=Depends(ca_hai)):
        """Ảnh nhân vật DEMO (mặt tổng hợp, nền trong suốt) để trình duyệt tự dựng video camera giả."""
        try:
            png = camera_gia.anh_nhan_vat_png(ten)
        except KeyError:
            raise Loi('Không có ảnh mẫu này.', 404)
        return Response(png, media_type='image/png', headers={'Cache-Control': 'private, max-age=3600'})

    # ---------------- WebSocket ----------------
    @app.websocket('/ws')
    async def ws(websocket: WebSocket):
        nguon = websocket.headers.get('origin')
        if nguon and urlsplit(nguon).netloc != websocket.headers.get('host'):
            await websocket.close(code=4403)
            return
        nd = await asyncio.to_thread(phien.doc_phien, websocket.cookies.get(COOKIE))
        if nd is None:
            await websocket.close(code=4401)
            return
        await websocket.accept()
        tram.gan_vong_lap(asyncio.get_running_loop())
        await tram.them(websocket)
        try:
            await websocket.send_json({'loai': 'xin_chao', 'du_lieu': {'luc': time.time()}})
            while True:
                tin = await websocket.receive_text()
                if tin == 'ping':
                    await websocket.send_text('pong')
        except WebSocketDisconnect:
            pass
        finally:
            tram.bot(websocket)

    # ---------------- trang tĩnh ----------------
    @app.get('/{duong:path}', include_in_schema=False)
    def trang(duong: str, request: Request):
        p = '/' + duong
        if p.startswith('/api/'):
            raise StarletteHTTPException(404)
        if p in DUONG_CU:
            q = request.url.query
            return RedirectResponse(DUONG_CU[p] + ('?' + q if q else ''), status_code=301)
        for mau, vai in TUYEN_SPA:
            if mau.match(p):
                if vai:
                    nd = phien.doc_phien(request.cookies.get(COOKIE))
                    if nd is None:
                        return RedirectResponse('/dang-nhap?tiep=' + quote(p), status_code=303)
                    if nd['vai_tro'] not in vai:
                        return FileResponse(THU_MUC_WEB / 'index.html', status_code=403)
                return FileResponse(THU_MUC_WEB / 'index.html')
        file = (THU_MUC_WEB / p.lstrip('/')).resolve()
        if THU_MUC_WEB.resolve() not in file.parents or not file.is_file():
            raise StarletteHTTPException(404)
        return FileResponse(file)

    return app
