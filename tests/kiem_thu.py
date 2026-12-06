"""
Kiểm thử agent và logic vụ việc (không cần camera, không cần model):
    python tests/kiem_thu.py
Đây là kiểm tra "luật chạy đúng như thiết kế", KHÔNG phải độ chính xác trên dữ liệu thật.
"""
import datetime as dt
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding='utf-8')

import numpy as np

from backend import agent, ma_hoa, mo_hinh
from backend.dich_vu import DichVu
from backend import dich_vu
from backend.theo_doi import Vet, bo_phieu

dat = tong = 0


def kiem(ten, dung):
    global dat, tong
    tong += 1
    dat += bool(dung)
    print(('ĐẠT  ' if dung else 'SAI  ') + ten)


HOM_NAY = '2026-06-15'
nv = {'loai': 'nhan_vien', 'trang_thai': 'dang_lam', 'het_han': ''}
nt = {'loai': 'nha_thau', 'trang_thai': 'dang_lam', 'het_han': '2026-06-01'}

# ----- 1) phân loại và thứ tự ưu tiên -----
for ten, n, gia, mong in [
    ('cư dân hợp lệ', nv, False, 'hop_le'),
    ('người lạ', None, False, 'nguoi_la'),
    ('ảnh giả của người lạ', None, True, 'gia_mao'),
    ('ảnh giả của cư dân', nv, True, 'gia_mao'),
    ('cư dân đã chuyển đi', {**nv, 'trang_thai': 'da_nghi'}, False, 'da_nghi'),
    ('nhân viên dịch vụ hết hạn', nt, False, 'het_han'),
    ('khách còn hạn hôm nay', {**nt, 'loai': 'khach', 'het_han': HOM_NAY}, False, 'hop_le'),
    ('người bị cấm', {**nv, 'trang_thai': 'cam'}, False, 'bi_cam'),
    ('xung đột: vừa cấm vừa hết hạn', {**nt, 'trang_thai': 'cam'}, False, 'bi_cam'),
    ('xung đột: dùng ảnh người bị cấm', {**nv, 'trang_thai': 'cam'}, True, 'bi_cam'),
]:
    kiem(f'phân loại: {ten}', agent.loai_cua(n, gia, HOM_NAY) == mong)

# ----- 2) mức độ -----
for ten, loai, bc, mong in [
    ('người lạ lần đầu', 'nguoi_la', {}, 'vua'),
    ('người lạ đi cùng người quen', 'nguoi_la', {'di_cung': 'A'}, 'thap'),
    ('người lạ ban đêm', 'nguoi_la', {'gio': 23}, 'cao'),
    ('người lạ đã bị từ chối', 'nguoi_la', {'so_lan_truoc': 1, 'quyet_dinh_truoc': 'tu_choi'}, 'cao'),
    ('người lạ từng được cho vào', 'nguoi_la', {'so_lan_truoc': 1, 'quyet_dinh_truoc': 'cho_vao'}, 'thap'),
    ('người lạ đến nhiều lần', 'nguoi_la', {'so_lan_truoc': 3}, 'cao'),
    ('người bị cấm', 'bi_cam', {}, 'cao'),
    ('giả mạo', 'gia_mao', {}, 'cao'),
    ('hết hạn', 'het_han', {}, 'vua'),
    ('mất camera', 'mat_camera', {}, 'vua'),
]:
    kiem(f'mức độ: {ten}', agent.danh_gia(loai, bc)[0] == mong)

# ----- 3) hiểu câu trả lời của bảo vệ -----
tat_ca = set(agent.HANH_DONG)
for cau, mong in [('khách của căn A1203, tên Lan, hôm nay', 'tao_khach'), ('không cho vào', 'tu_choi'),
                  ('hệ thống nhận nhầm rồi', 'bao_nham'), ('cho vào đi', 'cho_vao'), ('gọi thêm người hỗ trợ', 'goi_ho_tro'),
                  ('gia hạn 7 ngày', 'gia_han'), ('trời hôm nay đẹp', None)]:
    kiem(f'hiểu câu: "{cau}"', agent.hieu_cau_tra_loi({}, cau, tat_ca)['hanh_dong'] == mong)
k = agent.hieu_cau_tra_loi({}, 'khách của căn A1203, tên Lan, 3 ngày', tat_ca)
kiem('tách được tên, người tiếp, số ngày', (k['ho_ten'], k['gap_ai'], k['so_ngay']) == ('Lan', 'căn A1203', 3))
kiem('không đề xuất hành động ngoài quyền', agent.hieu_cau_tra_loi({}, 'gia hạn', {'tu_choi'})['hanh_dong'] is None)

