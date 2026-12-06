// CAMERA GIẢ (DEMO): dựng video 30 hình/giây ngay trong trình duyệt từ ảnh mặt TỔNG HỢP (người không có thật)
// theo kịch bản cảnh do máy chủ gửi (backend/camera_gia.py). Video được đưa qua đúng đường xử lý của webcam.
const RONG = 640;
const CAO = 480;
const GOC_XOAY = ['thang', 'trai', 'phai', 'tren', 'duoi'];
export const KHUNG_MOI_GIAY = 30;

// Cùng công thức với backend/camera_gia.py: vi_tri()
function viTri(nv, tt) {
  const { cd, x, y, tl, anh } = nv;
  if (cd === 'di_vao') {
    const tien = Math.min(1, tt / 1.2);
    return [x + 14 * Math.sin(tt * 1.7), y - 20 * tien, tl * (0.65 + 0.35 * tien), anh];
  }
  if (cd === 'nhanh') return [x + 200 * Math.sin((2 * Math.PI * tt) / 1.6), y + 30 * Math.sin((2 * Math.PI * tt) / 0.9), tl, anh];
  if (cd === 'lang_vang') return [x + 60 * Math.sin((2 * Math.PI * tt) / 8), y, tl, anh];
  if (cd === 'xoay') return [x, y, tl, `${anh}_${GOC_XOAY[Math.floor(tt / 2) % GOC_XOAY.length]}`];
  if (cd === 'dien_thoai') return [320 + 10 * Math.sin(tt * 1.3), 240, 1, `dt_${anh}`];
  throw new Error(`Kiểu chuyển động lạ: ${cd}`);
}

function tenAnhCan(canh) {
  const ten = new Set();
  for (const d of canh.doan) {
    for (const nv of d.nguoi) {
      if (nv.cd === 'xoay') GOC_XOAY.forEach((g) => ten.add(`${nv.anh}_${g}`));   // cùng tên với viTri(), kể cả góc 'thang'
      else if (nv.cd === 'dien_thoai') ten.add(`dt_${nv.anh}`);
      else ten.add(nv.anh);
    }
  }
  return [...ten];
}

function veNen() {
  const c = document.createElement('canvas');
  c.width = RONG; c.height = CAO;
  const g = c.getContext('2d');
  for (let y = 0; y < CAO; y += 1) {
    g.fillStyle = `rgb(${220 - Math.floor(y / 16)},${228 - Math.floor(y / 14)},${236 - Math.floor(y / 12)})`;
    g.fillRect(0, y, RONG, 1);
  }
  g.strokeStyle = 'rgb(188,196,205)';
  g.lineWidth = 6;
  g.strokeRect(120, 30, 400, 440);
  g.fillStyle = 'rgb(178,184,190)';
  g.fillRect(0, 400, RONG, 80);
  return c;
}

export class CameraGia {
  constructor() {
    this.canvas = document.createElement('canvas');
    this.canvas.width = RONG;
    this.canvas.height = CAO;
    this.g = this.canvas.getContext('2d');
    this.nen = veNen();
    this.anh = new Map();
    this.canh = null;
    this.batDauLuc = 0;
    this.henGio = null;
  }

  async taiAnh(ten) {
    if (this.anh.has(ten)) return;
    const r = await fetch(`/api/camera_gia/anh/${encodeURIComponent(ten)}`, { credentials: 'same-origin' });
    if (!r.ok) throw new Error(`Không tải được ảnh mẫu ${ten} (${r.status}).`);
    this.anh.set(ten, await createImageBitmap(await r.blob()));
  }

  async chonCanh(canh) {
    await Promise.all(tenAnhCan(canh).map((t) => this.taiAnh(t)));
    this.canh = canh;
    this.tongGiay = canh.doan.reduce((s, d) => s + d.giay, 0);
    this.batDauLuc = performance.now();
  }

  ve() {
    const g = this.g;
    g.drawImage(this.nen, 0, 0);
    if (!this.canh) return;
    let t = ((performance.now() - this.batDauLuc) / 1000) % this.tongGiay;
    for (const d of this.canh.doan) {
      if (t < d.giay) {
        for (const nv of d.nguoi) {
          const [cx, cy, tl, ten] = viTri(nv, t);
          const a = this.anh.get(ten);
          if (!a) continue;
          const w = a.width * tl; const h = a.height * tl;
          g.drawImage(a, Math.round(cx - w / 2), Math.round(cy - h / 2), Math.round(w), Math.round(h));
        }
        return;
      }
      t -= d.giay;
    }
  }

  // Luồng video 30 hình/giây từ canvas, dùng như webcam
  phat() {
    this.ve();
    const luong = this.canvas.captureStream(KHUNG_MOI_GIAY);
    this.henGio = setInterval(() => this.ve(), 1000 / KHUNG_MOI_GIAY);
    return luong;
  }

  dung() {
    clearInterval(this.henGio);
    this.henGio = null;
  }
}
