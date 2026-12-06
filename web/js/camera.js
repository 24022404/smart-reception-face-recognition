// Camera dùng chung cho màn hình cổng và chụp đăng ký: webcam thật, hoặc CAMERA GIẢ (khung hình mẫu DEMO
// do máy chủ dựng từ ảnh mặt tổng hợp) khi không có webcam hoặc khi máy chủ bật FACEGREET_CAMERA_GIA=1.
import { api } from './chung.js';

const LY_DO_WEBCAM = {
  NotFoundError: 'Không tìm thấy webcam trên máy này.',
  OverconstrainedError: 'Không tìm thấy webcam phù hợp.',
  NotAllowedError: 'Trình duyệt chưa được phép dùng camera (bấm biểu tượng camera trên thanh địa chỉ để cho phép).',
  NotReadableError: 'Webcam đang bị ứng dụng khác dùng (Zoom, Teams…).',
  SecurityError: 'Trình duyệt chặn camera trên địa chỉ này.',
  AbortError: 'Webcam không khởi động được.',
};

export class Camera {
  constructor(khung, { onTrangThai = () => {}, canhMacDinh = 'tong_hop' } = {}) {
    this.khung = khung;
    this.onTrangThai = onTrangThai;
    this.canh = canhMacDinh;
    this.cheDo = null;
    this.lyDoGia = '';
    this.dsCanh = [];
    this.video = null;
    this.canvas = null;
    this.luong = null;
    this.henGio = null;
    this.chiSo = 0;
    this.daDung = false;
  }

  bao(trangThai, chiTiet = '') {
    this.trangThai = trangThai;
    this.onTrangThai(trangThai, chiTiet);
  }

  async batDau({ batBuocGia = false } = {}) {
    this.dung();
    this.daDung = false;
    this.bao('dang_mo');
    let thongTin = { bat_buoc: false, canh: [] };
    try {
      thongTin = await api('/api/camera_gia');
    } catch (e) {
      this.bao('loi', e.message);
      return;
    }
    this.dsCanh = thongTin.canh;
    if (thongTin.bat_buoc) return this.batGia('Máy chủ đang bật chế độ camera giả (FACEGREET_CAMERA_GIA=1).');
    if (batBuocGia) return this.batGia('Bạn đã chọn dùng camera giả.');
    if (!window.isSecureContext) {
      return this.batGia(`Trình duyệt chỉ cho dùng webcam trên https hoặc http://127.0.0.1, còn trang đang mở qua ${location.host}. Mở trang trên chính máy chạy FaceGreet, hoặc đặt máy chủ sau https.`);
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      return this.batGia('Trình duyệt này không hỗ trợ webcam.');
    }
    try {
      this.luong = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: 'user' }, audio: false,
      });
    } catch (e) {
      return this.batGia(LY_DO_WEBCAM[e.name] || `Không mở được webcam (${e.name}).`);
    }
    if (this.daDung) { this.luong.getTracks().forEach((t) => t.stop()); return undefined; }
    this.cheDo = 'webcam';
    this.video = document.createElement('video');
    this.video.muted = true;
    this.video.playsInline = true;
    this.video.setAttribute('aria-label', 'Hình ảnh trực tiếp từ webcam');
    this.video.srcObject = this.luong;
    this.khung.replaceChildren(this.video);
    const track = this.luong.getVideoTracks()[0];
    track.addEventListener('ended', () => this.bao('mat_camera', 'Webcam vừa bị ngắt (rút dây hoặc ứng dụng khác chiếm).'));
    await this.video.play().catch(() => {});
    this.bao('dang_chay');
    return undefined;
  }

  async batGia(lyDo) {
    this.cheDo = 'gia';
    this.lyDoGia = lyDo;
    this.canvas = document.createElement('canvas');
    this.canvas.width = 640;
    this.canvas.height = 480;
    this.canvas.setAttribute('role', 'img');
    this.canvas.setAttribute('aria-label', 'Camera giả: khung hình mẫu DEMO');
    this.khung.replaceChildren(this.canvas);
    this.chiSo = 0;
    this.loiLienTiep = 0;
    this.bao('dang_chay', lyDo);
    this.phat();
  }

  doiCanh(canh) {
    this.canh = canh;
    this.chiSo = 0;
  }

  async phat() {
    if (this.daDung || this.cheDo !== 'gia') return;
    const canh = this.dsCanh.find((c) => c.ma === this.canh) || this.dsCanh[0];
    const batDau = performance.now();
    try {
      const r = await fetch(`/api/camera_gia/${canh.ma}/${this.chiSo % canh.so_khung}`, { credentials: 'same-origin' });
      if (!r.ok) throw new Error(String(r.status));
      const anh = await createImageBitmap(await r.blob());
      if (this.daDung) return;
      this.canvas.getContext('2d').drawImage(anh, 0, 0, this.canvas.width, this.canvas.height);
      anh.close();
      this.chiSo += 1;
      if (this.loiLienTiep) { this.loiLienTiep = 0; this.bao('dang_chay', this.lyDoGia); }
    } catch (e) {
      this.loiLienTiep += 1;
      if (this.loiLienTiep === 3) this.bao('mat_camera', 'Không nhận được khung hình của camera giả từ máy chủ.');
    }
    const cho = Math.max(0, 1000 / canh.khung_moi_giay - (performance.now() - batDau));
    this.henGio = setTimeout(() => this.phat(), this.loiLienTiep ? 2000 : cho);
  }

  nguon() {
    return this.cheDo === 'webcam' ? this.video : this.canvas;
  }

  kichThuoc() {
    if (this.cheDo === 'webcam' && this.video) return { w: this.video.videoWidth, h: this.video.videoHeight };
    if (this.canvas) return { w: this.canvas.width, h: this.canvas.height };
    return { w: 0, h: 0 };
  }

  sanSang() {
    const { w, h } = this.kichThuoc();
    if (this.trangThai !== 'dang_chay' || !w || !h) return false;
    if (this.cheDo === 'webcam') return this.video.readyState >= 2;
    return this.chiSo > 0;
  }

  // Chụp khung hình hiện tại thành JPEG (thu nhỏ còn tối đa rongToiDa điểm ảnh chiều ngang)
  async chupJpeg(rongToiDa = 640, chatLuong = 0.85) {
    if (!this.sanSang()) return null;
    const { w, h } = this.kichThuoc();
    const tl = Math.min(1, rongToiDa / w);
    const c = document.createElement('canvas');
    c.width = Math.round(w * tl);
    c.height = Math.round(h * tl);
    c.getContext('2d').drawImage(this.nguon(), 0, 0, c.width, c.height);
    const blob = await new Promise((ok) => c.toBlob(ok, 'image/jpeg', chatLuong));
    return blob ? { blob, w: c.width, h: c.height } : null;
  }

  dung() {
    this.daDung = true;
    clearTimeout(this.henGio);
    if (this.luong) this.luong.getTracks().forEach((t) => t.stop());
    this.luong = null;
    this.cheDo = null;
  }
}

// Vị trí khung hình thật bên trong phần tử hiển thị (object-fit: contain) để vẽ khung mặt khớp tỉ lệ
export function vungHienThi(phanTu, w, h) {
  const r = phanTu.getBoundingClientRect();
  const tl = Math.min(r.width / w, r.height / h);
  return { tl, x: (r.width - w * tl) / 2, y: (r.height - h * tl) / 2, rong: r.width, cao: r.height };
}
