const $ = s => document.querySelector(s);
const an = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

async function goi(url, du, cach) {
  const r = await fetch(url, du === undefined && !cach ? {} :
    {method: cach || 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(du || {})});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) { const e = new Error(typeof j.detail === 'string' ? j.detail : 'Lỗi ' + r.status); e.ma = r.status; throw e; }
  return j;
}

function bao(chu, loi) {
  let o = $('#thong_bao');
  if (!o) { o = document.createElement('div'); o.id = 'thong_bao'; }
  ($('dialog[open]') || document.body).append(o);
  o.className = loi ? 'loi' : ''; o.textContent = chu; o.hidden = false;
  clearTimeout(o.hen); o.hen = setTimeout(() => o.hidden = true, 6000);
}

async function moCamera(video) {
  if (!navigator.mediaDevices) throw new Error('Trình duyệt không cho dùng camera. Hãy mở bằng http://127.0.0.1:8000');
  video.srcObject = await navigator.mediaDevices.getUserMedia({video: {width: {ideal: 960}, height: {ideal: 720}}, audio: false});
  await video.play();
}
function tatCamera(video) { video?.srcObject?.getTracks().forEach(t => t.stop()); if (video) video.srcObject = null; }
const _tamChup = document.createElement('canvas');
function chup(video, rong = 960, chat = .88) {
  if (!video.videoWidth) return null;
  const c = _tamChup, t = Math.min(1, rong / video.videoWidth);
  c.width = video.videoWidth * t; c.height = video.videoHeight * t;
  c.getContext('2d').drawImage(video, 0, 0, c.width, c.height);
  return {anh: c.toDataURL('image/jpeg', chat), rong: c.width, cao: c.height};
}


/* Biểu tượng nét mảnh dùng chung: <i data-i="ten"></i> hoặc bieu('ten') */
const HINH = {
  khoa: 'M6 11h12v9H6zM9 11V8a3 3 0 0 1 6 0v3',
  cong: 'M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3M9 10h.01M15 10h.01M9 15c1.8 1.5 4.2 1.5 6 0',
  khien: 'M12 3l7 3v5c0 5-3 8.500-7 10-4-1.500-7-5-7-10V6zM9 12l2 2 4-4',
  nguoi: 'M16 20v-1a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v1M9.500 11a3.500 3.500 0 1 0 0-7 3.500 3.500 0 0 0 0 7M17 11h5M19.500 8.500v5',
  chuong: 'M6 9a6 6 0 0 1 12 0c0 6 2.500 7 2.500 7h-17S6 15 6 9M10 20a2.200 2.200 0 0 0 4 0',
  vao: 'M14 4h4a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-4M10 16l4-4-4-4M14 12H3',
  mo: 'M12 3l8 4.5v9L12 21l-8-4.500v-9zM4 7.500l8 4.500 8-4.500M12 12v9',
  ve: 'M3 7h18v3a2 2 0 0 0 0 4v3H3v-3a2 2 0 0 0 0-4zM14 7v10',
  luoi: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z',
  cot: 'M4 20V11M10 20V4M16 20v-6M22 20H2',
  chinh: 'M4 7h10M18 7h2M4 17h2M10 17h10M16 5v4M8 15v4',
  man: 'M3 5h18v11H3zM8 20h8M12 16v4',
  thoat: 'M10 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h4M15 16l4-4-4-4M19 12H9',
  bao: 'M12 4L2.500 20h19zM12 10v4M12 17h.01',
  tro: 'M12 3l1.800 5.200L19 10l-5.200 1.800L12 17l-1.800-5.200L5 10l5.200-1.800zM19 16v4M17 18h4',
  dung: 'M5 12.500l4.500 4.500L19 7.500',
  tot: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M8 12l3 3 5-6',
  may: 'M4 8h3l2-3h6l2 3h3v11H4zM12 16.500a3.500 3.500 0 1 0 0-7 3.500 3.500 0 0 0 0 7',
};
const bieu = t => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="${HINH[t]}"/></svg>`;
const veBieu = g => (g || document).querySelectorAll('i[data-i]').forEach(e => e.outerHTML = bieu(e.dataset.i));
