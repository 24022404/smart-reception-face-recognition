"""Kiểm tra bố cục ở 4 cỡ màn hình (360, 768, 1280, 1920 px) bằng trình duyệt thật:
không tràn ngang, không cắt chữ, không phần tử bấm được đè lên nhau, khung camera đúng tỉ lệ,
kể cả với dữ liệu khắc nghiệt (tên rất dài, hàng chờ rất dài, nhật ký nhiều trang).
Đặt FACEGREET_LUU_ANH=1 để lưu ảnh chụp từng trang vào docs/anh/."""
import os
import re
import sqlite3
import sys
from datetime import datetime, timedelta

import cv2
import pytest
from playwright.sync_api import expect

from .conftest import GOC, chay_may_chu, dung_may_chu
from .tro_giup import dang_nhap

sys.path.insert(0, str(GOC))
from backend.ma_hoa import BoMaHoa  # noqa: E402

CO = {360: 740, 768: 1024, 1280: 800, 1920: 1080}
LUU_ANH = os.environ.get('FACEGREET_LUU_ANH') == '1'
THU_MUC_ANH = GOC / 'docs' / 'anh'
TEN_DAI = 'Nguyễn Hoàng Phương Thảo Tôn Nữ Thị Diễm Hương Công Tằng Tôn Nữ Khánh Ngọc Bảo'   # 80 ký tự

