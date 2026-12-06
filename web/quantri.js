let vai, trang, tenLoai = {}, tenHD = {}, tenDiem = {}, khanCap = false, socket;
const chinh = $('#chinh'), hop = $('#hop');
const LOAI_NGUOI = {nhan_vien: 'Cư dân', nha_thau: 'Nhân viên dịch vụ', khach: 'Khách'};
const TRANG_THAI = {dang_lam: 'Được phép', da_nghi: 'Đã chuyển đi', cam: 'Cấm vào'};
const homNay = () => new Date().toLocaleDateString('sv-SE');
const gio = s => s ? s.slice(11, 16) + ' ' + s.slice(8, 10) + '/' + s.slice(5, 7) : '';
const hoi = e => { if (e.ma === 401) batDau(); else bao(e.message, true); };
const lam = f => async (...a) => { try { await f(...a); } catch (e) { hoi(e); } };

// Nhớ sẵn dữ liệu đã tải để bấm tab là hiện ngay. Xóa khi có thay đổi (máy chủ báo, hoặc mình vừa sửa).
const nho = new Map(), goiThang = goi;
goi = async function (url, du, cach) {
  if (du !== undefined || cach) { nho.clear(); try { return await goiThang(url, du, cach); } finally { nho.clear(); } }
  if (!/^\/api\/(vu|tong_hop|tong_quan|ra_vao|nguoi|ve|cai_dat|xung_dot|thao_tac|mo_phong)/.test(url)) return goiThang(url);
  let m = nho.get(url);
  if (!m || Date.now() - m.luc > 20000) {
    m = {luc: Date.now(), kq: goiThang(url)};
    nho.set(url, m); m.kq.catch(() => nho.delete(url));
  }
  return structuredClone(await m.kq);
};
function taiTruoc() {
  const ds = ['/api/tong_hop', '/api/ve', '/api/ra_vao?ngay=' + homNay(), '/api/mo_phong'];
  if (vai === 'quanly') ds.push('/api/nguoi', '/api/tong_quan?ngay=' + homNay(), '/api/cai_dat', '/api/xung_dot');
  ds.forEach(u => goi(u).catch(() => {}));
}

const TRANG = {
  truc: {ten: 'Trực cổng', ve: veTruc},
  nguoi: {ten: 'Hồ sơ đã đăng ký', ve: veNguoi, ql: 1},
  ve: {ten: 'Vé khách QR', ve: veVeKhach},
  vao: {ten: 'Lượt vào', ve: veRaVao},
  baocao: {ten: 'Báo cáo', ve: veBaoCao, ql: 1},
  giaodien: {ten: 'Giao diện', ve: veGiaoDien, ql: 1},
  caidat: {ten: 'Hệ thống', ve: veCaiDat, ql: 1},
  mophong: {ten: 'Thử sự cố', ve: veMoPhong},
};
// 4 mục trên thanh menu, mỗi mục gồm một hoặc hai trang
const NHOM = [
  {i: 'chuong', ten: () => 'Trực cổng', cac: ['truc']},
  {i: 'nguoi', ten: () => vai === 'quanly' ? 'Cư dân và khách' : 'Vé khách', cac: ['nguoi', 've']},
  {i: 'cot', ten: () => 'Nhật ký', cac: ['vao', 'baocao', 'mophong']},
  {i: 'chinh', ten: () => 'Cài đặt', cac: ['giaodien', 'caidat']},
];
const duocXem = t => TRANG[t] && (vai === 'quanly' || !TRANG[t].ql);
const lanCuoi = {};
function veMenu() {
  const n = NHOM.findIndex(g => g.cac.includes(trang));
  document.querySelectorAll('#menu [data-n]').forEach((b, i) => { b.classList.toggle('chon', i === n); b.setAttribute('aria-current', i === n); });
  const cac = NHOM[n].cac.filter(duocXem);
  $(`#menu [data-n="${n}"]`).after($('#phu'));               // mục con nằm ngay dưới mục đang chọn
  $('#phu').innerHTML = cac.length > 1 ? cac.map(t => `<button data-t="${t}" class="${t === trang ? 'chon' : ''}">${TRANG[t].ten}</button>`).join('') : '';
}
const tieuDe = (ten, them = '') => `<div class="tieu_de"><h1>${ten}</h1>${them}</div>`;
const chuCai = ten => `<span class="hinh">${an(ten.trim().split(' ').pop()[0] || '?')}</span>`;

async function batDau() {
  dongHop(); socket?.close(); socket = null; const tb = $('#thong_bao'); if (tb) tb.hidden = true;
  const p = await goi('/api/phien');
  vai = p.vai;
  $('#khung_app').hidden = !vai; $('#man_vao').innerHTML = '';
  if (!vai) return veDangNhap(p.goi_y);
  nho.clear();
  $('#menu').innerHTML = NHOM.map((g, i) => { const khoa = !g.cac.some(duocXem); return `<button data-n="${i}"${khoa ? ' disabled class="khoa" title="Chỉ quản lý an ninh được mở"' : ''}>${bieu(g.i)}<span>${g.ten()}</span>${khoa ? bieu('khoa') : ''}</button>`; }).join('') + '<div id="phu" class="phu"></div>';
  $('#menu').onclick = e => { const b = e.target.closest('[data-n]'); if (b) { const cac = NHOM[b.dataset.n].cac.filter(duocXem); mo(lanCuoi[b.dataset.n] || cac[0]); } };
  $('#phu').onclick = e => { const t = e.target.dataset.t; if (t) mo(t); };
  $('#ten_vai').textContent = p.ten_vai;
  noiSocket();
  await mo(duocXem(location.hash.slice(1)) ? location.hash.slice(1) : 'truc');
  taiTruoc();
}

