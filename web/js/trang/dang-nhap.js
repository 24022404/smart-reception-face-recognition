import { LOGO, api, datPhien, dangXuat } from '../chung.js';
import { hienDan } from '../hieu-ung.js';

export const tieuDe = 'Đăng nhập';
const TRANG_HOP_LE = { quan_tri: /^\/(quan-tri(\/[a-z-]+)?|cong)$/, bao_ve: /^\/cong$/ };

export async function gan(goc, ctx) {
  const $ = (id) => goc.querySelector(`#${id}`);
  const thamSo = ctx.truyVan;
  const thongDiep = $('thong-diep');
  const hien = (noiDung, kieu) => {
    thongDiep.textContent = noiDung;
    thongDiep.className = `thong-bao-khung ${kieu}`;
  };
  const trangTiep = (vaiTro) => {
    const tiep = thamSo.get('tiep') || '';
    if (TRANG_HOP_LE[vaiTro].test(tiep.split('?')[0])) return tiep;
    return vaiTro === 'quan_tri' ? '/quan-tri' : '/cong';
  };

  $('logo').insertAdjacentHTML('afterbegin', LOGO);
  if (thamSo.get('het_phien')) hien('Phiên đăng nhập đã hết hạn hoặc chưa đăng nhập. Hãy đăng nhập lại.', 'canh-bao');
  if (thamSo.get('da_dang_xuat')) hien('Bạn đã đăng xuất.', 'tot');
  // Đã đăng nhập rồi: chuyển thẳng (trừ khi người dùng muốn đổi tài khoản)
  if (ctx.phien && !thamSo.get('het_phien')) {
    if (thamSo.get('doi')) {
      try { await dangXuat.khongChuyen(); } catch (e) { hien(e.message, 'loi'); }
    } else {
      queueMicrotask(() => ctx.di(trangTiep(ctx.phien.vai_tro), { thay: true }));
    }
  }

  const nutHien = $('hien-mat-khau');
  const oMatKhau = $('mat-khau');
  nutHien.addEventListener('click', () => {
    const dangAn = oMatKhau.type === 'password';
    oMatKhau.type = dangAn ? 'text' : 'password';
    nutHien.setAttribute('aria-pressed', String(dangAn));
    nutHien.setAttribute('aria-label', dangAn ? 'Ẩn mật khẩu' : 'Hiện mật khẩu');
  });

  const form = $('form-dang-nhap');
  const nut = $('nut-dang-nhap');
  let henMoKhoa = null;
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
      ctx.di(trangTiep(p.vai_tro), { thay: true });
      return;
    } catch (loi) {
      hien(loi.message, 'loi');
      form.mat_khau.value = '';
      form.mat_khau.focus();
      if (loi.ma === 429) {
        const giay = loi.duLieu.giay_cho || 60;
        nut.title = `Tạm khóa do đăng nhập sai nhiều lần. Thử lại sau ${Math.ceil(giay / 60)} phút.`;
        henMoKhoa = setTimeout(() => { nut.disabled = false; nut.removeAttribute('title'); }, Math.min(giay, 900) * 1000);
        nut.classList.remove('dang-tai');
        return;
      }
    }
    nut.disabled = false;
    nut.classList.remove('dang-tai');
  });
  return {
    tieuDe,
    tapTrung: () => $('ten'),
    sauKhiHien() { hienDan(goc); if (!ctx.phien || thamSo.get('doi')) $('ten').focus(); },
    huy() { clearTimeout(henMoKhoa); },
  };
}