KIEM_TRA_BO_CUC = r'''() => {
  const loi = [];
  const ten = (el) => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') +
    (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).join('.') : '') +
    ' "' + (el.textContent || el.value || '').trim().slice(0, 40) + '"';
  const hien = (el) => {
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && Number(cs.opacity) > 0 &&
      !el.closest('dialog:not([open]), .chi-doc-man-hinh, .bo-qua, [hidden], .an');
  };
  const de = document.documentElement;
  if (de.scrollWidth > window.innerWidth + 1) loi.push(`tràn ngang: trang rộng ${de.scrollWidth}px > ${window.innerWidth}px`);
  for (const el of document.querySelectorAll('body *')) {
    if (!hien(el) || el.matches('canvas, video, img, svg, svg *, select, option, input')) continue;
    const cs = getComputedStyle(el);
    const anX = ['hidden', 'clip'].includes(cs.overflowX);
    const anY = ['hidden', 'clip'].includes(cs.overflowY);
    if (anX && el.scrollWidth > el.clientWidth + 1 && el.clientWidth > 0) loi.push('cắt chữ ngang: ' + ten(el));
    if (anY && el.scrollHeight > el.clientHeight + 1 && el.clientHeight > 0 && el.textContent.trim()) loi.push('cắt chữ dọc: ' + ten(el));
    if (cs.textOverflow === 'ellipsis' && el.scrollWidth > el.clientWidth + 1 && !el.title) loi.push('chữ bị "..." mà không có title: ' + ten(el));
  }
  // Phần tử bấm được và tiêu đề không được đè nhau (trừ cha-con, nhãn bọc ô nhập)
  // Khi có hộp thoại modal đang mở, phần nền bị trơ (inert): chỉ xét phần tử trong hộp thoại. Thông báo nổi được phép phủ lên.
  const goc = document.querySelector('dialog[open]') || document;
  const ds = [...goc.querySelectorAll('a, button, input, select, label, h1, h2, h3, .nhan-trang-thai')]
    .filter(hien).filter((el) => !el.closest('.vung-thong-bao')).filter((el) => !el.closest('.bang-cuon') || el.closest('thead') === null);
  const hop = ds.map((el) => [el, el.getBoundingClientRect()]);
  // Thanh dính (position: sticky, ví dụ chân hộp thoại có nút) phủ lên nội dung CUỘN được bên dưới là đúng thiết kế:
  // người dùng cuộn là thấy. Chỉ bỏ qua cặp đó khi phần bị phủ nằm trong vùng thật sự cuộn được.
  const dinh = (el) => { for (let p = el; p; p = p.parentElement) if (getComputedStyle(p).position === 'sticky') return p; return null; };
  const cuonDuoc = (el) => { for (let p = el.parentElement; p; p = p.parentElement) {
    const s = getComputedStyle(p); if (['auto', 'scroll'].includes(s.overflowY) && p.scrollHeight > p.clientHeight + 1) return true; } return false; };
  const phuKhiCuon = (a, b) => { const d = dinh(a); return d && !d.contains(b) && !dinh(b) && cuonDuoc(b); };
  for (let i = 0; i < hop.length; i++) {
    for (let j = i + 1; j < hop.length; j++) {
      const [a, ra] = hop[i];
      const [b, rb] = hop[j];
      if (a.contains(b) || b.contains(a)) continue;
      if (a.tagName === 'LABEL' && (a.htmlFor === b.id || a.querySelector('input') === b)) continue;
      if (phuKhiCuon(a, b) || phuKhiCuon(b, a)) continue;
      const w = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
      const h = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
      if (w > 2 && h > 2) loi.push(`đè nhau: ${ten(a)} / ${ten(b)}`);
    }
  }
  // Khung camera: tỉ lệ hiển thị phải bằng tỉ lệ nguồn (không méo)
  for (const c of document.querySelectorAll('.khung-hinh canvas, .khung-hinh video')) {
    if (!hien(c)) continue;
    const r = c.getBoundingClientRect();
    const nw = c.videoWidth || c.width;
    const nh = c.videoHeight || c.height;
    const cs = getComputedStyle(c);
    if (nw && nh && cs.objectFit !== 'contain' && cs.objectFit !== 'cover' && Math.abs(r.width / r.height - nw / nh) > 0.02) {
      loi.push(`khung camera méo: ${Math.round(r.width)}x${Math.round(r.height)} so với nguồn ${nw}x${nh}`);
    }
  }
  // Nút / liên kết / ô nhập phải có tên đọc được (nút chỉ có biểu tượng cần aria-label)
  for (const el of document.querySelectorAll('button, a[href], input:not([type=hidden]), select')) {
    if (!hien(el)) continue;
    const coNhan = (el.labels && el.labels.length) || el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || el.title;
    const chu = (el.textContent || '').replace(/[×\s]/g, '');
    if (!coNhan && !chu && !(el.querySelector && el.querySelector('img[alt]:not([alt=""])'))) loi.push('thiếu nhãn: ' + ten(el));
  }
  // Tương phản chữ/nền theo WCAG AA: 4.5 cho chữ thường, 3 cho chữ lớn (>= 24px hoặc >= 18.66px đậm)
  const rgb = (c) => (c.match(/[\d.]+/g) || []).map(Number);
  const sang = ([r, g, b]) => [r, g, b].map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; })
    .reduce((t, v, i) => t + v * [0.2126, 0.7152, 0.0722][i], 0);
  const nen = (el) => {
    for (let p = el; p; p = p.parentElement) {
      const cs = getComputedStyle(p);
      if (cs.backgroundImage !== 'none' && p !== el) return null;     // nền ảnh/gradient: bỏ qua, xem bằng mắt
      const c = rgb(cs.backgroundColor);
      if (c.length >= 3 && (c.length === 3 || c[3] >= 0.95)) return c;
    }
    return [255, 255, 255];
  };
  for (const el of document.querySelectorAll('body *')) {
    if (!hien(el) || el.closest('[disabled], .lop-thong-bao, canvas, svg, .vung-thong-bao')) continue;
    const coChu = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    if (!coChu) continue;
    const cs = getComputedStyle(el);
    const b = nen(el);
    if (!b) continue;
    const c = rgb(cs.color);
    const a = c.length > 3 ? c[3] : 1;
    const tron = c.slice(0, 3).map((v, i) => v * a + b[i] * (1 - a));
    const [l1, l2] = [sang(tron), sang(b)].sort((x, y) => y - x);
    const ti = (l1 + 0.05) / (l2 + 0.05);
    const co = parseFloat(cs.fontSize);
    const lon = co >= 24 || (co >= 18.66 && Number(cs.fontWeight) >= 700);
    if (ti < (lon ? 3 : 4.5)) loi.push(`tương phản thấp ${ti.toFixed(2)}: ${ten(el)}`);
  }
  return [...new Set(loi)];
}'''


