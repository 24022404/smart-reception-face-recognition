"""
Mô hình số (Digital Twin) của cổng. Chạy hoàn toàn bằng luật xác định, không dùng AI:
cùng đầu vào luôn cho cùng kết quả. Không điều khiển cửa của hệ thống đang chạy.

  - Khóa cửa: nhiều luật cùng đề xuất -> luật ưu tiên cao thắng, ghi lại xung đột.
  - Đèn: tối ưu đa mục tiêu (điện - tiện nghi - an toàn) trong các mức 0/20/50/100 %.
  - Cảm biến: khói phải báo 3 lần liên tiếp mới tin, hết 3 lần mới tắt báo động; mất dữ liệu quá 2 bước thì báo mất kết nối.
"""

MUC_DEN = (0, 20, 50, 100)
TRONG_SO = {'dien': 3, 'tien_nghi': 4, 'an_toan': 6}
KHOI_LIEN_TIEP = 3
MAT_DU_LIEU = 2

# mỗi bước = 10 giây. Chỉ ghi những gì THAY ĐỔI so với bước trước.
GOC = {'dem': False, 'nguoi': 0, 'khoi': False, 'dien': True, 'tiep_xuc_mo': False, 'duoc_phep': False, 'ket_noi': True}
KICH_BAN = {
    'ban_ngay': ('Ngày thường có người ra vào', 1, [
        {}, {'nguoi': 1}, {'duoc_phep': True}, {'tiep_xuc_mo': True}, {'tiep_xuc_mo': False, 'duoc_phep': False, 'nguoi': 0}, {}]),
    'ban_dem': ('Ban đêm vắng, tiết kiệm điện', 1, [
        {'dem': True}, {}, {'nguoi': 1}, {}, {'nguoi': 0}, {}]),
    'pha_cua': ('Cố mở cửa lúc ban đêm', 1, [
        {'dem': True}, {'nguoi': 1}, {}, {'tiep_xuc_mo': True}, {}, {'tiep_xuc_mo': False, 'nguoi': 0}]),
    'khoi_nhieu': ('Cảm biến khói bị nhiễu', 1, [
        {}, {'khoi': True}, {'khoi': False}, {}, {'khoi': True}, {'khoi': False}]),
    'chay_dem': ('Cháy thật lúc ban đêm', 1, [
        {'dem': True}, {'khoi': True}, {}, {}, {'nguoi': 2}, {}, {'khoi': False}, {}, {}]),
    'mat_dien': ('Mất điện', 1, [
        {'dem': True, 'nguoi': 1}, {'dien': False}, {}, {}, {'dien': True}, {}]),
    'mat_ket_noi': ('Cảm biến mất kết nối', 1, [
        {'nguoi': 1}, {'ket_noi': False}, {}, {}, {}, {'ket_noi': True}]),
}


def luat_khoa(c, chay, mat_kn, diem):
    """Các luật đang đúng cho ổ khóa: [(ưu tiên, tên luật, nhóm, giá trị)]."""
    ds = [(10, 'Mặc định cửa khóa', 'An ninh', 'khóa')]
    if c['duoc_phep']:
        ds.append((50, 'Người hợp lệ được mở cửa', 'Tiện nghi', 'mở'))
    if c['dem']:
        ds.append((60, 'Ban đêm giữ khóa, bảo vệ xác nhận mới mở', 'An ninh', 'khóa'))
    if mat_kn:
        ds.append((70, 'Mất cảm biến thì giữ khóa, cử người đến', 'An ninh', 'khóa'))
    if not c['dien']:
        ds.append((80, 'Mất điện: mở cổng để thoát hiểm', 'An toàn', 'mở'))
    if chay:
        ds.append((100, 'Cháy: mở khóa để thoát hiểm', 'An toàn', 'mở'))
    return ds


def chon_den(c, chay, trong_so):
    """Chọn mức đèn có tổng chi phí thấp nhất. Trả về (mức, bảng chi phí)."""
    can_tien_nghi = 100 if c['nguoi'] and c['dem'] else 50 if c['nguoi'] else 0
    can_an_toan = 100 if chay else 50 if c['dem'] and c['nguoi'] else 20 if c['dem'] else 0
    # ràng buộc cứng: cháy thì sáng hết cỡ; mất điện chỉ còn pin (tối đa 50 %)
    cho_phep = [100] if chay else list(MUC_DEN)
    if not c['dien']:
        cho_phep = [m for m in MUC_DEN if m <= 50]
    bang = {}
    for m in cho_phep:
        bang[m] = round(trong_so['dien'] * m / 100
                        + trong_so['tien_nghi'] * max(0, can_tien_nghi - m) / 100
                        + trong_so['an_toan'] * max(0, can_an_toan - m) / 100, 2)
    return min(bang, key=lambda m: (bang[m], m)), bang


def chay_kich_ban(ma, trong_so=None):
    """Chạy một kịch bản, trả về từng bước: cảm biến, quyết định, xung đột, cảnh báo."""
    ten, diem, thay_doi = KICH_BAN[ma]
    ts = {k: min(10, max(0, float((trong_so or {}).get(k, v)))) for k, v in TRONG_SO.items()}
    c, khoi, mat, da_bao, cac_buoc = dict(GOC), 0, 0, set(), []
    chay, sach = False, 0
    for i, td in enumerate(thay_doi):
        c.update(td)
        mat = 0 if c['ket_noi'] else mat + 1
        mat_kn = mat > MAT_DU_LIEU
        khoi = khoi + 1 if c['khoi'] else 0
        # đã báo cháy thì giữ trạng thái, hết khói đủ số lần mới trở lại bình thường
        sach = 0 if c['khoi'] else sach + 1
        chay = khoi >= KHOI_LIEN_TIEP or (chay and sach < KHOI_LIEN_TIEP)
        ds = sorted(luat_khoa(c, chay, mat_kn, diem), reverse=True)
        thang = ds[0]
        # xung đột: luật (ngoài mặc định) đòi giá trị khác với luật thắng
        xung_dot = [f'"{thang[1]}" ({thang[2]}) thắng "{r[1]}" ({r[2]})' for r in ds[1:] if r[3] != thang[3] and r[0] > 10]
        den, bang = chon_den(c, chay, ts)
        canh_bao, ghi_chu = [], []
        if c['tiep_xuc_mo'] and thang[3] == 'khóa':
            canh_bao.append('pha_cua')
        if chay:
            canh_bao.append('chay')
        if mat_kn:
            canh_bao.append('mat_cam_bien')
        if chay and not c['khoi']:
            ghi_chu.append(f'Hết khói {sach}/{KHOI_LIEN_TIEP}, vẫn giữ trạng thái cháy')
        if c['khoi'] and not chay:
            ghi_chu.append(f'Có tín hiệu khói {khoi}/{KHOI_LIEN_TIEP}, chờ xác nhận thêm')
        if not c['ket_noi'] and not mat_kn:
            ghi_chu.append('Dữ liệu cảm biến đang trễ, tạm dùng giá trị gần nhất')
        moi = [x for x in canh_bao if x not in da_bao]
        da_bao.update(moi)
        cac_buoc.append({'giay': i * 10, 'cam_bien': dict(c), 'khoa': thang[3], 'luat': thang[1], 'den': den,
                         'chi_phi': bang, 'xung_dot': xung_dot, 'canh_bao': canh_bao, 'canh_bao_moi': moi,
                         'ghi_chu': ghi_chu})
    return {'ten': ten, 'diem': diem, 'trong_so': ts, 'buoc': cac_buoc}
