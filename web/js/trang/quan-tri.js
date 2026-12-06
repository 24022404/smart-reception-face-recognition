// Trang quản trị: tổng quan, nhân viên (chụp 5 góc), nhật ký, cài đặt, sao lưu, đánh giá chất lượng.
// Các mục là đường dẫn con (/quan-tri/nhat-ky…): đổi mục không tải lại trang, bộ lọc được giữ khi quay lại.
import { Camera } from '../camera.js';
import {
  LOGO, api, bamNut, dangXuat, hienTrangThaiKetNoi, ketNoiThoiGianThuc, ngayGio, tao, thongBao, vohieu,
} from '../chung.js';
import { VAO, demLen, dongBangCho, dongHop, hienDan, hoatHinh, khungCho, moHop } from '../hieu-ung.js';
import { veDanhGia } from './danh-gia.js';

export const tieuDe = 'Quản trị';
const MUC = ['tong-quan', 'nhan-vien', 'nhat-ky', 'cai-dat', 'sao-luu', 'danh-gia'];
const DANH_XUNG = ['', 'Anh', 'Chị', 'Em', 'Cô', 'Chú', 'Bác', 'Ông', 'Bà'];
const HUONG_DAN_GOC = {
  thang: 'Nhìn thẳng vào camera.', trai: 'Quay mặt sang trái một chút.', phai: 'Quay mặt sang phải một chút.',
  tren: 'Hơi ngẩng mặt lên.', duoi: 'Hơi cúi mặt xuống.',
};
const GOI_Y_CAI_DAT = {
  nguong_nhan_dien: 'Khoảng cách tối đa (1 − cosin) để coi là cùng người. Nhỏ hơn: khắt khe hơn, ít nhận nhầm nhưng dễ không nhận ra. Giá trị 0.57 được chọn trong notebook 01.ipynb.',
  nguong_that: 'Xác suất "người thật" tối thiểu. Lớn hơn: chặn ảnh giả chặt hơn nhưng dễ báo nhầm người thật khi thiếu sáng.',
  so_khung_xac_nhan: 'Phải thấy cùng một kết quả ở ngần này khung hình liên tiếp mới chào hoặc đưa vào hàng chờ.',
  phut_chong_lap: 'Cùng một nhân viên đi qua nhiều lần trong khoảng này chỉ ghi một lần.',
  ngay_giu_anh_nguoi_la: 'Ảnh và dữ liệu khuôn mặt của người lạ tự xóa sau ngần này ngày.',
  nguong_tu_mo_cua: 'Độ giống (1 − khoảng cách) tối thiểu để cửa TỰ mở cho nhân viên đã nhận ra. Thấp hơn thì vẫn chào nhưng bảo vệ phải duyệt mở cửa. Xem trang Đánh giá chất lượng để chọn.',
  giay_lang_vang: 'Một người chưa nhận ra đứng trước cổng liên tục ngần này giây thì báo bảo vệ.',
  giay_di_kem: 'Sau khi cửa mở cho một nhân viên, người khác xuất hiện trong ngần này giây (trước hoặc sau) mà không tự xác thực thì báo "đi kèm".',
};
const BUOC = { nguong_nhan_dien: 0.01, nguong_that: 0.01, nguong_tu_mo_cua: 0.01 };