def nap_du_lieu_kho(thu_muc):
    """Dữ liệu dành riêng cho test bố cục (không có trong luồng thật): 30 người lạ chờ duyệt, 130 lượt nhật ký tên dài."""
    mh = BoMaHoa(thu_muc / 'khoa_ma_hoa.key')
    anh = cv2.resize(cv2.imread(str(GOC / 'mau_demo' / 'mat' / 'la01.png')), (112, 112))
    jpg = cv2.imencode('.jpg', anh)[1].tobytes()
    import numpy as np
    kn = sqlite3.connect(thu_muc / 'facegreet.db')
    gio = datetime.now()
    for i in range(30):
        tg = (gio - timedelta(minutes=i)).isoformat(' ', 'seconds')
        kn.execute('INSERT INTO nguoi_la (anh_ma_hoa, vector_ma_hoa, diem_that, lan_dau, lan_cuoi, so_lan_thay) VALUES (?, ?, ?, ?, ?, ?)',
                   (mh.ma(jpg), mh.ma_vector(np.random.default_rng(i).normal(size=512)), 0.97, tg, tg, 1 + i % 4))
    for i in range(130):
        tg = (gio - timedelta(minutes=3 * i)).isoformat(' ', 'seconds')
        kn.execute("INSERT INTO ra_vao (thoi_diem, loai, ten_hien_thi, do_giong, diem_that, ghi_chu) VALUES (?, 'nhan_vien', ?, 0.31, 0.99, ?)",
                   (tg, TEN_DAI if i % 3 == 0 else f'Lê Thu Hà {i}', 'Ghi chú dài để thử xuống dòng trong bảng nhật ký ra vào' if i % 5 == 0 else ''))
    kn.commit()
    kn.close()


@pytest.fixture(scope='module')
def may_chu(tmp_path_factory):
    thu_muc = tmp_path_factory.mktemp('du_lieu_bo_cuc')
    tien_trinh, dia_chi, log = chay_may_chu(thu_muc)      # chạy khoi_tao (tạo CSDL, khóa) trước
    nap_du_lieu_kho(thu_muc)
    yield dia_chi
    dung_may_chu(tien_trinh, log)


@pytest.fixture(scope='module')
def co_nhan_vien_ten_dai(trinh_duyet, may_chu):
    ctx = trinh_duyet.new_context(base_url=may_chu)
    pg = ctx.new_page()
    dang_nhap(pg, 'quantri', 'quantri123')
    csrf = pg.request.get('/api/phien/kiem_tra').json()['phien']['csrf']
    r = pg.request.post('/api/nhan_vien', data={'ma_nv': 'NV-TEN-DAI-0000001', 'ho_ten': TEN_DAI, 'danh_xung': 'Chị',
                                                'phong_ban': 'Phòng Chăm sóc Khách hàng Doanh nghiệp Khu vực Phía Nam'},
                        headers={'X-CSRF-Token': csrf, 'Origin': may_chu})
    assert r.status == 201, r.text()
    ctx.close()


def chup(pg, ten, rong):
    if LUU_ANH:
        THU_MUC_ANH.mkdir(parents=True, exist_ok=True)
        pg.screenshot(path=str(THU_MUC_ANH / f'{ten}_{rong}.jpg'), full_page=True, type='jpeg', quality=78)


