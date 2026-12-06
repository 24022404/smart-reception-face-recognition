// Trang mở đầu: hiện ảnh tĩnh ngay, sau đó (nếu thiết bị đủ khỏe) tải lười cảnh 3D. Không chặn việc dùng trang.
import { LOGO } from '../chung.js';
import { hienDan, hienKhiCuonToi } from '../hieu-ung.js';

export const tieuDe = 'FaceGreet · Cổng văn phòng nhận diện khuôn mặt';

function lyDoDungAnhTinh(thamSo) {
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

export async function gan(goc, ctx) {
  const $ = (id) => goc.querySelector(`#${id}`);
  $('logo').insertAdjacentHTML('afterbegin', LOGO);
  const khung = $('hero-canh');
  const trangThai = $('trang-thai-3d');
  const nutChuyenDong = $('nut-chuyen-dong');
  let canh = null;
  let daHuy = false;
  let nguoiDungTamDung = false;
  let quanSat = null;
  let henNap = null;

  const bao = (chu, dangTai = false) => {
    trangThai.textContent = chu;
    trangThai.classList.toggle('dang-tai', dangTai);
    trangThai.classList.toggle('an', !chu);
  };
  const veAnhTinh = (lyDo) => {
    if (canh) { canh.dung(); canh = null; }
    khung.classList.remove('co-3d');
    nutChuyenDong.classList.add('an');
    bao(lyDo);
  };
  const khiAn = () => { if (canh) canh.tamDung(document.hidden || nguoiDungTamDung); };

  async function nap3D() {
    bao('Đang tải cảnh 3D…', true);
    try {
      const { khoiTaoCanh } = await import('../canh-3d.js');
      if (daHuy) return;
      canh = await khoiTaoCanh($('canvas-3d'), {
        khiCham: () => veAnhTinh('Đã chuyển sang ảnh tĩnh vì máy chạy cảnh 3D chậm.'),
      });
      if (daHuy) { canh.dung(); canh = null; return; }
      khung.classList.add('co-3d');
      nutChuyenDong.classList.remove('an');
      bao('');
      quanSat = new IntersectionObserver(([muc]) => {
        if (canh) canh.tamDung(!muc.isIntersecting || nguoiDungTamDung || document.hidden);
      });
      quanSat.observe(khung);
      document.addEventListener('visibilitychange', khiAn);
    } catch (e) {
      if (!daHuy) veAnhTinh('Không tải được cảnh 3D, đang hiện ảnh tĩnh.');
    }
  }

  nutChuyenDong.addEventListener('click', () => {
    nguoiDungTamDung = !nguoiDungTamDung;
    nutChuyenDong.setAttribute('aria-pressed', String(nguoiDungTamDung));
    nutChuyenDong.textContent = nguoiDungTamDung ? 'Tiếp tục chuyển động' : 'Tạm dừng chuyển động';
    if (canh) canh.tamDung(nguoiDungTamDung);
  });

  const lyDo = lyDoDungAnhTinh(ctx.truyVan);
  if (lyDo) bao(lyDo);
  else {
    henNap = window.requestIdleCallback ? requestIdleCallback(nap3D, { timeout: 1500 }) : setTimeout(nap3D, 300);
  }
  let boCuon = () => {};
  return {
    tieuDe,
    sauKhiHien() { hienDan(goc); boCuon = hienKhiCuonToi(goc); },
    huy() {
      daHuy = true;
      if (henNap && window.cancelIdleCallback) cancelIdleCallback(henNap); else clearTimeout(henNap);
      if (canh) canh.dung();
      canh = null;
      if (quanSat) quanSat.disconnect();
      document.removeEventListener('visibilitychange', khiAn);
      boCuon();
    },
  };
}
