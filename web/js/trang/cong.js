// Màn hình cổng. Hai luồng độc lập:
//  - Luồng theo mặt (trình duyệt, bam-mat/): khung bám mặt ở mỗi khung hình, không chờ mạng.
//  - Luồng nhận diện (máy chủ): chỉ gửi ẢNH MẶT ĐÃ CẮT của từng vết khi cần; tên và độ tin cậy gắn vào vết
//    bằng mã vết, không kéo khung. Sự kiện thời gian thực (hàng chờ, cảnh báo) đi qua WebSocket riêng.
import { Camera, vungHienThi } from '../camera.js';
import { LuongTheoMat, catMat } from '../bam-mat/luong-theo-mat.js';
import {
  LOGO, api, bamNut, dangXuat, hienTrangThaiKetNoi, ketNoiThoiGianThuc, ngayGio, tao, thongBao, vohieu,
} from '../chung.js';
import { capNhatDanhSach, dongHop, khungCho, moHop } from '../hieu-ung.js';

export const tieuDe = 'Màn hình cổng';
const DANH_XUNG = ['', 'Anh', 'Chị', 'Em', 'Cô', 'Chú', 'Bác', 'Ông', 'Bà'];
const MAU = { nhan_ra: '#12a06e', cho_bao_ve: '#c77d12', nguoi_la: '#e39a1f', gia_mao: '#e5483d', cho: '#4d9cf0' };
const MA_MAY = 'cong-chinh';
const GIU_LOI_CHAO_MS = 4000;
const KIEM_LAI_MS = 3000;         // vết đã có kết luận: nhận diện lại mỗi 3 giây phòng đổi người
const THU_LAI_KHONG_THAY_MS = 300;
const BAO_VET_MS = 500;           // gửi danh sách vết cho luật đi kèm / lảng vảng