# ----- 4) giảm báo động giả -----
vec = np.eye(512, dtype=np.float32)


def phieu(ds):
    v = Vet(1, (0, 0, 100, 100))
    for nid, kc in ds:
        bo_phieu(v, nid, kc, vec[0], None, .55, 3, .07)
    return v.ket_luan


kiem('1 khung chưa kết luận', phieu([(None, .9)]) is None)
kiem('1 khung nhòe giữa 2 khung đúng -> vẫn là người quen', phieu([(1, .3), (1, .8), (1, .3)])['nguoi_id'] == 1)
kiem('chưa chắc (sát ngưỡng) -> xem thêm', phieu([(1, .58)] * 3) is None)
kiem('người lạ rõ ràng -> kết luận sau 3 khung', phieu([(1, .9)] * 3)['nguoi_id'] is None)

dich_vu.LUU_VU_VIEC = True      # vụ việc đang tắt trên web nhưng phần xử lý vẫn được kiểm tra
# ----- 5) vụ việc, gộp, quyền, con người duyệt -----
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as thu_muc:
    d = DichVu(thu_muc)
    ids = [d.bao_su_kien('nguoi_la', None, vec[0]) for _ in range(5)]
    kiem('cùng người lạ 5 lần -> 1 vụ', len(set(ids)) == 1 and d.kho.vu(ids[0])['so_lan'] == 5)
    kiem('người lạ khác -> vụ mới', d.bao_su_kien('nguoi_la', None, vec[1]) != ids[0])
    kiem('hành động lạ bị chặn', d.thuc_hien(ids[0], 'mo_cong', 'quanly', {}) is not None)
    kiem('bảo vệ không được cấm', 'cam' not in d.hanh_dong_cho_phep({'loai': 'nguoi_la', 'nguoi_id': None, 'anh_mat': 'x'}, 'baove'))
    kiem('con người từ chối', d.thuc_hien(ids[0], 'tu_choi', 'baove', {}) is None)
    kiem('không xử lý 2 lần', d.thuc_hien(ids[0], 'cho_vao', 'baove', {}) is not None)
    d.kho.sua_vu(ids[0], cap_nhat='2020-01-01T00:00:00')
    moi = d.kho.vu(d.bao_su_kien('nguoi_la', None, vec[0]))
    kiem('trí nhớ: quay lại sau khi bị từ chối -> mức cao', moi['muc'] == 'cao' and moi['boi_canh']['so_lan_truoc'] == 1)
    cu = (dt.datetime.now() - dt.timedelta(hours=1)).isoformat(timespec='seconds')
    d.kho.sua_vu(moi['id'], tao=cu)
    d.kiem_tra_dinh_ky()
    v = d.kho.vu(moi['id'])
    kiem('quá hạn -> chuyển quản lý, không tự quyết', v['chuyen_cap'] == 1 and v['trang_thai'] == 'cho')
    d.diem[1].luc_khung_cuoi = 1
    d.kiem_tra_dinh_ky()
    kiem('mất camera -> tạo vụ', any(v['loai'] == 'mat_camera' for v in d.kho.ds_vu()))
    d.khan_cap = True
    kiem('khẩn cấp -> không cho từ chối người', 'tu_choi' not in d.hanh_dong_cho_phep(moi, 'quanly'))
    d.kho.don_anh(0)
    kiem('xóa dữ liệu mặt', d.kho.vec_vu(moi['id']) is None)
    d.kho.db.close(); d.danh_ba.db.close()

# ----- 6) cổng, cửa, lảng vảng, đi kèm, vé khách, mã hóa -----
anh = np.zeros((480, 640, 3), np.uint8)
mat = np.full((120, 120, 3), 128, np.uint8)


def vet(ma, nid, x=0, tu_truoc=0):
    v = Vet(ma, (x, 0, 100, 100))
    v.bat_dau = time.time() - tu_truoc
    v.ket_luan = {'nguoi_id': nid, 'gia_mao': False, 'vec': vec[10 + ma], 'khoang_cach': .3, 'face': mat}
    return v