function veDangNhap(goiY) {
  $('#man_vao').innerHTML = `<div class="trang_vao">
    <div class="vao_trai"><a class="hieu" href="./"><b></b>Trợ lý trực cổng</a><h2>Biết ai đang ở cổng, ngay khi họ tới.</h2><p>Nhận diện cư dân và khách đã đăng ký rồi chào đúng tên.</p></div>
    <div class="vao_phai"><a href="./">Về trang chủ</a>
    <form class="o_vao"><div><h1>Đăng nhập</h1><p class="mo">Dành cho bảo vệ và quản lý an ninh</p></div>
    <label>Tên đăng nhập<input name="ten" required autofocus autocomplete="username"></label>
    <label>Mật khẩu<span class="o_mk"><input type="password" name="mat_khau" required autocomplete="current-password"><button type="button" id="hien_mk">Hiện</button></span></label>
    <button class="chinh to">Đăng nhập</button>
    ${goiY.length ? `<div class="goi_y"><span class="mo">Đăng nhập nhanh (chỉ hiện khi mật khẩu còn mặc định)</span><div class="hang">${goiY.map((g, i) => `<button type="button" data-g="${i}">${an(g.ten_vai)}</button>`).join('')}</div></div>` : ''}</form></div></div>`;
  const f = $('#man_vao form');
  f.onclick = e => { const g = goiY[e.target.dataset?.g]; if (g) { f.ten.value = g.ten; f.mat_khau.value = g.mat_khau; f.requestSubmit(); } };
  $('#hien_mk').onclick = () => { const a = f.mat_khau.type === 'password'; f.mat_khau.type = a ? 'text' : 'password'; $('#hien_mk').textContent = a ? 'Ẩn' : 'Hiện'; };
  f.onsubmit = lam(async e => {
    e.preventDefault();
    try { await goi('/api/dang_nhap', {ten: f.ten.value, mat_khau: f.mat_khau.value}); await batDau(); }
    catch (e) { bao(e.message, true); f.mat_khau.select(); }
  });
}

function datKetNoi(co) {
  $('#mat_kn').hidden = co;
  $('#ket_noi').className = 'nhan ' + (co ? 'n-thap' : 'n-cao');
  $('#ket_noi').textContent = co ? 'Đã kết nối' : 'Mất kết nối';
}

function noiSocket() {
  const s = socket = new WebSocket(`ws://${location.host}/ws`);
  let dau = true;
  s.onopen = () => { if (!$('#mat_kn').hidden) mo(trang); datKetNoi(true); };
  s.onmessage = lam(async () => {
    if (dau) { dau = false; return; }
    nho.clear();
    await capNhatDau();
    if (hop.open) return;
    if (trang === 'truc') await taiTongQuan();
    if (trang === 'vao') await veRaVao();
    taiTruoc();
  });
  s.onclose = () => {
    if (socket !== s) return;
    datKetNoi(false);
    const thu = async () => {
      if (socket !== s) return;
      try { const p = await goi('/api/phien'); p.vai ? noiSocket() : batDau(); }
      catch { setTimeout(thu, 3000); }                    // máy chủ vẫn tắt thì thử tiếp
    };
    setTimeout(thu, 2000);
  };
}

async function capNhatDau() {
  const r = await goi('/api/vu?trang_thai=cho');
  tenLoai = r.ten_loai; tenHD = r.ten_hanh_dong; tenDiem = r.ten_diem; khanCap = r.khan_cap;
  $('#khan').hidden = !khanCap;
  $('#nut_khan').innerHTML = bieu('bao') + `<span>${khanCap ? 'Tắt khẩn cấp' : 'Báo khẩn cấp'}</span>`;
}

$('#nut_khan').onclick = lam(async () => {
  if (!confirm(khanCap ? 'Tắt chế độ khẩn cấp?' : 'BẬT chế độ khẩn cấp? Màn hình cổng sẽ hiện hướng dẫn sơ tán.')) return;
  await goi('/api/khan_cap', {bat: !khanCap}); await capNhatDau(); await mo(trang);
});
$('#thoat').onclick = lam(async () => { await goi('/api/dang_xuat', {}); location.href = './'; });

let dangChuyen = Promise.resolve();
function mo(t) {
  if (!duocXem(t)) t = 'truc';
  return dangChuyen = dangChuyen.then(async () => {
    const khac = trang !== t;
    const ve = async () => {
      trang = t; lanCuoi[NHOM.findIndex(g => g.cac.includes(t))] = t; history.replaceState(null, '', '#' + t);
      veMenu();
      try { await capNhatDau(); await TRANG[t].ve(); if (khac) scrollTo(0, 0); } catch (e) { hoi(e); }
    };
    if (!khac || !document.startViewTransition) return ve();
    const c = document.startViewTransition(ve);
    c.ready.catch(() => {});                              // bấm nhanh thì hiệu ứng cũ bị bỏ qua, không phải lỗi
    await c.updateCallbackDone;
  });
}

/* ===== TRỰC CỔNG: camera, người vừa vào, việc cần xử lý trên cùng một trang ===== */
let henHinh, loc = 'cho';
async function veTruc() {
  chinh.innerHTML = `<div class="tieu_de"><div><h1>Trực cổng</h1><p id="tq_so" class="tom_tat"></p></div></div>
    <div id="bat_dau"></div>
    <div class="tren"><div id="cac_diem" class="cac_diem">${[1].map(so => `<div data-so="${so}"><div class="hang"><h2></h2><span class="tin_hieu nhan day">Đang kết nối</span></div>
      <div class="truc_tiep"><div class="khung_hinh" hidden><img alt="Hình tại điểm ra vào"><div class="khung_mat"></div></div><p>Camera chưa bật.<br><a href="cong.html" target="_blank">Mở màn hình cổng</a></p></div></div>`).join('')}</div>
    <section class="vua"><h2>Vừa vào</h2><div id="tq_vao"></div></section></div>
`;
  await taiTongQuan();
  clearTimeout(henHinh); taiHinh();
}