def kiem(pg, ten, rong):
    pg.evaluate('document.fonts.ready.then(() => true)')
    loi = pg.evaluate(KIEM_TRA_BO_CUC)
    chup(pg, ten, rong)
    assert not loi, f'{ten} ở {rong}px:\n' + '\n'.join(loi)
    assert pg.evaluate("[...document.fonts].some(f => f.family.includes('Be Vietnam Pro') && f.status === 'loaded')"), 'phông chưa tải'


@pytest.fixture(params=list(CO), ids=lambda w: f'{w}px')
def rong(request):
    return request.param


@pytest.fixture
def trang_co(trinh_duyet, may_chu, rong, request):
    from .conftest import GhiLoi
    ctx = trinh_duyet.new_context(viewport={'width': rong, 'height': CO[rong]}, locale='vi-VN', base_url=may_chu,
                                  reduced_motion='no-preference')
    pg = ctx.new_page()
    pg.set_default_timeout(15000)
    cho_phep = request.node.get_closest_marker('cho_phep_http')
    ghi = GhiLoi(pg, cho_phep.args if cho_phep else ())
    yield pg
    ctx.close()
    assert not ghi.loi, 'Lỗi console hoặc mạng:\n' + '\n'.join(ghi.loi)


def test_trang_mo_dau(trang_co, rong):
    pg = trang_co
    pg.goto('/')
    if rong >= 768:
        expect(pg.locator('#hero-canh')).to_have_class('hero-canh co-3d', timeout=20000)
        pg.wait_for_timeout(2500)         # để cửa mở, lời chào hiện trong ảnh chụp
    kiem(pg, 'trang_chu', rong)
    pg.goto('/?anh_tinh=1')
    kiem(pg, 'trang_chu_anh_tinh', rong)


@pytest.mark.cho_phep_http('/khong-co-trang-nay', '/quan-tri')
def test_dang_nhap_va_trang_loi(trang_co, rong):
    pg = trang_co
    pg.goto('/dang-nhap')
    kiem(pg, 'dang_nhap', rong)
    pg.goto('/khong-co-trang-nay')
    kiem(pg, 'loi_404', rong)
    pg.goto('/dang-nhap')
    dang_nhap(pg, 'baove', 'baove123', cho='**/cong')
    pg.goto('/quan-tri')
    kiem(pg, 'loi_403', rong)


@pytest.mark.usefixtures('co_nhan_vien_ten_dai')
def test_man_hinh_cong(trang_co, rong):
    pg = trang_co
    dang_nhap(pg, 'baove', 'baove123', cho='**/cong')
    expect(pg.locator('.muc-nguoi-la')).to_have_count(30)
    pg.locator('#chon-canh').select_option('nhan_vien')
    expect(pg.locator('#loi-chao')).to_contain_text('chị Hà', timeout=20000)
    kiem(pg, 'cong', rong)
    pg.locator('#chon-canh').select_option('gia_mao')
    expect(pg.locator('#loi-chao')).to_have_text('Phát hiện giả mạo: màn hình', timeout=20000)
    kiem(pg, 'cong_gia_mao', rong)
    pg.locator('#chon-canh').select_option('trong')
    pg.get_by_role('button', name='Gọi bảo vệ').click()
    pg.get_by_role('tab', name=re.compile('^Yêu cầu, cảnh báo')).click()
    expect(pg.locator('.muc-yeu-cau').first).to_be_visible()
    kiem(pg, 'cong_yeu_cau', rong)
    pg.get_by_role('button', name='Nhập mã nhân viên').click()
    expect(pg.locator('#hop-nhap-ma')).to_be_visible()
    pg.wait_for_timeout(300)                       # hết hiệu ứng mở hộp thoại
    kiem(pg, 'cong_hop_nhap_ma', rong)


