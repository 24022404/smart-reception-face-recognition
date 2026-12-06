import { LOGO, api, datPhien, layPhien } from './chung.js';

const TRANG_HOP_LE = { quan_tri: ['/quan-tri.html', '/cong.html'], bao_ve: ['/cong.html'] };
const thamSo = new URLSearchParams(location.search);
const thongDiep = document.getElementById('thong-diep');

function hien(noiDung, kieu) {
  thongDiep.textContent = noiDung;
  thongDiep.className = `thong-bao-khung ${kieu}`;
}

function trangTiep(vaiTro) {
  const tiep = (thamSo.get('tiep') || '').split('#')[0];
  if (TRANG_HOP_LE[vaiTro].includes(tiep)) return thamSo.get('tiep');
  return vaiTro === 'quan_tri' ? '/quan-tri.html' : '/cong.html';
}

document.getElementById('logo').insertAdjacentHTML('afterbegin', LOGO);
if (thamSo.get('het_phien')) hien('Phiên đăng nhập đã hết hạn hoặc chưa đăng nhập. Hãy đăng nhập lại.', 'canh-bao');
if (thamSo.get('da_dang_xuat')) hien('Bạn đã đăng xuất.', 'tot');

layPhien().then((p) => { if (p && !thamSo.get('het_phien')) location.replace(trangTiep(p.vai_tro)); }).catch(() => {});

const nutHien = document.getElementById('hien-mat-khau');
const oMatKhau = document.getElementById('mat-khau');
nutHien.addEventListener('click', () => {
  const dangAn = oMatKhau.type === 'password';
  oMatKhau.type = dangAn ? 'text' : 'password';
  nutHien.setAttribute('aria-pressed', String(dangAn));
  nutHien.setAttribute('aria-label', dangAn ? 'Ẩn mật khẩu' : 'Hiện mật khẩu');
});

const form = document.getElementById('form-dang-nhap');
const nut = document.getElementById('nut-dang-nhap');
form.addEventListener('submit', async (e) => {
  e.preventDefault();
  if (nut.disabled) return;
  const ten = form.ten_dang_nhap.value.trim();
  const matKhau = form.mat_khau.value;
  form.ten_dang_nhap.setAttribute('aria-invalid', String(!ten));
  form.mat_khau.setAttribute('aria-invalid', String(!matKhau));
  if (!ten || !matKhau) { hien('Nhập đủ tên đăng nhập và mật khẩu.', 'loi'); (ten ? form.mat_khau : form.ten_dang_nhap).focus(); return; }
  nut.disabled = true;
  nut.classList.add('dang-tai');
  try {
    const p = await api('/api/dang_nhap', { method: 'POST', json: { ten_dang_nhap: ten, mat_khau: matKhau } });
    datPhien(p);
    hien(`Xin chào ${p.ho_ten || p.ten_dang_nhap}. Đang chuyển trang…`, 'tot');
    location.href = trangTiep(p.vai_tro);
    return;
  } catch (loi) {
    hien(loi.message, 'loi');
    form.mat_khau.value = '';
    form.mat_khau.focus();
    if (loi.ma === 429) {
      const giay = loi.duLieu.giay_cho || 60;
      nut.title = `Tạm khóa do đăng nhập sai nhiều lần. Thử lại sau ${Math.ceil(giay / 60)} phút.`;
      setTimeout(() => { nut.disabled = false; nut.removeAttribute('title'); }, Math.min(giay, 900) * 1000);
      nut.classList.remove('dang-tai');
      return;
    }
  }
  nut.disabled = false;
  nut.classList.remove('dang-tai');
});
