// Ứng dụng một trang: định tuyến phía trình duyệt, chuyển cảnh mượt, không tải lại cả trang.
// Mỗi màn hình là một mô-đun trong js/trang/ (hàm gan) và một khuôn HTML trong views/.
// Trạng thái từng màn hình (bộ lọc, vị trí cuộn) được giữ khi rời đi và trả lại khi quay về.
import { LoiApi, datChuyenTrang, datPhien, layPhien, thongBao } from './chung.js';
import { NHANH, RA, VAO, VUA, giamChuyenDong, hoatHinh } from './hieu-ung.js';

const TUYEN = [
  { mau: /^\/$/, ten: 'trang-chu' },
  { mau: /^\/dang-nhap$/, ten: 'dang-nhap' },
  { mau: /^\/cong$/, ten: 'cong', vai: ['quan_tri', 'bao_ve'] },
  { mau: /^\/quan-tri(?:\/(tong-quan|nhan-vien|nhat-ky|cai-dat|sao-luu|danh-gia))?$/, ten: 'quan-tri', vai: ['quan_tri'] },
];
const VAI_TRO = { quan_tri: 'quản trị', bao_ve: 'bảo vệ' };

const goc = document.getElementById('ung-dung');
const thanhTienTrinh = document.getElementById('thanh-tien-trinh');
const khuon = new Map();
const moDun = new Map();
const trangThaiManHinh = new Map();    // tên màn hình -> đối tượng trạng thái do màn hình tự ghi
const viTriCuon = new Map();           // đường dẫn -> vị trí cuộn
let hienTai = null;                     // { ten, phanTu, dieuKhien, duong }
let lanDi = 0;

function taiKhuon(ten) {
  if (!khuon.has(ten)) {
    khuon.set(ten, fetch(`/views/${ten}.html`, { credentials: 'same-origin' }).then((r) => {
      if (!r.ok) throw new Error(`Không tải được giao diện "${ten}" (lỗi ${r.status}).`);
      return r.text();
    }).catch((e) => { khuon.delete(ten); throw e; }));
  }
  return khuon.get(ten);
}

function taiMoDun(ten) {
  if (!moDun.has(ten)) {
    moDun.set(ten, import(`./trang/${ten}.js`).catch((e) => { moDun.delete(ten); throw e; }));
  }
  return moDun.get(ten);
}

function timTuyen(duong) {
  for (const t of TUYEN) {
    const m = duong.match(t.mau);
    if (m) return { ...t, thamSo: m.slice(1) };
  }
  return null;
}

function tienTrinh(bat) {
  thanhTienTrinh.classList.toggle('dang-chay', bat);
}

// Màn hình báo lỗi 403 / 404 / không tải được: dựng bằng mã, không cần khuôn
function manHinhLoi(tieuDe, noiDung, nut = [['/', 'Về trang chủ']]) {
  const el = document.createElement('main');
  el.className = 'trang trang-loi trang-dang-nhap';
  el.innerHTML = '<section class="the hop-dang-nhap"><h1 tabindex="-1"></h1><p class="phu"></p><p class="hang-nut"></p></section>';
  el.querySelector('h1').textContent = tieuDe;
  el.querySelector('p.phu').textContent = noiDung;
  for (const [href, chu] of nut) {
    const a = document.createElement('a');
    a.className = 'nut';
    a.href = href;
    a.textContent = chu;
    el.querySelector('.hang-nut').append(a);
  }
  return { phanTu: el, dieuKhien: { tieuDe } };
}

async function doiManHinh(moi, duong, cuonToi) {
  const cu = hienTai;
  hienTai = { ...moi, duong };
  if (cu) {
    viTriCuon.set(cu.duong, scrollY);
    try { cu.dieuKhien.huy?.(); } catch (e) { console.error(e); }
    // trang cũ được "nhấc" ra khỏi dòng bố cục rồi mờ đi, nên trang mới không bị đẩy xuống
    const r = cu.phanTu.getBoundingClientRect();
    Object.assign(cu.phanTu.style, { position: 'fixed', top: `${r.top}px`, left: `${r.left}px`, width: `${r.width}px`, pointerEvents: 'none' });
    cu.phanTu.inert = true;
    hoatHinh(cu.phanTu, RA, NHANH).then(() => cu.phanTu.remove());
    if (giamChuyenDong()) cu.phanTu.remove();
  } else {
    goc.replaceChildren();
  }
  goc.append(moi.phanTu);
  scrollTo(0, cuonToi || 0);
  const td = typeof moi.dieuKhien.tieuDe === 'function' ? moi.dieuKhien.tieuDe() : moi.dieuKhien.tieuDe;   // màn hình có mục con tự đặt tên theo mục
  document.title = `${td || 'FaceGreet'}${moi.ten === 'trang-chu' ? '' : ' · FaceGreet'}`;
  await hoatHinh(moi.phanTu, VAO, VUA);
}

