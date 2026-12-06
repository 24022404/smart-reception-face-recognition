"""Đánh giá độ chính xác và độ bền nhận diện (mục I.1 và I.4), so model gốc với model tinh chỉnh.

Dữ liệu: ảnh LFW (Labeled Faces in the Wild, bộ ảnh công khai dùng cho nghiên cứu nhận diện khuôn mặt),
TẢI LÚC CHẠY vào danh_gia/du_lieu/ (thư mục này nằm trong .gitignore, không đưa lên git, không vào gói zip).

Model so sánh:
- "gốc": SFace (OpenCV Zoo, giấy phép Apache 2.0) - model nhận diện công khai mà notebook 01/02 của đồ án đã đem
  ra so. Model gốc thật sự của bản cũ là ArcFace qua deepface/TensorFlow; dự án đã bỏ TensorFlow nên không chạy lại
  được ở đây (ghi rõ trong kết quả).
- "tinh chỉnh": mo_hinh/model_tinh_chinh.onnx (MobileNetV2 tinh chỉnh, đang dùng trong hệ thống).
Cả hai dùng chung bộ tìm mặt YuNet của hệ thống. Mặt được căn theo đúng cách của từng model.

Cách đo (giống lúc chạy ở cổng):
- 30 "người quen" (nhân viên), đăng ký 5 ảnh mỗi người; ảnh còn lại (tối đa 10/người) để thử.
- Người lạ: những người không đăng ký, tối đa 3 ảnh/người.
- Mỗi ảnh thử: tìm nhân viên gần nhất (khoảng cách cosin), dưới ngưỡng thì "chào tên", không thì "người lạ".
- Ngưỡng chọn trên NỬA "chọn ngưỡng" (lớn nhất mà người lạ bị nhận nhầm <= 1%), số liệu báo trên NỬA "kiểm tra"
  (người và ảnh khác), để con số không bị "học tủ".
- ROC: so từng cặp ảnh (cùng người / khác người) trên toàn bộ ảnh.
- Độ bền: biến đổi ảnh thử của người quen (thiếu sáng, mờ, mặt nhỏ, khẩu trang tổng hợp) và chia theo góc nghiêng.

Chạy:  python -m danh_gia.do_nhan_dien            (lần đầu cần mạng để tải khoảng 15 MB ảnh và 37 MB model)
Kết quả: danh_gia/ket_qua/nhan_dien.json, danh_gia/ket_qua/ben_vung.json
"""
import argparse
import hashlib
import json
import random
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

GOC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GOC))
from backend.nhan_dien import MAU_112, BoNhanDien  # noqa: E402

THU_MUC = GOC / 'danh_gia' / 'du_lieu'
KET_QUA = GOC / 'danh_gia' / 'ket_qua'
NGUON_LFW = [
    'http://vis-www.cs.umass.edu/lfw/images/{ten}/{ten}_{so:04d}.jpg',        # trang chính thức của LFW
    'https://raw.githubusercontent.com/Ryao01/lfw/main/{ten}/{ten}_{so:04d}.jpg',   # bản sao trên GitHub
]
SFACE = {'file': 'face_recognition_sface_2021dec.onnx',
         'url': 'https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx',
         'sha256': '0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79'}

