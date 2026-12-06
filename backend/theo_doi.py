"""
Theo dõi khuôn mặt qua nhiều khung hình rồi mới kết luận (giảm báo động giả).
  - Mặt quá nhỏ / mờ -> không tính phiếu.
  - Cần đủ `so_khung` phiếu và quá nửa phiếu trùng nhau mới kết luận.
  - Khoảng cách chỉ hơi vượt ngưỡng ("chưa chắc") -> xem gấp đôi số khung trước khi gọi là người lạ.
"""
from collections import Counter

import numpy as np


class Vet:
    """Một khuôn mặt đang đứng trước camera."""

    def __init__(self, ma, box):
        self.ma, self.box = ma, box
        self.phieu = []          # (id người hoặc None, khoảng cách, vector)
        self.that = []           # điểm "mặt thật"
        self.ket_luan = None     # {'nguoi_id', 'gia_mao', 'vec', 'khoang_cach'}
        self.lech = 0
        self.bat_dau = self.luc_thay = self.luc_xem = 0.0
        self.da_bao = False
        self.cac_vu = []         # mọi vụ việc đã tạo cho mặt này
        self.da_lang_vang = self.da_di_kem = False
        self.theo_ve = None      # tên khách nếu đã quét vé hợp lệ


def trung(a, b):
    """Hai khung có phải cùng một mặt ở khung hình trước không (tâm đủ gần, cỡ tương đương)."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    xa = abs((ax + aw / 2) - (bx + bw / 2))
    ya = abs((ay + ah / 2) - (by + bh / 2))
    return xa < max(aw, bw) * 0.8 and ya < max(ah, bh) * 0.8 and 0.5 < aw / max(bw, 1) < 2


class BoTheoDoi:
    def __init__(self):
        self.vet, self.so = {}, 0

    def cap_nhat(self, cac_box, gio):
        """Ghép khung mới với vết cũ. Trả về danh sách vết theo đúng thứ tự cac_box."""
        for k in [k for k, v in self.vet.items() if gio - v.luc_thay > 2.5]:
            del self.vet[k]
        ra, da_dung = [], set()
        for box in cac_box:
            ung = [v for k, v in self.vet.items() if k not in da_dung and trung(v.box, box)]
            if ung:
                v = min(ung, key=lambda v: abs(v.box[0] - box[0]) + abs(v.box[1] - box[1]))
            else:
                self.so += 1
                v = self.vet[self.so] = Vet(self.so, box)
                v.bat_dau = gio
            v.box, v.luc_thay = box, gio
            da_dung.add(v.ma)
            ra.append(v)
        return ra


def bo_phieu(v, nguoi_id, kc, vec, diem_that, nguong, so_khung, vung_nghi_ngo):
    """Thêm 1 phiếu. Trả về 'moi' (vừa kết luận / đổi kết luận), 'cu' (giữ nguyên) hoặc 'cho' (chưa đủ)."""
    quen = nguoi_id if nguoi_id is not None and kc < nguong else None
    if diem_that is not None:
        v.that.append(diem_that)
        del v.that[:-max(3, so_khung)]
    gia = len(v.that) >= min(2, so_khung) and float(np.mean(v.that)) < 0.5

    if v.ket_luan is not None:
        # Đã kết luận: chỉ đổi khi 2 lần liên tiếp khác
        khac = quen != v.ket_luan['nguoi_id'] or gia != v.ket_luan['gia_mao']
        v.lech = v.lech + 1 if khac else 0
        if v.lech < 2:
            return 'cu'
        v.ket_luan, v.phieu, v.lech, v.da_bao, v.cac_vu = None, [], 0, False, []
        v.da_lang_vang = v.da_di_kem = False
        v.theo_ve = None
        v.bat_dau = v.luc_thay

    v.phieu.append((quen, kc, vec))
    del v.phieu[:-so_khung * 2]
    if len(v.phieu) < so_khung:
        return 'cho'
    ai, so = Counter(p[0] for p in v.phieu).most_common(1)[0]
    if so * 2 <= len(v.phieu):
        if len(v.phieu) < so_khung * 2:
            return 'cho'
        ai = None
    chon = [p for p in v.phieu if p[0] == ai] or v.phieu
    kc_tot = min(p[1] for p in chon)
    if ai is None and not gia and kc_tot < nguong + vung_nghi_ngo and len(v.phieu) < so_khung * 2:
        return 'cho'
    vec_tb = np.mean([p[2] for p in chon], axis=0)
    vec_tb = vec_tb / (np.linalg.norm(vec_tb) or 1)
    v.ket_luan = {'nguoi_id': ai, 'gia_mao': gia, 'vec': vec_tb.astype(np.float32), 'khoang_cach': kc_tot}
    return 'moi'
