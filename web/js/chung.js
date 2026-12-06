// Hàm dùng chung: gọi API, thông báo, trạng thái nút, WebSocket tự nối lại.

import { NHANH, hoatHinh } from './hieu-ung.js';

let phienHienTai = null;
// Bộ định tuyến (ung-dung.js) đăng ký hàm chuyển trang; trước khi có thì chuyển trang kiểu thường
let chuyenTrang = (duong) => { location.href = duong; };
export function datChuyenTrang(ham) { chuyenTrang = ham; }
export function di(duong, tuyChon) { return chuyenTrang(duong, tuyChon); }

export class LoiApi extends Error {
  constructor(thongBao, ma, duLieu) {
    super(thongBao);
    this.ma = ma;
    this.duLieu = duLieu || {};
  }
}

export function datPhien(p) { phienHienTai = p; }
export function layPhienDaNap() { return phienHienTai; }

export async function api(duong, { method = 'GET', json, than, kieu, tho = false } = {}) {
  const headers = {};
  let body;
  if (json !== undefined) { headers['Content-Type'] = 'application/json'; body = JSON.stringify(json); }
  if (than !== undefined) { headers['Content-Type'] = kieu || 'application/octet-stream'; body = than; }
  if (method !== 'GET' && phienHienTai) headers['X-CSRF-Token'] = phienHienTai.csrf;
  let r;
  try {
    r = await fetch(duong, { method, headers, body, credentials: 'same-origin', cache: 'no-store' });
  } catch (e) {
    throw new LoiApi('Mất kết nối tới máy chủ. Kiểm tra máy chủ FaceGreet còn chạy không rồi thử lại.', 0);
  }
  if (r.status === 401 && !duong.endsWith('/dang_nhap') && !duong.endsWith('/phien')) {
    const tiep = encodeURIComponent(location.pathname + location.search);
    datPhien(null);
    chuyenTrang(`/dang-nhap?tiep=${tiep}&het_phien=1`, { thay: true });
    throw new LoiApi('Phiên đăng nhập đã hết hạn.', 401);
  }
  if (tho) {
    if (!r.ok) throw await taoLoi(r);
    return r;
  }
  if (!r.ok) throw await taoLoi(r);
  return r.json();
}

async function taoLoi(r) {
  let d = {};
  try { d = await r.json(); } catch (e) { /* phản hồi không phải JSON */ }
  return new LoiApi(d.loi || `Máy chủ trả lỗi ${r.status}. Thử lại sau.`, r.status, d);
}

export async function layPhien() {
  const { phien } = await api('/api/phien/kiem_tra');
  datPhien(phien);
  return phien;
}

// ---------- thông báo nổi ----------
function vungThongBao() {
  let v = document.querySelector('.vung-thong-bao');
  if (!v) {
    v = document.createElement('div');
    v.className = 'vung-thong-bao';
    v.setAttribute('role', 'status');
    v.setAttribute('aria-live', 'polite');
    document.body.append(v);
  }
  return v;
}

export function thongBao(noiDung, kieu = '', giay = 5) {
  const t = document.createElement('div');
  t.className = `thong-bao ${kieu}`;
  const p = document.createElement('p');
  p.textContent = noiDung;
  const dong = document.createElement('button');
  dong.type = 'button';
  dong.setAttribute('aria-label', 'Đóng thông báo');
  dong.textContent = '×';
  const bo = () => {
    if (t.dataset.dangBo) return;
    t.dataset.dangBo = '1';
    hoatHinh(t, [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'translateX(24px)' }], NHANH).then(() => t.remove());
  };
  dong.addEventListener('click', bo);
  t.append(p, dong);
  vungThongBao().append(t);
  if (giay) setTimeout(bo, giay * 1000);
  return t;
}

// ---------- nút có trạng thái đang tải; chặn bấm đúp ----------
export async function bamNut(nut, viec, { thanhCong } = {}) {
  if (nut.dataset.dangChay === '1') return undefined;
  nut.dataset.dangChay = '1';
  const conTat = nut.disabled;
  nut.disabled = true;
  nut.classList.add('dang-tai');
  nut.setAttribute('aria-busy', 'true');
  try {
    const kq = await viec();
    if (thanhCong) thongBao(typeof thanhCong === 'function' ? thanhCong(kq) : thanhCong, 'tot');
    return kq;
  } catch (e) {
    thongBao(e.message || String(e), 'loi', 8);
    return undefined;
  } finally {
    nut.classList.remove('dang-tai');
    nut.removeAttribute('aria-busy');
    nut.disabled = conTat;
    delete nut.dataset.dangChay;
  }
}

