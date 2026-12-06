// Luồng theo mặt, phần phát hiện: chạy trong Web Worker để không chặn giao diện.
// Dùng MediaPipe Face Detector (BlazeFace tầm gần, 128x128) bằng WebAssembly trên CPU, không cần mạng:
// thư viện, file wasm và model nằm sẵn trong web/vendor/mediapipe.
import { FaceDetector, FilesetResolver } from '../../vendor/mediapipe/vision_bundle.mjs';

// Thư viện wasm của MediaPipe in nhật ký nội bộ (dòng "INFO: …", "W1206 …") ra console.error/warn.
// Đó không phải lỗi; chỉ lọc đúng các dòng có mẫu nhật ký của MediaPipe/TFLite, lỗi thật vẫn hiện.
const NHAT_KY_NOI_BO = /^(INFO: |[IW]\d{4} \d\d:\d\d:\d\d\.\d+ +\d+ [\w.]+:\d+\] )/;
for (const muc of ['error', 'warn', 'info', 'log']) {
  const goc = console[muc].bind(console);
  console[muc] = (...ts) => { if (!(typeof ts[0] === 'string' && NHAT_KY_NOI_BO.test(ts[0]))) goc(...ts); };
}

let boPhatHien = null;
let nguongDiem = 0.5;

async function khoiTao(nguong) {
  nguongDiem = nguong;
  const goc = new URL('../../vendor/mediapipe/', import.meta.url).href;
  const tep = await FilesetResolver.forVisionTasks(`${goc}wasm`, true);
  boPhatHien = await FaceDetector.createFromOptions(tep, {
    baseOptions: { modelAssetPath: `${goc}blaze_face_short_range.tflite`, delegate: 'CPU' },
    runningMode: 'VIDEO',
    minDetectionConfidence: nguongDiem,
    minSuppressionThreshold: 0.3,
  });
}

let tgCuoi = 0;
self.onmessage = async (e) => {
  const tin = e.data;
  if (tin.loai === 'khoi_tao') {
    try {
      await khoiTao(tin.nguong ?? 0.5);
      self.postMessage({ loai: 'san_sang' });
    } catch (loi) {
      self.postMessage({ loai: 'loi', thong_bao: String(loi && loi.message ? loi.message : loi) });
    }
    return;
  }
  if (tin.loai !== 'khung') return;
  const { anh, tg, tiLe } = tin;
  if (!boPhatHien) { anh.close(); return; }
  const batDau = performance.now();
  // MediaPipe đòi mốc thời gian tăng dần
  const moc = Math.max(tgCuoi + 1, Math.round(tg));
  tgCuoi = moc;
  let mat = [];
  try {
    const kq = boPhatHien.detectForVideo(anh, moc);
    mat = kq.detections.map((d) => {
      const b = d.boundingBox;
      return {
        x: b.originX / tiLe, y: b.originY / tiLe, w: b.width / tiLe, h: b.height / tiLe,
        diem: d.categories[0] ? d.categories[0].score : 0,
      };
    });
  } catch (loi) {
    self.postMessage({ loai: 'loi_khung', thong_bao: String(loi && loi.message ? loi.message : loi), tg });
  } finally {
    anh.close();
  }
  self.postMessage({ loai: 'ket_qua', tg, mat, ms: performance.now() - batDau });
};