export async function gan(goc, ctx) {
const $ = (id) => goc.querySelector(`#${id}`);
const trangThai = ctx.trangThai;
const huyBo = [];
let daHuy = false;

const phien = ctx.phien;
let mucHienTai = null;
let dsGoc = {};
let trangNhatKy = trangThai.trangNhatKy || 1;
let tongTrang = 1;
let caiDatGoc = [];

// ---------------- xác nhận ----------------
function xacNhan(noiDung, chuDongY = 'Đồng ý') {
  return new Promise((ok) => {
    const hop = $('hop-xac-nhan');
    $('noi-dung-xac-nhan').textContent = noiDung;
    $('nut-dong-y').textContent = chuDongY;
    const xong = (kq) => { dongHop(hop); ok(kq); };
    $('nut-dong-y').onclick = () => xong(true);
    $('nut-huy-xac-nhan').onclick = () => xong(false);
    hop.oncancel = () => ok(false);
    moHop(hop);
    $('nut-huy-xac-nhan').focus();
  });
}

// ---------------- điều hướng giữa các mục ----------------
function tieuDeMuc() {
  const a = goc && mucHienTai ? goc.querySelector(`[data-muc="${mucHienTai}"]`) : null;
  return a ? `${a.textContent} · ${tieuDe}` : tieuDe;
}

async function moMuc(ten) {
  const muc = MUC.includes(ten) ? ten : 'tong-quan';
  const cu = mucHienTai;
  for (const m of MUC) $(`muc-${m}`).classList.toggle('an', m !== muc);
  goc.querySelectorAll('.menu-chinh a').forEach((a) => {
    if (a.dataset.muc === muc) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  });
  mucHienTai = muc;
  trangThai.muc = muc;
  document.title = `${tieuDeMuc()} · FaceGreet`;
  if (cu !== null && cu !== muc) {
    // đổi mục (kể cả bằng nút lùi của trình duyệt): đóng hộp thoại đang mở của mục cũ, không để treo
    goc.querySelectorAll('dialog[open]').forEach((d) => dongHop(d));
    hoatHinh($(`muc-${muc}`), VAO);
    $(`muc-${muc}`).querySelector('h1').focus({ preventScroll: true });
    scrollTo(0, 0);
  }
  ({ 'tong-quan': taiTongQuan, 'nhan-vien': taiNhanVien, 'nhat-ky': taiNhatKy, 'cai-dat': taiCaiDat, 'sao-luu': () => {}, 'danh-gia': taiDanhGia })[muc]();
}

function loiTrongKhung(khung, e, thuLai) {
  khung.replaceChildren(tao('div', { class: 'trong-rong' }, tao('p', { text: e.message }),
    tao('button', { class: 'nut phu nho-gon', type: 'button', text: 'Thử lại', onclick: thuLai })));
}

// ---------------- tổng quan ----------------
function bieuDo(khung, du, nhanCot, moTa) {
  const lonNhat = Math.max(1, ...du.map((d) => d.so));
  khung.setAttribute('aria-label', `${moTa}: ${du.map((d) => `${nhanCot(d)} ${d.so}`).join(', ')}`);
  khung.replaceChildren(...du.map((d) => {
    const thanh = tao('div', { class: `thanh${d.so ? '' : ' rong'}` });
    thanh.style.height = `${Math.round((d.so / lonNhat) * 100)}%`;
    return tao('div', { class: 'cot-bieu-do' }, thanh, tao('span', { class: 'so', text: String(d.so) }),
      tao('span', { class: 'nhan-cot', text: nhanCot(d) }));
  }));
}

async function taiTongQuan() {
  const o = $('o-so-lieu');
  o.setAttribute('aria-busy', 'true');
  if (!o.children.length) o.replaceChildren(...Array.from({ length: 6 }, () => tao('div', { class: 'the so-lieu' }, khungCho(2))));
  try {
    const [tk, cong] = await Promise.all([api('/api/thong_ke'), api('/api/cong/trang_thai')]);
    const the = (nhan, giaTri, lop = '') => {
      const so = tao('span', { class: 'gia-tri', text: '0' });
      demLen(so, giaTri);
      return tao('div', { class: `the so-lieu ${lop}`, 'data-hien-dan': true }, so, tao('span', { class: 'nhan', text: nhan }));
    };
    o.replaceChildren(
      the('Nhân viên đang hoạt động', `${tk.so_dang_hoat_dong}/${tk.so_nhan_vien}`),
      the('Nhân viên đã đến hôm nay', tk.den_hom_nay),
      the('Người lạ hôm nay', tk.nguoi_la_hom_nay),
      the('Người lạ chờ duyệt', tk.cho_duyet, tk.cho_duyet ? 'canh-bao' : ''),
      the('Lần giả mạo hôm nay', tk.gia_mao_hom_nay, tk.gia_mao_hom_nay ? 'loi' : ''),
      the('Nhân viên chưa đủ 5 góc ảnh', tk.so_chua_du_anh, tk.so_chua_du_anh ? 'canh-bao' : ''),
      the('Yêu cầu, cảnh báo chờ xử lý', tk.yeu_cau_cho, tk.yeu_cau_cho ? 'canh-bao' : ''));
    hienDan(o);
    bieuDo($('bieu-do-ngay'), tk.luot_7_ngay, (d) => `${d.ngay.slice(8, 10)}/${d.ngay.slice(5, 7)}`, 'Lượt nhân viên đến 7 ngày gần nhất');
    bieuDo($('bieu-do-gio'), tk.luot_theo_gio, (d) => (d.gio % 3 === 0 ? `${d.gio}h` : ''), 'Lượt đến theo giờ');
    $('gio-den').replaceChildren(...(tk.gio_den_hom_nay.length
      ? tk.gio_den_hom_nay.map((g) => tao('div', { class: 'dong' }, tao('span', { text: g.ho_ten }), tao('b', { class: 'so', text: g.gio_den.slice(11, 16) })))
      : [tao('p', { class: 'phu', text: 'Hôm nay chưa có nhân viên nào đến.' })]));
    const mh = cong.mo_hinh;
    const nhanMh = { san_sang: ['sẵn sàng', 'tot'], dang_nap: ['đang nạp', 'chinh'], chua_nap: ['chưa nạp', 'chinh'], loi: [`lỗi: ${mh.loi}`, 'loi'] }[mh.trang_thai];
    $('thiet-bi').replaceChildren(
      tao('p', {}, tao('span', { class: `nhan-trang-thai ${nhanMh[1]}`, text: `Model nhận diện: ${nhanMh[0]}` })),
      ...(cong.cong.length ? cong.cong.map((c) => tao('p', { class: 'nho' },
        tao('span', { class: `nhan-trang-thai ${c.mat_camera ? 'loi' : 'tot'}`, text: c.mat_camera ? 'Mất tín hiệu camera' : 'Camera đang gửi hình' }),
        ` Máy cổng "${c.may}", khung hình cuối cách đây ${Math.round(c.giay_tu_khung_cuoi)} giây.`))
        : [tao('p', { class: 'phu nho', text: 'Chưa có màn hình cổng nào gửi hình từ lúc máy chủ khởi động.' })]));
  } catch (e) {
    loiTrongKhung(o, e, taiTongQuan);
  } finally {
    o.setAttribute('aria-busy', 'false');
  }
}

// ---------------- nhân viên ----------------
function anhNhanVien(nv) {
  const chuCai = nv.ho_ten.split(' ').slice(-2).map((t) => t[0]).join('').toUpperCase();
  const thay = () => tao('span', { class: 'anh-nv', 'aria-hidden': 'true', text: chuCai });
  if (!nv.goc_da_chup.length) return thay();
  const img = tao('img', { class: 'anh-nv', src: `/api/nhan_vien/${nv.id}/anh?v=${nv.goc_da_chup.join('')}`, alt: `Ảnh ${nv.ho_ten}`, width: 44, height: 44, loading: 'lazy' });
  img.addEventListener('error', () => img.replaceWith(thay()));
  return img;
}

async function taiNhanVien() {
  const bang = $('bang-nv');
  trangThai.timNv = $('tim-nv').value;
  if (!bang.querySelector('tr[data-nv]')) bang.replaceChildren(...dongBangCho(7));
  try {
    const kq = await api(`/api/nhan_vien?tim=${encodeURIComponent($('tim-nv').value.trim())}`);
    dsGoc = kq.goc;
    $('nut-xoa-demo').classList.toggle('an', !kq.muc.some((n) => n.la_demo));
    if (!kq.muc.length) {
      bang.replaceChildren(tao('tr', {}, tao('td', { colspan: 7, class: 'trong-rong',
        text: $('tim-nv').value.trim() ? 'Không có nhân viên nào khớp từ khóa.' : 'Chưa có nhân viên. Bấm "Thêm nhân viên" để bắt đầu.' })));
      return;
    }
    bang.replaceChildren(...kq.muc.map(dongNhanVien));
  } catch (e) {
    bang.replaceChildren(tao('tr', {}, tao('td', { colspan: 7 }, tao('div', { class: 'trong-rong' }, tao('p', { text: e.message }),
      tao('button', { class: 'nut phu nho-gon', type: 'button', text: 'Thử lại', onclick: taiNhanVien })))));
  }
}

function dongNhanVien(nv) {
  const soGoc = nv.goc_da_chup.length;
  const congTac = tao('input', { type: 'checkbox', 'aria-label': `${nv.ho_ten} đang hoạt động` });
  congTac.checked = nv.dang_hoat_dong;
  congTac.addEventListener('change', async () => {
    congTac.disabled = true;
    try {
      await api(`/api/nhan_vien/${nv.id}`, { method: 'PATCH', json: { dang_hoat_dong: congTac.checked } });
      thongBao(`${nv.ho_ten}: ${congTac.checked ? 'đã bật, sẽ được nhận diện' : 'đã tắt, cổng sẽ không chào'}.`, 'tot');
    } catch (e) {
      congTac.checked = !congTac.checked;
      thongBao(e.message, 'loi', 8);
    } finally {
      congTac.disabled = false;
    }
  });
  const nutChup = tao('button', { class: 'nut phu nho-gon', type: 'button', text: 'Chụp ảnh', onclick: () => moChup(nv) });
  const nutSua = tao('button', { class: 'nut phu nho-gon', type: 'button', text: 'Sửa', onclick: () => moHopNhanVien(nv) });
  const nutXoa = tao('button', { class: 'nut nguy nho-gon', type: 'button', text: 'Xóa' });
  nutXoa.addEventListener('click', async () => {
    if (!await xacNhan(`Xóa nhân viên ${nv.ho_ten} (${nv.ma_nv})? Toàn bộ ảnh khuôn mặt của người này bị xóa. Nhật ký ra vào cũ vẫn giữ tên.`, 'Xóa')) return;
    await bamNut(nutXoa, async () => { await api(`/api/nhan_vien/${nv.id}`, { method: 'DELETE' }); taiNhanVien(); },
      { thanhCong: `Đã xóa ${nv.ho_ten}.` });
  });
  return tao('tr', { 'data-nv': nv.id },
    tao('td', {}, anhNhanVien(nv)),
    tao('td', { class: 'so', text: nv.ma_nv }),
    tao('td', { class: 'o-ten' }, tao('span', { text: nv.ho_ten }), nv.la_demo ? [' ', tao('span', { class: 'demo', text: 'DEMO' })] : null,
      nv.danh_xung ? tao('div', { class: 'nho phu', text: `Danh xưng: ${nv.danh_xung}` }) : null),
    tao('td', { text: nv.phong_ban || '—' }),
    tao('td', {}, tao('div', { class: 'goc-nho', title: `Đã chụp ${soGoc}/5 góc`, 'aria-hidden': 'true' },
      Object.keys(dsGoc).map((g) => tao('span', { class: nv.goc_da_chup.includes(g) ? 'co' : '' }))),
    tao('span', { class: `nho ${soGoc < 5 ? 'phu' : ''}`, text: soGoc < 5 ? `${soGoc}/5, cần chụp thêm` : '5/5' })),
    tao('td', {}, tao('label', { class: 'cong-tac' }, congTac, tao('span', { class: 'ray' }))),
    tao('td', {}, tao('div', { class: 'thao-tac' }, nutChup, nutSua, nutXoa)));
}

let nhanVienDangSua = null;
function moHopNhanVien(nv = null) {
  nhanVienDangSua = nv;
  const form = $('form-nv');
  form.reset();
  $('loi-nv').classList.add('an');
  form.querySelectorAll('input').forEach((i) => i.removeAttribute('aria-invalid'));
  $('tieu-de-hop-nv').textContent = nv ? `Sửa: ${nv.ho_ten}` : 'Thêm nhân viên';
  $('nut-luu-nv').textContent = nv ? 'Lưu thay đổi' : 'Thêm và chụp ảnh';
  if (nv) {
    form.ma_nv.value = nv.ma_nv;
    form.ho_ten.value = nv.ho_ten;
    form.danh_xung.value = nv.danh_xung;
    form.phong_ban.value = nv.phong_ban;
    form.dang_hoat_dong.checked = nv.dang_hoat_dong;
  }
  moHop($('hop-nv'));
  form.ma_nv.focus();
}

async function luuNhanVien(e) {
  e.preventDefault();
  const form = $('form-nv');
  const d = {
    ma_nv: form.ma_nv.value.trim(), ho_ten: form.ho_ten.value.trim(), danh_xung: form.danh_xung.value,
    phong_ban: form.phong_ban.value.trim(), dang_hoat_dong: form.dang_hoat_dong.checked,
  };
  const loi = $('loi-nv');
  const thieu = [];
  form.ma_nv.setAttribute('aria-invalid', String(!d.ma_nv));
  form.ho_ten.setAttribute('aria-invalid', String(!d.ho_ten));
  if (!d.ma_nv) thieu.push('mã nhân viên');
  if (!d.ho_ten) thieu.push('họ tên');
  if (thieu.length) { loi.textContent = `Nhập ${thieu.join(' và ')}.`; loi.classList.remove('an'); return; }
  await bamNut($('nut-luu-nv'), async () => {
    try {
      const nv = nhanVienDangSua
        ? await api(`/api/nhan_vien/${nhanVienDangSua.id}`, { method: 'PATCH', json: d })
        : await api('/api/nhan_vien', { method: 'POST', json: d });
      dongHop($('hop-nv'));
      thongBao(nhanVienDangSua ? `Đã lưu ${nv.ho_ten}.` : `Đã thêm ${nv.ho_ten}. Chụp 5 góc khuôn mặt để hệ thống nhận ra.`, 'tot');
      taiNhanVien();
      if (!nhanVienDangSua) moChup(nv);
    } catch (er) {
      loi.textContent = er.message;
      loi.classList.remove('an');
    }
  });
}

// ---------------- chụp 5 góc ----------------
let camChup = null;
let nvChup = null;
let gocChon = 'thang';

function veDsGoc() {
  const ds = $('ds-goc');
  ds.replaceChildren(...Object.entries(dsGoc).map(([ma, ten]) => {
    const co = nvChup.goc_da_chup.includes(ma);
    const chon = tao('button', { class: 'chon-goc', type: 'button', 'aria-pressed': String(ma === gocChon), onclick: () => { gocChon = ma; veDsGoc(); } },
      tao('span', { text: ten }), tao('span', { class: `nho ${co ? '' : 'phu'}`, text: co ? 'Đã chụp' : 'Chưa chụp' }));
    const xoa = co ? tao('button', { class: 'nut nguy nho-gon', type: 'button', text: 'Xóa ảnh', 'aria-label': `Xóa ảnh góc ${ten}` }) : null;
    if (xoa) {
      xoa.addEventListener('click', () => bamNut(xoa, async () => {
        nvChup = await api(`/api/nhan_vien/${nvChup.id}/khuon_mat/${ma}`, { method: 'DELETE' });
        veDsGoc();
      }, { thanhCong: `Đã xóa ảnh góc "${ten}".` }));
    }
    return tao('li', { class: ma === gocChon ? 'dang-chon' : '' }, chon, xoa);
  }));
  $('huong-dan-goc').textContent = `Góc "${dsGoc[gocChon]}": ${HUONG_DAN_GOC[gocChon]} (${nvChup.goc_da_chup.length}/5 góc đã chụp)`;
  $('nut-chup').textContent = nvChup.goc_da_chup.includes(gocChon) ? 'Chụp lại góc này' : 'Chụp góc này';
}

function trangThaiCamChup(tt, chiTiet) {
  const nhan = $('trang-thai-chup');
  const gia = camChup && camChup.cheDo === 'gia';
  $('thanh-gia-chup').classList.toggle('an', !gia);
  if (tt === 'dang_mo') { nhan.className = 'nhan-trang-thai chinh'; nhan.textContent = 'Đang mở camera…'; }
  if (tt === 'dang_chay') {
    nhan.className = `nhan-trang-thai ${gia ? 'canh-bao' : 'tot'}`;
    nhan.textContent = gia ? 'Đang dùng CAMERA GIẢ (DEMO)' : 'Webcam đang chạy';
    $('mat-camera-chup').classList.add('an');
    if (gia) $('ly-do-gia-chup').textContent = `${chiTiet} Cảnh "Người mới DEMO xoay mặt" đổi góc mỗi 2 giây.`;
  }
  if (tt === 'mat_camera' || tt === 'loi') {
    nhan.className = 'nhan-trang-thai loi';
    nhan.textContent = 'Mất camera';
    $('chu-mat-camera-chup').textContent = chiTiet || 'Mất tín hiệu camera.';
    $('mat-camera-chup').classList.remove('an');
  }
  vohieu($('nut-chup'), tt === 'dang_chay' ? '' : 'Camera chưa sẵn sàng');
}

async function moCamChup() {
  await camChup.batDau();
  if (camChup.cheDo === 'gia') {
    $('canh-chup').replaceChildren(...camChup.dsCanh.map((c) => tao('option', { value: c.ma, text: c.ten })));
    $('canh-chup').value = camChup.canh;
  }
}

async function moChup(nv) {
  nvChup = nv;
  gocChon = Object.keys(dsGoc).find((g) => !nv.goc_da_chup.includes(g)) || 'thang';
  $('tieu-de-chup').textContent = `Chụp khuôn mặt: ${nv.ho_ten}`;
  $('kq-chup').classList.add('an');
  veDsGoc();
  moHop($('hop-chup'));
  camChup = new Camera($('khung-chup'), { onTrangThai: trangThaiCamChup, canhMacDinh: 'dang_ky' });
  await moCamChup();
}

async function chupGoc() {
  const kq = $('kq-chup');
  await bamNut($('nut-chup'), async () => {
    const anh = await camChup.chupJpeg(960, 0.9);
    if (!anh) throw new Error('Camera chưa có hình. Đợi camera mở xong rồi chụp.');
    const ten = dsGoc[gocChon];
    try {
      nvChup = await api(`/api/nhan_vien/${nvChup.id}/khuon_mat/${gocChon}`, { method: 'PUT', than: anh.blob, kieu: 'image/jpeg' });
      const nhac = nvChup.canh_bao || [];
      kq.className = `thong-bao-khung ${nhac.length ? 'canh-bao' : 'tot'}`;
      kq.textContent = `Đã lưu góc "${ten}".` + (nhac.length ? ` Lưu ý: ${nhac.join(' ')}` : '');
      gocChon = Object.keys(dsGoc).find((g) => !nvChup.goc_da_chup.includes(g)) || gocChon;
      if (nvChup.goc_da_chup.length === 5) kq.textContent += ' Đã đủ 5 góc. Bấm "Xong" để đóng.';
    } catch (e) {
      kq.className = 'thong-bao-khung loi';
      kq.textContent = `Góc "${ten}": ${e.message}`;
    }
    kq.classList.remove('an');
    veDsGoc();
  });
}

// ---------------- nhật ký ----------------
function boLoc() {
  const f = $('form-loc');
  const p = new URLSearchParams();
  trangThai.loc = {};
  for (const k of ['tu', 'den', 'loai', 'tim']) {
    trangThai.loc[k] = f[k].value;
    if (f[k].value.trim()) p.set(k, f[k].value.trim());
  }
  trangThai.trangNhatKy = trangNhatKy;
  return p;
}

async function taiNhatKy() {
  const bang = $('bang-nhat-ky');
  const loi = $('loi-loc');
  const p = boLoc();
  $('nut-xuat-csv').href = `/api/ra_vao.csv?${p}`;
  p.set('trang', trangNhatKy);
  bang.setAttribute('aria-busy', 'true');
  if (!bang.querySelector('tr[data-dong]')) bang.replaceChildren(...dongBangCho(6));
  try {
    const kq = await api(`/api/ra_vao?${p}`);
    loi.classList.add('an');
    tongTrang = Math.max(1, Math.ceil(kq.tong / kq.co_trang));
    $('so-trang').textContent = `Trang ${kq.trang}/${tongTrang} · ${kq.tong} lượt`;
    vohieu($('trang-truoc'), kq.trang <= 1 ? 'Đang ở trang đầu' : '');
    vohieu($('trang-sau'), kq.trang >= tongTrang ? 'Đang ở trang cuối' : '');
    if (!kq.muc.length) {
      bang.replaceChildren(tao('tr', {}, tao('td', { colspan: 6, class: 'trong-rong', text: 'Không có lượt ra vào nào khớp bộ lọc.' })));
      return;
    }
    const pt = (x) => (x == null ? '—' : `${Math.round(x * 100)}%`);
    bang.replaceChildren(...kq.muc.map((r) => tao('tr', { 'data-dong': r.id },
      tao('td', { class: 'so', text: ngayGio(r.thoi_diem) }),
      tao('td', {}, tao('span', { class: `nhan-trang-thai khong-cham ${{ nhan_vien: 'tot', khach_duoc_duyet: 'chinh', tu_choi: 'canh-bao', gia_mao: 'loi' }[r.loai]}`, text: r.ten_loai })),
      tao('td', { class: 'o-ten', text: r.ten_hien_thi }),
      tao('td', { class: 'so', text: pt(r.do_giong) }),
      tao('td', { class: 'so', text: pt(r.diem_that) }),
      tao('td', { class: 'nho phu', text: r.ghi_chu || '' }))));
  } catch (e) {
    if (e.ma === 422) { loi.textContent = e.message; loi.classList.remove('an'); }
    bang.replaceChildren(tao('tr', {}, tao('td', { colspan: 6 }, tao('div', { class: 'trong-rong' }, tao('p', { text: e.message }),
      tao('button', { class: 'nut phu nho-gon', type: 'button', text: 'Thử lại', onclick: taiNhatKy })))));
  } finally {
    bang.setAttribute('aria-busy', 'false');
  }
}

// ---------------- cài đặt ----------------
async function taiCaiDat() {
  const o = $('o-cai-dat');
  if (!o.children.length) o.replaceChildren(khungCho(4));
  try {
    caiDatGoc = (await api('/api/cai_dat')).muc;
    o.replaceChildren(...caiDatGoc.map((m) => tao('div', { class: 'truong' },
      tao('label', { for: `cd-${m.khoa}`, text: m.nhan }),
      tao('input', { id: `cd-${m.khoa}`, name: m.khoa, type: 'number', min: m.thap, max: m.cao, step: BUOC[m.khoa] || 1, value: m.gia_tri, required: true, 'aria-describedby': `gy-${m.khoa}` }),
      tao('span', { class: 'goi-y', id: `gy-${m.khoa}`, text: `Từ ${m.thap} đến ${m.cao}, mặc định ${m.mac_dinh}. ${GOI_Y_CAI_DAT[m.khoa] || ''}` }))));
  } catch (e) {
    loiTrongKhung(o, e, taiCaiDat);
  }
}

async function luuCaiDat(e) {
  e.preventDefault();
  const loi = $('loi-cai-dat');
  const d = {};
  const sai = [];
  for (const m of caiDatGoc) {
    const o = $(`cd-${m.khoa}`);
    const v = Number(o.value);
    const hong = o.value === '' || Number.isNaN(v) || v < m.thap || v > m.cao || (m.kieu === 'int' && !Number.isInteger(v));
    o.setAttribute('aria-invalid', String(hong));
    if (hong) sai.push(`${m.nhan}: cần ${m.kieu === 'int' ? 'số nguyên' : 'số'} từ ${m.thap} đến ${m.cao}.`);
    d[m.khoa] = v;
  }
  if (sai.length) { loi.textContent = sai.join(' '); loi.classList.remove('an'); return; }
  loi.classList.add('an');
  await bamNut($('nut-luu-cai-dat'), async () => {
    try {
      caiDatGoc = (await api('/api/cai_dat', { method: 'PATCH', json: d })).muc;
    } catch (er) {
      loi.textContent = er.message;
      loi.classList.remove('an');
      throw er;
    }
  }, { thanhCong: 'Đã lưu cài đặt. Màn hình cổng dùng ngay giá trị mới.' });
}

// ---------------- sao lưu ----------------
async function taiSaoLuu() {
  await bamNut($('nut-sao-luu'), async () => {
    const r = await api('/api/sao_luu', { tho: true });
    const ten = (r.headers.get('content-disposition') || '').match(/filename="([^"]+)"/);
    const url = URL.createObjectURL(await r.blob());
    const a = tao('a', { href: url, download: ten ? ten[1] : 'sao_luu_facegreet.zip' });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  }, { thanhCong: 'Đã tạo bản sao lưu. Trình duyệt đang tải file về.' });
}

