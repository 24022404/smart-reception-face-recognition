// Camera dùng chung cho màn hình cổng và chụp đăng ký. Cả webcam thật lẫn CAMERA GIẢ đều cho ra một phần tử
// <video>, nên phần theo mặt và nhận diện chạy y hệt nhau ở hai chế độ.
import { api } from './chung.js';
import { CameraGia } from './camera-gia.js';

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
    this.luong = null;
    this.gia = null;
    this.daDung = false;
    this.phien = 0;
  }

  bao(trangThai, chiTiet = '') {
    this.trangThai = trangThai;
    this.onTrangThai(trangThai, chiTiet);
  }

  async batDau({ batBuocGia = false } = {}) {
    this.dung();
    this.daDung = false;
    const phien = ++this.phien;
    this.bao('dang_mo');
    let thongTin;
    try {
      thongTin = await api('/api/camera_gia');
    } catch (e) {
      this.bao('loi', e.message);
      return;
    }
    if (phien !== this.phien) return;
    this.dsCanh = thongTin.canh;
    if (thongTin.bat_buoc) { await this.batGia('Máy chủ đang bật chế độ camera giả (FACEGREET_CAMERA_GIA=1).', phien); return; }
    if (batBuocGia) { await this.batGia('Bạn đã chọn dùng camera giả.', phien); return; }
    if (!window.isSecureContext) {
      await this.batGia(`Trình duyệt chỉ cho dùng webcam trên https hoặc http://127.0.0.1, còn trang đang mở qua ${location.host}. Mở trang trên chính máy chạy FaceGreet, hoặc đặt máy chủ sau https.`, phien);
      return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { await this.batGia('Trình duyệt này không hỗ trợ webcam.', phien); return; }
    let luong;
    try {
      // 640x480, 30 hình/giây là đủ cho nhận diện và nhẹ cho bộ phát hiện mặt
      luong = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 30 }, facingMode: 'user' }, audio: false,
      });
    } catch (e) {
      if (phien === this.phien) await this.batGia(LY_DO_WEBCAM[e.name] || `Không mở được webcam (${e.name}).`, phien);
      return;
    }
    if (phien !== this.phien || this.daDung) { luong.getTracks().forEach((t) => t.stop()); return; }
    this.cheDo = 'webcam';
    const track = luong.getVideoTracks()[0];
    this.khoaPhoiSang(track);
    track.addEventListener('ended', () => this.bao('mat_camera', 'Webcam vừa bị ngắt (rút dây hoặc ứng dụng khác chiếm).'));
    await this.gan(luong, 'Hình ảnh trực tiếp từ webcam');
    this.bao('dang_chay');
  }

  // Khóa phơi sáng nếu thiết bị cho phép: để camera tự chỉnh 2 giây cho hợp ánh sáng rồi giữ nguyên mức đó,
  // tránh hình sáng tối nhấp nháy làm bộ phát hiện mặt chập chờn. Thiết bị không hỗ trợ thì bỏ qua.
  khoaPhoiSang(track) {
    setTimeout(async () => {
      try {
        if (track.readyState !== 'live' || !track.getCapabilities) return;
        const kn = track.getCapabilities();
        const hien = track.getSettings();
        if (kn.exposureMode && kn.exposureMode.includes('manual') && hien.exposureTime) {
          await track.applyConstraints({ advanced: [{ exposureMode: 'manual', exposureTime: hien.exposureTime }] });
          this.daKhoaPhoiSang = true;
        }
      } catch (e) { /* thiết bị từ chối: giữ phơi sáng tự động */ }
    }, 2000);
  }

  async gan(luong, nhan) {
    this.luong = luong;
    this.video = document.createElement('video');
    this.video.muted = true;
    this.video.playsInline = true;
    this.video.setAttribute('aria-label', nhan);
    this.video.srcObject = luong;
    this.khung.replaceChildren(this.video);
    await this.video.play().catch(() => {});
  }

  async batGia(lyDo, phien) {
    this.cheDo = 'gia';
    this.lyDoGia = lyDo;
    // giữ biến cục bộ: trong lúc chờ tải ảnh mẫu, người dùng có thể rời trang (dung() đặt this.gia = null)
    const gia = new CameraGia();
    this.gia = gia;
    try {
      await gia.chonCanh(this.dsCanh.find((c) => c.ma === this.canh) || this.dsCanh[0]);
    } catch (e) {
      if (phien === this.phien) this.bao('mat_camera', `Không dựng được camera giả: ${e.message}`);
      return;
    }
    if (phien !== this.phien || this.daDung) { gia.dung(); return; }
    await this.gan(gia.phat(), 'Camera giả: video mẫu DEMO');
    if (phien !== this.phien || this.daDung) { gia.dung(); return; }
    this.bao('dang_chay', lyDo);
  }

  async doiCanh(canh) {
    this.canh = canh;
    if (this.gia) {
      try {
        await this.gia.chonCanh(this.dsCanh.find((c) => c.ma === canh));
      } catch (e) {
        this.bao('mat_camera', `Không dựng được camera giả: ${e.message}`);
      }
    }
  }

  kichThuoc() {
    return this.video ? { w: this.video.videoWidth, h: this.video.videoHeight } : { w: 0, h: 0 };
  }

  sanSang() {
    const { w, h } = this.kichThuoc();
    return this.trangThai === 'dang_chay' && w > 0 && h > 0 && this.video.readyState >= 2;
  }

  // Chụp khung hình hiện tại thành JPEG (thu nhỏ còn tối đa rongToiDa điểm ảnh chiều ngang)
  async chupJpeg(rongToiDa = 640, chatLuong = 0.85) {
    if (!this.sanSang()) return null;
    const { w, h } = this.kichThuoc();
    const tl = Math.min(1, rongToiDa / w);
    const c = document.createElement('canvas');
    c.width = Math.round(w * tl);
    c.height = Math.round(h * tl);
    // Camera giả: chụp thẳng từ khung đang dựng. Khung đầu của captureStream có thể chưa tới thẻ video
    // ngay lúc vừa mở (hình trống), làm lần chụp đầu báo "không thấy mặt" dù trên màn hình đã có mặt.
    if (this.gia) this.gia.ve();
    c.getContext('2d').drawImage(this.gia ? this.gia.canvas : this.video, 0, 0, c.width, c.height);
    const blob = await new Promise((ok) => c.toBlob(ok, 'image/jpeg', chatLuong));
    return blob ? { blob, w: c.width, h: c.height } : null;
  }

  dung() {
    this.daDung = true;
    this.phien += 1;
    if (this.gia) { this.gia.dung(); this.gia = null; }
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