async function taiTongQuan() {
  const t = await goi('/api/tong_hop');
  if (!$('#tq_so')) return;
  $('#tq_so').innerHTML = `Hôm nay <b>${t.vao}</b> lượt vào. Đã đăng ký <b>${t.so_nguoi}</b> người.`;
  $('#bat_dau').innerHTML = t.so_nguoi ? '' : `<div class="bat_dau"><h2>Bắt đầu trong 3 bước</h2><ol>
    <li>${vai === 'quanly' ? '<button class="chinh" id="bd_dk">Đăng ký người đầu tiên</button>' : 'Nhờ quản lý đăng ký người đầu tiên'}</li><li><a class="nut" href="cong.html" target="_blank">Mở màn hình cổng</a></li><li>Đứng trước camera để được chào tên</li></ol></div>`;
  if ($('#bd_dk')) $('#bd_dk').onclick = lam(async () => { await mo('nguoi'); hopNguoi(); });
  $('#tq_vao').innerHTML = t.vua_vao.length ? t.vua_vao.slice(0, 6).map(v => `<div class="dong_sk">${chuCai(v.ho_ten)}<span><b>${an(v.ho_ten)}</b><span class="mo">${LOAI_NGUOI[v.loai_nguoi]}, ${an(t.ten_diem[v.diem])}</span></span><time>${v.thoi_gian.slice(11, 16)}</time></div>`).join('') : '<p class="mo">Hôm nay chưa có ai.</p>';
}

async function taiHinh() {
  if (trang !== 'truc' || !vai || !$('#cac_diem')) return;
  try {
    const ds = await goi('/api/truc_tiep');
    for (const h of ds) {
      const o = $(`#cac_diem [data-so="${h.so}"]`); if (!o) return;
      const tim = s => o.querySelector(s);
      tim('h2').textContent = h.ten;
      tim('.khung_hinh').hidden = !h.anh; tim('p').hidden = !!h.anh;
      if (h.anh) {                                      // khung bao đúng tỉ lệ hình để ô mặt không lệch
        const img = tim('img');
        img.onload = () => { const tl = img.naturalWidth / img.naturalHeight, k = tim('.khung_hinh'); k.style.aspectRatio = tl; k.classList.toggle('ngang', tl > 16 / 9); };
        img.src = h.anh;
      }
      const kh = tim('.khung_mat');                    // dùng lại các ô cũ để ô trượt mượt tới vị trí mới
      while (kh.children.length > h.mat.length) kh.lastChild.remove();
      h.mat.forEach((m, i) => {
        const [x, y, w, c] = m.khung.map(n => n * 100), o = kh.children[i] || kh.appendChild(document.createElement('div'));
        o.className = 'o_mat ' + m.trang_thai; o.style.cssText = `left:${x}%;top:${y}%;width:${w}%;height:${c}%`;
        if (o.dataset.chu !== (m.chu || '')) { o.dataset.chu = m.chu || ''; o.innerHTML = m.chu ? `<span>${an(m.chu)}</span>` : ''; }
      });
      tim('.tin_hieu').textContent = h.anh ? 'Đang có tín hiệu' : 'Không có tín hiệu';
      tim('.tin_hieu').className = 'tin_hieu nhan day ' + (h.anh ? 'n-thap' : '');
    }
  } catch (e) { return hoi(e); }
  clearTimeout(henHinh); henHinh = setTimeout(taiHinh, 200);
}

/* ===== VÉ KHÁCH ===== */
async function veVeKhach() {
  chinh.innerHTML = tieuDe('Vé khách QR') + `<div class="cot_doc"><form id="fv" class="the form_ve">
      <label>Họ tên khách<input name="ho_ten" required maxlength="80"></label><label>Căn hộ tiếp<input name="can_ho" required maxlength="80"></label>
      <label>Còn hiệu lực thêm (0 = hết hôm nay)<input name="so_ngay" type="number" min="0" max="30" value="0"></label><button class="chinh">Tạo vé</button></form>
    <p class="mo">Khách đưa mã QR vào camera cổng để được chào tên và mở cửa. Ai cầm mã cũng dùng được, hãy hủy vé khi không cần nữa.</p>
    <div id="ds_ve" class="the bang"></div></div>`;
  const tai = async () => {
    const ds = await goi('/api/ve'); if (!$('#ds_ve')) return;
    const tt = v => v.huy ? ['Đã hủy', ''] : v.het_han < homNay() ? ['Hết hạn', 'n-cao'] : ['Còn hiệu lực', 'n-thap'];
    $('#ds_ve').innerHTML = ds.length ? `<table><tr><th>Số vé</th><th>Khách</th><th>Căn hộ tiếp</th><th>Hết hạn</th><th>Tình trạng</th><th></th></tr>${ds.map(v => { const [chu, lop] = tt(v); return `<tr><td>${v.id}</td><td>${an(v.ho_ten)}</td><td>${an(v.can_ho)}</td><td>${v.het_han}</td><td><span class="nhan ${lop}">${chu}</span></td>
      <td class="phai">${chu === 'Còn hiệu lực' ? `<button data-xem="${v.id}">Xem mã QR</button> <button class="nguy" data-huy="${v.id}">Hủy</button>` : ''}</td></tr>`; }).join('')}</table>` : trongRong('ve', 'Chưa có vé khách nào', 'Điền tên khách và căn hộ ở trên rồi bấm “Tạo vé”. Khách đưa mã QR vào camera để vào cổng.', '<button class="chinh" data-dau>Tạo vé đầu tiên</button>');
  };
  const xemQR = id => {
    hop.className = '';
    hop.innerHTML = `<form><h2>Mã QR vé số ${id}</h2><img class="qr" src="/api/ve/${id}/qr" alt="Mã QR"><div class="hang"><a class="nut chinh" href="/api/ve/${id}/qr" download="ve-${id}.png">Tải ảnh</a><button type="button" data-dong>Đóng</button></div></form>`;
    hop.querySelector('[data-dong]').onclick = dongHop; hop.showModal();
  };
  $('#fv').onsubmit = lam(async e => { e.preventDefault(); const r = await goi('/api/ve', Object.fromEntries(new FormData(e.target))); e.target.reset(); await tai(); xemQR(r.id); });
  $('#ds_ve').onclick = lam(async e => {
    const {xem, huy, dau} = e.target.dataset;
    if (dau !== undefined) $('#fv [name=ho_ten]').focus();
    if (xem) xemQR(xem);
    if (huy && confirm('Hủy vé này?')) { await goi('/api/ve/' + huy, {}, 'DELETE'); await tai(); }
  });
  await tai();
}

