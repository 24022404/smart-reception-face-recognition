// Trang mở đầu: hiện ảnh tĩnh ngay, sau đó (nếu thiết bị đủ khỏe) tải lười cảnh 3D. Không chặn việc dùng trang.
import { LOGO } from './chung.js';

const $ = (id) => document.getElementById(id);
$('logo').insertAdjacentHTML('afterbegin', LOGO);

const khung = $('hero-canh');
const trangThai = $('trang-thai-3d');
const nutChuyenDong = $('nut-chuyen-dong');
const thamSo = new URLSearchParams(location.search);

function bao(chu, dangTai = false) {
  trangThai.textContent = chu;
  trangThai.classList.toggle('dang-tai', dangTai);
  trangThai.classList.toggle('an', !chu);
}

function lyDoDungAnhTinh() {
  if (thamSo.get('anh_tinh') === '1') return 'Đang hiện ảnh tĩnh theo yêu cầu.';
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return 'Đang hiện ảnh tĩnh vì thiết bị bật giảm chuyển động.';
  const kn = navigator.connection;
  if (kn && kn.saveData) return 'Đang hiện ảnh tĩnh vì bật chế độ tiết kiệm dữ liệu.';
  if (navigator.hardwareConcurrency && navigator.hardwareConcurrency < 4) return 'Đang hiện ảnh tĩnh vì máy có ít nhân xử lý.';
  if (navigator.deviceMemory && navigator.deviceMemory < 4) return 'Đang hiện ảnh tĩnh vì máy ít bộ nhớ.';
  const thu = document.createElement('canvas');
  if (!(thu.getContext('webgl2') || thu.getContext('webgl'))) return 'Đang hiện ảnh tĩnh vì trình duyệt không hỗ trợ WebGL.';
  return '';
}

let canh = null;
let nguoiDungTamDung = false;

function veAnhTinh(lyDo) {
  if (canh) { canh.dung(); canh = null; }
  khung.classList.remove('co-3d');
  nutChuyenDong.classList.add('an');
  bao(lyDo);
}

async function nap3D() {
  bao('Đang tải cảnh 3D…', true);
  try {
    const { khoiTaoCanh } = await import('./canh-3d.js');
    canh = await khoiTaoCanh($('canvas-3d'), {
      khiCham: () => veAnhTinh('Đã chuyển sang ảnh tĩnh vì máy chạy cảnh 3D chậm.'),
    });
    khung.classList.add('co-3d');
    nutChuyenDong.classList.remove('an');
    bao('');
    const quanSat = new IntersectionObserver(([muc]) => {
      if (canh) canh.tamDung(!muc.isIntersecting || nguoiDungTamDung || document.hidden);
    });
    quanSat.observe(khung);
    document.addEventListener('visibilitychange', () => { if (canh) canh.tamDung(document.hidden || nguoiDungTamDung); });
  } catch (e) {
    veAnhTinh('Không tải được cảnh 3D, đang hiện ảnh tĩnh.');
  }
}

nutChuyenDong.addEventListener('click', () => {
  nguoiDungTamDung = !nguoiDungTamDung;
  nutChuyenDong.setAttribute('aria-pressed', String(nguoiDungTamDung));
  nutChuyenDong.textContent = nguoiDungTamDung ? 'Tiếp tục chuyển động' : 'Tạm dừng chuyển động';
  if (canh) canh.tamDung(nguoiDungTamDung);
});

const lyDo = lyDoDungAnhTinh();
if (lyDo) {
  bao(lyDo);
} else {
  const henNap = () => (window.requestIdleCallback ? requestIdleCallback(nap3D, { timeout: 1500 }) : setTimeout(nap3D, 300));
  if (document.readyState === 'complete') henNap(); else window.addEventListener('load', henNap, { once: true });
}
