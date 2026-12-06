// Trang "Đánh giá chất lượng": hiện số đo do các lệnh trong danh_gia/ ghi ra.
// Không có số mặc định: phần nào chưa đo thì ghi "Chưa đo" kèm lệnh để đo.
import { tao } from '../chung.js';

const MAU_MO_HINH = ['#257de0', '#f47230'];   // 2 màu đầu của bảng màu phân loại đã kiểm tra mù màu
const SVG = 'http://www.w3.org/2000/svg';

const pt = (x, so = 1) => (x === null || x === undefined ? '—' : `${(x * 100).toFixed(so).replace('.', ',')}%`);
const so = (x, chu = 3) => (x === null || x === undefined ? '—' : String(Number(x).toFixed(chu)).replace('.', ','));
const ms = (x) => (x === null || x === undefined ? '—' : `${Math.round(x)} ms`);

function chuaDo(lenh, lyDo) {
  return tao('p', { class: 'thong-bao-khung canh-bao' }, 'Chưa đo. ', lyDo ? `${lyDo} ` : '', 'Chạy ', tao('code', { text: lenh }), ' để đo.');
}

function bang(tieuDe, cot, dong) {
  const b = tao('table', { class: 'bang bang-so' });
  if (tieuDe) b.append(tao('caption', { text: tieuDe }));
  b.append(tao('thead', {}, tao('tr', {}, ...cot.map((c, i) => tao('th', { scope: 'col', class: i ? 'so' : '', text: c })))));
  b.append(tao('tbody', {}, ...dong.map((d) => tao('tr', {}, ...d.map((o, i) => (i
    ? tao('td', { class: 'so', text: String(o) })
    : tao('th', { scope: 'row', text: String(o) })))))));
  return tao('div', { class: 'cuon-bang' }, b);
}

function phan(id, tieuDe, moTa, ...noiDung) {
  return tao('section', { class: 'the phan-danh-gia', 'aria-labelledby': id },
    tao('h2', { id, text: tieuDe }), moTa ? tao('p', { class: 'phu', text: moTa }) : '', ...noiDung);
}

function ghiChu(ds) {
  return ds && ds.length ? tao('ul', { class: 'ghi-chu' }, ...ds.map((g) => tao('li', { text: g }))) : '';
}

function svg(ten, thuocTinh = {}) {
  const e = document.createElementNS(SVG, ten);
  for (const [k, v] of Object.entries(thuocTinh)) e.setAttribute(k, v);
  return e;
}