let giuTamDung;
function dongHop() {
  tatCamera(hop.querySelector('video')); if (hop.open) hop.close(); hop.innerHTML = '';
  if (giuTamDung) { clearInterval(giuTamDung); giuTamDung = null; goi('/api/tam_dung', {bat: false}).catch(() => {}); }
}
hop.addEventListener('cancel', e => { e.preventDefault(); dongHop(); });

/* ===== LƯỢT VÀO ===== */
const locVao = {tim: '', diem: '', loai: ''};
async function veRaVao() {
  const ngay = $('#ngay')?.value || homNay(), ds = await goi('/api/ra_vao?ngay=' + ngay);
  if (trang !== 'vao') return;
  const chonO = (id, ten, cac) => `<select id="${id}" class="loc_o" aria-label="${ten}"><option value="">${ten}: tất cả</option>${Object.entries(cac).map(([k, t]) => `<option value="${k}">${an(t)}</option>`).join('')}</select>`;
  if (!$('#bang_vao')) {
    chinh.innerHTML = tieuDe('Lượt vào', `<span class="nhan n-lam" id="so_luot"></span><input type="date" id="ngay" class="day loc_o" value="${ngay}" aria-label="Ngày"><button id="tai_csv">Tải CSV</button>`) +
      `<div class="thanh_loc"><input id="tim_vao" class="loc_o" placeholder="Tìm theo tên" aria-label="Tìm theo tên">${chonO('loc_loai', 'Loại', LOAI_NGUOI)}</div><div class="the bang" id="bang_vao"></div>`;
    $('#tim_vao').value = locVao.tim; $('#loc_loai').value = locVao.loai;
  }
  const ve = () => {
    locVao.tim = $('#tim_vao').value; locVao.loai = $('#loc_loai').value;
    const t = locVao.tim.trim().toLowerCase();
    const loc = ds.filter(r => r.ho_ten.toLowerCase().includes(t) && (!locVao.loai || r.loai_nguoi === locVao.loai));
    $('#so_luot').textContent = `${loc.length} lượt`;
    $('#bang_vao').innerHTML = loc.length ? `<table><tr><th>Họ tên</th><th>Loại</th><th>Giờ vào</th></tr>${loc.map(r => `<tr><td><div class="hang">${chuCai(r.ho_ten)}<b>${an(r.ho_ten)}</b></div></td><td>${LOAI_NGUOI[r.loai_nguoi]}</td><td>${r.thoi_gian.slice(11, 19)}</td></tr>`).join('')}</table>`
      : ds.length ? '<div class="trong"><h2>Không có lượt nào khớp bộ lọc</h2></div>' : trongRong('vao', 'Chưa có ai vào trong ngày này', 'Khi cổng nhận ra cư dân hoặc khách, lượt vào sẽ được ghi ở đây.', '<a class="nut chinh" href="cong.html" target="_blank">Mở màn hình cổng</a>');
    $('#tai_csv').disabled = !loc.length;
    $('#tai_csv').onclick = () => taiCSV(`luot_vao_${ngay}.csv`, [['Họ tên', 'Loại', 'Thời điểm'], ...loc.map(r => [r.ho_ten, LOAI_NGUOI[r.loai_nguoi], r.thoi_gian.replace('T', ' ')])]);
  };
  $('#tim_vao').oninput = $('#loc_loai').onchange = ve;
  $('#ngay').onchange = lam(veRaVao);
  ve();
}
function taiCSV(ten, hang) {
  // ô bắt đầu bằng = + - @ bị Excel hiểu là công thức
  const o = x => { x = String(x ?? ''); if (/^[=+\-@]/.test(x)) x = "'" + x; return `"${x.replaceAll('"', '""')}"`; };
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob(['\ufeff' + hang.map(h => h.map(o).join(',')).join('\r\n')], {type: 'text/csv'}));
  a.download = ten; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

/* ===== NGƯỜI ĐĂNG KÝ ===== */
let dsNguoi = [];
async function veNguoi() {
  dsNguoi = await goi('/api/nguoi');
  if (trang !== 'nguoi') return;
  chinh.innerHTML = tieuDe('Hồ sơ đã đăng ký', `<input id="tim" class="day loc_o" placeholder="Tìm theo tên hoặc căn hộ" aria-label="Tìm người"><select id="loc_nguoi" class="loc_o" aria-label="Loại"><option value="">Loại: tất cả</option>${Object.entries(LOAI_NGUOI).map(([k, t]) => `<option value="${k}">${t}</option>`).join('')}</select><button class="chinh" id="them">${bieu('nguoi')}Đăng ký người</button>`) + '<div id="luoi"></div>';
  const ve = () => {
    const t = $('#tim').value.toLowerCase(), loai = $('#loc_nguoi').value, ds = dsNguoi.filter(n => `${n.ho_ten} ${n.phong_ban} ${n.don_vi}`.toLowerCase().includes(t) && (!loai || n.loai === loai));
    $('#luoi').innerHTML = ds.length ? `<div class="the bang"><table><tr><th>Ảnh</th><th>Họ tên</th><th>Mã</th><th>Loại</th><th>Đơn vị</th><th>Hạn ra vào</th><th>Số ảnh</th><th>Tình trạng</th></tr>${ds.map(n => `<tr data-id="${n.id}" tabindex="0"><td>${n.anh[0] ? `<img class="hinh" src="/api/anh/${n.anh[0].ma}" alt="">` : chuCai(n.ho_ten)}</td>
      <td>${an(n.ho_ten)}</td><td>${an(n.ma_nv)}</td><td>${LOAI_NGUOI[n.loai]}</td><td>${an(n.phong_ban || n.don_vi)}</td><td>${an(n.het_han)}</td><td>${n.anh.length}</td>
      <td><span class="nhan ${n.con_hieu_luc ? 'n-thap' : 'n-cao'}">${n.con_hieu_luc ? 'Được vào' : n.trang_thai !== 'dang_lam' ? TRANG_THAI[n.trang_thai] : 'Hết hạn'}</span></td></tr>`).join('')}</table></div>`
      : dsNguoi.length ? '<div class="trong"><h2>Không tìm thấy</h2><p class="mo">Thử tên khác.</p></div>'
      : trongRong('nguoi', 'Chưa có hồ sơ nào', 'Chụp vài ảnh khuôn mặt, sau đó cổng sẽ chào đúng tên.', '<button class="chinh" data-dau>Đăng ký người đầu tiên</button>');
  };
  $('#tim').oninput = $('#loc_nguoi').onchange = ve; ve();
  $('#them').onclick = () => hopNguoi();
  $('#luoi').onclick = e => { if (e.target.dataset.dau !== undefined) return hopNguoi(); const b = e.target.closest('[data-id]'); if (b) hopNguoi(dsNguoi.find(n => n.id === +b.dataset.id)); };
  $('#luoi').onkeydown = e => { if (e.key === 'Enter') $('#luoi').onclick(e); };
}