async function khoiPhuc() {
  const file = $('file-khoi-phuc').files[0];
  const kq = $('kq-khoi-phuc');
  if (!file) return;
  if (!await xacNhan(`Khôi phục từ "${file.name}"? Dữ liệu nhân viên, nhật ký và cài đặt hiện tại sẽ bị thay thế (bản hiện tại được tự lưu trước).`, 'Khôi phục')) return;
  await bamNut($('nut-khoi-phuc'), async () => {
    try {
      const r = await api('/api/khoi_phuc', { method: 'POST', than: file, kieu: 'application/zip' });
      kq.className = 'thong-bao-khung tot';
      kq.textContent = `Đã khôi phục bản sao lưu tạo lúc ${ngayGio(r.tao_luc)}: ${r.so_dong.nhan_vien} nhân viên, ${r.so_dong.ra_vao} lượt ra vào. Bản trước đó lưu ở du_lieu/sao_luu_tu_dong/${r.ban_truoc}.`;
    } catch (e) {
      kq.className = 'thong-bao-khung loi';
      kq.textContent = `Không khôi phục được: ${e.message}`;
    }
    kq.classList.remove('an');
  });
}

// ---------------- đánh giá chất lượng ----------------
async function taiDanhGia() {
  const o = $('o-danh-gia');
  o.setAttribute('aria-busy', 'true');
  if (!o.children.length) o.replaceChildren(khungCho(6));
  try {
    veDanhGia(o, await api('/api/danh_gia'));
    hienDan(o);
  } catch (e) {
    loiTrongKhung(o, e, taiDanhGia);
  } finally {
    o.setAttribute('aria-busy', 'false');
  }
}