@pytest.mark.usefixtures('co_nhan_vien_ten_dai')
def test_man_hinh_cong_dang_ky_nguoi_la(trang_co, rong):
    pg = trang_co
    dang_nhap(pg, 'quantri', 'quantri123')
    pg.goto('/cong')
    pg.locator('.muc-nguoi-la').first.get_by_role('button', name='Đăng ký nhân viên').click()
    expect(pg.locator('#hop-dang-ky')).to_be_visible()
    kiem(pg, 'cong_hop_dang_ky', rong)


@pytest.mark.usefixtures('co_nhan_vien_ten_dai')
@pytest.mark.parametrize('muc', ['tong-quan', 'nhan-vien', 'nhat-ky', 'cai-dat', 'sao-luu', 'danh-gia'])
def test_quan_tri(trang_co, rong, muc):
    pg = trang_co
    dang_nhap(pg, 'quantri', 'quantri123')
    pg.goto(f'/quan-tri/{muc}')
    pg.wait_for_load_state('networkidle')
    if muc == 'nhan-vien':
        expect(pg.locator('#bang-nv')).to_contain_text(TEN_DAI)
    if muc == 'nhat-ky':
        expect(pg.locator('#so-trang')).to_contain_text('Trang 1/3')
    if muc == 'danh-gia':
        expect(pg.locator('#o-danh-gia')).to_have_attribute('aria-busy', 'false')
    kiem(pg, f'quan_tri_{muc}', rong)


@pytest.mark.usefixtures('co_nhan_vien_ten_dai')
def test_quan_tri_hop_thoai(trang_co, rong):
    pg = trang_co
    dang_nhap(pg, 'quantri', 'quantri123')
    pg.goto('/quan-tri/nhan-vien')
    pg.get_by_role('button', name='Thêm nhân viên').click()
    kiem(pg, 'quan_tri_hop_them', rong)
    pg.locator('#hop-nv').get_by_role('button', name='Hủy').click()
    pg.locator('#bang-nv tr', has_text='NV-TEN-DAI').get_by_role('button', name='Chụp ảnh').click()
    expect(pg.locator('#trang-thai-chup')).to_have_text('Đang dùng CAMERA GIẢ (DEMO)')
    pg.wait_for_timeout(500)
    kiem(pg, 'quan_tri_hop_chup', rong)


TRANG_BAN_PHIM = [('/dang-nhap', None), ('/cong', 'baove'), ('/quan-tri/nhan-vien', 'quantri'), ('/', None)]


@pytest.mark.parametrize('duong,ai', TRANG_BAN_PHIM, ids=[d for d, _ in TRANG_BAN_PHIM])
def test_ban_phim_tab_qua_moi_phan_tu_co_vien_tap_trung(trinh_duyet, may_chu, duong, ai):
    ctx = trinh_duyet.new_context(viewport={'width': 1280, 'height': 800}, base_url=may_chu)
    pg = ctx.new_page()
    if ai:
        dang_nhap(pg, ai, ai + '123', cho=re.compile(r'/(cong|quan-tri)$'))
    pg.goto(duong)
    pg.wait_for_load_state('networkidle')
    da_qua = []
    for _ in range(25):
        pg.keyboard.press('Tab')
        tt = pg.evaluate("""() => { const el = document.activeElement; if (!el || el === document.body) return null;
          const cs = getComputedStyle(el); const r = el.getBoundingClientRect();
          return { ten: el.tagName + '#' + el.id + ' ' + (el.textContent || el.getAttribute('aria-label') || '').trim().slice(0, 30),
                   vien: (cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0) || cs.boxShadow !== 'none',
                   hien: r.width > 0 && r.height > 0 }; }""")
        if tt is None:
            continue
        da_qua.append(tt['ten'])
        assert tt['vien'], f'{duong}: phần tử đang được chọn bằng Tab không có viền tập trung: {tt["ten"]}'
        assert tt['hien'], f'{duong}: Tab rơi vào phần tử vô hình: {tt["ten"]}'
    assert len(da_qua) >= 3, da_qua
    ctx.close()
