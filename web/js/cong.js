// Màn hình cổng: gửi khung hình lên máy chủ, vẽ khung mặt, hiện lời chào, hàng chờ người lạ (thời gian thực).
import { Camera, vungHienThi } from './camera.js';
import {
  LOGO, api, bamNut, dangXuat, hienTrangThaiKetNoi, ketNoiThoiGianThuc, layPhien, ngayGio, tao, thongBao, vohieu,
} from './chung.js';

const $ = (id) => document.getElementById(id);
const DANH_XUNG = ['', 'Anh', 'Chị', 'Em', 'Cô', 'Chú', 'Bác', 'Ông', 'Bà'];
const MAU = { nhan_ra: '#12a06e', nguoi_la: '#e39a1f', gia_mao: '#e5483d', dang_xac_minh: '#4d9cf0' };
const MA_MAY = 'cong-chinh';
const GIU_LOI_CHAO_MS = 4000;

let phien = null;
let camera = null;
let dangGui = false;
let ketQuaCuoi = null;
let lanChaoCuoi = 0;
let tabHienTai = 'cho_duyet';
let nguoiLaDangDangKy = null;

function capNhatDongHo() {
  const bay = new Date();
  $('dong-ho').textContent = bay.toLocaleString('vi-VN', { weekday: 'long', hour: '2-digit', minute: '2-digit', second: '2-digit' });
  $('dong-ho').dateTime = bay.toISOString();
}

// ---------------- camera ----------------
function trangThaiCamera(tt, chiTiet) {
  const nhan = $('trang-thai-camera');
  const lop = $('lop-mat-camera');
  const gia = camera && camera.cheDo === 'gia';
  $('thanh-gia').classList.toggle('an', !gia);
  $('nut-dung-gia').classList.toggle('an', gia || tt === 'dang_mo');
  if (tt === 'dang_mo') { nhan.className = 'nhan-trang-thai chinh'; nhan.textContent = 'Đang mở camera…'; }
  if (tt === 'dang_chay') {
    nhan.className = `nhan-trang-thai ${gia ? 'canh-bao' : 'tot'}`;
    nhan.textContent = gia ? 'Đang dùng CAMERA GIẢ (DEMO)' : 'Webcam đang chạy';
    lop.classList.add('an');
    if (gia) $('ly-do-gia').textContent = chiTiet;
  }
  if (tt === 'mat_camera' || tt === 'loi') {
    nhan.className = 'nhan-trang-thai loi';
    nhan.textContent = 'Mất camera';
    $('chu-mat-camera').textContent = `${chiTiet || 'Mất tín hiệu camera.'} Nhận diện tạm dừng.`;
    lop.classList.remove('an');
    veKhung([]);
  }
}

async function moCamera(batBuocGia = false) {
  await camera.batDau({ batBuocGia });
  if (camera.cheDo === 'gia') {
    const chon = $('chon-canh');
    chon.replaceChildren(...camera.dsCanh.map((c) => tao('option', { value: c.ma, text: c.ten })));
    chon.value = camera.canh;
  }
}

// ---------------- gửi khung hình ----------------
async function vongNhanDien() {
  const batDau = performance.now();
  let cho = 200;
  if (!dangGui && camera && camera.sanSang() && document.visibilityState === 'visible') {
    dangGui = true;
    try {
      const anh = await camera.chupJpeg(640, 0.82);
      if (anh) {
        const kq = await api(`/api/cong/khung?may=${MA_MAY}`, { method: 'POST', than: anh.blob, kieu: 'image/jpeg' });
        ketQuaCuoi = kq;
        hienMoHinh('san_sang');
        xuLyKetQua(kq);
      }
    } catch (e) {
      cho = 2000;
      if (e.ma === 503) hienMoHinh('loi', e.message);
      else if (e.ma === 0) hienMoHinh('mat_may_chu', e.message);
      else if (e.ma !== 401) hienMoHinh('loi_khung', e.message);
      veKhung([]);
    } finally {
      dangGui = false;
    }
  }
  setTimeout(vongNhanDien, Math.max(0, cho - (performance.now() - batDau)));
}