def xet(d, vets, so=1):
    return d._quyet_dinh(anh, vets, so, time.time())


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as goc:
    d = DichVu(os.path.join(goc, 'du_lieu'))
    loai_vu = lambda: [v['loai'] for v in d.kho.ds_vu()]
    d.danh_ba.nguoi[1] = {'id': 1, 'loai': 'nhan_vien', 'ho_ten': 'An', 'danh_xung': '', 'phong_ban': 'A1', 'don_vi': '',
                          'trang_thai': 'dang_lam', 'het_han': ''}
    kq = xet(d, [vet(1, 1)])
    kiem('cư dân ở cổng chính -> chào và mở cửa', kq[0]['trang_thai'] == 'chao' and d.cua_mo(1))
    d.diem[1].cua_mo_den = 0
    xet(d, [vet(3, 1), vet(4, None, 300)])
    kiem('người lạ đi cùng cư dân -> báo đi kèm, cửa không mở', 'di_kem' in loai_vu() and not d.cua_mo(1))
    v = vet(5, None, tu_truoc=60)
    xet(d, [v]); xet(d, [v])
    kiem('người lạ đứng lâu -> báo lảng vảng đúng 1 lần',
         sum(d.kho.vu(i)['loai'] == 'lang_vang' for i in v.cac_vu) == 1)
    kiem('người lạ vừa tới -> chưa báo lảng vảng', len(vet(6, None).cac_vu) == 0)
    d.thuc_hien(v.cac_vu[0], 'cho_vao', 'baove', {})
    kiem('bảo vệ cho vào -> cửa mở và cổng mời vào', d.cua_mo(1) and xet(d, [v])[0]['trang_thai'] == 'chao')
    d.diem[1].cua_mo_den = 0
    d.diem[1].ve = (time.time() + 10, {'id': 1, 'ho_ten': 'Lan'})
    k = vet(7, None)
    kiem('vé khách còn hạn -> chào tên khách, không báo người lạ', xet(d, [k])[0]['chu'] == 'Xin chào Lan' and not k.cac_vu)
    d.khan_cap = True
    kiem('khẩn cấp -> mở mọi cửa', d.cua_mo(1))
    vid = d.bao_su_kien('nguoi_la', None, vec[30], b'anh-goc', b'mat-goc', diem=1)
    r = d.kho.vu(vid)
    tho = open(d.kho.duong_dan(r['anh']), 'rb').read()
    kiem('ảnh ghi ra đĩa đã mã hóa, đọc lại đúng', b'anh-goc' not in tho and ma_hoa.doc_file(d.kho.duong_dan(r['anh'])) == b'anh-goc')
    kiem('khóa nằm ngoài thư mục dữ liệu', os.path.exists(os.path.join(goc, 'khoa_du_lieu.key')))
    kiem('vector đọc lại đúng', np.allclose(d.kho.vec_vu(vid), vec[30]))
    d.kho.db.close(); d.danh_ba.db.close()

# ----- 7) mô hình số -----
chay = lambda ma, ts=None: mo_hinh.chay_kich_ban(ma, ts)['buoc']
cb = lambda ma: {x for b in chay(ma) for x in b['canh_bao']}
kiem('cùng đầu vào -> cùng kết quả', chay('chay_dem') == chay('chay_dem'))
kiem('khói chớp tắt -> không báo cháy', 'chay' not in cb('khoi_nhieu'))
kiem('cháy -> mở khóa dù ban đêm đang khóa, có ghi xung đột',
     any('chay' in b['canh_bao'] and b['khoa'] == 'mở' and b['xung_dot'] and b['den'] == 100 for b in chay('chay_dem')))
kiem('cửa mở khi đang khóa -> cố mở cửa', 'pha_cua' in cb('pha_cua') and 'pha_cua' not in cb('ban_ngay'))
kiem('mất kết nối kéo dài -> báo mất cảm biến, giữ khóa',
     any('mat_cam_bien' in b['canh_bao'] and b['khoa'] == 'khóa' for b in chay('mat_ket_noi')))
kiem('mất điện -> cổng chính mở, đèn không quá 50%',
     all(b['khoa'] == 'mở' and b['den'] <= 50 for b in chay('mat_dien') if not b['cam_bien']['dien']))
b = chay('chay_dem')
kiem('hết khói một lần chưa khóa lại, hết đủ lần mới trở về', b[6]['khoa'] == 'mở' and b[-1]['khoa'] == 'khóa')
tiet_kiem = sum(b['den'] for b in chay('ban_dem', {'dien': 10, 'tien_nghi': 1, 'an_toan': 1}))
thoai_mai = sum(b['den'] for b in chay('ban_dem', {'dien': 1, 'tien_nghi': 10, 'an_toan': 10}))
kiem('ưu tiên điện thì đèn tối hơn ưu tiên an toàn', tiet_kiem < thoai_mai)

print(f'\nKết quả: {dat}/{tong} tình huống đạt')
sys.exit(0 if dat == tong else 1)