# Người có nhiều ảnh trong LFW (ứng viên "người quen") và người khác (chỉ dùng làm người lạ).
NHIEU_ANH = '''George_W_Bush Colin_Powell Tony_Blair Donald_Rumsfeld Gerhard_Schroeder Ariel_Sharon Hugo_Chavez
Junichiro_Koizumi Jean_Chretien John_Ashcroft Jacques_Chirac Serena_Williams Vladimir_Putin Luiz_Inacio_Lula_da_Silva
Gloria_Macapagal_Arroyo Arnold_Schwarzenegger Jennifer_Capriati Lleyton_Hewitt Laura_Bush Hans_Blix Alejandro_Toledo
Nestor_Kirchner Andre_Agassi Alvaro_Uribe Tom_Ridge Silvio_Berlusconi Megawati_Sukarnoputri Vicente_Fox Roh_Moo-hyun
Kofi_Annan John_Negroponte David_Beckham Recep_Tayyip_Erdogan Guillermo_Coria Bill_Clinton Mahmoud_Abbas
Juan_Carlos_Ferrero Jack_Straw Rudolph_Giuliani Ricardo_Lagos Gray_Davis Tom_Daschle Jeremy_Greenstock
Atal_Bihari_Vajpayee Winona_Ryder Lindsay_Davenport Saddam_Hussein Pete_Sampras Tiger_Woods Naomi_Watts
Jennifer_Lopez Hamid_Karzai George_Robertson Jennifer_Aniston Jose_Maria_Aznar'''.split()
NGUOI_KHAC = '''Aaron_Eckhart Aaron_Sorkin Abdoulaye_Wade Adam_Sandler Adrien_Brody Ahmed_Chalabi Al_Gore Al_Pacino
Al_Sharpton Alan_Greenspan Alec_Baldwin Amanda_Bynes Ana_Palacio Andrew_Cuomo Andy_Roddick Angela_Bassett
Angelina_Jolie Ann_Veneman Anna_Kournikova Antonio_Banderas Arianna_Huffington Ashanti Ashton_Kutcher Avril_Lavigne
Barbara_Walters Barbra_Streisand Ben_Affleck Ben_Stiller Benazir_Bhutto Benjamin_Netanyahu Bernard_Law Bill_Frist
Bill_McBride Bill_Paxton Billy_Crystal Bob_Graham Bob_Hope Bob_Stoops Boris_Becker Brad_Garrett Brad_Pitt
Brian_Williams Bruce_Springsteen Bruce_Willis Bulent_Ecevit Calista_Flockhart Cameron_Diaz Carmen_Electra
Catherine_Zeta-Jones Cate_Blanchett Celine_Dion Cesar_Gaviria Charles_Moose Charles_Taylor Charlton_Heston
Chen_Shui-bian Cher Christine_Todd_Whitman Clint_Eastwood Daniel_Radcliffe David_Duval David_Wells Debra_Messing
Demi_Moore Denzel_Washington Diana_Krall Dennis_Kucinich Diana_Taurasi Dominique_de_Villepin Donald_Trump
Drew_Barrymore Dustin_Hoffman Ed_Smart Edward_Lu Elizabeth_Hurley Elton_John Emma_Watson Eric_Shinseki
Fernando_Henrique_Cardoso Fernando_Gonzalez Frank_Solich Gene_Robinson Geoff_Hoon George_Clooney George_HW_Bush
George_Lopez George_Pataki Gerry_Adams Goldie_Hawn Gordon_Brown Gwyneth_Paltrow Harrison_Ford Harbhajan_Singh
Heidi_Klum Helen_Hunt Holly_Hunter Hugh_Grant Ian_Thorpe Jackie_Chan James_Blake James_Kelly Jane_Fonda Jason_Kidd
Jay_Garner Jeb_Bush Jennifer_Garner Jesse_Jackson Jessica_Lange Jim_Carrey Jimmy_Carter Joan_Laporta Joe_Lieberman
John_Abizaid John_Allen_Muhammad John_Bolton John_Edwards John_Kerry John_McCain John_Paul_II John_Snow
John_Travolta Jon_Gruden Jose_Serra Joseph_Biden Justin_Timberlake Kate_Hudson Keanu_Reeves Kevin_Costner
Kim_Dae-jung Leonardo_DiCaprio Lance_Armstrong Li_Peng Liza_Minnelli Ludivine_Sagnier Mahathir_Mohamad
Martha_Stewart Martin_Scorsese Matt_Damon Meg_Ryan Mel_Gibson Michael_Douglas Michael_Jackson Michelle_Kwan
Mike_Myers Mike_Weir Mohamed_ElBaradei Monica_Seles Muhammad_Ali Nancy_Pelosi Nia_Vardalos Oscar_De_La_Hoya
Pamela_Anderson Paul_Burrell Paul_McCartney Paul_Wolfowitz Paula_Radcliffe Pedro_Almodovar Penelope_Cruz
Pierce_Brosnan Prince_Charles Queen_Elizabeth_II Rainer_Schuettler Ralf_Schumacher Ray_Romano Renee_Zellweger
Richard_Gephardt Richard_Gere Richard_Myers Robert_Blake Robert_De_Niro Robert_Redford Robin_Williams Roger_Federer
Ron_Dittemore Salma_Hayek Sarah_Hughes Sarah_Jessica_Parker Sean_Penn Sergey_Lavrov Sergio_Vieira_De_Mello
Shimon_Peres Sharon_Stone Steven_Spielberg Susan_Sarandon Sylvester_Stallone Taha_Yassin_Ramadan Thabo_Mbeki
Tom_Cruise Tom_Hanks Tommy_Franks Tommy_Thompson Vojislav_Kostunica Walter_Mondale Wen_Jiabao Wesley_Clark
Woody_Allen Yao_Ming Yasser_Arafat Zhu_Rongji Zinedine_Zidane'''.split()

