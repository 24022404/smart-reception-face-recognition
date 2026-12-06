// Theo dõi nhiều khuôn mặt: gán mã vết cho từng mặt, ghép khung mới với vết cũ, dự đoán vị trí bằng bộ lọc
// Kalman (vận tốc không đổi) để khung vẫn bám khi mặt chạy nhanh hoặc một khung hình bị lỡ.
// Thời gian tính bằng mili giây (mốc hiển thị của khung video), tọa độ theo điểm ảnh của video.

const Q_VI_TRI = 4e-1;     // nhiễu quá trình của tâm (px²/ms³): cho phép đổi hướng gấp
const R_VI_TRI = 4;        // nhiễu đo của tâm (px²): bộ phát hiện lệch khoảng 2 px
const Q_CO = 4e-3;         // cỡ khung đổi chậm hơn vị trí nhiều
const R_CO = 9;
const DU_DOAN_TOI_DA_MS = 120;   // không ngoại suy quá xa khi bộ phát hiện chậm
export const MAT_DAU_MS = 100;   // 3 khung hình ở 30 hình/giây: quá ngần này không thấy lại thì coi là mất dấu, khung mờ dần
export const MO_DAN_MS = 150;    // thời gian khung mờ dần khi mất dấu
const NHAN_LAI_MS = 600;         // mặt xuất hiện lại gần chỗ cũ trong khoảng này: giữ mã vết (giữ tên đã nhận)

class Kalman1D {
  constructor(x, q, r) {
    this.x = x; this.v = 0; this.q = q; this.r = r;
    this.p00 = r; this.p01 = 0; this.p10 = 0; this.p11 = 1;   // vận tốc ban đầu chưa biết
  }

  duDoan(dt) {
    this.x += this.v * dt;
    const { q } = this;
    const p00 = this.p00 + dt * (this.p10 + this.p01) + dt * dt * this.p11 + q * dt ** 3 / 3;
    const p01 = this.p01 + dt * this.p11 + q * dt * dt / 2;
    const p10 = this.p10 + dt * this.p11 + q * dt * dt / 2;
    const p11 = this.p11 + q * dt;
    this.p00 = p00; this.p01 = p01; this.p10 = p10; this.p11 = p11;
  }

  capNhat(z) {
    const s = this.p00 + this.r;
    const k0 = this.p00 / s;
    const k1 = this.p10 / s;
    const y = z - this.x;
    this.x += k0 * y;
    this.v += k1 * y;
    const p00 = (1 - k0) * this.p00;
    const p01 = (1 - k0) * this.p01;
    const p10 = this.p10 - k1 * this.p00;
    const p11 = this.p11 - k1 * this.p01;
    this.p00 = p00; this.p01 = p01; this.p10 = p10; this.p11 = p11;
  }

  tai(dt) { return this.x + this.v * dt; }
}

export function iou(a, b) {
  const x1 = Math.max(a.x, b.x); const y1 = Math.max(a.y, b.y);
  const x2 = Math.min(a.x + a.w, b.x + b.w); const y2 = Math.min(a.y + a.h, b.y + b.h);
  const giao = Math.max(0, x2 - x1) * Math.max(0, y2 - y1);
  const hop = a.w * a.h + b.w * b.h - giao;
  return hop > 0 ? giao / hop : 0;
}

class Vet {
  constructor(id, d, t) {
    this.id = id;
    this.kx = new Kalman1D(d.x + d.w / 2, Q_VI_TRI, R_VI_TRI);
    this.ky = new Kalman1D(d.y + d.h / 2, Q_VI_TRI, R_VI_TRI);
    this.kw = new Kalman1D(d.w, Q_CO, R_CO);
    this.tiLeCao = d.h / d.w;
    this.tCuoi = t;
    this.tDau = t;
    this.soLanThay = 1;
    this.diem = d.diem;
  }

  duDoanDen(t) {
    const dt = t - this.tCuoi;
    if (dt > 0) { this.kx.duDoan(dt); this.ky.duDoan(dt); this.kw.duDoan(dt); this.tCuoi = t; }
  }

  capNhat(d, t) {
    this.duDoanDen(t);
    this.kx.capNhat(d.x + d.w / 2);
    this.ky.capNhat(d.y + d.h / 2);
    this.kw.capNhat(d.w);
    this.tiLeCao += 0.3 * (d.h / d.w - this.tiLeCao);
    this.soLanThay += 1;
    this.diem = d.diem;
  }