const GOI_Y = ['Nhìn thẳng', 'Hơi quay trái', 'Hơi quay phải', 'Hơi ngẩng', 'Cười tự nhiên'];
function hopNguoi(n) {
  const v = k => an(n?.[k] || ''), anhMoi = [];
  const chonO = (ten, ds, cu) => `<select name="${ten}">${Object.entries(ds).map(([k, t]) => `<option value="${k}" ${k === cu ? 'selected' : ''}>${t}</option>`).join('')}</select>`;
  const o = (k, ten, cho, them = '') => `<label data-cho="${cho}">${ten}<input name="${k}" value="${v(k)}" ${them}></label>`;
  hop.className = 'rong';
  hop.innerHTML = `<form><h2>${n ? 'Hồ sơ: ' + an(n.ho_ten) : 'Đăng ký người mới'}</h2><div class="dang_ky">
    <div class="cot_doc"><div class="may_anh"><video id="cam" class="guong" muted playsinline></video></div>
      <button type="button" id="chup" class="chinh to">${bieu('may')}<span id="chu_chup">Chụp</span></button>
      <div class="o_anh" id="o_anh"></div>
      <label>Hoặc chọn ảnh từ máy<input type="file" id="tep" accept="image/*" multiple></label></div>
    <div class="cot_doc"><div class="o_nhap">
      ${o('ho_ten', 'Họ tên', 'nhan_vien nha_thau khach', 'required')}<label>Loại${chonO('loai', LOAI_NGUOI, n?.loai)}</label>
      ${o('danh_xung', 'Xưng hô', 'nhan_vien nha_thau khach', 'placeholder="anh, chị, cô"')}
      ${o('ma_nv', 'Mã cư dân', 'nhan_vien', 'placeholder="Tự tạo nếu để trống"')}${o('phong_ban', 'Căn hộ', 'nhan_vien')}
      ${o('don_vi', 'Đơn vị', 'nha_thau khach')}${o('gap_ai', 'Căn hộ / người tiếp', 'khach nha_thau')}
      <label data-cho="nha_thau khach">Hạn ra vào<input type="date" name="het_han" value="${v('het_han')}"></label>
      ${n ? `<label>Tình trạng${chonO('trang_thai', TRANG_THAI, n.trang_thai)}</label>` : ''}</div>
      <label class="tich"><input type="checkbox" name="dong_y" ${n?.dong_y ? 'checked' : ''}>Người này đồng ý cho lưu khuôn mặt</label>
      <div class="hang"><button class="chinh to" id="luu">${n ? 'Lưu thay đổi' : 'Đăng ký'}</button><button type="button" data-dong class="to">Đóng</button>${n ? '<button type="button" class="nguy day" id="xoa">Xóa</button>' : ''}</div></div></div>${n ? '<div id="ls_nguoi" class="ls_nguoi"></div>' : ''}</form>`;
  const f = hop.querySelector('form');
  const theoLoai = () => f.querySelectorAll('[data-cho]').forEach(e => e.hidden = !e.dataset.cho.includes(f.loai.value));
  f.loai.onchange = theoLoai; theoLoai();
  const veAnh = () => {
    const cu = (n?.anh || []).map(a => `<img src="/api/anh/${a.ma}" alt="Ảnh đã lưu">`);
    const moi = anhMoi.map(a => `<img src="${a}" alt="Ảnh mới">`);
    const trong = Array.from({length: Math.max(0, 5 - cu.length - moi.length)}, (_, i) => `<span>${cu.length + moi.length + i + 1}</span>`);
    $('#o_anh').innerHTML = [...cu, ...moi, ...trong].join('');
    $('#chu_chup').textContent = anhMoi.length < 5 ? `Chụp: ${GOI_Y[anhMoi.length]}` : 'Chụp thêm';
  };
  veAnh();
  $('#chup').onclick = () => { const k = chup($('#cam')); if (!k) return bao('Camera chưa sẵn sàng', true); if (anhMoi.length < 8) { anhMoi.push(k.anh); veAnh(); } };
  $('#tep').onchange = lam(async e => {
    for (const t of [...e.target.files].slice(0, 8 - anhMoi.length)) {
      const b = await createImageBitmap(t), c = document.createElement('canvas'), tl = Math.min(1, 1280 / Math.max(b.width, b.height));
      c.width = b.width * tl; c.height = b.height * tl; c.getContext('2d').drawImage(b, 0, 0, c.width, c.height);
      anhMoi.push(c.toDataURL('image/jpeg', .92));
    }
    veAnh();
  });
  hop.querySelector('[data-dong]').onclick = () => { dongHop(); lam(veNguoi)(); };
  if (n) $('#xoa').onclick = lam(async () => { if (confirm(`Xóa ${n.ho_ten} và toàn bộ ảnh?`)) { await goi('/api/nguoi/' + n.id, {}, 'DELETE'); dongHop(); await veNguoi(); } });
  f.onsubmit = async e => {
    e.preventDefault();
    const d = Object.fromEntries(new FormData(f)); d.dong_y = !!d.dong_y;
    if (d.loai === 'nhan_vien' && !d.ma_nv.trim()) d.ma_nv = 'CD' + Date.now().toString().slice(-6);
    if (!n && !anhMoi.length) return bao('Chụp ít nhất 1 ảnh khuôn mặt', true);
    $('#luu').disabled = true; $('#luu').textContent = 'Đang xử lý ảnh…';
    try {
      let bo = [];
      if (!n) bo = (await goi('/api/nguoi', {ho_so: d, anh: anhMoi})).bo_qua;
      else {
        await goi('/api/nguoi/' + n.id, d, 'PUT');
        if (anhMoi.length) bo = (await goi(`/api/nguoi/${n.id}/anh`, {anh: anhMoi})).bo_qua;
      }
      dongHop(); await veNguoi(); bao(bo.length ? 'Đã lưu. ' + bo.join('; ') : `Đã lưu ${d.ho_ten}`);
    } catch (e) { hoi(e); if ($('#luu')) { $('#luu').disabled = false; $('#luu').textContent = n ? 'Lưu thay đổi' : 'Đăng ký'; } }
  };
  hop.showModal();
  if (n) lam(async () => {
    const l = await goi(`/api/nguoi/${n.id}/lich_su`);
    if (!$('#ls_nguoi')) return;
    $('#ls_nguoi').innerHTML = `<div><h3>Lượt vào gần đây</h3>${l.vao.length ? `<table>${l.vao.map(r => `<tr><td>${gio(r.thoi_gian)}</td><td class="mo">${an(tenDiem[r.diem])}</td></tr>`).join('')}</table>` : '<p class="mo">Chưa có lượt vào.</p>'}</div>`;
  })();
  // tạm dừng cổng để không báo "người lạ" cho người đang đăng ký
  const dung = () => goi('/api/tam_dung', {bat: true}).catch(() => {});
  dung(); giuTamDung = setInterval(dung, 30000);
  moCamera($('#cam')).then(() => { if (!hop.open) tatCamera(hop.querySelector('video')); }).catch(() => bao('Không mở được camera, bạn vẫn có thể chọn ảnh từ máy.', true));
}

