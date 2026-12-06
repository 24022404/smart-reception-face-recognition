"""Nghiệp vụ: cài đặt, nhân viên và khuôn mặt, cổng (nhận diện qua nhiều khung), hàng chờ người lạ,
nhật ký ra vào, thống kê, dọn ảnh người lạ quá hạn."""
import csv
import io
import logging
import threading
import time
from datetime import datetime, timedelta

import numpy as np

from .bat_thuong import LuatBatThuong
from .nhan_dien import LoiAnh, giai_ma_anh, kiem_tra_anh_dang_ky, lam_mo_mat, ma_hoa_jpeg, thu_nho

log = logging.getLogger('facegreet.dich_vu')

GOC_CHUP = {'thang': 'Nhìn thẳng', 'trai': 'Quay sang trái', 'phai': 'Quay sang phải',
            'tren': 'Hơi ngẩng lên', 'duoi': 'Hơi cúi xuống'}
LOAI_RA_VAO = {'nhan_vien': 'Nhân viên', 'khach_duoc_duyet': 'Khách được duyệt',
               'tu_choi': 'Bị từ chối', 'gia_mao': 'Giả mạo'}
LOAI_YEU_CAU = {'tin_cay_thap': 'Cần duyệt mở cửa', 'nhap_ma': 'Nhập mã nhân viên', 'goi_bao_ve': 'Gọi bảo vệ',
               'di_kem': 'Cảnh báo đi kèm', 'lang_vang': 'Cảnh báo lảng vảng'}
TRANG_THAI_YEU_CAU = {'cho_xu_ly': 'Chờ xử lý', 'da_mo_cua': 'Đã mở cửa', 'tu_choi': 'Đã từ chối', 'da_xu_ly': 'Đã xử lý'}
TEN_HANH_DONG_YC = {'mo_cua': 'mở cửa', 'tu_choi': 'từ chối', 'da_xu_ly': 'đã xử lý'}
TRANG_THAI_NGUOI_LA = {'cho_duyet': 'Chờ duyệt', 'cho_vao': 'Đã cho vào', 'tu_choi': 'Đã từ chối',
                       'da_dang_ky': 'Đã đăng ký nhân viên'}

# khóa: (kiểu, mặc định, thấp, cao, nhãn)
CAI_DAT = {
    'nguong_nhan_dien': (float, 0.57, 0.30, 0.80, 'Ngưỡng khoảng cách nhận diện'),
    'nguong_that': (float, 0.60, 0.10, 0.99, 'Ngưỡng người thật (chống giả mạo)'),
    'so_khung_xac_nhan': (int, 3, 1, 10, 'Số khung hình liên tiếp để kết luận'),
    'phut_chong_lap': (int, 5, 1, 240, 'Không ghi lặp cùng người trong (phút)'),
    'ngay_giu_anh_nguoi_la': (int, 7, 1, 365, 'Số ngày giữ ảnh người lạ'),
    'nguong_tu_mo_cua': (float, 0.55, 0.30, 0.95, 'Độ giống tối thiểu để tự mở cửa (thấp hơn: bảo vệ duyệt)'),
    'giay_lang_vang': (int, 20, 5, 600, 'Cảnh báo lảng vảng sau (giây)'),
    'giay_di_kem': (int, 4, 1, 30, 'Khoảng thời gian xét đi kèm (giây)'),
}
GIAY_QUEN_VET = 30          # vết mặt không gửi ảnh lại sau ngần này giây thì quên kết quả bỏ phiếu
GIAY_MAT_CAMERA = 10        # không nhận khung nào trong ngần này giây -> báo mất camera
PHUT_GOP_NGUOI_LA = 60      # cùng người lạ quay lại trong khoảng này -> gộp, không tạo mục mới


class LoiNghiepVu(Exception):
    def __init__(self, thong_bao, ma=400):
        super().__init__(thong_bao)
        self.thong_bao = thong_bao
        self.ma = ma


def bay_gio():
    return datetime.now()


def chuoi_tg(t=None):
    return (t or bay_gio()).isoformat(' ', 'seconds')


def loi_chao(nv, luc=None):
    gio = (luc or bay_gio()).hour
    if 4 <= gio < 11:
        buoi = 'buổi sáng'
    elif 11 <= gio < 13:
        buoi = 'buổi trưa'
    elif 13 <= gio < 18:
        buoi = 'buổi chiều'
    else:
        buoi = 'buổi tối'
    if nv['danh_xung']:
        ten_goi = nv['ho_ten'].split()[-1]
        return f'Chào {buoi}, {nv["danh_xung"].lower()} {ten_goi}!'
    return f'Chào {buoi}, {nv["ho_ten"]}!'