// ---------------- khởi động ----------------
  $('logo').insertAdjacentHTML('afterbegin', LOGO);
  $('nguoi-dung').replaceChildren(tao('b', { text: phien.ho_ten || phien.ten_dang_nhap }), ` · ${phien.ten_vai_tro}`);
  $('nut-dang-xuat').addEventListener('click', (e) => bamNut(e.currentTarget, dangXuat));
  goc.querySelectorAll('[data-dong]').forEach((n) => n.addEventListener('click', () => dongHop(n.closest('dialog'))));

  $('nv-xung').replaceChildren(...DANH_XUNG.map((x) => tao('option', { value: x, text: x || '(không dùng)' })));
  $('nut-them-nv').addEventListener('click', () => moHopNhanVien());
  $('form-nv').addEventListener('submit', luuNhanVien);
  let henTim = null;
  $('tim-nv').value = trangThai.timNv || '';
  $('tim-nv').addEventListener('input', () => { clearTimeout(henTim); henTim = setTimeout(taiNhanVien, 250); });
  huyBo.push(() => clearTimeout(henTim));
  $('form-tim-nv').addEventListener('submit', (e) => { e.preventDefault(); taiNhanVien(); });
  $('nut-xoa-demo').addEventListener('click', async (e) => {
    const nut = e.currentTarget;
    if (!await xacNhan('Xóa toàn bộ nhân viên DEMO (mã DEMO-01 đến DEMO-03) và ảnh của họ? Chạy lại ./chay.sh không nạp lại.', 'Xóa dữ liệu DEMO')) return;
    await bamNut(nut, async () => { const kq = await api('/api/du_lieu_demo', { method: 'DELETE' }); taiNhanVien(); return kq; },
      { thanhCong: (kq) => `Đã xóa ${kq.da_xoa} nhân viên DEMO.` });
  });

  $('nut-chup').addEventListener('click', chupGoc);
  $('canh-chup').addEventListener('change', (e) => camChup.doiCanh(e.target.value));
  $('nut-mo-lai-chup').addEventListener('click', moCamChup);
  $('hop-chup').addEventListener('close', () => { if (camChup) camChup.dung(); camChup = null; if (!daHuy) taiNhanVien(); });

  for (const [k, v] of Object.entries(trangThai.loc || {})) $('form-loc')[k].value = v;
  $('form-loc').addEventListener('submit', (e) => { e.preventDefault(); trangNhatKy = 1; taiNhatKy(); });
  $('nut-xoa-loc').addEventListener('click', () => { $('form-loc').reset(); trangNhatKy = 1; taiNhatKy(); });
  $('trang-truoc').addEventListener('click', () => { if (trangNhatKy > 1) { trangNhatKy -= 1; taiNhatKy(); } });
  $('trang-sau').addEventListener('click', () => { if (trangNhatKy < tongTrang) { trangNhatKy += 1; taiNhatKy(); } });

  $('form-cai-dat').addEventListener('submit', luuCaiDat);
  $('nut-mac-dinh').addEventListener('click', () => {
    for (const m of caiDatGoc) $(`cd-${m.khoa}`).value = m.mac_dinh;
    thongBao('Đã điền giá trị mặc định. Bấm "Lưu cài đặt" để áp dụng.');
  });

  $('nut-sao-luu').addEventListener('click', taiSaoLuu);
  $('file-khoi-phuc').addEventListener('change', (e) => vohieu($('nut-khoi-phuc'), e.target.files.length ? '' : 'Chọn file sao lưu trước'));
  $('nut-khoi-phuc').addEventListener('click', khoiPhuc);
  $('nut-tai-tong-quan').addEventListener('click', (e) => bamNut(e.currentTarget, taiTongQuan));
  $('nut-tai-danh-gia').addEventListener('click', (e) => bamNut(e.currentTarget, taiDanhGia));

  const kn = ketNoiThoiGianThuc((sk) => {
    if (['chao', 'nguoi_la', 'gia_mao', 'khoi_phuc', 'yeu_cau'].includes(sk.loai) && mucHienTai === 'tong-quan') taiTongQuan();
    if (sk.loai === 'khoi_phuc' && mucHienTai === 'nhan-vien') taiNhanVien();
  }, (tt, giay) => hienTrangThaiKetNoi($('ket-noi'), tt, giay));
  huyBo.push(() => kn.dong());
  const khiCoMang = () => kn.noiLaiNgay();
  addEventListener('online', khiCoMang);
  huyBo.push(() => removeEventListener('online', khiCoMang));
  huyBo.push(() => { if (camChup) camChup.dung(); });
  moMuc(ctx.thamSo[0] || 'tong-quan');

  return {
    tieuDe: tieuDeMuc,
    capNhat: (thamSo) => moMuc(thamSo[0] || 'tong-quan'),
    huy() {
      daHuy = true;
      for (const h of huyBo) { try { h(); } catch (e) { /* dọn tiếp phần còn lại */ } }
      goc.querySelectorAll('dialog[open]').forEach((d) => d.close());
    },
  };
}
