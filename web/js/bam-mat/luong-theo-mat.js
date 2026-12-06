// Luồng theo mặt (chạy hoàn toàn trong trình duyệt, không chờ mạng):
// requestVideoFrameCallback lấy từng khung video -> Web Worker phát hiện mặt (MediaPipe) -> bộ theo dõi Kalman
// gán mã vết -> mỗi lần trình duyệt vẽ, khung được dự đoán tới đúng khung video đang hiển thị rồi vẽ lên canvas.
import { BoTheoDoi } from './theo-doi.js';

const RONG_PHAT_HIEN = 320;    // thu nhỏ khung trước khi gửi sang worker (BlazeFace chỉ dùng 128x128)

export class LuongTheoMat {
  constructor({ khiTrangThai = () => {}, khiVe = () => {} } = {}) {
    this.theoDoi = new BoTheoDoi();
    this.khiTrangThai = khiTrangThai;
    this.khiVe = khiVe;
    this.worker = null;
    this.sanSang = false;
    this.dangBan = false;
    this.video = null;
    this.tKhungHien = 0;          // mốc hiển thị của khung video đang trên màn hình
    this.lanVideo = 0;
    this.raf = 0;
    this.thongKe = { msPhatHien: 0, soKhung: 0, soPhatHien: 0, batDau: performance.now() };
  }

  khoiDong() {
    try {
      this.worker = new Worker(new URL('./bo-phat-hien.worker.js', import.meta.url), { type: 'module' });
    } catch (e) {
      this.khiTrangThai('loi', 'Trình duyệt không chạy được Web Worker dạng mô-đun. Dùng Chrome, Edge hoặc Firefox bản mới.');
      return;
    }
    this.worker.onmessage = (e) => this.nhan(e.data);
    this.worker.onerror = (e) => {
      this.sanSang = false;
      this.khiTrangThai('loi', `Bộ theo mặt bị lỗi: ${e.message || 'không rõ lý do'}. Tải lại trang để thử lại.`);
    };
    this.worker.postMessage({ loai: 'khoi_tao', nguong: 0.5 });
    this.khiTrangThai('dang_tai');
    const ve = () => {
      this.raf = requestAnimationFrame(ve);
      this.khiVe(this.theoDoi.khungVe(this.tKhungHien), this.tKhungHien);
    };
    this.raf = requestAnimationFrame(ve);
  }

  nhan(tin) {
    if (tin.loai === 'san_sang') { this.sanSang = true; this.khiTrangThai('san_sang'); return; }
    if (tin.loai === 'loi') { this.khiTrangThai('loi', `Không tải được bộ phát hiện mặt: ${tin.thong_bao}`); return; }
    if (tin.loai === 'loi_khung') { this.dangBan = false; return; }
    if (tin.loai === 'ket_qua') {
      this.dangBan = false;
      this.theoDoi.capNhat(tin.mat, tin.tg);
      this.thongKe.msPhatHien = 0.9 * this.thongKe.msPhatHien + 0.1 * tin.ms;
      this.thongKe.soPhatHien += 1;
    }
  }

  gan(video) {
    this.video = video;
    this.theoDoi.xoa();
    const lan = ++this.lanVideo;
    if (!video) return;
    const coRvfc = 'requestVideoFrameCallback' in HTMLVideoElement.prototype;
    const moiKhung = async (bay, md) => {
      if (lan !== this.lanVideo) return;
      if (coRvfc) video.requestVideoFrameCallback(moiKhung); else requestAnimationFrame(moiKhung);
      const t = md && md.expectedDisplayTime ? md.expectedDisplayTime : performance.now();
      if (!coRvfc && video.currentTime === this.thoiDiemVideoCuoi) return;
      this.thoiDiemVideoCuoi = video.currentTime;
      this.tKhungHien = t;
      this.thongKe.soKhung += 1;
      if (!this.sanSang || this.dangBan || !video.videoWidth) return;   // worker còn bận: bỏ khung này
      this.dangBan = true;
      try {
        const tiLe = Math.min(1, RONG_PHAT_HIEN / video.videoWidth);
        const anh = await createImageBitmap(video, {
          resizeWidth: Math.round(video.videoWidth * tiLe), resizeHeight: Math.round(video.videoHeight * tiLe), resizeQuality: 'low',
        });
        this.worker.postMessage({ loai: 'khung', anh, tg: t, tiLe }, [anh]);
      } catch (e) {
        this.dangBan = false;
      }
    };
    if (coRvfc) video.requestVideoFrameCallback(moiKhung); else requestAnimationFrame(moiKhung);
  }

  hinhMoiGiay() {
    const giay = (performance.now() - this.thongKe.batDau) / 1000;
    const kq = { video: this.thongKe.soKhung / giay, phatHien: this.thongKe.soPhatHien / giay, ms: this.thongKe.msPhatHien };
    this.thongKe.soKhung = 0; this.thongKe.soPhatHien = 0; this.thongKe.batDau = performance.now();
    return kq;
  }

  dung() {
    this.lanVideo += 1;
    cancelAnimationFrame(this.raf);
    if (this.worker) this.worker.terminate();
    this.worker = null;
    this.sanSang = false;
  }
}

// Cắt vùng vuông quanh mặt (rộng gấp heSo lần khung, có bối cảnh cho chống giả mạo), thu nhỏ, nén JPEG
const canvasCat = document.createElement('canvas');
export async function catMat(video, khung, heSo = 2, toiDa = 256) {
  const canh = Math.max(khung.w, khung.h) * heSo;
  const sx = Math.round(khung.x + khung.w / 2 - canh / 2);
  const sy = Math.round(khung.y + khung.h / 2 - canh / 2);
  const s = Math.max(16, Math.round(canh));
  const ra = Math.min(toiDa, s);
  canvasCat.width = ra; canvasCat.height = ra;
  const g = canvasCat.getContext('2d');
  g.fillStyle = '#000';
  g.fillRect(0, 0, ra, ra);
  g.drawImage(video, sx, sy, s, s, 0, 0, ra, ra);
  return new Promise((ok) => canvasCat.toBlob(ok, 'image/jpeg', 0.85));
}
