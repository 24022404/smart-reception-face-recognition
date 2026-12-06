"""Phát hiện hành vi bất thường ở cổng bằng LUẬT ĐƠN GIẢN (không dùng mô hình học máy), dễ giải thích.

Đầu vào: các vết mặt (mã theo dõi do luồng theo mặt ở trình duyệt gán) gửi lên định kỳ, và các lần
xác thực (cửa mở cho một nhân viên). Hai luật:

1. ĐI KÈM: cửa mở cho một nhân viên lúc t. Người KHÁC đang đứng trước camera lúc cửa mở, hoặc xuất hiện trong
   W giây sau đó (W = giay_di_kem), mà không tự xác thực được trước khi hết W giây, thì báo
   "k người qua cửa với một lần xác thực". Người đã rời khỏi hình trước khi cửa mở không tính (không thể qua cửa).
   Kết luận lúc hết W giây, để người đi cùng kịp được nhận diện.
2. LẢNG VẢNG: một người (vết mặt) có mặt liên tục trước camera từ N giây trở lên (N = giay_lang_vang) mà
   không phải nhân viên đã được nhận ra thì báo một lần cho vết đó.
"""
from dataclasses import dataclass, field

GIAY_BO_VET = 10.0      # vết không thấy lại sau ngần này giây thì quên hẳn
GIAY_DUT_QUANG = 1.5    # mất dấu ngắn hơn ngần này vẫn coi là "có mặt liên tục"


@dataclass
class Vet:
    dau: float
    cuoi: float
    lien_tuc_tu: float
    danh_tinh: str = ''            # '', 'nhan_vien', 'nguoi_la', 'gia_mao'
    da_xac_thuc: bool = False
    da_bao_lang_vang: bool = False


@dataclass
class LanXacThuc:
    vet_id: int
    luc: float
    ten: str
    nguoi_khac: set = field(default_factory=set)


class LuatBatThuong:
    def __init__(self, giay_lang_vang=20, giay_di_kem=4):
        self.giay_lang_vang = giay_lang_vang
        self.giay_di_kem = giay_di_kem
        self.vet = {}
        self.cho_ket_luan = []

    def dat_nguong(self, giay_lang_vang, giay_di_kem):
        self.giay_lang_vang, self.giay_di_kem = giay_lang_vang, giay_di_kem

    def cap_nhat(self, ds_vet_id, luc):
        """Các vết đang thấy lúc `luc`. Trả về danh sách cảnh báo mới: [{'loai', 'noi_dung', 'vet'}]."""
        canh_bao = []
        for vid in ds_vet_id:
            v = self.vet.get(vid)
            if v is None:
                v = self.vet[vid] = Vet(dau=luc, cuoi=luc, lien_tuc_tu=luc)
            elif luc - v.cuoi > GIAY_DUT_QUANG:
                v.lien_tuc_tu = luc
            v.cuoi = luc
            for lx in self.cho_ket_luan:
                if vid != lx.vet_id and luc <= lx.luc + self.giay_di_kem:
                    lx.nguoi_khac.add(vid)
            if (not v.da_bao_lang_vang and v.danh_tinh != 'nhan_vien'
                    and luc - v.lien_tuc_tu >= self.giay_lang_vang):
                v.da_bao_lang_vang = True
                ai = {'nguoi_la': 'Người lạ', 'gia_mao': 'Đối tượng nghi giả mạo'}.get(v.danh_tinh, 'Một người chưa nhận ra')
                canh_bao.append({'loai': 'lang_vang', 'vet': vid,
                                 'noi_dung': f'{ai} đứng trước cổng liên tục {int(luc - v.lien_tuc_tu)} giây '
                                             f'(ngưỡng {self.giay_lang_vang} giây).'})
        canh_bao += self._ket_luan_di_kem(luc)
        for vid in [k for k, v in self.vet.items() if luc - v.cuoi > GIAY_BO_VET]:
            del self.vet[vid]
        return canh_bao

    def danh_dau(self, vet_id, danh_tinh, luc):
        v = self.vet.setdefault(vet_id, Vet(dau=luc, cuoi=luc, lien_tuc_tu=luc))
        v.danh_tinh = danh_tinh

    def xac_thuc(self, vet_id, ten, luc):
        """Cửa vừa mở cho nhân viên ở vết `vet_id`."""
        v = self.vet.setdefault(vet_id, Vet(dau=luc, cuoi=luc, lien_tuc_tu=luc))
        v.danh_tinh, v.da_xac_thuc = 'nhan_vien', True
        lx = LanXacThuc(vet_id, luc, ten)
        for vid, k in self.vet.items():          # người đang đứng đó lúc cửa mở (mất dấu ngắn vẫn tính)
            if vid != vet_id and k.cuoi >= luc - GIAY_DUT_QUANG:
                lx.nguoi_khac.add(vid)
        self.cho_ket_luan.append(lx)

    def _ket_luan_di_kem(self, luc):
        ra, con = [], []
        for lx in self.cho_ket_luan:
            if luc <= lx.luc + self.giay_di_kem:
                con.append(lx)
                continue
            di_kem = [vid for vid in lx.nguoi_khac if not (vid in self.vet and self.vet[vid].da_xac_thuc)]
            if di_kem:
                ra.append({'loai': 'di_kem', 'vet': lx.vet_id,
                           'noi_dung': f'{len(di_kem) + 1} người qua cửa với một lần xác thực của {lx.ten} '
                                       f'({len(di_kem)} người đi kèm chưa xác thực).'})
        self.cho_ket_luan = con
        return ra
