"""Nối nhận diện + theo dõi + agent + kho dữ liệu. Đây là "bộ não" của hệ thống."""
import base64
import datetime as dt
import os
import threading
import time

import cv2
import numpy as np

from . import agent, face_core, ma_hoa
from .cau_hinh import CaiDat
from .kho import Kho, iso, bay_gio
from .theo_doi import BoTheoDoi, bo_phieu

MAT_NHO = 60          # mặt hẹp hơn (điểm ảnh) -> mời lại gần
DO_NET_THAP = 0.04    # quá mờ -> không tính phiếu
CUA_MO_GIAY = 6
TIEN_TO_VE = 'VE:'
# Vụ việc không gắn với một người nào
KHONG_NGUOI = ('mat_camera', 'pha_cua', 'chay', 'mat_cam_bien')
# Tắt: người lạ do bảo vệ tại cổng tự xử lý, không tạo vụ việc và không lưu ảnh của họ.
LUU_VU_VIEC = False
# Những vụ việc mà đối tượng có thể là người chưa đăng ký (cần nhớ khuôn mặt)
VE_NGUOI_LA = ('nguoi_la', 'gia_mao', 'di_kem', 'lang_vang')


def jpg(img, chat=85):
    return cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, chat])[1].tobytes()


def lam_mo(frame, giu, tat_ca):
    """Làm mờ mọi khuôn mặt trừ mặt `giu` (bảo vệ quyền riêng tư người đứng gần)."""
    anh = frame.copy()
    H, W = anh.shape[:2]
    for b in tat_ca:
        if b == giu:
            continue
        x, y, w, h = [int(i) for i in b]
        x1, y1 = max(0, x - w // 4), max(0, y - h // 4)
        x2, y2 = min(W, x + w + w // 4), min(H, y + h + h // 4)
        if x2 > x1 and y2 > y1:
            nho = cv2.resize(anh[y1:y2, x1:x2], (6, 6))
            anh[y1:y2, x1:x2] = cv2.resize(nho, (x2 - x1, y2 - y1), interpolation=cv2.INTER_LINEAR)
    return anh


class Diem:
    """Trạng thái đang chạy của một điểm ra vào."""

    def __init__(self):
        self.theo_doi = BoTheoDoi()
        self.khoa_nhanh = threading.Lock()   # chỉ giữ rất ngắn: tìm mặt và ghép vết
        self.co_viec = threading.Event()     # có khung hình mới cho luồng nhận diện
        self.cho_xu_ly = None
        self.luong = None
        self.luc_khung_cuoi = None     # để phát hiện mất camera
        self.truc_tiep = None          # khung hình mới nhất, chỉ giữ trong bộ nhớ, không lưu ra đĩa
        self.cua_mo_den = 0
        self.ve = None                 # (hết hiệu lực lúc, vé) vừa quét được


class DichVu:
    def __init__(self, thu_muc):
        os.makedirs(thu_muc, exist_ok=True)
        ma_hoa.khoi_tao(thu_muc)
        self.cai_dat = CaiDat(thu_muc)
        self.danh_ba = face_core.DanhBa(os.path.join(thu_muc, 'danh_ba.db'), os.path.join(thu_muc, 'anh_dang_ky'))
        self.kho = Kho(os.path.join(thu_muc, 'vu_viec.db'), os.path.join(thu_muc, 'anh_su_kien'))
        if self.danh_ba.vua_doi:                  # vector người lạ lưu trong vụ việc là của model cũ, không so được nữa
            self.kho._chay('UPDATE vu_viec SET vec = NULL')
        self.khoa = threading.RLock()
        self.diem = {1: Diem()}      # một cổng duy nhất
        self.san_sang = False
        self.khan_cap = False
        self.phien_ban = 0             # tăng mỗi khi dữ liệu đổi -> trang web tải lại
        self.tam_dung_den = 0          # đang đăng ký người -> cổng tạm ngừng nhận diện
        self._qr = cv2.QRCodeDetector()

    def doi(self):
        self.phien_ban += 1

    def quen_mat_dang_theo(self):
        for d in self.diem.values():
            d.theo_doi = BoTheoDoi()

    def ten_diem(self, so):
        return self.cai_dat.d['ten_nha_may']

    # ================= CỬA (mô phỏng) =================
    def cua_mo(self, so):
        return self.khan_cap or time.time() < self.diem[so].cua_mo_den

    def mo_cua(self, so, giay=CUA_MO_GIAY):
        self.diem[so].cua_mo_den = max(self.diem[so].cua_mo_den, time.time() + giay)

    # ================= NHẬN DIỆN =================
    def duoc_vao(self, loai_nguoi, so):
        """Chỉ có một cổng: mọi người đã đăng ký và còn hiệu lực đều được vào."""
        return True

    def _loai(self, kl, so):
        n = self.danh_ba.nguoi.get(kl['nguoi_id'])
        loai = agent.loai_cua(n, kl['gia_mao'])
        if loai == 'hop_le' and not self.duoc_vao(n['loai'], so):
            loai = 'sai_khu'
        return n, loai

    def xu_ly_khung(self, frame, so=1):
        """Một khung hình từ một điểm ra vào. Chạy NHANH: chỉ tìm vị trí mặt (ô vuông bám theo mặt) và trả về
        kết luận đã có. Việc nặng (nhận ra là ai) chạy ở luồng riêng, xong thì khung sau tự hiện tên."""
        t0 = time.time()
        diem = self.diem[so]
        diem.luc_khung_cuoi = t0
        with diem.khoa_nhanh:
            mats = sorted(face_core.tim_mat_nhanh(frame), key=lambda m: -m['box'][2])[:5]
            vets = diem.theo_doi.cap_nhat([tuple(int(i) for i in m['box']) for m in mats], t0)
            diem.cho_xu_ly = (frame, mats, vets)
            diem.co_viec.set()
            ket_qua = [self._ket_qua(v, so) for v in vets]
            diem.truc_tiep = (t0, frame, ket_qua)
        if not diem.luong:
            diem.luong = threading.Thread(target=self._vong_nhan_dien, args=(so,), daemon=True)
            diem.luong.start()
        return ket_qua

    def _vong_nhan_dien(self, so):
        """Luồng nền của một điểm: lấy khung hình mới nhất, nhận ra từng mặt, quyết định chào / mở cửa."""
        diem = self.diem[so]
        while True:
            diem.co_viec.wait()
            diem.co_viec.clear()
            frame, mats, vets = diem.cho_xu_ly
            try:
                with self.khoa:
                    self.nhan_ra(frame, mats, vets, so)
            except Exception as e:
                print('Lỗi nhận diện:', e)

    def nhan_ra(self, frame, mats, vets, so):
        t0 = time.time()
        cd, diem = self.cai_dat.d, self.diem[so]
        self._quet_ve(frame, so)
        for m, v in zip(mats, vets):
            if v.ket_luan is not None and t0 - v.luc_xem < 2.0 and v.lech == 0:
                continue                                   # đã biết là ai, 2 giây mới kiểm tra lại
            if v.box[2] < MAT_NHO:
                continue
            mat = self._cat_mat(frame, m)
            if mat is None or face_core.chat_luong(mat['face'], mat['diem'] or m['diem'])['do_net'] < DO_NET_THAP:
                self.kho.dem('khung_kem')
                continue
            v.luc_xem = t0
            that = face_core.diem_mat_that(frame, v.box) if cd['chong_gia_mao'] else None
            nid, kc, vec = self.danh_ba.phan_tich(mat['face'])
            n = self.danh_ba.nguoi.get(nid) if nid is not None and kc < face_core.NGUONG else None
            # đếm cảnh báo "nếu báo ngay từng khung" để so với số vụ việc thật sự tạo ra
            if agent.loai_cua(n, that is not None and that < 0.5) != 'hop_le':
                self.kho.dem('khung_bat_thuong')
            if bo_phieu(v, nid, kc, vec, that, face_core.NGUONG, cd['so_khung'], cd['vung_nghi_ngo']) == 'moi':
                v.ket_luan['face'] = mat['face']
        self._quyet_dinh(frame, vets, so, time.time())
        self.kho.dem('ms_khung', (time.time() - t0) * 1000)
        self.kho.dem('so_khung_xl')

    def _quet_ve(self, frame, so):
        """Tìm mã QR vé khách trong khung hình."""
        if not self.kho.co_ve_con_han():
            return
        try:
            chu = self._qr.detectAndDecode(frame)[0]
        except cv2.error:
            return
        if not chu.startswith(TIEN_TO_VE):
            return
        ve = self.kho.ve_theo_ma(chu[len(TIEN_TO_VE):])
        hop_le = bool(ve and not ve['huy'] and ve['het_han'] >= dt.date.today().isoformat()
                      and self.duoc_vao('khach', so))
        self.diem[so].ve = (time.time() + 10, ve if hop_le else None)
        if hop_le:
            self.mo_cua(so)
            if self.kho.ghi_ra_vao({'id': None, 'ho_ten': ve['ho_ten'], 'loai': 'khach'}, so):
                self.kho.ghi_thao_tac('hệ thống', f"Vé khách #{ve['id']} được dùng tại điểm {so}")
                self.doi()

    def _quyet_dinh(self, frame, vets, so, t0):
        """Từ kết luận về từng khuôn mặt -> chào, mở cửa, tạo vụ việc."""
        cd, diem = self.cai_dat.d, self.diem[so]
        xet = [(v, *self._loai(v.ket_luan, so)) for v in vets if v.ket_luan]
        # vé hợp lệ chỉ áp dụng khi có đúng 1 người chưa đăng ký đang đứng đó
        ve = diem.ve[1] if diem.ve and t0 < diem.ve[0] else None
        la = [v for v, _, loai in xet if loai == 'nguoi_la']
        if ve and len(la) == 1 and not la[0].theo_ve:
            la[0].theo_ve = ve['ho_ten']
            for vid in la[0].cac_vu:
                if self.kho.vu(vid)['trang_thai'] == 'cho':
                    self.kho.sua_vu(vid, trang_thai='xong', quyet_dinh='cho_vao', nguoi_xu_ly='hệ thống',
                                    ghi_chu=f"Có vé khách #{ve['id']} còn hiệu lực", luc_xu_ly=iso(bay_gio()))
                    self.doi()
        hop_le = [(v, n) for v, n, loai in xet if loai == 'hop_le']
        di_cung = hop_le[0][1]['ho_ten'] if hop_le else ''
        co_nguoi_la_cua = False
        for v, n, loai in xet:
            if loai == 'hop_le':
                if not v.da_bao:
                    v.da_bao = True
                    if self.kho.ghi_ra_vao(n, so):
                        self.doi()
                    self.kho.dem('ms_chao', (t0 - v.bat_dau) * 1000)
                    self.kho.dem('lan_chao')
                continue
            if v.theo_ve or self._da_duyet(v):
                continue
            co_nguoi_la_cua = True
            moi = None
            if di_cung and not v.da_di_kem:
                moi, v.da_di_kem, v.da_bao = 'di_kem' if loai == 'nguoi_la' else loai, True, True
            elif not v.da_bao:
                moi, v.da_bao = loai, True
            if moi:
                self._bao_tu_khung(moi, frame, v, vets, n, so, di_cung)
            if not v.da_lang_vang and t0 - v.bat_dau >= cd['giay_lang_vang']:
                v.da_lang_vang = True
                self._bao_tu_khung('lang_vang', frame, v, vets, n, so, '')
        # chỉ tự mở cửa khi mọi người đang đứng đó đều đã được xác nhận hợp lệ
        if hop_le and not co_nguoi_la_cua and len(xet) == len(vets):
            self.mo_cua(so)
        return [self._ket_qua(v, so) for v in vets]

    def _da_duyet(self, v):
        return any((self.kho.vu(i) or {}).get('quyet_dinh') in ('cho_vao', 'tao_khach', 'gia_han') for i in v.cac_vu)

    def _bao_tu_khung(self, loai, frame, v, vets, n, so, di_cung):
        if not LUU_VU_VIEC:
            return
        anh = lam_mo(frame, v.box, [o.box for o in vets])
        v.cac_vu.append(self.bao_su_kien(loai, n, v.ket_luan['vec'], jpg(anh), jpg(v.ket_luan['face'], 95),
                                         di_cung, so))

    def _cat_mat(self, frame, m):
        x, y, w, h = [int(i) for i in m['box']]
        H, W = frame.shape[:2]
        x1, y1 = max(0, x - w // 2), max(0, y - h // 2)
        x2, y2 = min(W, x + w * 3 // 2), min(H, y + h * 3 // 2)
        trong = face_core.tach_mat(frame[y1:y2, x1:x2], nhanh=True)
        if trong:
            cx, cy = (x2 - x1) / 2, (y2 - y1) / 2
            return min(trong, key=lambda f: (f['box'][0] + f['box'][2] / 2 - cx) ** 2 +
                                            (f['box'][1] + f['box'][3] / 2 - cy) ** 2)
        return face_core.cat_theo_khung(frame, m['box'], m.get('diem') or [])

    def _ket_qua(self, v, so):
        ra = {'ma': v.ma, 'box': v.box}
        if v.ket_luan is None:
            nho = v.box[2] < MAT_NHO
            return {**ra, 'trang_thai': 'quet', 'chu': 'Mời lại gần camera' if nho else 'Đang nhận diện, xin đứng yên…'}
        n, loai = self._loai(v.ket_luan, so)
        if loai == 'hop_le':
            ten = f"{n['danh_xung']} {n['ho_ten']}".strip()
            return {**ra, 'trang_thai': 'chao', 'ten': ten, 'chu': f'Xin chào {ten}',
                    'phu': n['phong_ban'] or n['don_vi'] or ''}
        if v.theo_ve:
            return {**ra, 'trang_thai': 'chao', 'ten': v.theo_ve, 'chu': f'Xin chào {v.theo_ve}', 'phu': 'Khách có vé'}
        if self._da_duyet(v):
            return {**ra, 'trang_thai': 'chao', 'ten': f'duyet{v.ma}', 'chu': 'Bảo vệ đã đồng ý. Mời vào', 'phu': ''}
        if self.khan_cap:
            return {**ra, 'trang_thai': 'cho', 'chu': 'Đang khẩn cấp — làm theo hướng dẫn sơ tán'}
        # Không nói lý do cụ thể trên màn hình công cộng
        return {**ra, 'trang_thai': 'cho', 'chu': 'Chưa nhận ra bạn'}

    def xem_truc_tiep(self, so=1):
        """Hình đang diễn ra ở một điểm cho người trực. Cũ quá 5 giây thì coi như mất tín hiệu."""
        diem = self.diem[so]
        t = diem.truc_tiep
        ra = {'so': so, 'ten': self.ten_diem(so), 'cua_mo': self.cua_mo(so), 'anh': None, 'mat': []}
        if not t or time.time() - t[0] > 5:
            diem.truc_tiep = None
            return ra
        _, frame, mats = t
        if self.cai_dat.d['lam_mo_truc_tiep']:       # chỉ để rõ mặt người đang cần xử lý
            can_xem = [m['box'] for m in mats if m['trang_thai'] == 'cho']
            for m in mats:
                if m['box'] not in can_xem:
                    frame = lam_mo(frame, None, [m['box']])
        H, W = frame.shape[:2]
        ti_le = min(1, 640 / W)
        nho = cv2.resize(frame, None, fx=ti_le, fy=ti_le) if ti_le < 1 else frame
        ra['anh'] = 'data:image/jpeg;base64,' + base64.b64encode(jpg(nho, 70)).decode()
        ra['mat'] = [{'khung': [m['box'][0] / W, m['box'][1] / H, m['box'][2] / W, m['box'][3] / H],
                      'trang_thai': m['trang_thai'], 'chu': m.get('ten') if m['trang_thai'] == 'chao' else ''}
                     for m in mats]
        return ra

    # ================= VỤ VIỆC =================
    def bao_su_kien(self, loai, n, vec, anh=None, anh_mat=None, di_cung='', diem=1, mo_phong=False):
        """Tạo vụ việc mới, hoặc gộp vào vụ việc gần đây của cùng đối tượng. Trả về id."""
        cd = self.cai_dat.d
        nid = n['id'] if n else None
        # Ảnh giả: nhớ trông giống ai nhưng không gắn vào hồ sơ người đó
        gan = None if loai == 'gia_mao' else nid
        luu_vec = vec if loai == 'gia_mao' or loai in VE_NGUOI_LA and n is None else None
        cu = self.kho.tim_de_gop(loai, gan, luu_vec, cd['phut_gop'], face_core.NGUONG, diem)
        # Mức cao đã đóng mà lại xuất hiện thì phải báo mới, không gộp im lặng
        if cu and (cu['trang_thai'] == 'cho' or cu['muc'] != 'cao'):
            self.kho.sua_vu(cu['id'], so_lan=cu['so_lan'] + 1, cap_nhat=iso(bay_gio()))
            self.doi()
            return cu['id']
        bc = {'gio': bay_gio().hour, 'khan_cap': self.khan_cap, 'diem': self.ten_diem(diem), 'han_che': diem == 2,
              'giay': cd['giay_lang_vang']}
        truoc = []
        if gan is not None:
            truoc = self.kho.lich_su_nguoi(gan)
            bc.update(het_han=n.get('het_han', ''), gap_ai=n.get('gap_ai', ''))
        elif luu_vec is not None:
            truoc = self.kho.lich_su_mat(luu_vec, face_core.NGUONG)
        truoc = [t for t in truoc if t['quyet_dinh'] != 'bao_nham']
        bc['so_lan_truoc'] = len(truoc)
        bc['quyet_dinh_truoc'] = next((t['quyet_dinh'] for t in truoc
                                       if t['quyet_dinh'] in ('tu_choi', 'goi_ho_tro', 'cho_vao', 'tao_khach')), '')
        if di_cung:
            bc['di_cung'] = di_cung
        muc, ly_do, dx = agent.danh_gia(loai, bc)
        if mo_phong:
            bc['mo_phong'] = True
            ly_do = '[Từ mô phỏng, không phải sự cố thật] ' + ly_do
        vid = self.kho.them_vu(
            loai=loai, muc=muc, diem=diem, nguoi_id=gan, ho_ten=n['ho_ten'] if n else '', boi_canh=bc,
            danh_gia=ly_do, de_xuat=dx, vec=luu_vec,
            anh=self.kho.luu_anh(anh) if anh and cd['ngay_giu_anh'] > 0 else None,
            anh_mat=self.kho.luu_anh(anh_mat) if anh_mat and cd['ngay_giu_anh'] > 0 else None)
        self.doi()
        if cd['llm_url']:                      # chạy sau, không làm chậm màn hình cổng
            threading.Thread(target=self._bo_sung_llm, args=(vid, loai, muc, bc, ly_do), daemon=True).start()
        return vid

    def _bo_sung_llm(self, vid, loai, muc, bc, ly_do):
        chu = agent.giai_thich_llm(self.cai_dat.d, loai, muc, bc, ly_do)
        if chu:
            self.kho.sua_vu(vid, danh_gia=f'{ly_do}\n{chu[:500]}', nguon='ai')
            self.doi()

    def hanh_dong_cho_phep(self, vu, vai):
        ds = ['da_kiem_tra', 'goi_ho_tro', 'chuyen_quan_ly']
        loai = vu['loai']
        chua_dk = loai in ('nguoi_la', 'di_kem', 'lang_vang') and vu['nguoi_id'] is None
        if loai not in KHONG_NGUOI:
            ds += ['bao_nham', 'tu_choi']
        elif loai != 'mat_camera':
            ds += ['bao_nham']
        if loai in ('nguoi_la', 'di_kem', 'lang_vang', 'het_han', 'da_nghi', 'sai_khu'):
            ds += ['cho_vao']
        if chua_dk and vu['anh_mat']:
            ds += ['tao_khach', 'cam']
        if loai == 'het_han':
            ds += ['gia_han']
        if loai not in KHONG_NGUOI + ('bi_cam', 'gia_mao') and vu['nguoi_id'] is not None:
            ds += ['cam']
        if vai != 'quanly':
            ds = [h for h in ds if h not in agent.CHI_QUAN_LY]
        if self.khan_cap:                      # khẩn cấp: không chặn người, không làm thủ tục
            ds = [h for h in ds if h not in ('tu_choi', 'tao_khach', 'gia_han')]
        return list(dict.fromkeys(ds))

    def thuc_hien(self, vid, hanh_dong, vai, du_lieu):
        """Con người đã duyệt -> thực hiện. Trả về None nếu ổn, ngược lại là câu báo lỗi."""
        with self.khoa:
            vu = self.kho.vu(vid)
            if not vu:
                return 'Không thấy vụ việc'
            if vu['trang_thai'] == 'xong':
                return 'Vụ việc đã được xử lý'
            if hanh_dong not in self.hanh_dong_cho_phep(vu, vai):
                return 'Hành động này không được phép'
            ghi_chu = str(du_lieu.get('ghi_chu', ''))[:300]
            if hanh_dong == 'chuyen_quan_ly':
                self.kho.sua_vu(vid, chuyen_cap=1, ghi_chu=ghi_chu, cap_nhat=iso(bay_gio()))
            else:
                if hanh_dong in ('tao_khach', 'gia_han', 'cam'):
                    loi = self._doi_ho_so(vu, hanh_dong, du_lieu)
                    if loi:
                        return loi
                self.kho.sua_vu(vid, trang_thai='xong', quyet_dinh=hanh_dong, ghi_chu=ghi_chu,
                                nguoi_xu_ly=vai, luc_xu_ly=iso(bay_gio()))
            self.kho.ghi_thao_tac(vai, f'Vụ #{vid}: {agent.HANH_DONG[hanh_dong]}')
            if hanh_dong in ('cho_vao', 'tao_khach', 'gia_han'):
                self.mo_cua(vu.get('diem') or 1, 10)          # người trực đã đồng ý
            if hanh_dong in ('tao_khach', 'gia_han'):
                self.quen_mat_dang_theo()      # nhận diện lại để chào theo hồ sơ mới
            self.doi()
        return None

    def _doi_ho_so(self, vu, hanh_dong, d):
        try:
            so_ngay = max(0, min(90, int(d.get('so_ngay') or 0)))
        except (TypeError, ValueError):
            return 'Số ngày không hợp lệ'
        het_han = (dt.date.today() + dt.timedelta(days=so_ngay)).isoformat()
        nid = vu['nguoi_id']
        if hanh_dong == 'gia_han':
            loi = self.danh_ba.sua_nguoi(nid, {'het_han': het_han})
            return LOI.get(loi, loi) if loi else None
        if hanh_dong == 'cam' and nid is not None:
            loi = self.danh_ba.sua_nguoi(nid, {'trang_thai': 'cam'})
            return LOI.get(loi, loi) if loi else None
        face = self._doc_anh(vu['anh_mat'])
        if face is None:
            return 'Ảnh khuôn mặt đã bị xóa, hãy đăng ký lại bằng camera'
        ten = str(d.get('ho_ten', '')).strip()
        if not ten:
            return 'Cần nhập họ tên'
        if hanh_dong == 'tao_khach' and not d.get('dong_y'):
            return 'Cần người được đăng ký đồng ý lưu khuôn mặt'
        info = {'loai': 'khach', 'ho_ten': ten, 'gap_ai': d.get('gap_ai', ''),
                'het_han': het_han if hanh_dong == 'tao_khach' else '',
                'trang_thai': 'cam' if hanh_dong == 'cam' else 'dang_lam',
                'ghi_chu': f"Tạo từ vụ việc #{vu['id']}",
                # danh sách cấm lưu theo quy định an ninh, do quản lý quyết định
                'dong_y': 1}
        loi, ct, nid = self.danh_ba.tao_nguoi(info, face=face)
        if loi == 'trung_nguoi':
            return f"Khuôn mặt giống hồ sơ đã có: {ct['ho_ten']}. Hãy kiểm tra hồ sơ đó."
        if loi:
            return LOI.get(loi, loi)
        self.kho.sua_vu(vu['id'], nguoi_id=nid, ho_ten=ten)
        return None

    def _doc_anh(self, ma):
        """Đọc ảnh bằng Python để chịu được đường dẫn tiếng Việt trên Windows."""
        if not ma or not os.path.exists(self.kho.duong_dan(ma)):
            return None
        return cv2.imdecode(np.frombuffer(ma_hoa.doc_file(self.kho.duong_dan(ma)), np.uint8), cv2.IMREAD_COLOR)

    # ================= VIỆC ĐỊNH KỲ =================
    def kiem_tra_dinh_ky(self):
        cd = self.cai_dat.d
        # 1) Mất camera: cổng đã từng gửi hình rồi im lặng quá 15 giây
        for so, diem in self.diem.items():
            if diem.luc_khung_cuoi and time.time() - diem.luc_khung_cuoi > 15:
                diem.luc_khung_cuoi = None
                if LUU_VU_VIEC:
                    self.bao_su_kien('mat_camera', None, None, diem=so)
        # 2) Quá hạn xử lý -> chuyển quản lý (KHÔNG BAO GIỜ tự cho vào)
        moc = iso(bay_gio() - dt.timedelta(minutes=cd['phut_chuyen_cap']))
        for v in self.kho.ds_vu('cho'):
            if not v['chuyen_cap'] and v['muc'] != 'thap' and v['tao'] < moc:
                self.kho.sua_vu(v['id'], chuyen_cap=1)
                self.kho.ghi_thao_tac('hệ thống', f"Vụ #{v['id']} quá hạn xử lý, chuyển quản lý")
                self.doi()

    # ================= BÁO CÁO =================
    def tong_quan(self, ngay):
        vu = [v for v in self.kho.ds_vu(ngay=ngay, gioi_han=5000) if not v['boi_canh'].get('mo_phong')]
        vao = self.kho.ds_ra_vao(ngay, 5000)
        dem = self.kho.so_dem(ngay)
        theo_gio = [0] * 24
        for r in vao:
            theo_gio[int(r['thoi_gian'][11:13])] += 1
        theo_loai = {}
        for v in vu:
            theo_loai[v['loai']] = theo_loai.get(v['loai'], 0) + 1
        return {'ngay': ngay, 'luot_vao': len(vao), 'so_nguoi_vao': len({r['nguoi_id'] for r in vao}),
                'so_vu': len(vu), 'dang_cho': sum(v['trang_thai'] == 'cho' for v in vu),
                'muc_cao': sum(v['muc'] == 'cao' for v in vu),
                'bao_nham': sum(v['quyet_dinh'] == 'bao_nham' for v in vu),
                'khung_bat_thuong': int(dem.get('khung_bat_thuong', 0)),
                'tong_lan_gop': sum(v['so_lan'] for v in vu),
                'ms_chao': round(dem.get('ms_chao', 0) / dem['lan_chao']) if dem.get('lan_chao') else None,
                'theo_gio': theo_gio, 'theo_loai': theo_loai,
                'ms_khung': round(dem.get('ms_khung', 0) / dem['so_khung_xl']) if dem.get('so_khung_xl') else None,
                'theo_diem': [{'ten': self.ten_diem(s), 'vao': sum(r['diem'] == s for r in vao),
                               'vu': sum(v['diem'] == s for v in vu), 'cao': sum(v['diem'] == s and v['muc'] == 'cao' for v in vu)}
                              for s in self.diem],
                'diem_nong': self.kho.diem_nong(7)}

    def bao_cao_ca(self, ngay):
        t = self.tong_quan(ngay)
        vu = self.kho.ds_vu(ngay=ngay, gioi_han=5000)
        dong = [f"BÁO CÁO NGÀY {ngay} — {self.cai_dat.d['ten_nha_may']}",
                f"Lượt vào hợp lệ: {t['luot_vao']} ({t['so_nguoi_vao']} người)."]
        if LUU_VU_VIEC:
            dong.append(f"Vụ việc: {t['so_vu']}, trong đó mức cao {t['muc_cao']}, còn chờ {t['dang_cho']}, báo nhầm {t['bao_nham']}.")
            for k, s in sorted(t['theo_loai'].items()):
                dong.append(f'- {agent.TEN_LOAI[k]}: {s}')
            cho = [v for v in vu if v['trang_thai'] == 'cho']
            if cho:
                dong.append('Chưa xử lý:')
                dong += [f"- #{v['id']} {agent.TEN_LOAI[v['loai']]} lúc {v['tao'][11:16]}" for v in cho[:20]]
        chu = '\n'.join(dong)
        them = agent.goi_llm(self.cai_dat.d, 'Viết 3 câu tiếng Việt nhận xét ca trực và việc cần làm tiếp, '
                             'chỉ dựa trên số liệu được cho.', chu, 30)
        return {'chu': chu + (f'\n\nNhận xét (AI):\n{them}' if them else ''), 'nguon': 'ai' if them else 'luat'}

    def xung_dot(self):
        """Bộ kiểm tra xung đột quy tắc (xác định, không dùng AI)."""
        kq = []
        db = self.danh_ba
        ds = list(db.nguoi.values())
        cd = self.cai_dat.d
        if LUU_VU_VIEC and cd['giay_lang_vang'] >= cd['phut_chuyen_cap'] * 60:
            kq.append('Thời gian báo lảng vảng dài hơn thời hạn chuyển quản lý, nên rút ngắn.')
        if not cd['chong_gia_mao']:
            kq.append('Chống giả mạo đang tắt trong khi cửa tự mở theo khuôn mặt.')
        for n in ds:
            if n['loai'] != 'nhan_vien' and not n['het_han'] and n['trang_thai'] != 'cam':
                kq.append(f"{n['ho_ten']}: {'khách' if n['loai'] == 'khach' else 'nhân viên dịch vụ'} không có ngày hết hạn.")
            if not any(c == n['id'] for c in db.chu):
                kq.append(f"{n['ho_ten']}: chưa có ảnh nên không thể nhận diện.")
        if len(db.chu) > 1:
            M, chu = db._M, db._chu
            da = set()
            for i in range(len(chu)):
                for j in np.nonzero((1 - M @ M[i] < face_core.NGUONG) & (chu != chu[i]))[0]:
                    cap = tuple(sorted((int(chu[i]), int(chu[j]))))
                    if cap in da:
                        continue
                    da.add(cap)
                    a, b = db.nguoi[cap[0]], db.nguoi[cap[1]]
                    nang = db.con_hieu_luc(a) != db.con_hieu_luc(b)
                    kq.append(f"{a['ho_ten']} và {b['ho_ten']} có khuôn mặt giống nhau"
                              + (' nhưng MỘT NGƯỜI ĐƯỢC VÀO, MỘT NGƯỜI KHÔNG — cần xử lý ngay.' if nang else
                                 ', có thể trùng hồ sơ.'))
        return kq


LOI = {'sai_loai': 'Loại người không hợp lệ', 'thieu_ten': 'Cần nhập họ tên', 'thieu_ma_nv': 'Cần nhập mã cư dân',
       'trung_ma_nv': 'Mã cư dân đã tồn tại', 'sai_ngay': 'Ngày hết hạn không hợp lệ',
       'chua_dong_y': 'Cần người được đăng ký đồng ý lưu khuôn mặt', 'khong_thay_nguoi': 'Không thấy hồ sơ',
       'mat_nho': 'Khuôn mặt quá nhỏ, hãy lại gần', 'anh_mo': 'Ảnh bị mờ', 'anh_toi': 'Ảnh quá tối',
       'anh_choi': 'Ảnh quá chói'}