/* ===== BÁO CÁO ===== */
async function veBaoCao() {
  const ngay = $('#ngay')?.value || homNay();
  const [t, nk] = await Promise.all([goi('/api/tong_quan?ngay=' + ngay), goi('/api/thao_tac')]);
  if (trang !== 'baocao') return;
  const the = (ten, so, ghi = '') => `<div class="the"><h3>${ten}</h3><div class="so">${so}</div><div class="mo">${ghi}</div></div>`;
  const max = Math.max(1, ...t.theo_gio);
  chinh.innerHTML = tieuDe('Báo cáo', `<input type="date" id="ngay" class="day" value="${ngay}" style="width:auto"><a class="nut" href="/api/xuat_csv?ngay=${ngay}">Tải CSV</a><button id="viet" class="chinh">${bieu('tro')}Viết báo cáo ca</button>`) + `
    <div class="cot_doc"><div class="the" id="o_bc" hidden><pre id="bc"></pre></div>
    <div class="so_lieu">${the('Lượt vào hợp lệ', t.luot_vao, t.so_nguoi_vao + ' người')}${the('Tới lời chào', t.ms_chao == null ? '—' : (t.ms_chao / 1000).toFixed(1) + ' s', 'trung bình')}${the('Xử lý một khung', t.ms_khung == null ? '—' : t.ms_khung + ' ms', 'trung bình')}</div>
    <div class="the"><div class="hang"><h2>7 ngày gần đây</h2><span class="nhan n-lam day">Lượt vào</span></div><div id="bc_ngay" class="bieu_ngay"></div></div>
    <div class="the"><h2>Lượt vào theo giờ</h2><div class="cot">${t.theo_gio.map((s, i) => `<div data-s="${s}" title="${i} giờ: ${s} lượt" style="height:${s / max * 100}%"></div>`).join('')}</div><div class="truc_gio"><span>0 giờ</span><span>6 giờ</span><span>12 giờ</span><span>18 giờ</span><span>23 giờ</span></div></div>
    <div class="the bang"><h2>Lịch sử thao tác</h2><table>${nk.map(r => `<tr><td class="mo">${gio(r.thoi_gian)}</td><td>${r.ai === 'quanly' ? 'Quản lý' : r.ai === 'baove' ? 'Bảo vệ' : 'Hệ thống'}</td><td>${an(r.viec)}</td></tr>`).join('')}</table></div></div>`;
  goi('/api/tong_hop').then(h => {
    if (!$('#bc_ngay')) return;
    const max = Math.max(1, ...h.theo_ngay.map(d => d.vao)), cot = (so, lop) => `<i class="${lop}" style="height:${so / max * 100}%" title="${so}"></i>`;
    $('#bc_ngay').innerHTML = h.theo_ngay.map(d => `<div><div class="cap">${cot(d.vao, '')}</div><span>${d.ngay.slice(8)}/${d.ngay.slice(5, 7)}</span><span class="mo">${d.vao}</span></div>`).join('');
  }).catch(hoi);
  $('#ngay').onchange = lam(veBaoCao);
  $('#viet').onclick = lam(async () => { $('#o_bc').hidden = false; $('#bc').textContent = 'Đang viết…'; $('#bc').textContent = (await goi('/api/bao_cao?ngay=' + ngay)).chu; });
}