function hienMoHinh(tt, chiTiet = '') {
  const e = $('trang-thai-mo-hinh');
  const bang = {
    san_sang: ['Model nhận diện: sẵn sàng', 'tot'],
    loi: [`Model nhận diện: ${chiTiet}`, 'loi'],
    mat_may_chu: [chiTiet, 'loi'],
    loi_khung: [`Lỗi khung hình: ${chiTiet}`, 'canh-bao'],
  };
  const [chu, lop] = bang[tt];
  if (e.textContent !== chu) e.textContent = chu;
  e.className = `nhan-trang-thai ${lop}`;
}

function veKhung(mats) {
  const lop = $('lop-ve');
  const r = lop.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  if (lop.width !== Math.round(r.width * dpr)) { lop.width = Math.round(r.width * dpr); lop.height = Math.round(r.height * dpr); }
  const g = lop.getContext('2d');
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0, 0, r.width, r.height);
  if (window.__FG_DO) window.__FG_DO.push({ t: performance.now(), mat: ketQuaCuoi ? mats.map((m) => m.box) : [] });
  if (!mats.length || !ketQuaCuoi) return;
  const [w, h] = ketQuaCuoi.kich_thuoc;
  const v = vungHienThi(lop, w, h);
  g.font = '600 14px "Be Vietnam Pro", system-ui, sans-serif';
  for (const m of mats) {
    const [x, y, bw, bh] = m.box;
    const X = v.x + x * v.tl; const Y = v.y + y * v.tl; const W = bw * v.tl; const H = bh * v.tl;
    const mau = MAU[m.trang_thai];
    g.lineWidth = 3;
    g.strokeStyle = mau;
    g.beginPath();
    g.roundRect(X, Y, W, H, 8);
    g.stroke();
    const nhan = m.trang_thai === 'nhan_ra' ? m.ho_ten
      : m.trang_thai === 'nguoi_la' ? 'Người lạ'
        : m.trang_thai === 'gia_mao' ? 'Giả mạo' : `Đang xác minh ${m.tien_do}/${m.can}`;
    const rong = g.measureText(nhan).width + 16;
    const yNhan = Y - 26 < 0 ? Y + H + 2 : Y - 26;
    g.fillStyle = mau;
    g.beginPath();
    g.roundRect(X, yNhan, rong, 24, 6);
    g.fill();
    g.fillStyle = '#fff';
    g.fillText(nhan, X + 8, yNhan + 17);
  }
}

function datChao(lop, loiChao, chiTiet, chongGia) {
  const khu = document.querySelector('.khu-chao');
  khu.className = `the khu-chao ${lop}`;
  if ($('loi-chao').textContent !== loiChao) $('loi-chao').textContent = loiChao;
  if ($('chi-tiet-chao').textContent !== chiTiet) $('chi-tiet-chao').textContent = chiTiet;
  const cg = $('chong-gia');
  if (chongGia) {
    cg.classList.remove('an');
    cg.className = `nhan-trang-thai ${chongGia[1]}`;
    cg.textContent = chongGia[0];
  } else cg.classList.add('an');
}