// Đường ROC: trục ngang là tỉ lệ nhận nhầm (FAR, thang log), trục dọc là tỉ lệ nhận đúng (1 - FRR).
function doThiRoc(moHinh) {
  const R = 520, C = 320, L = 52, P = 16, T = 12, D = 40;
  const w = R - L - P, h = C - T - D;
  const xMin = 1e-3;
  const x = (far) => L + ((Math.log10(Math.max(far, xMin)) + 3) / 3) * w;
  const y = (tar) => T + (1 - tar) * h;
  const goc = svg('svg', { viewBox: `0 0 ${R} ${C}`, class: 'do-thi-roc', role: 'img',
    'aria-label': `Đường ROC: ${moHinh.map((m) => `${m.ten} AUC ${so(m.auc)}`).join('; ')}. Số liệu đầy đủ ở bảng bên dưới.` });
  for (const v of [1e-3, 1e-2, 1e-1, 1]) {
    goc.append(svg('line', { x1: x(v), x2: x(v), y1: T, y2: T + h, class: 'luoi' }));
    const t = svg('text', { x: x(v), y: T + h + 16, 'text-anchor': 'middle', class: 'nhan-truc' });
    t.textContent = pt(v, v < 0.01 ? 1 : 0);
    goc.append(t);
  }
  for (const v of [0, 0.25, 0.5, 0.75, 1]) {
    goc.append(svg('line', { x1: L, x2: L + w, y1: y(v), y2: y(v), class: 'luoi' }));
    const t = svg('text', { x: L - 6, y: y(v) + 4, 'text-anchor': 'end', class: 'nhan-truc' });
    t.textContent = pt(v, 0);
    goc.append(t);
  }
  const tx = svg('text', { x: L + w / 2, y: C - 4, 'text-anchor': 'middle', class: 'ten-truc' });
  tx.textContent = 'Tỉ lệ nhận nhầm cặp khác người (FAR, thang log)';
  const ty = svg('text', { x: 12, y: T + h / 2, 'text-anchor': 'middle', class: 'ten-truc', transform: `rotate(-90 12 ${T + h / 2})` });
  ty.textContent = 'Nhận đúng cặp cùng người';
  goc.append(tx, ty);
  moHinh.forEach((m, i) => {
    const d = m.roc.filter(([f]) => f >= xMin).map(([f, t], k) => `${k ? 'L' : 'M'}${x(f).toFixed(1)},${y(t).toFixed(1)}`).join('');
    goc.append(svg('path', { d, class: 'duong', stroke: MAU_MO_HINH[i] }));
    // nhãn trực tiếp ở cuối đường bên trái, lệch dọc để hai nhãn không đè nhau
    const dau = m.roc.find(([f]) => f >= xMin);
    if (dau) {
      const nhan = svg('text', { x: x(dau[0]) + 6, y: y(dau[1]) + (i ? 16 : -8), class: 'nhan-duong' });
      nhan.textContent = m.ten_ngan || m.ten;
      goc.append(nhan);
    }
  });
  // lớp trỏ chuột: đường dọc + chấm + chú thích số tại FAR gần nhất
  const docLine = svg('line', { y1: T, y2: T + h, class: 'duong-tro an' });
  const cham = moHinh.map((_, i) => svg('circle', { r: 5, class: 'cham an', fill: MAU_MO_HINH[i] }));
  goc.append(docLine, ...cham);
  const khung = tao('div', { class: 'khung-do-thi' }, goc);
  const chuThich = tao('div', { class: 'chu-thich-do-thi an', role: 'status' });
  khung.append(chuThich);
  const vung = svg('rect', { x: L, y: T, width: w, height: h, fill: 'transparent' });
  goc.append(vung);
  vung.addEventListener('pointermove', (e) => {
    const hop = goc.getBoundingClientRect();
    const sx = ((e.clientX - hop.left) / hop.width) * R;
    const far = 10 ** (((sx - L) / w) * 3 - 3);
    const dong = moHinh.map((m, i) => {
      let tot = m.roc[0];
      for (const p of m.roc) if (Math.abs(Math.log10(Math.max(p[0], xMin)) - Math.log10(far)) < Math.abs(Math.log10(Math.max(tot[0], xMin)) - Math.log10(far))) tot = p;
      cham[i].setAttribute('cx', x(tot[0])); cham[i].setAttribute('cy', y(tot[1])); cham[i].classList.remove('an');
      return tao('div', {}, tao('span', { class: `o-mau mau-${i + 1}` }), `${m.ten_ngan || m.ten}: nhận đúng ${pt(tot[1])} khi nhận nhầm ${pt(tot[0], 2)}`);
    });
    docLine.setAttribute('x1', x(far)); docLine.setAttribute('x2', x(far)); docLine.classList.remove('an');
    chuThich.replaceChildren(...dong);
    chuThich.classList.remove('an');
  });
  vung.addEventListener('pointerleave', () => {
    [docLine, ...cham, chuThich].forEach((n) => n.classList.add('an'));
  });
  const chuGiai = tao('div', { class: 'chu-giai' }, ...moHinh.map((m, i) => tao('span', {},
    tao('span', { class: `o-mau mau-${i + 1}` }), m.ten)));
  return tao('figure', { class: 'hinh-roc' }, chuGiai, khung);
}

function phanNhanDien(d) {
  const lenh = 'python -m danh_gia.do_nhan_dien';
  if (!d) return phan('dg-nd', '1. Độ chính xác nhận diện', null, chuaDo(lenh));
  if (d.loi) return phan('dg-nd', '1. Độ chính xác nhận diện', null, chuaDo(lenh, d.loi));
  const b = d.bo_du_lieu;
  return phan('dg-nd', '1. Độ chính xác nhận diện',
    `Bộ dữ liệu: ${b.mo_ta}. ${b.so_nguoi_quen} người quen (đăng ký ${b.so_anh_dang_ky_moi_nguoi} ảnh mỗi người, thử ${b.so_anh_thu_quen} ảnh khác), ${b.so_nguoi_la} người lạ (${b.so_anh_la} ảnh). Đo lúc ${d.thoi_diem}.`,
    bang('Nhận diện như ở cổng (tìm người đăng ký gần nhất, so với ngưỡng)',
      ['Model', 'Ngưỡng', 'Nhận đúng', 'Nhận nhầm người lạ (FAR)', 'Bỏ sót nhân viên (FRR)', 'Gọi sai tên', 'AUC', 'EER'],
      d.mo_hinh.map((m) => [m.ten, so(m.nguong, 2), pt(m.do_chinh_xac), pt(m.far, 2), pt(m.frr), pt(m.goi_sai_ten, 2), so(m.auc), pt(m.eer)])),
    doThiRoc(d.mo_hinh),
    tao('p', { text: d.ly_do_nguong }),
    ghiChu(d.ghi_chu));
}