export async function gan(goc, ctx) {
  const $ = (id) => goc.querySelector(`#${id}`);
  const phien = ctx.phien;
  const huyBo = [];
  let daHuy = false;
  let camera = null;
  let lanChaoCuoi = 0;
  let tab = ctx.trangThai.tab || 'cho_duyet';
  let nguoiLaDangDangKy = null;
  const ketQua = new Map();       // mã vết -> { kq, luc, tiep }
  let dangNhanDien = false;
  let msNhanDien = 0;

  $('logo').insertAdjacentHTML('afterbegin', LOGO);
  $('nguoi-dung').replaceChildren(tao('b', { text: phien.ho_ten || phien.ten_dang_nhap }), ` · ${phien.ten_vai_tro}`);
  if (phien.vai_tro === 'quan_tri') $('lien-ket-quan-tri').classList.remove('an');
  $('nut-dang-xuat').addEventListener('click', (e) => bamNut(e.currentTarget, dangXuat));

  const capNhatDongHo = () => {
    const bay = new Date();
    $('dong-ho').textContent = bay.toLocaleString('vi-VN', { weekday: 'long', hour: '2-digit', minute: '2-digit', second: '2-digit' });
    $('dong-ho').dateTime = bay.toISOString();
  };
  capNhatDongHo();
  const henDongHo = setInterval(capNhatDongHo, 1000);
  huyBo.push(() => clearInterval(henDongHo));

  // ---------------- vẽ khung mặt ----------------
  const lopVe = $('lop-ve');
  const g = lopVe.getContext('2d');
  let vung = null;
  const doKichThuoc = () => {
    const r = lopVe.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    lopVe.width = Math.round(r.width * dpr);
    lopVe.height = Math.round(r.height * dpr);
    vung = null;
  };
  const quanSatCo = new ResizeObserver(doKichThuoc);
  quanSatCo.observe(lopVe);
  huyBo.push(() => quanSatCo.disconnect());

  function nhanVet(id) {
    const k = ketQua.get(id);
    const m = k && k.kq;
    if (!m || m.trang_thai === 'khong_thay_mat' || m.trang_thai === 'bo_qua') return ['Đang nhận diện…', MAU.cho];
    if (m.trang_thai === 'dang_xac_minh') return [`Đang xác minh ${m.tien_do}/${m.can}`, MAU.cho];
    if (m.trang_thai === 'nhan_ra') return m.cua === 'cho_bao_ve' ? [`${m.ho_ten} · chờ bảo vệ`, MAU.cho_bao_ve] : [m.ho_ten, MAU.nhan_ra];
    if (m.trang_thai === 'nguoi_la') return ['Người lạ', MAU.nguoi_la];
    return ['Giả mạo', MAU.gia_mao];
  }

  function veKhung(ds) {
    const dpr = window.devicePixelRatio || 1;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, lopVe.width, lopVe.height);
    if (window.__FG_DO) window.__FG_DO.push({ t: performance.now(), mat: ds.filter((k) => k.mo > 0.2).map((k) => [k.x, k.y, k.w, k.h]) });
    if (!ds.length || !camera || !camera.video) return;
    const { w, h } = camera.kichThuoc();
    if (!w) return;
    if (!vung) vung = vungHienThi(lopVe, w, h);
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.font = '600 14px "Be Vietnam Pro", system-ui, sans-serif';
    for (const k of ds) {
      const X = vung.x + k.x * vung.tl; const Y = vung.y + k.y * vung.tl;
      const W = k.w * vung.tl; const H = k.h * vung.tl;
      const [nhan, mau] = nhanVet(k.id);
      g.globalAlpha = k.mo;
      g.lineWidth = 3;
      g.strokeStyle = mau;
      g.beginPath();
      g.roundRect(X, Y, W, H, 8);
      g.stroke();
      const rong = g.measureText(nhan).width + 16;
      const yNhan = Y - 26 < 0 ? Y + H + 2 : Y - 26;
      g.fillStyle = mau;
      g.beginPath();
      g.roundRect(X, yNhan, rong, 24, 6);
      g.fill();
      g.fillStyle = '#fff';
      g.fillText(nhan, X + 8, yNhan + 17);
    }
    g.globalAlpha = 1;
  }

  let theoMatLoi = false;
  const theoMat = new LuongTheoMat({
    khiVe: veKhung,
    khiTrangThai: (tt, chiTiet) => {
      const e = $('trang-thai-theo-mat');
      const bang = { dang_tai: ['Bộ theo mặt: đang tải…', 'chinh'], san_sang: ['Bộ theo mặt: sẵn sàng', 'tot'], loi: ['Bộ theo mặt: lỗi', 'loi'] };
      e.textContent = bang[tt][0];
      e.className = `nhan-trang-thai ${bang[tt][1]}`;
      e.title = tt === 'loi' ? chiTiet : '';
      theoMatLoi = tt === 'loi';
      if (tt === 'loi') {
        thongBao(`${chiTiet} Trong lúc đó dùng nút "Nhập mã nhân viên" hoặc "Gọi bảo vệ".`, 'loi', 0);
      }
    },
  });
  theoMat.khoiDong();
  huyBo.push(() => theoMat.dung());

  const henSoDo = setInterval(() => {
    const s = theoMat.hinhMoiGiay();
    $('so-do-khung').textContent = `Video ${Math.round(s.video)} hình/giây · tìm mặt ${Math.round(s.phatHien)} lần/giây, ${s.ms.toFixed(0)} ms · nhận diện ${msNhanDien.toFixed(0)} ms`;
  }, 1000);
  huyBo.push(() => clearInterval(henSoDo));

  // ---------------- luồng nhận diện (máy chủ) ----------------
  function chonVetCanNhanDien() {
    const bay = performance.now();
    let chon = null;
    let uuTien = 99;
    for (const v of theoMat.theoDoi.dangTheo()) {
      const k = ketQua.get(v.id);
      let u;
      if (!k) u = 0;                                                     // mặt mới
      else if (k.tiep > bay) continue;                                   // chưa tới lúc kiểm lại
      else if (!k.kq || ['dang_xac_minh', 'bo_qua'].includes(k.kq.trang_thai)) u = 1;
      else u = 2;                                                        // đã kết luận: kiểm lại định kỳ
      if (u < uuTien) { uuTien = u; chon = v; }
    }
    return chon;
  }

  async function vongNhanDien() {
    if (daHuy) return;
    let cho = 30;
    const v = camera && camera.sanSang() && theoMat.sanSang && !document.hidden ? chonVetCanNhanDien() : null;
    if (v && !dangNhanDien) {
      dangNhanDien = true;
      const bd = performance.now();
      try {
        const anh = await catMat(camera.video, v.khungTai(theoMat.tKhungHien));
        const kq = await api(`/api/cong/nhan_dien?may=${MA_MAY}&vet=${v.id}`, { method: 'POST', than: anh, kieu: 'image/jpeg' });
        msNhanDien = 0.8 * msNhanDien + 0.2 * (performance.now() - bd);
        const cu = ketQua.get(v.id);
        const giuCu = ['khong_thay_mat', 'bo_qua'].includes(kq.trang_thai) && cu && cu.kq;
        const daKetLuan = ['nhan_ra', 'nguoi_la', 'gia_mao'].includes(kq.trang_thai);
        ketQua.set(v.id, {
          kq: giuCu ? cu.kq : kq,
          tiep: performance.now() + (daKetLuan ? KIEM_LAI_MS : kq.trang_thai === 'khong_thay_mat' ? THU_LAI_KHONG_THAY_MS : 0),
        });
        hienMoHinh('san_sang');
        if (!giuCu) xuLyKetQua();
      } catch (e) {
        cho = 2000;
        if (e.ma === 503) hienMoHinh('loi', e.message);
        else if (e.ma === 0) hienMoHinh('mat_may_chu', e.message);
        else if (e.ma !== 401) hienMoHinh('loi_khung', e.message);
      } finally {
        dangNhanDien = false;
      }
    } else if (!v) {
      cho = 60;
    }
    if (!daHuy) setTimeout(vongNhanDien, cho);
  }

  // dọn kết quả của vết đã biến mất
  const henDon = setInterval(() => {
    const con = new Set(theoMat.theoDoi.vet.map((v) => v.id).concat(theoMat.theoDoi.daMat.map((m) => m.vet.id)));
    for (const id of ketQua.keys()) if (!con.has(id)) ketQua.delete(id);
    xuLyKetQua();
  }, 1000);
  huyBo.push(() => clearInterval(henDon));

  // báo danh sách vết cho máy chủ (luật đi kèm, lảng vảng); cảnh báo về qua WebSocket
  let henBaoVet = null;
  const baoVet = async () => {
    if (daHuy) return;
    if (camera && camera.sanSang() && theoMat.sanSang) {
      try {
        await api('/api/cong/vet', { method: 'POST', json: { may: MA_MAY, vet: theoMat.theoDoi.dangTheo().map((v) => v.id).slice(0, 20) } });
      } catch (e) { /* trạng thái kết nối đã hiện ở chỗ khác */ }
    }
    henBaoVet = setTimeout(baoVet, BAO_VET_MS);
  };
  huyBo.push(() => clearTimeout(henBaoVet));

  // trạng thái model ở máy chủ, hỏi khi (nối lại) kết nối; lần nhận diện kế tiếp sẽ cập nhật tiếp
  async function kiemTraMoHinh() {
    try {
      const { mo_hinh: mh } = await api('/api/cong/trang_thai');
      if (daHuy) return;
      if (mh.trang_thai === 'san_sang') hienMoHinh('san_sang');
      else if (mh.trang_thai === 'loi') hienMoHinh('loi', mh.loi);
      else hienMoHinh('dang_nap');
    } catch (e) { /* trạng thái kết nối đã hiện ở chỗ khác */ }
  }

  function hienMoHinh(tt, chiTiet = '') {
    const e = $('trang-thai-mo-hinh');
    const bang = {
      san_sang: ['Nhận diện: sẵn sàng', 'tot'],
      dang_nap: ['Nhận diện: model đang nạp…', 'chinh'],
      loi: [`Nhận diện: ${chiTiet}`, 'loi'],
      mat_may_chu: [chiTiet, 'loi'],
      loi_khung: [`Lỗi ảnh gửi đi: ${chiTiet}`, 'canh-bao'],
    };
    const [chu, lop] = bang[tt];
    if (e.textContent !== chu) e.textContent = chu;
    e.className = `nhan-trang-thai ${lop}`;
  }

  function datChao(lop, loiChao, chiTiet, chongGia, cua) {
    const khu = goc.querySelector('.khu-chao');
    const lopMoi = `the khu-chao ${lop}`;
    if (khu.className !== lopMoi) {
      khu.className = lopMoi;
      khu.animate?.([{ opacity: 0.6, transform: 'translateY(4px)' }, { opacity: 1, transform: 'none' }], { duration: 200, easing: 'ease-out' });
    }
    if ($('loi-chao').textContent !== loiChao) $('loi-chao').textContent = loiChao;
    if ($('chi-tiet-chao').textContent !== chiTiet) $('chi-tiet-chao').textContent = chiTiet;
    const cg = $('chong-gia');
    if (chongGia) { cg.className = `nhan-trang-thai ${chongGia[1]}`; cg.textContent = chongGia[0]; } else cg.classList.add('an');
    const c = $('trang-thai-cua');
    if (cua) { c.className = `trang-thai-cua ${cua[1]}`; c.textContent = cua[0]; } else c.classList.add('an');
  }

  function xuLyKetQua() {
    const uuTien = ['gia_mao', 'nhan_ra', 'nguoi_la', 'dang_xac_minh'];
    const ds = theoMat.theoDoi.dangTheo().map((v) => ketQua.get(v.id)).filter((k) => k && k.kq && uuTien.includes(k.kq.trang_thai)).map((k) => k.kq);
    const m = ds.sort((a, b) => uuTien.indexOf(a.trang_thai) - uuTien.indexOf(b.trang_thai))[0];
    const pt = (x) => `${Math.round(x * 100)}%`;
    if (!m) {
      if (Date.now() - lanChaoCuoi > GIU_LOI_CHAO_MS) {
        if (theoMat.theoDoi.dangTheo().length) datChao('dang-xac-minh', 'Đang nhận diện…', 'Giữ yên khuôn mặt trong giây lát.', null, null);
        else datChao('', 'Xin mời nhìn vào camera', 'Hệ thống sẽ chào khi nhận ra bạn.', null, null);
      }
      return;
    }
    lanChaoCuoi = Date.now();
    if (m.trang_thai === 'nhan_ra') {
      const gio = new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });
      if (m.cua === 'mo') {
        datChao('nhan-ra', m.loi_chao, m.da_ghi ? `${m.ho_ten} · đã ghi giờ đến ${gio}` : `${m.ho_ten} · đã ghi giờ đến trước đó`,
          [`Người thật (${pt(m.diem_that)})`, 'tot'], ['Cửa đã mở · mời vào', 'tot']);
      } else {
        datChao('cho-bao-ve', m.loi_chao, `${m.ho_ten} · độ giống ${pt(m.do_giong)}. ${m.thong_bao}`,
          [`Người thật (${pt(m.diem_that)})`, 'tot'], ['Cửa đóng · chờ bảo vệ xác nhận', 'canh-bao']);
      }
    } else if (m.trang_thai === 'gia_mao') {
      datChao('gia-mao', m.thong_bao, 'Không chào và không ghi giờ. Đã báo bảo vệ.', [`Khả năng là người thật: ${pt(m.diem_that)}`, 'loi'], ['Cửa đóng', 'loi']);
    } else if (m.trang_thai === 'nguoi_la') {
      const duyet = { cho_vao: ['Bảo vệ đã cho vào. Mời bạn vào.', ['Cửa đã mở · bảo vệ duyệt', 'tot']],
        tu_choi: ['Bảo vệ chưa cho vào. Vui lòng liên hệ quầy lễ tân.', ['Cửa đóng', 'loi']] }[m.trang_thai_duyet];
      datChao('nguoi-la', 'Xin chào, hệ thống chưa nhận ra bạn', duyet ? duyet[0] : m.thong_bao,
        [`Người thật (${pt(m.diem_that)})`, 'tot'], duyet ? duyet[1] : ['Cửa đóng · chờ bảo vệ duyệt', 'canh-bao']);
    } else {
      datChao('dang-xac-minh', 'Đang nhận diện…', `Giữ yên khuôn mặt (${m.tien_do}/${m.can} lần khớp).`, null, null);
    }
  }

  // ---------------- camera ----------------
  function trangThaiCamera(tt, chiTiet) {
    const nhan = $('trang-thai-camera');
    const lop = $('lop-mat-camera');
    const gia = camera && camera.cheDo === 'gia';
    $('thanh-gia').classList.toggle('an', !gia || tt !== 'dang_chay');
    $('nut-dung-gia').classList.toggle('an', gia || tt === 'dang_mo');
    if (tt === 'dang_mo') { nhan.className = 'nhan-trang-thai chinh'; nhan.textContent = 'Đang mở camera…'; }
    if (tt === 'dang_chay') {
      nhan.className = `nhan-trang-thai ${gia ? 'canh-bao' : 'tot'}`;
      nhan.textContent = gia ? 'Đang dùng CAMERA GIẢ (DEMO)' : 'Webcam đang chạy';
      lop.classList.add('an');
      if (gia) $('ly-do-gia').textContent = chiTiet;
      theoMat.gan(camera.video);
      vung = null;
    }
    if (tt === 'mat_camera' || tt === 'loi') {
      nhan.className = 'nhan-trang-thai loi';
      nhan.textContent = 'Mất camera';
      $('chu-mat-camera').textContent = `${chiTiet || 'Mất tín hiệu camera.'} Nhận diện tạm dừng.`;
      lop.classList.remove('an');
      theoMat.gan(null);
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

  // ---------------- hàng chờ người lạ, yêu cầu, cảnh báo ----------------
  let henTai = null;
  const taiSau = (ms = 300) => { clearTimeout(henTai); henTai = setTimeout(taiDanhSach, ms); };
  huyBo.push(() => clearTimeout(henTai));
  let lanTai = 0;

  async function taiDanhSach() {
    const ds = $('ds-nguoi-la');
    const lan = ++lanTai;
    ds.setAttribute('aria-busy', 'true');
    try {
      const [nl, yc] = await Promise.all([
        api(`/api/nguoi_la?trang_thai=${tab === 'cho_duyet' ? 'cho_duyet' : 'tat_ca'}`),
        api(`/api/yeu_cau?trang_thai=${tab === 'da_xu_ly' ? 'da_xu_ly_het' : 'cho_xu_ly'}`),
      ]);
      if (lan !== lanTai || daHuy) return;
      $('so-cho').textContent = nl.so_cho_duyet;
      $('so-yeu-cau').textContent = yc.so_cho_xu_ly;
      let muc;
      if (tab === 'cho_duyet') muc = nl.muc.map((m) => ({ ...m, kieu: 'nl', luc: m.lan_cuoi }));
      else if (tab === 'yeu_cau') muc = yc.muc.map((m) => ({ ...m, kieu: 'yc' }));
      else {
        muc = [...nl.muc.filter((m) => m.trang_thai !== 'cho_duyet').map((m) => ({ ...m, kieu: 'nl', luc: m.thoi_diem_xu_ly || m.lan_cuoi })),
          ...yc.muc.map((m) => ({ ...m, kieu: 'yc', luc: m.thoi_diem_xu_ly || m.luc }))].sort((a, b) => (a.luc < b.luc ? 1 : -1));
      }
      if (!muc.length) {
        const chu = { cho_duyet: 'Không có ai đang chờ duyệt.', yeu_cau: 'Không có yêu cầu hay cảnh báo nào đang chờ.', da_xu_ly: 'Chưa xử lý việc nào.' }[tab];
        ds.replaceChildren(tao('p', { class: 'trong-rong', text: chu }));
      } else {
        capNhatDanhSach(ds, muc, (m) => `${m.kieu}-${m.id}-${m.trang_thai}`, (m) => (m.kieu === 'nl' ? veNguoiLa(m) : veYeuCau(m)));
      }
    } catch (e) {
      ds.replaceChildren(tao('div', { class: 'trong-rong' },
        tao('p', { text: `Không tải được danh sách: ${e.message}` }),
        tao('button', { class: 'nut phu nho-gon', type: 'button', text: 'Thử lại', onclick: taiDanhSach })));
    } finally {
      ds.setAttribute('aria-busy', 'false');
    }
  }

  function anh(src, alt) {
    const img = tao('img', { src, alt, width: 72, height: 72, loading: 'lazy' });
    img.addEventListener('error', () => img.replaceWith(tao('div', { class: 'anh-thay-the', text: 'Không tải được ảnh' })));
    return img;
  }

  function veNguoiLa(m) {
    const thongTin = tao('div', { class: 'thong-tin' },
      tao('h3', { text: `Người lạ #${m.id}` }),
      tao('p', { class: 'nho phu', text: `Lần đầu: ${ngayGio(m.lan_dau)} · lần cuối: ${ngayGio(m.lan_cuoi)}` }),
      tao('p', { class: 'nho phu', text: `Camera thấy ${m.so_lan_thay} lần${m.diem_that != null ? ` · người thật ${Math.round(m.diem_that * 100)}%` : ''}` }));
    const muc = tao('article', { class: 'muc-nguoi-la', 'aria-label': `Người lạ số ${m.id}` },
      m.co_anh ? anh(`/api/nguoi_la/${m.id}/anh`, `Ảnh người lạ số ${m.id}`) : tao('div', { class: 'anh-thay-the', text: 'Ảnh đã xóa theo hạn lưu' }), thongTin);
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
        taiDanhSach();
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

  function veYeuCau(m) {
    const lopNhan = m.la_canh_bao ? 'loi' : 'canh-bao';
    const thongTin = tao('div', { class: 'thong-tin' },
      tao('h3', {}, tao('span', { class: `nhan-trang-thai ${lopNhan}`, text: m.ten_loai }), ` #${m.id}`),
      m.ten_hien_thi ? tao('p', { class: 'o-ten', text: m.ten_hien_thi }) : null,
      tao('p', { class: 'nho', text: m.noi_dung }),
      tao('p', { class: 'nho phu', text: `${ngayGio(m.luc)} · máy ${m.may}` }));
    const muc = tao('article', { class: `muc-nguoi-la muc-yeu-cau ${m.la_canh_bao ? 'canh-bao' : ''}`, 'aria-label': `${m.ten_loai} số ${m.id}` },
      m.co_anh ? anh(`/api/yeu_cau/${m.id}/anh`, `Ảnh kèm yêu cầu số ${m.id}`) : tao('div', { class: 'anh-thay-the', text: m.la_canh_bao ? 'Cảnh báo' : 'Không có ảnh' }), thongTin);
    if (m.trang_thai !== 'cho_xu_ly') {
      thongTin.append(tao('p', { class: 'nho' }, tao('span', { class: `nhan-trang-thai ${m.trang_thai === 'tu_choi' ? 'loi' : 'tot'}`, text: m.ten_trang_thai }),
        ` bởi ${m.nguoi_xu_ly} lúc ${ngayGio(m.thoi_diem_xu_ly)}`));
      return muc;
    }
    const nut = (chu, lop, hanhDong, bao) => {
      const b = tao('button', { class: `nut ${lop} nho-gon`, type: 'button', text: chu });
      b.addEventListener('click', () => bamNut(b, async () => {
        try {
          await api(`/api/yeu_cau/${m.id}/${hanhDong}`, { method: 'POST' });
          thongBao(bao, 'tot');
        } finally { taiDanhSach(); }
      }));
      return b;
    };
    const hanh = tao('div', { class: 'hanh-dong' });
    if (['tin_cay_thap', 'nhap_ma'].includes(m.loai)) {
      hanh.append(nut('Mở cửa', 'thanh-cong', 'mo_cua', `Đã mở cửa cho ${m.ten_hien_thi}.`), nut('Từ chối', 'nguy', 'tu_choi', `Đã từ chối yêu cầu #${m.id}.`));
    } else {
      hanh.append(nut('Đã xử lý', 'phu', 'da_xu_ly', `Đã đánh dấu xử lý #${m.id}.`));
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
    moHop($('hop-dang-ky'));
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
        dongHop($('hop-dang-ky'));
        thongBao(`Đã đăng ký ${nv.ho_ten}. Vào trang quản trị để chụp thêm 4 góc.`, 'tot', 8);
        taiDanhSach();
      } catch (er) {
        loi.textContent = er.message;
        loi.classList.remove('an');
      }
    });
  }

  const TAB = ['cho_duyet', 'yeu_cau', 'da_xu_ly'];
  function chonTab(moi) {
    tab = moi;
    ctx.trangThai.tab = moi;
    for (const b of goc.querySelectorAll('[role="tab"]')) {
      const chon = b.dataset.tab === moi;
      b.setAttribute('aria-selected', String(chon));
      b.tabIndex = chon ? 0 : -1;
      if (chon) $('ds-nguoi-la').setAttribute('aria-labelledby', b.id);
    }
    $('ds-nguoi-la').replaceChildren(khungCho(3, 'cho-danh-sach'));
    taiDanhSach();
  }

  // ---------------- phương án dự phòng khi nhận diện thất bại ----------------
  $('nut-nhap-ma').addEventListener('click', () => {
    $('form-nhap-ma').reset();
    $('loi-nhap-ma').classList.add('an');
    moHop($('hop-nhap-ma'));
    $('o-ma-nv').focus();
  });
  $('form-nhap-ma').addEventListener('submit', async (e) => {
    e.preventDefault();
    const ma = $('o-ma-nv').value.trim();
    const loi = $('loi-nhap-ma');
    $('o-ma-nv').setAttribute('aria-invalid', String(!ma));
    if (!ma) { loi.textContent = 'Nhập mã nhân viên.'; loi.classList.remove('an'); return; }
    await bamNut($('nut-gui-ma'), async () => {
      try {
        const yc = await api('/api/cong/nhap_ma', { method: 'POST', json: { may: MA_MAY, ma_nv: ma } });
        dongHop($('hop-nhap-ma'));
        thongBao(`Đã gửi yêu cầu #${yc.id} cho bảo vệ. Vui lòng đợi bảo vệ xác nhận.`, 'tot', 8);
        lanChaoCuoi = Date.now();
        datChao('cho-bao-ve', 'Đã gửi yêu cầu cho bảo vệ', `Mã ${ma}: bảo vệ sẽ đối chiếu và mở cửa.`, null, ['Cửa đóng · chờ bảo vệ xác nhận', 'canh-bao']);
      } catch (er) {
        loi.textContent = er.message;
        loi.classList.remove('an');
      }
    });
  });
  $('nut-goi-bao-ve').addEventListener('click', (e) => bamNut(e.currentTarget, async () => {
    const yc = await api('/api/cong/goi_bao_ve', { method: 'POST', json: { may: MA_MAY } });
    lanChaoCuoi = Date.now();
    datChao('cho-bao-ve', 'Đã gọi bảo vệ', 'Bảo vệ sẽ tới hỗ trợ trong giây lát.', null, ['Cửa đóng · chờ bảo vệ', 'canh-bao']);
    return yc;
  }, { thanhCong: (yc) => `Đã báo bảo vệ (yêu cầu #${yc.id}).` }));

  // ---------------- gắn sự kiện ----------------
  $('dk-xung').replaceChildren(...DANH_XUNG.map((x) => tao('option', { value: x, text: x || '(không dùng)' })));
  $('form-dang-ky').addEventListener('submit', guiDangKy);
  goc.querySelectorAll('[data-dong]').forEach((n) => n.addEventListener('click', () => dongHop(n.closest('dialog'))));
  goc.querySelectorAll('[role="tab"]').forEach((b) => b.addEventListener('click', () => chonTab(b.dataset.tab)));
  goc.querySelector('.tab').addEventListener('keydown', (e) => {
    if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
    const sau = TAB[(TAB.indexOf(tab) + (e.key === 'ArrowRight' ? 1 : TAB.length - 1)) % TAB.length];
    chonTab(sau);
    goc.querySelector(`[data-tab="${sau}"]`).focus();
  });

  camera = new Camera($('khung-hinh'), { onTrangThai: trangThaiCamera, canhMacDinh: ctx.trangThai.canh || 'tong_hop' });
  huyBo.push(() => camera.dung());
  $('chon-canh').addEventListener('change', (e) => { ctx.trangThai.canh = e.target.value; camera.doiCanh(e.target.value); });
  $('nut-thu-webcam').addEventListener('click', () => moCamera(false));
  $('nut-dung-gia').addEventListener('click', () => moCamera(true));
  $('nut-mo-lai-camera').addEventListener('click', () => moCamera(camera.cheDo === 'gia'));

  const kn = ketNoiThoiGianThuc((sk) => {
    if (sk.loai === 'nguoi_la') {
      if (sk.du_lieu.trang_thai === 'cho_duyet' && sk.du_lieu.so_lan_thay === 1) thongBao(`Người lạ #${sk.du_lieu.id} vừa vào hàng chờ.`);
      taiSau();
    } else if (sk.loai === 'yeu_cau') {
      const y = sk.du_lieu;
      if (y.trang_thai === 'cho_xu_ly') thongBao(`${y.ten_loai}: ${y.noi_dung}`, y.la_canh_bao ? 'loi' : '', 10);
      taiSau();
    } else if (sk.loai === 'gia_mao') {
      thongBao(`Cảnh báo: phát hiện giả mạo (${sk.du_lieu.kieu}) ở cổng.`, 'loi', 8);
    } else if (sk.loai === 'khoi_phuc' || sk.loai === 'xin_chao') {
      taiSau(0);
    }
  }, (tt, giay) => {
    hienTrangThaiKetNoi($('ket-noi'), tt, giay);
    // Nhận diện tên cần máy chủ; khung bám mặt và camera vẫn chạy trong trình duyệt khi mất máy chủ
    if (tt === 'mat_ket_noi') hienMoHinh('mat_may_chu', 'Mất kết nối tới máy chủ: chưa nhận diện được tên. Khung bám mặt vẫn chạy.');
    if (tt === 'da_ket_noi') {
      kiemTraMoHinh();
      // bộ theo mặt chưa tải được (máy chủ tắt giữa lúc tải thư viện): tải lại khi có kết nối
      if (theoMatLoi) {
        theoMat.dung();
        theoMat.khoiDong();
        if (camera && camera.video) theoMat.gan(camera.video);
      }
    }
  });
  huyBo.push(() => kn.dong());
  const khiCoMang = () => kn.noiLaiNgay();
  addEventListener('online', khiCoMang);
  huyBo.push(() => removeEventListener('online', khiCoMang));

  chonTab(tab);
  moCamera(false);
  vongNhanDien();
  baoVet();

  return {
    tieuDe,
    huy() {
      daHuy = true;
      for (const h of huyBo) { try { h(); } catch (e) { /* tiếp tục dọn phần còn lại */ } }
      goc.querySelectorAll('dialog[open]').forEach((d) => d.close());
    },
  };
}
