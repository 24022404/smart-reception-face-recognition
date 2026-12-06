// Hiệu ứng dùng chung. Ngắn (150-300 ms), chỉ dùng transform và opacity, tắt khi người dùng chọn giảm chuyển động.
// Mỗi hiệu ứng có mục đích: cho biết nội dung vừa đổi, vừa thêm hoặc vừa bớt.

export const giamChuyenDong = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
export const NHANH = 160;
export const VUA = 220;
const DUONG_CONG = 'cubic-bezier(.2, .7, .2, 1)';

export function hoatHinh(el, khung, ms = VUA, tre = 0) {
  if (!el || giamChuyenDong() || !el.animate) return Promise.resolve();
  const a = el.animate(khung, { duration: ms, delay: tre, easing: DUONG_CONG, fill: 'backwards' });
  return a.finished.catch(() => {});
}

export const VAO = [{ opacity: 0, transform: 'translateY(8px)' }, { opacity: 1, transform: 'none' }];
export const RA = [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'translateY(-6px)' }];

// Các phần tử [data-hien-dan] hiện dần lần lượt (tối đa 8 phần tử có độ trễ, phần còn lại hiện cùng lúc)
export function hienDan(goc, chon = '[data-hien-dan]') {
  [...goc.querySelectorAll(chon)].forEach((el, i) => hoatHinh(el, VAO, VUA, Math.min(i, 8) * 40));
}

// Hiện dần khi cuộn tới (trang mở đầu). Phần tử chưa tới vẫn hiện bình thường nếu giảm chuyển động.
export function hienKhiCuonToi(goc) {
  if (giamChuyenDong() || !('IntersectionObserver' in window)) return () => {};
  const qs = new IntersectionObserver((muc) => {
    for (const m of muc) {
      if (!m.isIntersecting) continue;
      m.target.classList.remove('cho-hien');
      qs.unobserve(m.target);
    }
  }, { rootMargin: '0px 0px -8% 0px' });
  goc.querySelectorAll('[data-hien-khi-cuon]').forEach((el) => {
    const r = el.getBoundingClientRect();
    if (r.top < innerHeight) return;            // đang trong màn hình thì giữ nguyên, không nháy
    el.classList.add('cho-hien');
    qs.observe(el);
  });
  return () => qs.disconnect();
}

// Số thống kê đếm lên. Giá trị dạng "12" hoặc "3/7".
export function demLen(el, giaTri, ms = 600) {
  const chuoi = String(giaTri);
  const so = chuoi.split('/').map(Number);
  if (giamChuyenDong() || so.some(Number.isNaN) || so.every((x) => x === 0)) { el.textContent = chuoi; return; }
  const bd = performance.now();
  const buoc = (t) => {
    const p = Math.min(1, (t - bd) / ms);
    const e = 1 - (1 - p) ** 3;
    el.textContent = so.map((x) => Math.round(x * e)).join('/');
    if (p < 1 && el.isConnected) requestAnimationFrame(buoc); else el.textContent = chuoi;
  };
  requestAnimationFrame(buoc);
}

// Khung chờ (skeleton) khi đang tải dữ liệu
export function khungCho(soDong = 3, lop = '') {
  const goc = document.createElement('div');
  goc.className = `khung-cho ${lop}`;
  goc.setAttribute('aria-hidden', 'true');
  for (let i = 0; i < soDong; i += 1) {
    const d = document.createElement('span');
    d.className = 'dong-cho';
    goc.append(d);
  }
  return goc;
}

export function dongBangCho(soCot, soDong = 4) {
  return Array.from({ length: soDong }, () => {
    const tr = document.createElement('tr');
    tr.className = 'dong-bang-cho';
    tr.setAttribute('aria-hidden', 'true');
    for (let i = 0; i < soCot; i += 1) {
      const td = document.createElement('td');
      td.innerHTML = '<span class="dong-cho"></span>';
      tr.append(td);
    }
    return tr;
  });
}

// Hộp thoại mở/đóng mượt. Đóng ngay nếu đang chạy hiệu ứng khác, không để hộp thoại treo mở sai.
export function moHop(hop) {
  hop.lanDong = (hop.lanDong || 0) + 1;     // hủy lần đóng đang chạy dở (nếu có): hộp thoại ở lại mở
  hop.inert = false;
  delete hop.dataset.dangDong;
  if (hop.open) return;
  hop.showModal();
  hoatHinh(hop, [{ opacity: 0, transform: 'translateY(10px) scale(.98)' }, { opacity: 1, transform: 'none' }], VUA);
}

export async function dongHop(hop) {
  if (!hop.open || hop.dataset.dangDong) return;
  const lan = (hop.lanDong || 0) + 1;
  hop.lanDong = lan;
  hop.dataset.dangDong = '1';
  hop.inert = true;            // đang mờ đi: không bấm nhầm được nút bên trong
  await hoatHinh(hop, [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'translateY(6px) scale(.98)' }], NHANH);
  if (hop.lanDong !== lan) return;          // đã được mở lại trong lúc mờ đi
  delete hop.dataset.dangDong;
  hop.inert = false;
  if (hop.open) hop.close();
}

// Cập nhật danh sách theo khóa: mục mới trượt vào, mục bị bỏ mờ đi, mục còn lại trượt tới chỗ mới (FLIP).
export function capNhatDanhSach(khung, ds, khoa, ve) {
  const cu = new Map();
  for (const el of khung.children) if (el.dataset.khoa) cu.set(el.dataset.khoa, el);
  const viTriCu = new Map();
  for (const [k, el] of cu) viTriCu.set(k, el.getBoundingClientRect().top);
  const moi = ds.map((m) => {
    const el = ve(m);
    el.dataset.khoa = String(khoa(m));
    return el;
  });
  const conLai = new Set(moi.map((el) => el.dataset.khoa));
  const bo = [...cu].filter(([k]) => !conLai.has(k)).map(([, el]) => el);
  khung.replaceChildren(...moi);
  if (giamChuyenDong()) return;
  for (const el of moi) {
    const k = el.dataset.khoa;
    if (!viTriCu.has(k)) {
      hoatHinh(el, [{ opacity: 0, transform: 'translateX(-12px)' }, { opacity: 1, transform: 'none' }], VUA);
    } else {
      const dy = viTriCu.get(k) - el.getBoundingClientRect().top;
      if (Math.abs(dy) > 1) hoatHinh(el, [{ transform: `translateY(${dy}px)` }, { transform: 'none' }], VUA);
    }
  }
  // mục bị bỏ: đặt chồng tại chỗ cũ rồi mờ đi, không chiếm chỗ nên không đẩy bố cục
  const gocKhung = khung.getBoundingClientRect();
  for (const el of bo) {
    const r = viTriCu.get(el.dataset.khoa);
    el.classList.add('dang-roi');
    el.style.top = `${r - gocKhung.top + khung.scrollTop}px`;
    el.setAttribute('aria-hidden', 'true');
    el.inert = true;
    khung.append(el);
    hoatHinh(el, [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'translateX(16px)' }], VUA)
      .then(() => el.remove());
  }
}