SO_QUEN, SO_DANG_KY, SO_THU_TOI_DA, SO_LA_MOI_NGUOI = 30, 5, 10, 3
FAR_MUC_TIEU = 0.01
FAR_TU_MO_CUA = 0.001


def tai(url, toi):
    if toi.exists():
        return True
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            du_lieu = r.read()
    except OSError:
        return False
    toi.parent.mkdir(parents=True, exist_ok=True)
    tam = toi.with_suffix('.tam')
    tam.write_bytes(du_lieu)
    tam.replace(toi)
    return True


def tai_anh(ten, so):
    toi = THU_MUC / 'lfw' / ten / f'{ten}_{so:04d}.jpg'
    if toi.exists():
        return toi
    for mau in NGUON_LFW:
        if tai(mau.format(ten=ten, so=so), toi):
            return toi
    return None


def tai_nguoi(ten, toi_da):
    ra = []
    for so in range(1, toi_da + 1):
        p = tai_anh(ten, so)
        if p is None:
            break
        ra.append(p)
    return ten, ra


def chuan_bi_du_lieu():
    print('Tải ảnh LFW (lần đầu cần mạng)…', flush=True)
    with ThreadPoolExecutor(16) as ex:
        nhieu = dict(ex.map(lambda t: tai_nguoi(t, SO_DANG_KY + SO_THU_TOI_DA), NHIEU_ANH))
        it = dict(ex.map(lambda t: tai_nguoi(t, SO_LA_MOI_NGUOI), NGUOI_KHAC))
    if sum(len(v) for v in nhieu.values()) == 0:
        raise SystemExit('Không tải được ảnh LFW: cần mạng (trang LFW hoặc raw.githubusercontent.com).')
    return nhieu, it


def tai_sface():
    p = THU_MUC / SFACE['file']
    if not p.exists():
        print('Tải model SFace (37 MB)…', flush=True)
        if not tai(SFACE['url'], p):
            raise SystemExit('Không tải được model SFace: cần mạng tới media.githubusercontent.com.')
    if hashlib.sha256(p.read_bytes()).hexdigest() != SFACE['sha256']:
        p.unlink()
        raise SystemExit('File SFace tải về bị hỏng (sai SHA-256), đã xóa. Chạy lại.')
    return p


# ---------------- biến đổi ảnh cho bài đo độ bền ----------------
def thieu_sang(anh, rng):
    toi = anh.astype(np.float32) * 0.22
    toi += rng.normal(0, 4, anh.shape)
    return np.clip(toi, 0, 255).astype(np.uint8)


def mo(anh, rng):
    return cv2.GaussianBlur(anh, (0, 0), 2.5)


