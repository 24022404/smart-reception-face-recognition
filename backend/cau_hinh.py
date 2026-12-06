"""Đường dẫn dữ liệu và các cài đặt (chỉnh được ở trang Quản lý)."""
import json
import os

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THU_MUC_WEB = os.path.join(GOC, 'web')
THU_MUC_DU_LIEU = os.environ.get('THU_MUC_DU_LIEU', os.path.join(GOC, 'du_lieu'))

MAC_DINH = {
    'ten_nha_may': 'Khu đô thị — Cổng chính',
    'chong_gia_mao': True,
    'giong_noi': True,
    'giay_lang_vang': 30,     # người chưa được vào đứng lâu hơn -> báo lảng vảng
    'lam_mo_truc_tiep': True, # làm mờ mặt người không cần xử lý trên hình trực tiếp
    'so_khung': 3,            # số khung hình phải xem trước khi kết luận
    'vung_nghi_ngo': 0.07,    # khoảng cách trên ngưỡng một chút -> "chưa chắc", xem thêm
    'phut_gop': 10,           # cùng đối tượng trong khoảng này -> gộp vào một vụ việc
    'phut_chuyen_cap': 2,     # bảo vệ chưa xử lý sau ngần này phút -> báo quản lý
    'ngay_giu_anh': 7,        # tự xóa ảnh và vector người lạ
    'llm_url': '',            # địa chỉ API kiểu OpenAI, để trống = chỉ dùng luật
    'llm_model': '',
    'llm_khoa': '',
}
GIOI_HAN = {'so_khung': (1, 8), 'vung_nghi_ngo': (0.0, 0.2), 'phut_gop': (1, 240),
            'phut_chuyen_cap': (1, 120), 'ngay_giu_anh': (0, 90),
            'giay_lang_vang': (5, 600)}


class CaiDat:
    def __init__(self, thu_muc):
        self.file = os.path.join(thu_muc, 'cai_dat.json')
        self.d = dict(MAC_DINH)
        self.rieng = {}                       # mật khẩu đã băm
        if os.path.exists(self.file):
            with open(self.file, encoding='utf-8') as f:
                luu = json.load(f)
            self.rieng = luu.pop('_rieng', {})
            self.d.update({k: v for k, v in luu.items() if k in MAC_DINH})
            if 'công nghiệp' in self.d['ten_nha_may']:     # tên cổng mặc định của bản cũ
                self.d['ten_nha_may'] = MAC_DINH['ten_nha_may']

    def luu(self):
        tam = self.file + '.tam'
        with open(tam, 'w', encoding='utf-8') as f:
            json.dump({**self.d, '_rieng': self.rieng}, f, ensure_ascii=False, indent=2)
        os.replace(tam, self.file)

    def sua(self, moi):
        for k, v in moi.items():
            if k not in MAC_DINH:
                continue
            kieu = type(MAC_DINH[k])
            if kieu is bool:
                v = bool(v)
            elif kieu in (int, float):
                thap, cao = GIOI_HAN[k]
                v = min(cao, max(thap, kieu(v)))
            else:
                v = str(v).strip()[:300]
                if k == 'llm_khoa' and not v:     # ô khóa để trống = giữ khóa cũ
                    continue
                if k == 'llm_khoa' and v == '-':
                    v = ''
            self.d[k] = v
        self.luu()

    def cong_khai(self):
        d = dict(self.d)
        d['llm_co_khoa'] = bool(d.pop('llm_khoa'))
        return d