function xuLyKetQua(kq) {
  veKhung(kq.mat);
  const uuTien = ['gia_mao', 'nhan_ra', 'nguoi_la', 'dang_xac_minh'];
  const m = [...kq.mat].sort((a, b) => uuTien.indexOf(a.trang_thai) - uuTien.indexOf(b.trang_thai))[0];
  const pt = (x) => `${Math.round(x * 100)}%`;
  if (!m) {
    if (Date.now() - lanChaoCuoi > GIU_LOI_CHAO_MS) datChao('', 'Xin mời nhìn vào camera', 'Hệ thống sẽ chào khi nhận ra bạn.', null);
    return;
  }
  if (m.trang_thai === 'nhan_ra') {
    lanChaoCuoi = Date.now();
    const gio = new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });
    datChao('nhan-ra', m.loi_chao, m.da_ghi ? `${m.ho_ten} · đã ghi giờ đến ${gio}` : `${m.ho_ten} · đã ghi giờ đến trước đó`,
      [`Người thật (${pt(m.diem_that)})`, 'tot']);
  } else if (m.trang_thai === 'gia_mao') {
    lanChaoCuoi = Date.now();
    datChao('gia-mao', m.thong_bao, 'Không chào và không ghi giờ. Đã báo bảo vệ.', [`Khả năng là người thật: ${pt(m.diem_that)}`, 'loi']);
  } else if (m.trang_thai === 'nguoi_la') {
    lanChaoCuoi = Date.now();
    const daDuyet = { cho_vao: 'Bảo vệ đã cho vào. Mời bạn vào.', tu_choi: 'Bảo vệ chưa cho vào. Vui lòng liên hệ quầy lễ tân.' };
    datChao('nguoi-la', 'Xin chào, hệ thống chưa nhận ra bạn', daDuyet[m.trang_thai_duyet] || m.thong_bao,
      [`Người thật (${pt(m.diem_that)})`, 'tot']);
  } else if (Date.now() - lanChaoCuoi > GIU_LOI_CHAO_MS) {
    datChao('dang-xac-minh', 'Đang nhận diện…', `Giữ yên khuôn mặt (${m.tien_do}/${m.can} khung hình).`, null);
  }
}

// ---------------- hàng chờ người lạ ----------------
let henTaiHangCho = null;
function taiHangChoSau(ms = 300) {
  clearTimeout(henTaiHangCho);
  henTaiHangCho = setTimeout(taiHangCho, ms);
}

async function taiHangCho() {
  const ds = $('ds-nguoi-la');
  ds.setAttribute('aria-busy', 'true');
  try {
    const kq = await api(`/api/nguoi_la?trang_thai=${tabHienTai === 'cho_duyet' ? 'cho_duyet' : 'tat_ca'}`);
    $('so-cho').textContent = kq.so_cho_duyet;
    const muc = tabHienTai === 'cho_duyet' ? kq.muc : kq.muc.filter((m) => m.trang_thai !== 'cho_duyet');
    if (!muc.length) {
      ds.replaceChildren(tao('p', { class: 'trong-rong', text: tabHienTai === 'cho_duyet' ? 'Không có ai đang chờ duyệt.' : 'Chưa xử lý người lạ nào.' }));
    } else {
      ds.replaceChildren(...muc.map(veNguoiLa));
    }
  } catch (e) {
    ds.replaceChildren(tao('div', { class: 'trong-rong' },
      tao('p', { text: `Không tải được hàng chờ: ${e.message}` }),
      tao('button', { class: 'nut phu nho-gon', type: 'button', text: 'Thử lại', onclick: taiHangCho })));
  } finally {
    ds.setAttribute('aria-busy', 'false');
  }
}

function anhNguoiLa(m) {
  if (!m.co_anh) return tao('div', { class: 'anh-thay-the', text: 'Ảnh đã xóa theo hạn lưu' });
  const img = tao('img', { src: `/api/nguoi_la/${m.id}/anh`, alt: `Ảnh người lạ số ${m.id}`, width: 72, height: 72, loading: 'lazy' });
  img.addEventListener('error', () => img.replaceWith(tao('div', { class: 'anh-thay-the', text: 'Không tải được ảnh' })));
  return img;
}