export function vohieu(nut, lyDo) {
  nut.disabled = Boolean(lyDo);
  if (lyDo) nut.title = lyDo; else nut.removeAttribute('title');
}

// ---------- tiện ích ----------
export function tao(the, thuocTinh = {}, ...con) {
  const e = document.createElement(the);
  for (const [k, v] of Object.entries(thuocTinh)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === 'class') e.className = v;
    else if (k === 'text') e.textContent = v;
    else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? '' : v);
  }
  for (const c of con.flat()) if (c !== null && c !== undefined && c !== false) e.append(c);
  return e;
}

export function gioPhut(chuoi) { return chuoi ? chuoi.slice(11, 16) : ''; }
export function ngayGio(chuoi) {
  if (!chuoi) return '';
  const [n, g] = chuoi.split(' ');
  const [y, m, d] = n.split('-');
  return `${d}/${m}/${y} ${g.slice(0, 5)}`;
}

async function huyPhien() {
  try {
    await api('/api/dang_xuat', { method: 'POST' });
  } catch (e) {
    // Mất mạng: phiên trên máy chủ chưa bị hủy, không được báo "đã đăng xuất".
    if (e.ma === 0) throw new Error('Chưa đăng xuất được vì mất kết nối tới máy chủ. Thử lại khi có kết nối.');
  }
  datPhien(null);
}

export async function dangXuat() {
  await huyPhien();
  chuyenTrang('/dang-nhap?da_dang_xuat=1');
}
dangXuat.khongChuyen = huyPhien;

// ---------- WebSocket tự kết nối lại ----------
export function ketNoiThoiGianThuc(nhanSuKien, doiTrangThai) {
  let ws = null;
  let lanThu = 0;
  let henGio = null;
  let ping = null;
  let daDong = false;
  const mo = () => {
    doiTrangThai(lanThu === 0 ? 'dang_ket_noi' : 'ket_noi_lai');
    ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`);
    ws.addEventListener('open', () => {
      lanThu = 0;
      doiTrangThai('da_ket_noi');
      ping = setInterval(() => { if (ws.readyState === 1) ws.send('ping'); }, 25000);
    });
    ws.addEventListener('message', (e) => {
      if (e.data === 'pong') return;
      try { nhanSuKien(JSON.parse(e.data)); } catch (loi) { /* bỏ qua gói hỏng */ }
    });
    ws.addEventListener('close', (e) => {
      clearInterval(ping);
      if (daDong) return;
      if (e.code === 4401) { datPhien(null); chuyenTrang(`/dang-nhap?het_phien=1&tiep=${encodeURIComponent(location.pathname)}`, { thay: true }); return; }
      lanThu += 1;
      doiTrangThai('mat_ket_noi', Math.min(30, 2 ** Math.min(lanThu, 5)));
      henGio = setTimeout(mo, Math.min(30, 2 ** Math.min(lanThu, 5)) * 1000);
    });
  };
  mo();
  return {
    dong() { daDong = true; clearTimeout(henGio); clearInterval(ping); if (ws) ws.close(); },
    noiLaiNgay() { clearTimeout(henGio); if (ws && ws.readyState <= 1) return; mo(); },
  };
}

export const NHAN_KET_NOI = {
  dang_ket_noi: ['Đang kết nối…', 'chinh'],
  ket_noi_lai: ['Đang kết nối lại…', 'canh-bao'],
  da_ket_noi: ['Đã kết nối thời gian thực', 'tot'],
  mat_ket_noi: ['Mất kết nối máy chủ', 'loi'],
};

export function hienTrangThaiKetNoi(phanTu, trangThai, giay) {
  const [chu, lop] = NHAN_KET_NOI[trangThai];
  phanTu.className = `nhan-trang-thai ${lop}`;
  phanTu.textContent = trangThai === 'mat_ket_noi' && giay ? `${chu}, thử lại sau ${giay} giây` : chu;
}

export const LOGO = '<svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="9" fill="#1b62c0"/><path d="M9 11V9.5A1.5 1.5 0 0 1 10.5 8H12M20 8h1.5A1.5 1.5 0 0 1 23 9.5V11M23 21v1.5a1.5 1.5 0 0 1-1.5 1.5H20M12 24h-1.5A1.5 1.5 0 0 1 9 22.5V21" stroke="#fff" stroke-width="2" fill="none" stroke-linecap="round"/><circle cx="13.5" cy="14" r="1.3" fill="#fff"/><circle cx="18.5" cy="14" r="1.3" fill="#fff"/><path d="M12.5 18.2c2 1.8 5 1.8 7 0" stroke="#fff" stroke-width="1.8" fill="none" stroke-linecap="round"/></svg>';