def mat_nho(anh, rng):
    h, w = anh.shape[:2]
    nho = cv2.resize(anh, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    return cv2.resize(nho, (w, h), interpolation=cv2.INTER_LINEAR)


def khau_trang(anh, mat):
    """Khẩu trang tổng hợp: đa giác màu xanh xám che từ dưới mũi tới cằm, theo 5 điểm mốc của mặt."""
    x, y, w, h = mat['box']
    d = mat['diem']
    mui = d[2]
    tren = mui[1] + 0.12 * h
    da_giac = np.array([[x + 0.02 * w, tren], [x + 0.98 * w, tren], [x + 0.9 * w, y + 0.95 * h],
                        [x + 0.5 * w, y + 1.08 * h], [x + 0.1 * w, y + 0.95 * h]], np.int32)
    ra = anh.copy()
    cv2.fillPoly(ra, [da_giac], (205, 196, 180))
    cv2.polylines(ra, [da_giac], True, (170, 160, 145), 2)
    return ra


def goc_nghieng(mat):
    d = mat['diem']
    mat_trai, mat_phai, mui = d[0], d[1], d[2]
    giua = (mat_trai + mat_phai) / 2
    kc = max(1.0, float(np.linalg.norm(mat_phai - mat_trai)))
    return abs(float(mui[0] - giua[0])) / kc


# ---------------- hai model ----------------
class HaiModel:
    def __init__(self, file_sface):
        self.bo = BoNhanDien(GOC / 'mo_hinh')
        self.bo.nap()
        self.bo.can_san_sang()
        self.sface = cv2.FaceRecognizerSF.create(str(file_sface), '')

    def mat_chinh(self, anh):
        mats = self.bo.tim_mat(anh)
        if not mats:
            return None
        H, W = anh.shape[:2]
        return min(mats, key=lambda m: (m['box'][0] + m['box'][2] / 2 - W / 2) ** 2 + (m['box'][1] + m['box'][3] / 2 - H / 2) ** 2)

    def vector(self, anh, mat=None):
        """(vector SFace, vector tinh chỉnh) đã chuẩn hóa, hoặc None nếu không thấy mặt."""
        mat = mat or self.mat_chinh(anh)
        if mat is None:
            return None
        M, _ = cv2.estimateAffinePartial2D(mat['diem'], MAU_112, method=cv2.LMEDS)
        if M is None:
            return None
        can = cv2.warpAffine(anh, M, (112, 112))
        v_tc = self.bo._chay_vector(can[:, :, ::-1])
        hang = np.array([*mat['box'], *mat['diem'].reshape(-1), 0.9], np.float32)[None]
        v_sf = self.sface.feature(self.sface.alignCrop(anh, hang)).reshape(-1).astype(np.float32)
        v_sf /= max(1e-9, float(np.linalg.norm(v_sf)))
        return {'sface': v_sf, 'tinh_chinh': v_tc}


TEN_MO_HINH = {'sface': ('SFace - model gốc công khai (OpenCV Zoo)', 'SFace (gốc)'),
               'tinh_chinh': ('MobileNetV2 tinh chỉnh (đang dùng)', 'Tinh chỉnh')}


def nhan_dien(vecs, thu, mh, gallery, nguong):
    """Trả về (tên đoán hoặc None, khoảng cách gần nhất)."""
    M, chu = gallery
    d = 1 - M @ vecs[mh]
    i = int(np.argmin(d))
    return (chu[i] if d[i] < nguong else None), float(d[i])


def tao_gallery(dang_ky, mh, cach):
    vec, chu = [], []
    for ten, ds in dang_ky.items():
        vs = [v[mh] for v in ds]
        if cach == 'mot_anh':
            vs = vs[:1]
        elif cach == 'trung_binh':
            tb = np.mean(vs, axis=0)
            vs = [tb / np.linalg.norm(tb)]
        vec += vs
        chu += [ten] * len(vs)
    return np.stack(vec), chu


def dem(quen, la, mh, gallery, nguong):
    dung = sai_ten = bo_sot = 0
    for ten, v in quen:
        doan, _ = nhan_dien(v, None, mh, gallery, nguong)
        if doan == ten:
            dung += 1
        elif doan is None:
            bo_sot += 1
        else:
            sai_ten += 1
    nham = sum(1 for _, v in la if nhan_dien(v, None, mh, gallery, nguong)[0] is not None)
    n = max(1, len(quen))
    return {'do_chinh_xac': dung / n, 'frr': (bo_sot + sai_ten) / n, 'bo_sot': bo_sot / n, 'goi_sai_ten': sai_ten / n,
            'far': nham / max(1, len(la))}


def chon_nguong(quen, la, mh, gallery, far_toi_da):
    """Ngưỡng lớn nhất mà tỉ lệ người lạ bị nhận nhầm <= far_toi_da (trên nửa chọn ngưỡng)."""
    M, _ = gallery
    d_la = np.sort([float(np.min(1 - M @ v[mh])) for _, v in la])
    k = int(np.floor(far_toi_da * len(d_la)))
    # cho phép tối đa k người lạ dưới ngưỡng: ngưỡng = khoảng cách của người lạ thứ k+1 (làm tròn xuống 0,005)
    t = d_la[k] if k < len(d_la) else 2.0
    return float(np.floor(t * 200) / 200)


def roc(vecs_theo_nguoi, mh, rng):
    ten = list(vecs_theo_nguoi)
    cung, khac = [], []
    for t in ten:
        vs = vecs_theo_nguoi[t]
        for i in range(len(vs)):
            for j in range(i + 1, len(vs)):
                cung.append(1 - float(vs[i][mh] @ vs[j][mh]))
    tat_ca = [(t, v) for t in ten for v in vecs_theo_nguoi[t]]
    for _ in range(30000):
        a, b = rng.choice(len(tat_ca), 2, replace=False)
        if tat_ca[a][0] != tat_ca[b][0]:
            khac.append(1 - float(tat_ca[a][1][mh] @ tat_ca[b][1][mh]))
    cung, khac = np.array(cung), np.array(khac)
    nguong = np.unique(np.concatenate([cung, khac]))
    far = np.searchsorted(np.sort(khac), nguong, side='right') / len(khac)
    tar = np.searchsorted(np.sort(cung), nguong, side='right') / len(cung)
    auc = float(np.trapezoid(np.concatenate([[0], tar, [1]]), np.concatenate([[0], far, [1]])))
    i = int(np.argmin(np.abs(far - (1 - tar))))
    eer = float((far[i] + 1 - tar[i]) / 2)
    diem = []
    for f in np.logspace(-3, 0, 61):
        j = np.searchsorted(far, f, side='right') - 1
        diem.append([round(float(f), 5), round(float(tar[j]) if j >= 0 else 0.0, 4)])
    return {'auc': round(auc, 4), 'eer': round(eer, 4), 'roc': diem, 'so_cap_cung': len(cung), 'so_cap_khac': len(khac)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--hat-giong', type=int, default=42)
    a = ap.parse_args()
    t0 = time.time()
    rng = np.random.default_rng(a.hat_giong)
    nhieu, it = chuan_bi_du_lieu()
    hm = HaiModel(tai_sface())

    print('Tính vector…', flush=True)
    anh_cache = {}

    def doc(p):
        if p not in anh_cache:
            anh_cache[p] = cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_COLOR)
        return anh_cache[p]

    vec, mat_cua = {}, {}
    for ds in [*nhieu.values(), *it.values()]:
        for p in ds:
            anh = doc(p)
            m = hm.mat_chinh(anh)
            mat_cua[p] = m
            vec[p] = hm.vector(anh, m) if m else None
    khong_thay = sum(1 for v in vec.values() if v is None)

    du_dk = [t for t in NHIEU_ANH if sum(1 for p in nhieu.get(t, []) if vec[p] is not None) >= SO_DANG_KY + 2]
    ngau = random.Random(a.hat_giong)
    ngau.shuffle(du_dk)
    ten_quen = sorted(du_dk[:SO_QUEN])
    dang_ky, thu_quen = {}, []
    for t in ten_quen:
        ds = [p for p in nhieu[t] if vec[p] is not None]
        dang_ky[t] = [vec[p] for p in ds[:SO_DANG_KY]]
        thu_quen += [(t, p) for p in ds[SO_DANG_KY:SO_DANG_KY + SO_THU_TOI_DA]]
    la = []
    for t in [*du_dk[SO_QUEN:], *[x for x in NHIEU_ANH if x not in du_dk], *NGUOI_KHAC]:
        ds = nhieu.get(t) or it.get(t) or []
        la += [(t, p) for p in ds[:SO_LA_MOI_NGUOI] if vec.get(p) is not None]
    # chia đôi: ảnh thử của người quen theo thứ tự xen kẽ; người lạ theo người
    chon_q = [x for i, x in enumerate(thu_quen) if i % 2 == 0]
    kiem_q = [x for i, x in enumerate(thu_quen) if i % 2 == 1]
    ten_la = sorted({t for t, _ in la})
    ngau.shuffle(ten_la)
    nua = set(ten_la[: len(ten_la) // 2])
    chon_l = [(t, vec[p]) for t, p in la if t in nua]
    kiem_l = [(t, vec[p]) for t, p in la if t not in nua]
    cq = [(t, vec[p]) for t, p in chon_q]
    kq_ = [(t, vec[p]) for t, p in kiem_q]

    theo_nguoi = {}
    for t, p in [*[(t, p) for t in ten_quen for p in nhieu[t]], *la]:
        if vec.get(p) is not None:
            theo_nguoi.setdefault(t, []).append(vec[p])
    mo_hinh, nguong_chon = [], {}
    for mh in ('sface', 'tinh_chinh'):
        g = tao_gallery(dang_ky, mh, 'gan_nhat')
        t = chon_nguong(cq, chon_l, mh, g, FAR_MUC_TIEU)
        t_cua = chon_nguong(cq, chon_l, mh, g, FAR_TU_MO_CUA)
        nguong_chon[mh] = t
        so = dem(kq_, kiem_l, mh, g, t)
        so_cua = dem(kq_, kiem_l, mh, g, t_cua)
        r = roc(theo_nguoi, mh, np.random.default_rng(a.hat_giong))
        mo_hinh.append({'ma': mh, 'ten': TEN_MO_HINH[mh][0], 'ten_ngan': TEN_MO_HINH[mh][1], 'nguong': t,
                        **{k: round(v, 4) for k, v in so.items()}, **r,
                        'nguong_tu_mo_cua': {'khoang_cach': t_cua, 'do_giong': round(1 - t_cua, 3),
                                             **{k: round(v, 4) for k, v in so_cua.items()}}})
        print(f"{mh}: ngưỡng {t}  {so}  AUC {r['auc']} EER {r['eer']}", flush=True)
    tc = mo_hinh[1]
    # so với ngưỡng 0,57 đang cài trong hệ thống
    g_tc = tao_gallery(dang_ky, 'tinh_chinh', 'gan_nhat')
    so_057 = dem(kq_, kiem_l, 'tinh_chinh', g_tc, 0.57)
    so_cua_045 = dem(kq_, kiem_l, 'tinh_chinh', g_tc, 0.45)
    ly_do = (f"Cách chọn ngưỡng: lớn nhất mà người lạ bị nhận nhầm không quá {FAR_MUC_TIEU:.0%} trên nửa dữ liệu chọn ngưỡng; "
             f"số trong bảng đo trên nửa còn lại. Với model tinh chỉnh ngưỡng này là {tc['nguong']:.3f}. "
             f"Hệ thống GIỮ ngưỡng 0.57: chặt hơn một chút, trên nửa kiểm tra cho nhận đúng {so_057['do_chinh_xac']:.1%} "
             f"và nhận nhầm người lạ {so_057['far']:.2%} (so với {tc['do_chinh_xac']:.1%} và {tc['far']:.2%} ở ngưỡng {tc['nguong']:.3f}); "
             f"ở cổng văn phòng, cho nhầm người lạ vào tệ hơn bắt nhân viên nhìn lại camera. "
             f"Ngưỡng tự mở cửa giữ độ giống 0.55 (khoảng cách 0.45): ở mức này {so_cua_045['do_chinh_xac']:.1%} lượt nhân viên "
             f"được tự mở cửa, người lạ bị nhận nhầm {so_cua_045['far']:.2%}; các lượt nhận ra nhưng độ giống thấp hơn sẽ chờ bảo vệ duyệt.")
    ly_do = re.sub(r'(\d)\.(\d)', r'\1,\2', ly_do)

    # ---------------- độ bền ----------------
    print('Đo độ bền…', flush=True)
    dieu_kien = [('goc', 'Ảnh gốc'), ('thieu_sang', 'Thiếu sáng (độ sáng còn 22%, có nhiễu)'),
                 ('mo', 'Mờ (Gaussian, sigma 2,5)'), ('mat_nho', 'Mặt nhỏ (thu 4 lần rồi phóng lại, mặt khoảng 28 px)'),
                 ('khau_trang', 'Khẩu trang tổng hợp'), ('thang', 'Mặt nhìn thẳng (ảnh gốc)'), ('nghieng', 'Mặt nghiêng (ảnh gốc)')]
    rng2 = np.random.default_rng(a.hat_giong)
    thu_ben = kiem_q
    vec_bien = {'thieu_sang': [], 'mo': [], 'mat_nho': [], 'khau_trang': []}
    for t, p in thu_ben:
        anh = doc(p)
        for ma, ham in (('thieu_sang', thieu_sang), ('mo', mo), ('mat_nho', mat_nho)):
            vec_bien[ma].append((t, hm.vector(ham(anh, rng2))))
        vec_bien['khau_trang'].append((t, hm.vector(khau_trang(anh, mat_cua[p]))))
    nghieng = [(t, vec[p]) for t, p in thu_ben if goc_nghieng(mat_cua[p]) > 0.18]
    thang = [(t, vec[p]) for t, p in thu_ben if goc_nghieng(mat_cua[p]) <= 0.18]

    def ti_le_dung(ds, mh):
        g = tao_gallery(dang_ky, mh, 'gan_nhat')
        ok = sum(1 for t, v in ds if v is not None and nhan_dien(v, None, mh, g, nguong_chon[mh])[0] == t)
        return round(ok / max(1, len(ds)), 4)

    ket_qua_ben = {}
    for mh in ('sface', 'tinh_chinh'):
        ket_qua_ben[TEN_MO_HINH[mh][1]] = {
            'goc': ti_le_dung(kq_, mh), **{k: ti_le_dung(v, mh) for k, v in vec_bien.items()},
            'thang': ti_le_dung(thang, mh), 'nghieng': ti_le_dung(nghieng, mh)}
    dang_ky_kq = []
    for cach, ten in (('mot_anh', '1 ảnh đăng ký mỗi người'), ('gan_nhat', '5 ảnh, so với ảnh gần nhất (cách cũ)'),
                      ('trung_binh', '5 ảnh, so với vector trung bình')):
        g = tao_gallery(dang_ky, 'tinh_chinh', cach)
        t = chon_nguong(cq, chon_l, 'tinh_chinh', g, FAR_MUC_TIEU)
        so = dem(kq_, kiem_l, 'tinh_chinh', g, t)
        dang_ky_kq.append({'cach': cach, 'ten': ten, 'nguong': t, **{k: round(v, 4) for k, v in so.items()}})

    bo = {'mo_ta': 'LFW (ảnh báo chí công khai, tải lúc chạy, không lưu vào git)',
          'so_nguoi_quen': len(ten_quen), 'so_anh_dang_ky_moi_nguoi': SO_DANG_KY,
          'so_anh_thu_quen': len(thu_quen), 'so_nguoi_la': len(ten_la), 'so_anh_la': len(la),
          'so_anh_khong_thay_mat': khong_thay}
    nd = {'thoi_diem': time.strftime('%Y-%m-%d %H:%M'), 'lenh': 'python -m danh_gia.do_nhan_dien', 'hat_giong': a.hat_giong,
          'bo_du_lieu': bo, 'mo_hinh': mo_hinh, 'ly_do_nguong': ly_do,
          'nguong_he_thong_057': {k: round(v, 4) for k, v in so_057.items()},
          'nguong_tu_mo_cua_045': {k: round(v, 4) for k, v in so_cua_045.items()},
          'ghi_chu': [
              'Model gốc thật của bản cũ là ArcFace chạy qua deepface/TensorFlow. Dự án đã bỏ TensorFlow (nặng, khó cài trên Windows) nên không chạy lại được; SFace là model công khai cùng loại mà notebook 01/02 của đồ án đã so, dùng làm mốc đối chứng.',
              'Ảnh LFW là ảnh báo chí, khác ảnh camera cổng (góc nhìn, ánh sáng). Số đo cho biết thứ hạng giữa hai model, không thay được việc thử với nhân viên thật.',
              f"Chia đôi để không học tủ: chọn ngưỡng trên {len(chon_q)} ảnh quen và {len(chon_l)} ảnh lạ, kiểm tra trên {len(kiem_q)} ảnh quen và {len(kiem_l)} ảnh lạ khác.",
              f"Mức nhận nhầm 0,1% không đo tin cậy được ở đây: nửa kiểm tra chỉ có {len(kiem_l)} ảnh người lạ (1 ảnh nhận nhầm đã là {1 / max(1, len(kiem_l)):.2%}).",
              f"Đường ROC tính trên {mo_hinh[0]['so_cap_cung']} cặp cùng người và {mo_hinh[0]['so_cap_khac']} cặp khác người.",
          ]}
    ben = {'thoi_diem': nd['thoi_diem'], 'mo_hinh': list(ket_qua_ben),
           'dieu_kien': [{'ma': m, 'ten': t} for m, t in dieu_kien], 'ket_qua': ket_qua_ben,
           'so_anh': {'thu': len(kq_), 'thang': len(thang), 'nghieng': len(nghieng)},
           'dang_ky': dang_ky_kq,
           'ghi_chu': [
               f"{len(kq_)} ảnh thử của {len(ten_quen)} người quen (nửa kiểm tra). Ảnh bị biến đổi rồi chạy lại cả tìm mặt lẫn nhận diện; không tìm thấy mặt tính là không nhận ra.",
               f"Mặt nghiêng: ước theo vị trí mũi so với giữa hai mắt (lệch quá 0,18 khoảng cách hai mắt): {len(nghieng)} ảnh nghiêng, {len(thang)} ảnh thẳng.",
               'Khẩu trang là hình vẽ tổng hợp che từ dưới mũi tới cằm, không phải ảnh người đeo khẩu trang thật.',
               'Cách đăng ký: mỗi cách chọn lại ngưỡng riêng cho cùng mức nhận nhầm người lạ 1%, rồi so tỉ lệ nhận đúng.',
           ]}
    KET_QUA.mkdir(parents=True, exist_ok=True)
    (KET_QUA / 'nhan_dien.json').write_text(json.dumps(nd, ensure_ascii=False, indent=1), encoding='utf-8')
    (KET_QUA / 'ben_vung.json').write_text(json.dumps(ben, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({'nhan_dien': [{k: m[k] for k in ('ma', 'nguong', 'do_chinh_xac', 'far', 'frr', 'auc', 'eer')} for m in mo_hinh],
                      'ben_vung': ket_qua_ben, 'dang_ky': dang_ky_kq, 'bo': bo}, ensure_ascii=False, indent=1))
    print(ly_do)
    print(f'Xong trong {time.time() - t0:.0f} giây.')


if __name__ == '__main__':
    main()