function veNguoiLa(m) {
  const thongTin = tao('div', { class: 'thong-tin' },
    tao('h3', { text: `Người lạ #${m.id}` }),
    tao('p', { class: 'nho phu', text: `Lần đầu: ${ngayGio(m.lan_dau)} · lần cuối: ${ngayGio(m.lan_cuoi)}` }),
    tao('p', { class: 'nho phu', text: `Camera thấy ${m.so_lan_thay} lần${m.diem_that != null ? ` · người thật ${Math.round(m.diem_that * 100)}%` : ''}` }));
  const muc = tao('article', { class: 'muc-nguoi-la', 'aria-label': `Người lạ số ${m.id}` }, anhNguoiLa(m), thongTin);
  if (m.trang_thai !== 'cho_duyet') {
    thongTin.append(tao('p', { class: 'nho' }, tao('span', { class: `nhan-trang-thai ${m.trang_thai === 'tu_choi' ? 'loi' : 'tot'}`, text: m.ten_trang_thai }),
      ` ${m.nguoi_xu_ly ? `bởi ${m.nguoi_xu_ly} lúc ${ngayGio(m.thoi_diem_xu_ly)}` : ''}`));
    return muc;
  }
  const choVao = tao('button', { class: 'nut thanh-cong nho-gon', type: 'button', text: 'Cho vào' });
  const tuChoi = tao('button', { class: 'nut nguy nho-gon', type: 'button', text: 'Từ chối' });
  const dangKy = tao('button', { class: 'nut phu nho-gon', type: 'button', text: 'Đăng ký nhân viên' });
  const hanh = tao('div', { class: 'hanh-dong' }, choVao, tuChoi, dangKy);
  const xuLy = (hanhDong, nut, chu) => bamNut(nut, async () => {
    try {
      await api(`/api/nguoi_la/${m.id}/${hanhDong}`, { method: 'POST' });
      thongBao(chu, 'tot');
    } finally {
      taiHangCho();
    }
  });
  choVao.addEventListener('click', () => xuLy('cho_vao', choVao, `Đã cho người lạ #${m.id} vào.`));
  tuChoi.addEventListener('click', () => xuLy('tu_choi', tuChoi, `Đã từ chối người lạ #${m.id}.`));
  if (phien.vai_tro !== 'quan_tri') {
    vohieu(dangKy, 'Chỉ tài khoản quản trị được đăng ký nhân viên.');
    hanh.append(tao('p', { class: 'ghi-chu-quyen', text: 'Đăng ký nhân viên cần tài khoản quản trị.' }));
  } else if (!m.co_anh) {
    vohieu(dangKy, 'Ảnh đã bị xóa theo hạn lưu trữ, không đăng ký từ đây được.');
  } else {
    dangKy.addEventListener('click', () => moDangKy(m));
  }
  muc.append(hanh);
  return muc;
}

function moDangKy(m) {
  nguoiLaDangDangKy = m;
  const form = $('form-dang-ky');
  form.reset();
  $('loi-dang-ky').classList.add('an');
  $('anh-dang-ky').src = `/api/nguoi_la/${m.id}/anh`;
  $('hop-dang-ky').showModal();
  form.ma_nv.focus();
}

async function guiDangKy(e) {
  e.preventDefault();
  const form = $('form-dang-ky');
  const d = Object.fromEntries(new FormData(form));
  const loi = $('loi-dang-ky');
  if (!d.ma_nv.trim() || !d.ho_ten.trim()) {
    loi.textContent = 'Nhập mã nhân viên và họ tên.';
    loi.classList.remove('an');
    return;
  }
  await bamNut($('nut-luu-dang-ky'), async () => {
    try {
      const nv = await api(`/api/nguoi_la/${nguoiLaDangDangKy.id}/dang_ky`, { method: 'POST', json: d });
      $('hop-dang-ky').close();
      thongBao(`Đã đăng ký ${nv.ho_ten}. Vào trang quản trị để chụp thêm 4 góc.`, 'tot', 8);
      taiHangCho();
    } catch (er) {
      loi.textContent = er.message;
      loi.classList.remove('an');
    }
  });
}