export async function di(dich, { thay = false, tuLichSu = false } = {}) {
  const url = new URL(dich, location.origin);
  const duong = url.pathname.replace(/\.html$/, '').replace(/\/index$/, '/') || '/';
  const lan = ++lanDi;
  const tuyen = timTuyen(duong);
  const dayDu = duong + url.search + url.hash;
  if (!tuLichSu) {
    if (thay) history.replaceState({}, '', dayDu); else history.pushState({}, '', dayDu);
  }
  const henTienTrinh = setTimeout(() => tienTrinh(true), 120);
  try {
    if (!tuyen) {
      await doiManHinh({ ten: 'loi', ...manHinhLoi('Không tìm thấy trang', 'Địa chỉ này không có trong FaceGreet. Kiểm tra lại đường dẫn.') }, dayDu);
      return;
    }
    let phien = null;
    if (tuyen.vai || tuyen.ten === 'dang-nhap') {
      phien = await layPhien();
      if (lan !== lanDi) return;
    }
    if (tuyen.vai && !phien) {
      di(`/dang-nhap?tiep=${encodeURIComponent(duong + url.search)}`, { thay: true });
      return;
    }
    if (tuyen.vai && !tuyen.vai.includes(phien.vai_tro)) {
      const can = tuyen.vai.map((v) => VAI_TRO[v]).join(' hoặc ');
      await doiManHinh({ ten: 'loi', ...manHinhLoi('Không đủ quyền',
        `Trang này cần tài khoản ${can}. Bạn đang đăng nhập bằng tài khoản ${VAI_TRO[phien.vai_tro]} (${phien.ten_dang_nhap}). Đăng xuất rồi đăng nhập bằng tài khoản ${can}.`,
        [['/cong', 'Về màn hình cổng'], ['/dang-nhap?doi=1', 'Đăng nhập tài khoản khác']]) }, dayDu);
      return;
    }
    // cùng màn hình, chỉ đổi mục con (ví dụ /quan-tri/nhan-vien -> /quan-tri/nhat-ky): màn hình tự chuyển mục
    if (hienTai && hienTai.ten === tuyen.ten && hienTai.dieuKhien.capNhat) {
      hienTai.duong = dayDu;
      await hienTai.dieuKhien.capNhat(tuyen.thamSo, url.searchParams);
      return;
    }
    const [html, md] = await Promise.all([taiKhuon(tuyen.ten), taiMoDun(tuyen.ten)]);
    if (lan !== lanDi) return;
    const phanTu = document.createElement('div');
    phanTu.className = `trang trang-${tuyen.ten}`;
    phanTu.innerHTML = html;
    if (!trangThaiManHinh.has(tuyen.ten)) trangThaiManHinh.set(tuyen.ten, {});
    const ctx = { thamSo: tuyen.thamSo, truyVan: url.searchParams, phien, trangThai: trangThaiManHinh.get(tuyen.ten), di };
    const dieuKhien = (await md.gan(phanTu, ctx)) || {};
    if (lan !== lanDi) { dieuKhien.huy?.(); return; }
    const lanDau = !hienTai;
    await doiManHinh({ ten: tuyen.ten, phanTu, dieuKhien }, dayDu, tuLichSu ? viTriCuon.get(dayDu) : 0);
    if (url.hash) document.getElementById(url.hash.slice(1))?.scrollIntoView();
    // chuyển tiêu điểm bàn phím vào trang mới (trình đọc màn hình đọc tiêu đề), trừ lần mở đầu tiên
    const tapTrung = dieuKhien.tapTrung?.() || phanTu.querySelector('h1');
    if (!lanDau && tapTrung && hienTai && hienTai.phanTu === phanTu) {
      if (tapTrung.tabIndex < 0 && !tapTrung.hasAttribute('tabindex')) tapTrung.tabIndex = -1;
      tapTrung.focus({ preventScroll: true });
    }
    dieuKhien.sauKhiHien?.();
  } catch (e) {
    if (lan !== lanDi) return;
    const chiTiet = e instanceof LoiApi ? e.message : `${e.message || e}. Kiểm tra máy chủ FaceGreet còn chạy rồi tải lại trang.`;
    await doiManHinh({ ten: 'loi', ...manHinhLoi('Không mở được trang', chiTiet, [[dayDu, 'Thử lại'], ['/', 'Về trang chủ']]) }, dayDu);
  } finally {
    clearTimeout(henTienTrinh);
    if (lan === lanDi) tienTrinh(false);
  }
}

function laLienKetNoiBo(a, e) {
  if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return false;
  if (a.target && a.target !== '_self') return false;
  if (a.hasAttribute('download') || a.dataset.taiTrang !== undefined) return false;
  const url = new URL(a.href, location.href);
  if (url.origin !== location.origin || url.pathname.startsWith('/api/')) return false;
  // liên kết tới một phần trong cùng trang (#tinh-nang): để trình duyệt tự cuộn
  if (url.pathname === location.pathname && url.search === location.search && url.hash) return false;
  return true;
}

document.addEventListener('click', (e) => {
  const a = e.target.closest('a[href]');
  if (!laLienKetNoiBo(a, e)) return;
  e.preventDefault();
  const url = new URL(a.href, location.href);
  if (url.pathname + url.search === location.pathname + location.search && !url.hash) return;
  di(url.pathname + url.search + url.hash);
});

// Tải trước khuôn và mã khi trỏ chuột hoặc Tab tới liên kết: bấm vào là chuyển gần như tức thì
function taiTruoc(e) {
  const a = e.target.closest && e.target.closest('a[href]');
  if (!a) return;
  const url = new URL(a.href, location.href);
  if (url.origin !== location.origin) return;
  const t = timTuyen(url.pathname);
  if (t) { taiKhuon(t.ten).catch(() => {}); taiMoDun(t.ten).catch(() => {}); }
}
document.addEventListener('pointerover', taiTruoc, { passive: true });
document.addEventListener('focusin', taiTruoc);

addEventListener('popstate', () => di(location.pathname + location.search + location.hash, { tuLichSu: true }));
history.scrollRestoration = 'manual';
datChuyenTrang((duong, tuyChon) => di(duong, tuyChon));
datPhien(null);
di(location.pathname + location.search + location.hash, { thay: true }).catch((e) => thongBao(e.message, 'loi', 0));