function phanBenVung(d) {
  const lenh = 'python -m danh_gia.do_nhan_dien';
  if (!d) return phan('dg-bv', '4. Nhận diện bền', null, chuaDo(lenh));
  return phan('dg-bv', '4. Nhận diện bền',
    'Cùng ảnh thử của người quen, biến đổi theo từng điều kiện; tỉ lệ nhận đúng tên ở ngưỡng đã chọn của mỗi model.',
    bang('Tỉ lệ nhận đúng theo điều kiện', ['Điều kiện', ...d.mo_hinh],
      d.dieu_kien.map((k) => [k.ten, ...d.mo_hinh.map((m) => pt(d.ket_qua[m][k.ma]))])),
    bang('Cách đăng ký (model tinh chỉnh, mỗi cách chọn ngưỡng riêng cho cùng mức nhận nhầm 1%)', ['Cách', 'Ngưỡng', 'Nhận đúng', 'Nhận nhầm người lạ'],
      d.dang_ky.map((k) => [k.ten, so(k.nguong, 3), pt(k.do_chinh_xac), pt(k.far, 2)])),
    ghiChu(d.ghi_chu));
}

function phanKhungBam(truoc, sau) {
  const lenh = 'python -m danh_gia.do_khung_bam --nhan sau';
  const dong = [
    ['Độ trễ khung khi mặt chạy nhanh (trung vị; âm = khung đi trước nhờ dự đoán)', 'do_tre_ms_trung_vi', ms],
    ['Độ trễ khung, 90% lần vẽ không quá', 'do_tre_ms_p90', ms],
    ['Độ trễ chung ước theo đối chiếu quỹ đạo', 'do_tre_ms_doi_chieu_quy_dao', ms],
    ['Sai lệch tâm khung khi mặt chạy nhanh', 'sai_lech_tam_px_khi_chuyen_dong', (v) => (v === null || v === undefined ? '—' : `${so(v, 1)} px`)],
    ['Tỉ lệ khung rơi khỏi mặt (IoU < 0,3)', 'ti_le_khung_roi_mat', (v) => pt(v)],
    ['IoU trung bình khung với mặt thật', 'iou_trung_binh', (v) => so(v)],
    ['Lần vẽ khung mỗi giây', 'lan_ve_khung_moi_giay', (v) => so(v, 1)],
    ['Hình mỗi giây của video', 'hinh_moi_giay_video', (v) => so(v, 1)],
  ];
  const tv = (k, d) => (d ? d.trung_vi[k] : null);
  return phan('dg-kb', '2. Khung bám mặt',
    'Video thử 14 giây, 30 hình/giây làm webcam giả cho Chromium: mặt lắc ngang 400 px trong 1 giây (đỉnh khoảng 1.250 px/giây), nhảy chỗ, đi vòng, rung. Trung vị của nhiều lần chạy. Mục tiêu: trễ dưới 50 ms, từ 30 hình/giây.',
    bang(null, ['Số đo', 'Trước (vòng 1)', 'Sau (vòng 2)'],
      dong.map(([ten, k, f]) => [ten, f(tv(k, truoc)), sau ? f(tv(k, sau)) : 'chưa đo'])),
    sau ? '' : chuaDo(lenh),
    ghiChu(sau?.ghi_chu || truoc?.ghi_chu));
}

function phanChongGiaMao(d) {
  const lenh = 'python -m danh_gia.do_chong_gia_mao';
  if (!d) return phan('dg-gm', '3. Chống giả mạo', null, chuaDo(lenh));
  return phan('dg-gm', '3. Chống giả mạo', d.mo_ta,
    bang(`Ngưỡng người thật ${so(d.nguong, 2)}`, ['Loại mẫu', 'Số mẫu', 'Tỉ lệ bị chặn'],
      d.ket_qua.map((k) => [k.ten, k.so_mau, pt(k.ti_le_chan)])),
    ghiChu(d.ghi_chu));
}

function phanBatThuong(d) {
  const lenh = 'python -m danh_gia.do_bat_thuong';
  if (!d) return phan('dg-bt', '5. Hành vi bất thường', null, chuaDo(lenh));
  return phan('dg-bt', '5. Hành vi bất thường',
    `Luật: lảng vảng khi một người không phải nhân viên ở trước cổng từ ${d.cau_hinh.giay_lang_vang} giây; đi kèm khi trong ±${d.cau_hinh.giay_di_kem} giây quanh lần mở cửa có người khác chưa tự xác thực. Chạy trên các cảnh video giả.`,
    bang(null, ['Cảnh', 'Cảnh báo mong đợi', 'Cảnh báo thực tế', 'Đúng', 'Thời điểm cảnh báo'],
      d.canh.map((c) => [c.ten, c.ky_vong.join(', ') || 'không', c.canh_bao.join(', ') || 'không', c.dung ? 'đúng' : 'SAI',
        c.giay_canh_bao === null ? '—' : `giây ${so(c.giay_canh_bao, 1)}`])),
    ghiChu(d.ghi_chu));
}

export function veDanhGia(o, d) {
  o.replaceChildren(
    phanNhanDien(d.nhan_dien),
    phanKhungBam(d.khung_bam_truoc, d.khung_bam_sau),
    phanChongGiaMao(d.chong_gia_mao),
    phanBenVung(d.ben_vung),
    phanBatThuong(d.bat_thuong));
}