function chonTab(tab) {
  tabHienTai = tab;
  $('tab-cho').setAttribute('aria-selected', String(tab === 'cho_duyet'));
  $('tab-da-xu-ly').setAttribute('aria-selected', String(tab !== 'cho_duyet'));
  $('tab-cho').tabIndex = tab === 'cho_duyet' ? 0 : -1;          // chỉ tab đang chọn nằm trong thứ tự Tab
  $('tab-da-xu-ly').tabIndex = tab === 'cho_duyet' ? -1 : 0;
  $('ds-nguoi-la').setAttribute('aria-labelledby', tab === 'cho_duyet' ? 'tab-cho' : 'tab-da-xu-ly');
  taiHangCho();
}

// ---------------- khởi động ----------------
async function batDau() {
  $('logo').insertAdjacentHTML('afterbegin', LOGO);
  phien = await layPhien();
  if (!phien) { location.href = '/dang-nhap.html?tiep=/cong.html'; return; }
  $('nguoi-dung').replaceChildren(tao('b', { text: phien.ho_ten || phien.ten_dang_nhap }), ` · ${phien.ten_vai_tro}`);
  if (phien.vai_tro === 'quan_tri') $('lien-ket-quan-tri').classList.remove('an');
  $('nut-dang-xuat').addEventListener('click', (e) => bamNut(e.currentTarget, dangXuat));
  capNhatDongHo();
  setInterval(capNhatDongHo, 1000);

  $('dk-xung').replaceChildren(...DANH_XUNG.map((x) => tao('option', { value: x, text: x || '(không dùng)' })));
  $('form-dang-ky').addEventListener('submit', guiDangKy);
  document.querySelectorAll('[data-dong]').forEach((n) => n.addEventListener('click', () => n.closest('dialog').close()));
  $('tab-cho').addEventListener('click', () => chonTab('cho_duyet'));
  $('tab-da-xu-ly').addEventListener('click', () => chonTab('da_xu_ly'));
  document.querySelector('.tab').addEventListener('keydown', (e) => {
    if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
      const sau = tabHienTai === 'cho_duyet' ? 'da_xu_ly' : 'cho_duyet';
      chonTab(sau);
      $(sau === 'cho_duyet' ? 'tab-cho' : 'tab-da-xu-ly').focus();
    }
  });

  camera = new Camera($('khung-hinh'), { onTrangThai: trangThaiCamera, canhMacDinh: 'tong_hop' });
  $('chon-canh').addEventListener('change', (e) => camera.doiCanh(e.target.value));
  $('nut-thu-webcam').addEventListener('click', () => moCamera(false));
  $('nut-dung-gia').addEventListener('click', () => moCamera(true));
  $('nut-mo-lai-camera').addEventListener('click', () => moCamera(camera.cheDo === 'gia'));
  window.addEventListener('resize', () => veKhung(ketQuaCuoi ? ketQuaCuoi.mat : []));

  const kn = ketNoiThoiGianThuc((sk) => {
    if (sk.loai === 'nguoi_la') {
      if (sk.du_lieu.trang_thai === 'cho_duyet' && sk.du_lieu.so_lan_thay === 1) thongBao(`Người lạ #${sk.du_lieu.id} vừa vào hàng chờ.`);
      taiHangChoSau();
    } else if (sk.loai === 'gia_mao') {
      thongBao(`Cảnh báo: phát hiện giả mạo (${sk.du_lieu.kieu}) ở cổng.`, 'loi', 8);
    } else if (sk.loai === 'khoi_phuc' || sk.loai === 'xin_chao') {
      taiHangChoSau(0);
    }
  }, (tt, giay) => hienTrangThaiKetNoi($('ket-noi'), tt, giay));
  window.addEventListener('online', () => kn.noiLaiNgay());

  await moCamera(false);
  vongNhanDien();
}

batDau().catch((e) => thongBao(`Không khởi động được màn hình cổng: ${e.message}`, 'loi', 0));