class DichVu:
    def __init__(self, cau_hinh, csdl, bo_ma_hoa, bo_nhan_dien, tram_phat):
        self.ch = cau_hinh
        self.csdl = csdl
        self.mh = bo_ma_hoa
        self.nd = bo_nhan_dien
        self.tram = tram_phat
        self._khoa_danh_ba = threading.Lock()
        self._khoa_cong = threading.Lock()
        self._vet = {}            # mã máy cổng -> {mã vết: phiếu bầu nhận diện}
        self._luat_may = {}       # mã máy cổng -> luật bất thường
        self._lan_cuoi_khung = {}  # mã máy cổng -> thời điểm nhận khung gần nhất
        self._mat_ma_tran = np.zeros((0, 512), np.float32)
        self._mat_chu = np.zeros(0, np.int64)
        self._nhan_vien = {}
        self._cai_dat = {}

    # ================= cài đặt =================
    def nap_lai(self):
        self.nap_cai_dat()
        self.nap_danh_ba()

    def nap_cai_dat(self):
        d = {k: v[1] for k, v in CAI_DAT.items()}
        d['ngay_giu_anh_nguoi_la'] = self.ch.ngay_giu_anh_nguoi_la
        with self.csdl.ket_noi() as kn:
            for r in kn.execute('SELECT khoa, gia_tri FROM cai_dat'):
                if r['khoa'] in CAI_DAT:
                    d[r['khoa']] = CAI_DAT[r['khoa']][0](r['gia_tri'])
        self._cai_dat = d

    def cai_dat(self):
        return dict(self._cai_dat)

    def mo_ta_cai_dat(self):
        return [{'khoa': k, 'nhan': v[4], 'kieu': v[0].__name__, 'thap': v[2], 'cao': v[3],
                 'mac_dinh': v[1], 'gia_tri': self._cai_dat[k]} for k, v in CAI_DAT.items()]

    def sua_cai_dat(self, moi):
        loi = {}
        sach = {}
        for k, v in moi.items():
            if k not in CAI_DAT:
                loi[k] = 'Không có cài đặt này.'
                continue
            kieu, _, thap, cao, nhan = CAI_DAT[k]
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                loi[k] = f'{nhan}: cần một số.'
                continue
            if kieu is int and float(v) != int(v):
                loi[k] = f'{nhan}: cần số nguyên.'
                continue
            if not thap <= v <= cao:
                loi[k] = f'{nhan}: phải trong khoảng {thap} đến {cao}.'
                continue
            sach[k] = kieu(v)
        if loi:
            raise LoiNghiepVu(' '.join(loi.values()), 422)
        with self.csdl.ket_noi(ghi=True) as kn:
            for k, v in sach.items():
                kn.execute('INSERT INTO cai_dat VALUES (?, ?) ON CONFLICT(khoa) DO UPDATE SET gia_tri = excluded.gia_tri',
                           (k, str(v)))
        self.nap_cai_dat()
        return self.cai_dat()

    # ================= danh bạ khuôn mặt (bộ nhớ đệm) =================
    def nap_danh_ba(self):
        with self.csdl.ket_noi() as kn:
            nv = {r['id']: dict(r) for r in kn.execute('SELECT * FROM nhan_vien')}
            hang = kn.execute('SELECT k.nhan_vien_id, k.vector_ma_hoa FROM khuon_mat k JOIN nhan_vien n '
                              'ON n.id = k.nhan_vien_id WHERE n.dang_hoat_dong = 1').fetchall()
        vec, chu = [], []
        for h in hang:
            vec.append(self.mh.giai_vector(h['vector_ma_hoa']))
            chu.append(h['nhan_vien_id'])
        with self._khoa_danh_ba:
            self._nhan_vien = nv
            self._mat_ma_tran = np.stack(vec).astype(np.float32) if vec else np.zeros((0, 512), np.float32)
            self._mat_chu = np.array(chu, dtype=np.int64)

    def so_khop(self, v, bo_qua_id=None):
        """Nhân viên đang hoạt động giống nhất: (id, khoảng cách) hoặc (None, 2.0)."""
        with self._khoa_danh_ba:
            M, chu = self._mat_ma_tran, self._mat_chu
        if bo_qua_id is not None and len(chu):
            giu = chu != bo_qua_id
            M, chu = M[giu], chu[giu]
        if not len(chu):
            return None, 2.0
        d = 1.0 - M @ v
        i = int(np.argmin(d))
        return int(chu[i]), float(d[i])

    # ================= nhân viên =================
    @staticmethod
    def _kiem_nhan_vien(d, cu=None):
        loi = []
        ra = {}
        for k, nhan, toi_da, bat_buoc in [('ma_nv', 'Mã nhân viên', 20, True), ('ho_ten', 'Họ tên', 80, True),
                                          ('danh_xung', 'Danh xưng', 20, False), ('phong_ban', 'Phòng ban', 60, False)]:
            if k not in d:
                if cu is None and bat_buoc:
                    loi.append(f'Thiếu {nhan.lower()}.')
                continue
            v = d[k]
            if not isinstance(v, str):
                loi.append(f'{nhan} phải là chữ.')
                continue
            v = ' '.join(v.split())
            if bat_buoc and not v:
                loi.append(f'{nhan} không được để trống.')
            elif len(v) > toi_da:
                loi.append(f'{nhan} dài quá {toi_da} ký tự.')
            elif k == 'ma_nv' and not all(c.isalnum() or c in '-_.' for c in v):
                loi.append('Mã nhân viên chỉ gồm chữ, số và các dấu - _ .')
            ra[k] = v
        if 'dang_hoat_dong' in d:
            if not isinstance(d['dang_hoat_dong'], bool):
                loi.append('Trạng thái hoạt động phải là đúng hoặc sai.')
            ra['dang_hoat_dong'] = 1 if d['dang_hoat_dong'] else 0
        if loi:
            raise LoiNghiepVu(' '.join(loi), 422)
        return ra

    def _nv_ra_ngoai(self, r, so_goc):
        return {'id': r['id'], 'ma_nv': r['ma_nv'], 'ho_ten': r['ho_ten'], 'danh_xung': r['danh_xung'],
                'phong_ban': r['phong_ban'], 'dang_hoat_dong': bool(r['dang_hoat_dong']), 'la_demo': bool(r['la_demo']),
                'ngay_tao': r['ngay_tao'], 'goc_da_chup': so_goc}

    def danh_sach_nhan_vien(self, tim=''):
        with self.csdl.ket_noi() as kn:
            hang = kn.execute('SELECT * FROM nhan_vien ORDER BY ho_ten COLLATE NOCASE').fetchall()
            goc = {}
            for r in kn.execute('SELECT nhan_vien_id, goc FROM khuon_mat'):
                goc.setdefault(r['nhan_vien_id'], []).append(r['goc'])
        tim = tim.strip().lower()
        return [self._nv_ra_ngoai(r, sorted(goc.get(r['id'], []), key=list(GOC_CHUP).index)) for r in hang
                if not tim or tim in r['ho_ten'].lower() or tim in r['ma_nv'].lower() or tim in r['phong_ban'].lower()]

    def lay_nhan_vien(self, nid):
        with self.csdl.ket_noi() as kn:
            r = kn.execute('SELECT * FROM nhan_vien WHERE id = ?', (nid,)).fetchone()
            if r is None:
                raise LoiNghiepVu('Không tìm thấy nhân viên (có thể đã bị xóa).', 404)
            goc = [g['goc'] for g in kn.execute('SELECT goc FROM khuon_mat WHERE nhan_vien_id = ?', (nid,))]
        return self._nv_ra_ngoai(r, sorted(goc, key=list(GOC_CHUP).index))

    def tao_nhan_vien(self, d, la_demo=False):
        d = self._kiem_nhan_vien(d)
        with self.csdl.ket_noi(ghi=True) as kn:
            if kn.execute('SELECT 1 FROM nhan_vien WHERE ma_nv = ?', (d['ma_nv'],)).fetchone():
                raise LoiNghiepVu(f'Mã nhân viên "{d["ma_nv"]}" đã có người dùng. Chọn mã khác.', 409)
            cur = kn.execute('INSERT INTO nhan_vien (ma_nv, ho_ten, danh_xung, phong_ban, dang_hoat_dong, la_demo, ngay_tao) '
                             'VALUES (?, ?, ?, ?, ?, ?, ?)',
                             (d['ma_nv'], d['ho_ten'], d.get('danh_xung', ''), d.get('phong_ban', ''),
                              d.get('dang_hoat_dong', 1), 1 if la_demo else 0, chuoi_tg()))
            nid = cur.lastrowid
        log.info('Tạo nhân viên #%s (%s)', nid, d['ma_nv'])
        self.nap_danh_ba()
        return self.lay_nhan_vien(nid)

    def sua_nhan_vien(self, nid, d):
        d = self._kiem_nhan_vien(d, cu=True)
        self.lay_nhan_vien(nid)
        if not d:
            raise LoiNghiepVu('Không có thông tin nào để sửa.', 422)
        with self.csdl.ket_noi(ghi=True) as kn:
            if 'ma_nv' in d and kn.execute('SELECT 1 FROM nhan_vien WHERE ma_nv = ? AND id != ?', (d['ma_nv'], nid)).fetchone():
                raise LoiNghiepVu(f'Mã nhân viên "{d["ma_nv"]}" đã có người dùng. Chọn mã khác.', 409)
            kn.execute(f'UPDATE nhan_vien SET {", ".join(k + " = ?" for k in d)} WHERE id = ?', (*d.values(), nid))
        self.nap_danh_ba()
        return self.lay_nhan_vien(nid)

    def xoa_nhan_vien(self, nid):
        nv = self.lay_nhan_vien(nid)
        with self.csdl.ket_noi(ghi=True) as kn:
            kn.execute('DELETE FROM nhan_vien WHERE id = ?', (nid,))
        log.info('Xóa nhân viên #%s (%s)', nid, nv['ma_nv'])
        self.nap_danh_ba()
        return nv

    def xoa_du_lieu_demo(self):
        with self.csdl.ket_noi(ghi=True) as kn:
            so = kn.execute('DELETE FROM nhan_vien WHERE la_demo = 1').rowcount
        self.nap_danh_ba()
        return so

    def anh_nhan_vien(self, nid):
        with self.csdl.ket_noi() as kn:
            r = kn.execute("SELECT anh_ma_hoa FROM khuon_mat WHERE nhan_vien_id = ? AND anh_ma_hoa IS NOT NULL "
                           "ORDER BY goc = 'thang' DESC, id LIMIT 1", (nid,)).fetchone()
        if r is None:
            raise LoiNghiepVu('Nhân viên chưa có ảnh khuôn mặt.', 404)
        return self.mh.giai(r['anh_ma_hoa'])

    def them_khuon_mat(self, nid, goc, du_lieu_anh):
        """Đăng ký một góc chụp: kiểm tra ảnh, kiểm tra cùng người với các góc khác, không trùng người khác."""
        if goc not in GOC_CHUP:
            raise LoiNghiepVu('Góc chụp không hợp lệ. Dùng một trong: ' + ', '.join(GOC_CHUP), 422)
        self.lay_nhan_vien(nid)
        try:
            anh = giai_ma_anh(du_lieu_anh)
            mats = self.nd.phan_tich(anh)
            m, nhac = kiem_tra_anh_dang_ky(mats, self._cai_dat['nguong_that'])
        except LoiAnh as loi:
            raise LoiNghiepVu(str(loi), 422)
        nv = self._luu_khuon_mat(nid, goc, m['vector'], self.nd.anh_mat(anh, m['box']))
        return {**nv, 'canh_bao': nhac}

    def _luu_khuon_mat(self, nid, goc, vector, anh_mat):
        nguong = self._cai_dat['nguong_nhan_dien']
        with self.csdl.ket_noi() as kn:
            cu = kn.execute('SELECT goc, vector_ma_hoa FROM khuon_mat WHERE nhan_vien_id = ? AND goc != ?', (nid, goc)).fetchall()
        # Cùng người: chỉ cần giống MỘT góc đã chụp (mặt quay trái và quay phải có thể khác nhau nhiều).
        # Ngưỡng rộng hơn ngưỡng nhận diện 0,25 vì ảnh góc nghiêng xa ảnh nhìn thẳng; người khác thường cách > 0,9.
        if cu:
            kc = [(1.0 - float(self.mh.giai_vector(r['vector_ma_hoa']) @ vector), r['goc']) for r in cu]
            d, goc_gan = min(kc)
            if d > nguong + 0.25:
                raise LoiNghiepVu(f'Ảnh này không giống các góc đã chụp (gần nhất là góc "{GOC_CHUP[goc_gan]}", '
                                  f'khoảng cách {d:.2f}). Có thể là người khác đứng trước camera. '
                                  'Nếu đúng người, xóa các góc cũ rồi chụp lại từ góc "Nhìn thẳng".', 422)
        khac, d = self.so_khop(vector, bo_qua_id=nid)
        if khac is not None and d < nguong:
            ten = self._nhan_vien.get(khac, {}).get('ho_ten', f'#{khac}')
            raise LoiNghiepVu(f'Khuôn mặt này giống nhân viên đã có: {ten} (khoảng cách {d:.2f}). '
                              'Không đăng ký một người hai lần.', 409)
        with self.csdl.ket_noi(ghi=True) as kn:
            if kn.execute('SELECT 1 FROM nhan_vien WHERE id = ?', (nid,)).fetchone() is None:
                raise LoiNghiepVu('Không tìm thấy nhân viên (có thể đã bị xóa).', 404)
            kn.execute('INSERT INTO khuon_mat (nhan_vien_id, goc, vector_ma_hoa, anh_ma_hoa, ngay_tao) VALUES (?, ?, ?, ?, ?) '
                       'ON CONFLICT(nhan_vien_id, goc) DO UPDATE SET vector_ma_hoa = excluded.vector_ma_hoa, '
                       'anh_ma_hoa = excluded.anh_ma_hoa, ngay_tao = excluded.ngay_tao',
                       (nid, goc, self.mh.ma_vector(vector), self.mh.ma(ma_hoa_jpeg(anh_mat)), chuoi_tg()))
        self.nap_danh_ba()
        return self.lay_nhan_vien(nid)

    def xoa_khuon_mat(self, nid, goc):
        self.lay_nhan_vien(nid)
        with self.csdl.ket_noi(ghi=True) as kn:
            if kn.execute('DELETE FROM khuon_mat WHERE nhan_vien_id = ? AND goc = ?', (nid, goc)).rowcount == 0:
                raise LoiNghiepVu('Góc này chưa được chụp.', 404)
        self.nap_danh_ba()
        return self.lay_nhan_vien(nid)

    # ================= cổng: luồng nhận diện (ảnh mặt đã cắt, gắn với mã vết của trình duyệt) =================
    def nhan_dien_vet(self, may, vet_id, du_lieu_anh):
        """Nhận diện MỘT mặt: ảnh do luồng theo mặt ở trình duyệt cắt quanh vết `vet_id`.

        Kết luận cần `so_khung_xac_nhan` lần liên tiếp giống nhau của CÙNG vết. Kết quả trả về gắn vào vết
        bằng mã vết; khung trên màn hình do trình duyệt tự vẽ, không chờ kết quả này."""
        try:
            anh = giai_ma_anh(du_lieu_anh)
        except LoiAnh as loi:
            raise LoiNghiepVu(str(loi), 400)
        bay = time.time()
        self._lan_cuoi_khung[may] = bay
        m, mat_khac = self.nd.phan_tich_anh_cat(anh)
        if m is None:
            return {'vet': vet_id, 'trang_thai': 'khong_thay_mat'}
        cd = self._cai_dat
        with self._khoa_cong:
            ds = self._vet.setdefault(may, {})
            for k in [k for k, v in ds.items() if bay - v['luc'] > GIAY_QUEN_VET]:
                del ds[k]
            v = ds.setdefault(vet_id, {'phieu': [], 'ket_luan': None, 'thong_tin': None, 'luc': bay})
            v['luc'] = bay
            nid, d = self.so_khop(m['vector'])
            if m['diem_that'] < cd['nguong_that']:
                phieu = 'gia'
            elif nid is not None and d < cd['nguong_nhan_dien']:
                phieu = nid
            else:
                phieu = 'la'
            v['phieu'] = (v['phieu'] + [phieu])[-cd['so_khung_xac_nhan']:]
            if (len(v['phieu']) == cd['so_khung_xac_nhan'] and len(set(v['phieu'])) == 1
                    and v['ket_luan'] != phieu):
                v['ket_luan'] = phieu
                v['thong_tin'] = self._ket_luan(may, vet_id, phieu, m, anh, mat_khac, d)
            return {'vet': vet_id, **self._mo_ta_mat(m, v, phieu, d)}

    def _mo_ta_mat(self, m, v, phieu, d):
        ra = {'diem_that': round(m['diem_that'], 3)}
        if v['ket_luan'] is None or v['ket_luan'] != phieu:
            ra['trang_thai'] = 'dang_xac_minh'
            ra['tien_do'] = sum(1 for p in v['phieu'] if p == phieu)
            ra['can'] = self._cai_dat['so_khung_xac_nhan']
            return ra
        ra.update(v['thong_tin'])
        if ra['trang_thai'] == 'nhan_ra':
            ra['do_giong'] = round(1 - d, 3)
        return ra

    def _ket_luan(self, may, vet_id, phieu, m, anh, mat_khac, d):
        luat = self._luat(may)
        bay = time.time()
        if phieu == 'gia':
            luat.danh_dau(vet_id, 'gia_mao', bay)
            self.ghi_ra_vao('gia_mao', ten='Không xác định', diem_that=m['diem_that'],
                            ghi_chu=f'Nghi là {m["kieu_gia"]}')
            self.tram.phat('gia_mao', {'kieu': m['kieu_gia'], 'luc': chuoi_tg()})
            return {'trang_thai': 'gia_mao', 'thong_bao': f'Phát hiện giả mạo: {m["kieu_gia"]}'}
        if phieu == 'la':
            luat.danh_dau(vet_id, 'nguoi_la', bay)
            nl = self._ghi_nguoi_la(m, anh, mat_khac)
            return {'trang_thai': 'nguoi_la', 'nguoi_la_id': nl['id'], 'trang_thai_duyet': nl['trang_thai'],
                    'thong_bao': 'Chưa nhận ra. Vui lòng chờ bảo vệ xác nhận.'}
        nv = self._nhan_vien.get(phieu)
        if nv is None:
            return {'trang_thai': 'nguoi_la', 'thong_bao': 'Chưa nhận ra.'}
        chao = loi_chao(nv)
        do_giong = 1 - d
        ra = {'trang_thai': 'nhan_ra', 'nhan_vien_id': nv['id'], 'ho_ten': nv['ho_ten'],
              'danh_xung': nv['danh_xung'], 'loi_chao': chao}
        # Chính sách mở cửa: chỉ TỰ mở khi danh tính rõ ràng (độ giống vượt ngưỡng mở cửa, chặt hơn ngưỡng
        # nhận diện) và là người thật. Còn lại: chào nhưng chờ bảo vệ duyệt mở cửa.
        if do_giong >= self._cai_dat['nguong_tu_mo_cua'] and m['diem_that'] >= self._cai_dat['nguong_that']:
            moi = self._ghi_den(nv, do_giong, m['diem_that'])
            luat.xac_thuc(vet_id, nv['ho_ten'], bay)
            if moi:
                self.tram.phat('chao', {'nhan_vien_id': nv['id'], 'ho_ten': nv['ho_ten'], 'loi_chao': chao,
                                        'luc': chuoi_tg()})
            return {**ra, 'cua': 'mo', 'da_ghi': moi}
        luat.danh_dau(vet_id, 'nhan_vien', bay)
        anh_luu = ma_hoa_jpeg(thu_nho(lam_mo_mat(anh, mat_khac), 320))
        yc = self._tao_yeu_cau('tin_cay_thap', may, nhan_vien_id=nv['id'], ten=nv['ho_ten'], do_giong=do_giong,
                               anh=anh_luu, noi_dung=f'Nhận ra {nv["ho_ten"]} nhưng độ giống {do_giong:.2f} thấp hơn '
                                                     f'ngưỡng tự mở cửa {self._cai_dat["nguong_tu_mo_cua"]:.2f}.')
        return {**ra, 'cua': 'cho_bao_ve', 'yeu_cau_id': yc['id'], 'da_ghi': False,
                'thong_bao': 'Độ tin cậy chưa đủ để tự mở cửa. Bảo vệ sẽ xác nhận.'}

    def _luat(self, may):
        luat = self._luat_may.get(may)
        if luat is None:
            luat = self._luat_may[may] = LuatBatThuong()
        luat.dat_nguong(self._cai_dat['giay_lang_vang'], self._cai_dat['giay_di_kem'])
        return luat

    def cap_nhat_vet(self, may, ds_vet_id):
        """Luồng theo mặt báo các vết đang thấy (định kỳ). Áp luật bất thường, sinh cảnh báo cho bảo vệ."""
        bay = time.time()
        self._lan_cuoi_khung[may] = bay
        with self._khoa_cong:
            canh_bao = self._luat(may).cap_nhat(ds_vet_id, bay)
        ra = [self._tao_yeu_cau(c['loai'], may, noi_dung=c['noi_dung']) for c in canh_bao]
        return {'canh_bao': ra}

    # ================= yêu cầu mở cửa và cảnh báo cho bảo vệ =================
    def _tao_yeu_cau(self, loai, may, nhan_vien_id=None, ten='', noi_dung='', do_giong=None, anh=None):
        with self.csdl.ket_noi(ghi=True) as kn:
            yid = kn.execute('INSERT INTO yeu_cau (loai, may, nhan_vien_id, ten_hien_thi, noi_dung, do_giong, anh_ma_hoa, luc) '
                             'VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                             (loai, may, nhan_vien_id, ten, noi_dung, None if do_giong is None else round(do_giong, 3),
                              None if anh is None else self.mh.ma(anh), chuoi_tg())).lastrowid
        log.info('Yêu cầu/cảnh báo #%s loại %s ở %s', yid, loai, may)
        yc = self.lay_yeu_cau(yid)
        self.tram.phat('yeu_cau', yc)
        return yc

    _COT_YC = ('id, loai, trang_thai, may, nhan_vien_id, ten_hien_thi, noi_dung, do_giong, anh_ma_hoa IS NOT NULL AS co_anh, '
               'luc, nguoi_xu_ly, thoi_diem_xu_ly')

    @staticmethod
    def _yc_ra_ngoai(r):
        d = dict(r)
        d['co_anh'] = d['co_anh'] == 1
        d['ten_loai'] = LOAI_YEU_CAU[d['loai']]
        d['ten_trang_thai'] = TRANG_THAI_YEU_CAU[d['trang_thai']]
        d['la_canh_bao'] = d['loai'] in ('di_kem', 'lang_vang')
        d['may'] = d['may'].split(':', 1)[-1]
        return d

    def lay_yeu_cau(self, yid):
        with self.csdl.ket_noi() as kn:
            r = kn.execute(f'SELECT {self._COT_YC} FROM yeu_cau WHERE id = ?', (yid,)).fetchone()
        if r is None:
            raise LoiNghiepVu('Không tìm thấy yêu cầu này.', 404)
        return self._yc_ra_ngoai(r)

    def ds_yeu_cau(self, trang_thai='cho_xu_ly', gioi_han=100):
        if trang_thai not in ('cho_xu_ly', 'da_xu_ly_het'):
            raise LoiNghiepVu('Trạng thái lọc không hợp lệ (cho_xu_ly hoặc da_xu_ly_het).', 422)
        dk = "trang_thai = 'cho_xu_ly'" if trang_thai == 'cho_xu_ly' else "trang_thai != 'cho_xu_ly'"
        with self.csdl.ket_noi() as kn:
            hang = kn.execute(f'SELECT {self._COT_YC} FROM yeu_cau WHERE {dk} ORDER BY luc DESC, id DESC LIMIT ?',
                              (gioi_han,)).fetchall()
            so = kn.execute("SELECT COUNT(*) FROM yeu_cau WHERE trang_thai = 'cho_xu_ly'").fetchone()[0]
        return {'muc': [self._yc_ra_ngoai(r) for r in hang], 'so_cho_xu_ly': so}

    def anh_yeu_cau(self, yid):
        with self.csdl.ket_noi() as kn:
            r = kn.execute('SELECT anh_ma_hoa FROM yeu_cau WHERE id = ?', (yid,)).fetchone()
        if r is None:
            raise LoiNghiepVu('Không tìm thấy yêu cầu này.', 404)
        if r['anh_ma_hoa'] is None:
            raise LoiNghiepVu('Yêu cầu này không có ảnh.', 404)
        return self.mh.giai(r['anh_ma_hoa'])

    def xu_ly_yeu_cau(self, yid, hanh_dong, nguoi):
        yc = self.lay_yeu_cau(yid)
        hop_le = ('mo_cua', 'tu_choi') if yc['loai'] in ('tin_cay_thap', 'nhap_ma') else ('da_xu_ly',)
        if hanh_dong not in hop_le:
            raise LoiNghiepVu(f'Yêu cầu loại "{yc["ten_loai"]}" chỉ nhận: ' +
                              ', '.join(TEN_HANH_DONG_YC[h] for h in hop_le) + '.', 422)
        trang_thai = {'mo_cua': 'da_mo_cua', 'tu_choi': 'tu_choi', 'da_xu_ly': 'da_xu_ly'}[hanh_dong]
        with self.csdl.ket_noi(ghi=True) as kn:
            n = kn.execute("UPDATE yeu_cau SET trang_thai = ?, nguoi_xu_ly = ?, thoi_diem_xu_ly = ? "
                           "WHERE id = ? AND trang_thai = 'cho_xu_ly'", (trang_thai, nguoi, chuoi_tg(), yid)).rowcount
        if n == 0:
            raise LoiNghiepVu(f'Yêu cầu này đã được xử lý ({yc["ten_trang_thai"].lower()}) bởi {yc["nguoi_xu_ly"]} '
                              f'lúc {yc["thoi_diem_xu_ly"]}.', 409)
        if hanh_dong == 'mo_cua' and yc['nhan_vien_id']:
            nv = self._nhan_vien.get(yc['nhan_vien_id'])
            if nv:
                cach = 'nhập mã nhân viên' if yc['loai'] == 'nhap_ma' else 'độ tin cậy nhận diện thấp'
                with self.csdl.ket_noi(ghi=True) as kn:
                    kn.execute('INSERT INTO ra_vao (thoi_diem, loai, nhan_vien_id, ten_hien_thi, do_giong, ghi_chu) '
                               "VALUES (?, 'nhan_vien', ?, ?, ?, ?)",
                               (chuoi_tg(), nv['id'], nv['ho_ten'], yc['do_giong'], f'Bảo vệ {nguoi} duyệt mở cửa ({cach})'))
        log.info('%s xử lý yêu cầu #%s: %s', nguoi, yid, hanh_dong)
        yc = self.lay_yeu_cau(yid)
        self.tram.phat('yeu_cau', yc)
        return yc

    def nhap_ma_nhan_vien(self, may, ma_nv):
        """Phương án dự phòng khi nhận diện thất bại: người ở cổng nhập mã nhân viên. Mã KHÔNG đủ để mở cửa
        (ai cũng có thể biết mã của người khác), nên chỉ tạo yêu cầu để bảo vệ đối chiếu và duyệt."""
        ma_nv = ' '.join((ma_nv or '').split())
        if not ma_nv or len(ma_nv) > 20:
            raise LoiNghiepVu('Nhập mã nhân viên (tối đa 20 ký tự).', 422)
        with self.csdl.ket_noi() as kn:
            r = kn.execute('SELECT id, ho_ten, dang_hoat_dong FROM nhan_vien WHERE ma_nv = ?', (ma_nv,)).fetchone()
        if r is None:
            raise LoiNghiepVu(f'Không có nhân viên mã "{ma_nv}". Kiểm tra lại mã hoặc bấm "Gọi bảo vệ".', 404)
        if not r['dang_hoat_dong']:
            raise LoiNghiepVu('Mã nhân viên này đang bị tạm khóa. Bấm "Gọi bảo vệ" để được hỗ trợ.', 409)
        return self._tao_yeu_cau('nhap_ma', may, nhan_vien_id=r['id'], ten=r['ho_ten'],
                                 noi_dung=f'Người ở cổng nhập mã {ma_nv} ({r["ho_ten"]}). Đối chiếu mặt trước khi mở cửa.')

    def goi_bao_ve(self, may):
        return self._tao_yeu_cau('goi_bao_ve', may, noi_dung='Người ở cổng bấm "Gọi bảo vệ".')

    def _ghi_den(self, nv, do_giong, diem_that):
        tu = chuoi_tg(bay_gio() - timedelta(minutes=self._cai_dat['phut_chong_lap']))
        with self.csdl.ket_noi(ghi=True) as kn:
            if kn.execute("SELECT 1 FROM ra_vao WHERE loai = 'nhan_vien' AND nhan_vien_id = ? AND thoi_diem >= ?",
                          (nv['id'], tu)).fetchone():
                return False
            kn.execute('INSERT INTO ra_vao (thoi_diem, loai, nhan_vien_id, ten_hien_thi, do_giong, diem_that) '
                       "VALUES (?, 'nhan_vien', ?, ?, ?, ?)", (chuoi_tg(), nv['id'], nv['ho_ten'], round(do_giong, 3),
                                                             round(diem_that, 3)))
        return True

    def ghi_ra_vao(self, loai, ten='', nhan_vien_id=None, nguoi_la_id=None, diem_that=None, ghi_chu=''):
        with self.csdl.ket_noi(ghi=True) as kn:
            kn.execute('INSERT INTO ra_vao (thoi_diem, loai, nhan_vien_id, ten_hien_thi, nguoi_la_id, diem_that, ghi_chu) '
                       'VALUES (?, ?, ?, ?, ?, ?, ?)',
                       (chuoi_tg(), loai, nhan_vien_id, ten, nguoi_la_id,
                        None if diem_that is None else round(diem_that, 3), ghi_chu))

    def trang_thai_cong(self):
        bay = time.time()
        return [{'may': k, 'giay_tu_khung_cuoi': round(bay - t, 1), 'mat_camera': bay - t > GIAY_MAT_CAMERA}
                for k, t in sorted(self._lan_cuoi_khung.items())]

    # ================= người lạ =================
    def _ghi_nguoi_la(self, m, anh, mat_khac=()):
        tu = chuoi_tg(bay_gio() - timedelta(minutes=PHUT_GOP_NGUOI_LA))
        nguong = self._cai_dat['nguong_nhan_dien']
        with self.csdl.ket_noi() as kn:
            gan = kn.execute("SELECT id, vector_ma_hoa FROM nguoi_la WHERE vector_ma_hoa IS NOT NULL AND "
                             "(trang_thai = 'cho_duyet' OR lan_cuoi >= ?)", (tu,)).fetchall()
        tot, chon = nguong, None
        for r in gan:
            d = 1.0 - float(self.mh.giai_vector(r['vector_ma_hoa']) @ m['vector'])
            if d < tot:
                tot, chon = d, r['id']
        if chon is not None:
            with self.csdl.ket_noi(ghi=True) as kn:
                kn.execute('UPDATE nguoi_la SET lan_cuoi = ?, so_lan_thay = so_lan_thay + 1 WHERE id = ?', (chuoi_tg(), chon))
            nl = self.lay_nguoi_la(chon)
            self.tram.phat('nguoi_la', nl)
            return nl
        # lưu cả ảnh cắt (có bối cảnh cho bảo vệ); mặt người không liên quan bị làm mờ trước khi lưu
        anh_mat = ma_hoa_jpeg(thu_nho(lam_mo_mat(anh, mat_khac), 320))
        with self.csdl.ket_noi(ghi=True) as kn:
            nid = kn.execute('INSERT INTO nguoi_la (anh_ma_hoa, vector_ma_hoa, diem_that, lan_dau, lan_cuoi) '
                             'VALUES (?, ?, ?, ?, ?)', (self.mh.ma(anh_mat), self.mh.ma_vector(m['vector']),
                                                        round(m['diem_that'], 3), chuoi_tg(), chuoi_tg())).lastrowid
        log.info('Người lạ mới #%s vào hàng chờ', nid)
        nl = self.lay_nguoi_la(nid)
        self.tram.phat('nguoi_la', nl)
        return nl

    @staticmethod
    def _nl_ra_ngoai(r):
        return {'id': r['id'], 'trang_thai': r['trang_thai'], 'ten_trang_thai': TRANG_THAI_NGUOI_LA[r['trang_thai']],
                'co_anh': r['co_anh'] == 1, 'diem_that': r['diem_that'], 'lan_dau': r['lan_dau'], 'lan_cuoi': r['lan_cuoi'],
                'so_lan_thay': r['so_lan_thay'], 'nguoi_xu_ly': r['nguoi_xu_ly'], 'thoi_diem_xu_ly': r['thoi_diem_xu_ly'],
                'nhan_vien_id': r['nhan_vien_id']}

    _COT_NL = ('id, trang_thai, anh_ma_hoa IS NOT NULL AS co_anh, diem_that, lan_dau, lan_cuoi, so_lan_thay, '
               'nguoi_xu_ly, thoi_diem_xu_ly, nhan_vien_id')

    def lay_nguoi_la(self, nid):
        with self.csdl.ket_noi() as kn:
            r = kn.execute(f'SELECT {self._COT_NL} FROM nguoi_la WHERE id = ?', (nid,)).fetchone()
        if r is None:
            raise LoiNghiepVu('Không tìm thấy người lạ này.', 404)
        return self._nl_ra_ngoai(r)

    def hang_cho(self, trang_thai='cho_duyet', gioi_han=100):
        if trang_thai not in (*TRANG_THAI_NGUOI_LA, 'tat_ca'):
            raise LoiNghiepVu('Trạng thái lọc không hợp lệ.', 422)
        dk, ts = ('', ()) if trang_thai == 'tat_ca' else ('WHERE trang_thai = ?', (trang_thai,))
        with self.csdl.ket_noi() as kn:
            hang = kn.execute(f'SELECT {self._COT_NL} FROM nguoi_la {dk} ORDER BY lan_cuoi DESC LIMIT ?',
                              (*ts, gioi_han)).fetchall()
            so_cho = kn.execute("SELECT COUNT(*) FROM nguoi_la WHERE trang_thai = 'cho_duyet'").fetchone()[0]
        return {'muc': [self._nl_ra_ngoai(r) for r in hang], 'so_cho_duyet': so_cho}

    def anh_nguoi_la(self, nid):
        with self.csdl.ket_noi() as kn:
            r = kn.execute('SELECT anh_ma_hoa FROM nguoi_la WHERE id = ?', (nid,)).fetchone()
        if r is None:
            raise LoiNghiepVu('Không tìm thấy người lạ này.', 404)
        if r['anh_ma_hoa'] is None:
            raise LoiNghiepVu('Ảnh đã được xóa theo hạn lưu trữ.', 410)
        return self.mh.giai(r['anh_ma_hoa'])

    def xu_ly_nguoi_la(self, nid, hanh_dong, nguoi):
        if hanh_dong not in ('cho_vao', 'tu_choi'):
            raise LoiNghiepVu('Hành động không hợp lệ.', 422)
        with self.csdl.ket_noi(ghi=True) as kn:
            r = kn.execute('SELECT trang_thai, nguoi_xu_ly, thoi_diem_xu_ly FROM nguoi_la WHERE id = ?', (nid,)).fetchone()
            if r is None:
                raise LoiNghiepVu('Không tìm thấy người lạ này.', 404)
            if r['trang_thai'] != 'cho_duyet':
                raise LoiNghiepVu(f'Người này đã được xử lý ({TRANG_THAI_NGUOI_LA[r["trang_thai"]].lower()}) '
                                  f'bởi {r["nguoi_xu_ly"]} lúc {r["thoi_diem_xu_ly"]}.', 409)
            kn.execute('UPDATE nguoi_la SET trang_thai = ?, nguoi_xu_ly = ?, thoi_diem_xu_ly = ? WHERE id = ?',
                       (hanh_dong, nguoi, chuoi_tg(), nid))
            loai = 'khach_duoc_duyet' if hanh_dong == 'cho_vao' else 'tu_choi'
            kn.execute('INSERT INTO ra_vao (thoi_diem, loai, ten_hien_thi, nguoi_la_id, ghi_chu) VALUES (?, ?, ?, ?, ?)',
                       (chuoi_tg(), loai, f'Người lạ #{nid}', nid, f'Xử lý bởi {nguoi}'))
        nl = self.lay_nguoi_la(nid)
        self.tram.phat('nguoi_la', nl)
        return nl

    def dang_ky_tu_nguoi_la(self, nid, d, nguoi):
        with self.csdl.ket_noi() as kn:
            r = kn.execute('SELECT trang_thai, anh_ma_hoa, vector_ma_hoa FROM nguoi_la WHERE id = ?', (nid,)).fetchone()
        if r is None:
            raise LoiNghiepVu('Không tìm thấy người lạ này.', 404)
        if r['trang_thai'] == 'da_dang_ky':
            raise LoiNghiepVu('Người này đã được đăng ký thành nhân viên.', 409)
        if r['vector_ma_hoa'] is None:
            raise LoiNghiepVu('Ảnh và dữ liệu khuôn mặt đã bị xóa theo hạn lưu trữ, không đăng ký từ đây được. '
                              'Hãy đăng ký trực tiếp ở trang Nhân viên.', 410)
        vector = self.mh.giai_vector(r['vector_ma_hoa'])
        khac, dist = self.so_khop(vector)
        if khac is not None and dist < self._cai_dat['nguong_nhan_dien']:
            ten = self._nhan_vien.get(khac, {}).get('ho_ten', f'#{khac}')
            raise LoiNghiepVu(f'Khuôn mặt này giống nhân viên đã có: {ten}. Không đăng ký một người hai lần.', 409)
        nv = self.tao_nhan_vien(d)
        try:
            import cv2
            anh = cv2.imdecode(np.frombuffer(self.mh.giai(r['anh_ma_hoa']), np.uint8), cv2.IMREAD_COLOR)
            nv = self._luu_khuon_mat(nv['id'], 'thang', vector, anh)
        except Exception:
            self.xoa_nhan_vien(nv['id'])
            raise
        with self.csdl.ket_noi(ghi=True) as kn:
            kn.execute("UPDATE nguoi_la SET trang_thai = 'da_dang_ky', nguoi_xu_ly = ?, thoi_diem_xu_ly = ?, "
                       'nhan_vien_id = ? WHERE id = ?', (nguoi, chuoi_tg(), nv['id'], nid))
        self.tram.phat('nguoi_la', self.lay_nguoi_la(nid))
        return nv

    def don_anh_nguoi_la(self):
        """Xóa ảnh và vector của người lạ quá số ngày lưu. Giữ lại dòng nhật ký (giờ, trạng thái)."""
        han = chuoi_tg(bay_gio() - timedelta(days=self._cai_dat['ngay_giu_anh_nguoi_la']))
        with self.csdl.ket_noi(ghi=True) as kn:
            so = kn.execute('UPDATE nguoi_la SET anh_ma_hoa = NULL, vector_ma_hoa = NULL '
                            'WHERE lan_cuoi < ? AND (anh_ma_hoa IS NOT NULL OR vector_ma_hoa IS NOT NULL)', (han,)).rowcount
        if so:
            log.info('Đã xóa ảnh của %s người lạ quá %s ngày', so, self._cai_dat['ngay_giu_anh_nguoi_la'])
        return so

    # ================= nhật ký ra vào =================
    def _loc_ra_vao(self, tu='', den='', loai='', tim=''):
        dk, ts = [], []
        for gia_tri, ten in ((tu, 'từ ngày'), (den, 'đến ngày')):
            if gia_tri:
                try:
                    datetime.strptime(gia_tri, '%Y-%m-%d')
                except ValueError:
                    raise LoiNghiepVu(f'Ngày lọc "{ten}" không hợp lệ, cần dạng NNNN-TT-NN.', 422)
        if tu and den and tu > den:
            raise LoiNghiepVu('"Từ ngày" phải trước hoặc bằng "đến ngày".', 422)
        if tu:
            dk.append('thoi_diem >= ?'); ts.append(tu + ' 00:00:00')
        if den:
            dk.append('thoi_diem <= ?'); ts.append(den + ' 23:59:59')
        if loai:
            if loai not in LOAI_RA_VAO:
                raise LoiNghiepVu('Loại lọc không hợp lệ.', 422)
            dk.append('loai = ?'); ts.append(loai)
        if tim.strip():
            dk.append('ten_hien_thi LIKE ?'); ts.append('%' + tim.strip() + '%')
        return ('WHERE ' + ' AND '.join(dk)) if dk else '', ts

    def nhat_ky(self, tu='', den='', loai='', tim='', trang=1, co_trang=50):
        where, ts = self._loc_ra_vao(tu, den, loai, tim)
        trang = max(1, trang)
        with self.csdl.ket_noi() as kn:
            tong = kn.execute(f'SELECT COUNT(*) FROM ra_vao {where}', ts).fetchone()[0]
            hang = kn.execute(f'SELECT * FROM ra_vao {where} ORDER BY thoi_diem DESC, id DESC LIMIT ? OFFSET ?',
                              (*ts, co_trang, (trang - 1) * co_trang)).fetchall()
        return {'tong': tong, 'trang': trang, 'co_trang': co_trang,
                'muc': [{**dict(r), 'ten_loai': LOAI_RA_VAO[r['loai']]} for r in hang]}

    def xuat_csv(self, tu='', den='', loai='', tim=''):
        where, ts = self._loc_ra_vao(tu, den, loai, tim)
        with self.csdl.ket_noi() as kn:
            hang = kn.execute(f'SELECT r.*, n.ma_nv FROM ra_vao r LEFT JOIN nhan_vien n ON n.id = r.nhan_vien_id '
                              f'{where} '
                              'ORDER BY r.thoi_diem, r.id', ts).fetchall()
        ra = io.StringIO()
        w = csv.writer(ra)
        w.writerow(['Thời điểm', 'Loại', 'Mã nhân viên', 'Tên', 'Độ giống', 'Điểm người thật', 'Ghi chú'])
        for r in hang:
            w.writerow([r['thoi_diem'], LOAI_RA_VAO[r['loai']], r['ma_nv'] or '', _an_toan_csv(r['ten_hien_thi']),
                        '' if r['do_giong'] is None else r['do_giong'],
                        '' if r['diem_that'] is None else r['diem_that'], _an_toan_csv(r['ghi_chu'])])
        return '﻿' + ra.getvalue()     # BOM để Excel đọc đúng tiếng Việt

    # ================= thống kê =================
    def thong_ke(self):
        hom_nay = bay_gio().strftime('%Y-%m-%d')
        bay_ngay = (bay_gio() - timedelta(days=6)).strftime('%Y-%m-%d')
        with self.csdl.ket_noi() as kn:
            dem = lambda sql, *ts: kn.execute(sql, ts).fetchone()[0]
            ra = {
                'so_nhan_vien': dem('SELECT COUNT(*) FROM nhan_vien'),
                'so_dang_hoat_dong': dem('SELECT COUNT(*) FROM nhan_vien WHERE dang_hoat_dong = 1'),
                'so_chua_du_anh': dem('SELECT COUNT(*) FROM nhan_vien n WHERE (SELECT COUNT(*) FROM khuon_mat k '
                                      'WHERE k.nhan_vien_id = n.id) < 5'),
                'den_hom_nay': dem("SELECT COUNT(DISTINCT nhan_vien_id) FROM ra_vao WHERE loai = 'nhan_vien' "
                                   'AND thoi_diem >= ?', hom_nay),
                'nguoi_la_hom_nay': dem('SELECT COUNT(*) FROM nguoi_la WHERE lan_dau >= ?', hom_nay),
                'cho_duyet': dem("SELECT COUNT(*) FROM nguoi_la WHERE trang_thai = 'cho_duyet'"),
                'gia_mao_hom_nay': dem("SELECT COUNT(*) FROM ra_vao WHERE loai = 'gia_mao' AND thoi_diem >= ?", hom_nay),
                'yeu_cau_cho': dem("SELECT COUNT(*) FROM yeu_cau WHERE trang_thai = 'cho_xu_ly'"),
            }
            ra['gio_den_hom_nay'] = [dict(r) for r in kn.execute(
                "SELECT ten_hien_thi AS ho_ten, MIN(thoi_diem) AS gio_den FROM ra_vao WHERE loai = 'nhan_vien' "
                'AND thoi_diem >= ? GROUP BY nhan_vien_id ORDER BY gio_den', (hom_nay,))]
            theo_ngay = {r['ngay']: r['so'] for r in kn.execute(
                "SELECT substr(thoi_diem, 1, 10) AS ngay, COUNT(*) AS so FROM ra_vao WHERE loai = 'nhan_vien' "
                'AND thoi_diem >= ? GROUP BY ngay', (bay_ngay,))}
            theo_gio = {int(r['gio']): r['so'] for r in kn.execute(
                "SELECT substr(thoi_diem, 12, 2) AS gio, COUNT(*) AS so FROM ra_vao WHERE loai = 'nhan_vien' "
                'AND thoi_diem >= ? GROUP BY gio', (bay_ngay,))}
        ra['luot_7_ngay'] = [{'ngay': (bay_gio() - timedelta(days=i)).strftime('%Y-%m-%d'),
                              'so': theo_ngay.get((bay_gio() - timedelta(days=i)).strftime('%Y-%m-%d'), 0)}
                             for i in range(6, -1, -1)]
        ra['luot_theo_gio'] = [{'gio': g, 'so': theo_gio.get(g, 0)} for g in range(24)]
        ra['cong'] = self.trang_thai_cong()
        return ra


def _an_toan_csv(s):
    """Chặn chèn công thức khi mở CSV bằng Excel (ô bắt đầu bằng = + - @)."""
    s = s or ''
    return "'" + s if s[:1] in ('=', '+', '-', '@', '\t', '\r') else s