  // khung dự đoán ở thời điểm t (không làm đổi trạng thái)
  khungTai(t) {
    const dt = Math.min(Math.max(0, t - this.tCuoi), DU_DOAN_TOI_DA_MS);
    const w = Math.max(4, this.kw.tai(dt));
    const h = w * this.tiLeCao;
    return { x: this.kx.tai(dt) - w / 2, y: this.ky.tai(dt) - h / 2, w, h };
  }
}

export class BoTheoDoi {
  constructor() {
    this.vet = [];
    this.daMat = [];          // vết vừa mất dấu: { vet, tMat }
    this.maTiep = 1;
  }

  // ds: các mặt phát hiện ở khung hình có mốc thời gian t
  capNhat(ds, t) {
    const conLai = new Set(ds.map((_, i) => i));
    const cap = [];
    for (const v of this.vet) {
      const k = v.khungTai(t);
      ds.forEach((d, i) => {
        const s = iou(k, d);
        const kc = Math.hypot(k.x + k.w / 2 - (d.x + d.w / 2), k.y + k.h / 2 - (d.y + d.h / 2));
        const gan = kc < 0.6 * Math.max(k.w, d.w);
        if (s > 0.15 || gan) cap.push({ v, i, diem: s + (gan ? 0.5 - kc / (2 * Math.max(k.w, d.w)) : 0) });
      });
    }
    cap.sort((a, b) => b.diem - a.diem);
    const daGhep = new Set();
    for (const c of cap) {
      if (daGhep.has(c.v) || !conLai.has(c.i)) continue;
      c.v.capNhat(ds[c.i], t);
      daGhep.add(c.v);
      conLai.delete(c.i);
    }
    // vết không được ghép: giữ dự đoán, quá MAT_DAU_MS thì chuyển sang "đã mất"
    for (const v of [...this.vet]) {
      if (!daGhep.has(v) && t - v.tCuoi > MAT_DAU_MS) {
        this.vet.splice(this.vet.indexOf(v), 1);
        this.daMat.push({ vet: v, tMat: t });
      }
    }
    this.daMat = this.daMat.filter((m) => t - m.tMat < NHAN_LAI_MS);
    for (const i of conLai) {
      const d = ds[i];
      // mặt xuất hiện lại gần chỗ vừa mất: dùng lại mã vết để không phải nhận diện lại từ đầu
      const cu = this.daMat.find((m) => {
        const k = m.vet.khungTai(m.tMat);
        return Math.hypot(k.x + k.w / 2 - (d.x + d.w / 2), k.y + k.h / 2 - (d.y + d.h / 2)) < 1.2 * Math.max(k.w, d.w);
      });
      if (cu) {
        this.daMat.splice(this.daMat.indexOf(cu), 1);
        const v = new Vet(cu.vet.id, d, t);
        v.tDau = cu.vet.tDau;
        v.soLanThay = cu.vet.soLanThay + 1;
        this.vet.push(v);
      } else {
        this.vet.push(new Vet(this.maTiep++, d, t));
      }
    }
  }

  // Khung để vẽ ở thời điểm t: vết đang theo (độ mờ 1) và vết vừa mất (mờ dần, vẫn trôi theo vận tốc)
  khungVe(t) {
    const ra = [];
    for (const v of this.vet) {
      if (v.soLanThay < 2 && v.diem < 0.75) continue;           // chờ thấy 2 lần để tránh khung báo nhầm
      const tre = t - v.tCuoi;
      const mo = tre > MAT_DAU_MS ? Math.max(0, 1 - (tre - MAT_DAU_MS) / MO_DAN_MS) : 1;
      if (mo > 0) ra.push({ id: v.id, ...v.khungTai(t), mo });
    }
    for (const m of this.daMat) {
      const mo = Math.max(0, 1 - (t - m.tMat) / MO_DAN_MS);
      if (mo > 0 && m.vet.soLanThay >= 2) ra.push({ id: m.vet.id, ...m.vet.khungTai(t), mo, dangMat: true });
    }
    return ra;
  }

  dangTheo() {
    return this.vet.filter((v) => v.soLanThay >= 2 || v.diem >= 0.75);
  }

  xoa() { this.vet = []; this.daMat = []; }
}