/* ===== MÔ PHỎNG ===== */
// sơ đồ mặt bằng của một điểm ra vào ở một bước mô phỏng
function soDo(b, diem, ten) {
  const s = b.cam_bien, mo = b.khoa === 'mở', chay = b.canh_bao.includes('chay'), pha = b.canh_bao.includes('pha_cua');
  const nguoi = Array.from({length: s.nguoi}, (_, i) => `<g transform="translate(${70 + i * 46},150)" fill="#393939"><rect x="6" y="0" width="16" height="16"/><rect y="20" width="28" height="34"/></g>`).join('');
  const bien = (x, t, bat, mau) => `<g transform="translate(${x},244)"><rect width="10" height="10" fill="${bat ? mau : '#c6c6c6'}"/><text x="16" y="9">${t}</text></g>`;
  return `<h2>${an(ten)}</h2><svg viewBox="0 0 440 262" role="img" aria-label="Sơ đồ: cửa ${b.khoa}, đèn ${b.den}%, ${s.nguoi} người">
    <rect width="440" height="226" fill="${s.dem ? '#8fa0bf' : '#e6edf8'}"/>
    <path d="M120 40 L40 226 H400 L320 40 Z" fill="#fddc69" opacity="${b.den / 100 * .55}"/>
    <rect x="195" y="14" width="50" height="14" fill="${b.den ? '#f1c21b' : '#8d8d8d'}"/>
    <rect x="0" y="92" width="170" height="16" fill="#6f6f6f"/><rect x="270" y="92" width="170" height="16" fill="#6f6f6f"/>
    <rect x="170" y="92" width="100" height="16" fill="${mo ? '#198038' : pha ? '#da1e28' : '#161616'}" transform="${mo || s.tiep_xuc_mo ? 'rotate(58 170 100)' : ''}"/>
    ${chay || s.khoi ? [300, 336, 372].map((x, i) => `<rect x="${x}" y="${128 - i * 16}" width="30" height="30" fill="#a8a8a8" opacity="${chay ? .9 : .5}"/>`).join('') : ''}
    ${chay ? '<rect x="2" y="2" width="436" height="222" fill="none" stroke="#da1e28" stroke-width="4"/>' : ''}
    ${nguoi}
    ${bien(0, 'Khói', s.khoi, '#da1e28')}${bien(84, 'Điện lưới', s.dien, '#198038')}${bien(196, 'Cửa bị mở', s.tiep_xuc_mo, pha ? '#da1e28' : '#198038')}${bien(318, 'Kết nối', s.ket_noi, '#198038')}
  </svg>`;
}
let henMP;
async function veMoPhong() {
  const c = await goi('/api/mo_phong');
  if (trang !== 'mophong') return;
  const ts = {dien: 'Tiết kiệm điện', tien_nghi: 'Tiện nghi', an_toan: 'An toàn'};
  chinh.innerHTML = tieuDe('Thử sự cố') + `<div class="cot_doc"><p class="mo">Bản sao số của cổng để thử sự cố. Không điều khiển cửa thật. Mỗi bước là 10 giây.</p>
    <form id="fmp" class="the form_mp"><label>Kịch bản<select name="kich_ban">${Object.entries(c.kich_ban).map(([k, t]) => `<option value="${k}">${an(t)}</option>`).join('')}</select></label>
    ${Object.entries(ts).map(([k, t]) => `<label>Trọng số ${t.toLowerCase()}: <output>${c.trong_so[k]}</output><input type="range" name="${k}" min="0" max="10" value="${c.trong_so[k]}"></label>`).join('')}<button class="chinh">Chạy</button></form>
    <div id="mp"></div></div>`;
  const f = $('#fmp');
  f.oninput = e => { if (e.target.type === 'range') e.target.previousElementSibling.value = e.target.value; };
  f.onsubmit = lam(async e => {
    e.preventDefault(); clearInterval(henMP);
    const d = Object.fromEntries(new FormData(f)), ma = d.kich_ban; delete d.kich_ban;
    const r = await goi('/api/mo_phong', {kich_ban: ma, trong_so: d});
    $('#mp').innerHTML = `<div class="cot_doc"><div class="the dieu_khien"><button type="button" id="mp_chay">Tạm dừng</button><input type="range" id="mp_buoc" min="1" max="${r.buoc.length}" value="1" aria-label="Bước"><span id="mp_so" class="mo"></span></div>
      <div class="mp_hai"><div class="the" id="so_do"></div><div id="mp_nay" class="so_lieu"></div></div>
      <div class="the bang"><table><tr><th>Giây</th><th>Cảm biến</th><th>Cửa</th><th>Luật quyết định</th><th>Đèn</th><th>Xung đột, cảnh báo</th></tr><tbody id="mp_dong"></tbody></table></div></div>`;
    const cb = s => [s.dem ? 'đêm' : 'ngày', `${s.nguoi} người`, s.khoi && 'có khói', !s.dien && 'mất điện', s.tiep_xuc_mo && 'cửa bị mở', s.duoc_phep && 'người hợp lệ', !s.ket_noi && 'mất kết nối'].filter(Boolean).join(', ');
    const the = (ten, so, ghi) => `<div class="the"><h3>${ten}</h3><div class="so">${so}</div><div class="mo">${an(ghi)}</div></div>`;
    const dong = b => `<tr><td>${b.giay}</td><td>${cb(b.cam_bien)}</td><td>${b.khoa}</td><td>${an(b.luat)}</td><td>${b.den}%</td>
        <td>${b.canh_bao_moi.map(x => `<span class="nhan n-cao">${an(c.ten_loai[x])}</span> `).join('')}${[...b.xung_dot, ...b.ghi_chu].map(x => `<div class="mo">${an(x)}</div>`).join('')}</td></tr>`;
    let i = 0;
    const den = n => {                       // hiện trạng thái ở bước n (từ 1)
      if (!$('#mp_dong')) return dung();
      i = n; const b = r.buoc[n - 1];
      $('#mp_buoc').value = n; $('#mp_so').textContent = `Bước ${n}/${r.buoc.length}, giây ${b.giay}`;
      $('#so_do').innerHTML = soDo(b, r.diem, c.ten_diem[r.diem]);
      $('#mp_nay').innerHTML = the('Cửa', b.khoa === 'mở' ? 'Mở khóa' : 'Khóa', b.luat) + the('Đèn', b.den + '%', 'mức có tổng chi phí thấp nhất') +
        the('Chi phí theo mức đèn', '', Object.entries(b.chi_phi).map(([m, v]) => `${m}%: ${v}`).join(', ')) + the('Cảm biến', '', cb(b.cam_bien));
      $('#mp_dong').innerHTML = r.buoc.slice(0, n).map(dong).join('');
    };
    const dung = () => { clearInterval(henMP); henMP = null; if ($('#mp_chay')) $('#mp_chay').textContent = i >= r.buoc.length ? 'Chạy lại' : 'Chạy tiếp'; };
    const phat = () => { clearInterval(henMP); $('#mp_chay').textContent = 'Tạm dừng'; henMP = setInterval(() => { den(i + 1); if (i >= r.buoc.length) dung(); }, 1100); };
    $('#mp_chay').onclick = () => { if (henMP) return dung(); if (i >= r.buoc.length) den(1); phat(); };
    $('#mp_buoc').oninput = e => { const n = +e.target.value; den(n); dung(); };
    den(1); phat();
  });
}

/* ===== CÀI ĐẶT ===== */
function veGiaoDien() {
  const nhom = (ten, khoa, cac) => `<fieldset class="chon_gd"><legend>${ten}</legend><div>${cac.map(([v, chu]) => `<label><input type="radio" name="${khoa}" value="${v}" ${GD[khoa] === v ? 'checked' : ''}><i class="mau_${v}"></i><span>${chu}</span></label>`).join('')}</div></fieldset>`;
  chinh.innerHTML = tieuDe('Giao diện') + `<form id="fgd">
    ${nhom('Ngôn ngữ', 'ngon_ngu', [['vi', 'Tiếng Việt'], ['en', 'English']])}
    ${nhom('Chế độ', 'che_do', [['sang', 'Sáng'], ['toi', 'Tối'], ['trung', 'Trung tính']])}
    ${nhom('Màu chủ đạo', 'mau', [['vang', 'Vàng biển báo'], ['xanh', 'Xanh dương'], ['la', 'Xanh lá'], ['cam', 'Cam']])}
    <p class="mo">Lựa chọn được lưu trên trình duyệt này, áp dụng cho mọi trang.</p></form>`;
  $('#fgd').onchange = e => {
    datGiaoDien(e.target.name, e.target.value);
    if (e.target.name === 'ngon_ngu') location.reload();      // dựng lại cả trang bằng ngôn ngữ mới
  };
}
async function veCaiDat() {
  const [c, xd] = await Promise.all([goi('/api/cai_dat'), goi('/api/xung_dot')]);
  if (trang !== 'caidat') return;
  const so = (k, ten, step = 1) => `<label>${ten}<input type="number" step="${step}" name="${k}" value="${c[k]}"></label>`;
  const bat = (k, ten) => `<label class="tich"><input type="checkbox" name="${k}" ${c[k] ? 'checked' : ''}>${ten}</label>`;
  chinh.innerHTML = tieuDe('Cài đặt hệ thống') + `<div class="hai"><div class="cot_doc">
    <div class="the"><h2>Kiểm tra xung đột</h2>${xd.length ? xd.map(x => `<p style="margin-top:8px"><span class="nhan n-vua">Cần xem</span> ${an(x)}</p>`).join('') : '<p style="margin-top:8px"><span class="nhan n-thap">Không có xung đột</span></p>'}</div>
    <form id="fm" class="the cot_doc"><h2>Đổi mật khẩu</h2><div class="o_nhap"><label>Tài khoản<select name="ten"><option value="admin">admin (Quản lý)</option><option value="baove">baove (Bảo vệ)</option></select></label>
      <label>Mật khẩu mới<input type="password" name="mat_khau" minlength="6" required autocomplete="new-password"></label></div><button>Đổi mật khẩu</button></form>
    <div class="the"><h2>Quyền riêng tư</h2><p class="mo">Ảnh và vector khuôn mặt được mã hóa trên đĩa. Chỉ lưu người đã đồng ý đăng ký, không lưu ảnh người lạ.</p><button class="nguy" id="xoa_anh" style="margin-top:12px">Xóa ảnh người lạ đã lưu trước đây</button></div></div>
    <form id="f" class="the cot_doc"><h2>Hệ thống</h2><label>Tên cổng<input name="ten_nha_may" value="${an(c.ten_nha_may)}"></label>
    ${bat('lam_mo_truc_tiep', 'Làm mờ mặt người không cần xử lý trên hình trực tiếp')}
    ${bat('chong_gia_mao', 'Chống giả mạo bằng ảnh')}${bat('giong_noi', 'Đọc lời chào bằng giọng nói')}
    <h2>Độ chắc chắn khi nhận diện</h2><div class="o_nhap">${so('so_khung', 'Số khung hình trước khi kết luận')}${so('vung_nghi_ngo', 'Vùng chưa chắc trên ngưỡng', .01)}</div>
    <h2>AI ngôn ngữ (không bắt buộc)</h2><p class="mo">API kiểu OpenAI, dùng để viết nhận xét trong báo cáo ca. Để trống thì không dùng. Chỉ số liệu báo cáo được gửi đi.</p>
    <label>Địa chỉ API<input name="llm_url" value="${an(c.llm_url)}" placeholder="https://…/v1"></label><label>Tên model<input name="llm_model" value="${an(c.llm_model)}"></label>
    <label>Khóa API ${c.llm_co_khoa ? '(đã lưu; để trống để giữ, gõ - để xóa)' : ''}<input type="password" name="llm_khoa" autocomplete="new-password"></label>
    <button class="chinh to">Lưu cài đặt</button></form></div>`;
  $('#f').onsubmit = lam(async e => {
    e.preventDefault();
    const d = Object.fromEntries(new FormData(e.target));
    for (const k of ['chong_gia_mao', 'giong_noi', 'lam_mo_truc_tiep']) d[k] = !!d[k];
    await goi('/api/cai_dat', d, 'PUT'); await veCaiDat(); bao('Đã lưu cài đặt');
  });
  $('#fm').onsubmit = lam(async e => {
    e.preventDefault();
    await goi('/api/mat_khau', Object.fromEntries(new FormData(e.target))); e.target.reset(); bao('Đã đổi mật khẩu');
  });
  $('#xoa_anh').onclick = lam(async () => { if (confirm('Xóa toàn bộ ảnh người lạ đã lưu trước đây?')) { await goi('/api/xoa_anh_su_kien', {}); bao('Đã xóa ảnh'); }; });
}

veBieu();
batDau().catch(hoi);
