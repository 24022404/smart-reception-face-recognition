const video = $('#video'), ve = $('#ve');
const DIEM = 1;
let dungVideo = false, lanChay = 0;
let chay = false, cauHinh = {}, daNoi = new Map(), giuDen = 0;
const vuaVao = [];
veBieu();
function datCua(mo) { $('#cua').textContent = mo ? 'Cửa đang mở' : 'Cửa đang đóng'; $('#cua').classList.toggle('mo_cua', mo); }

async function docCauHinh() {
  try {
    cauHinh = await goi('/api/cong?diem=' + DIEM);
    datCua(cauHinh.cua_mo);
    document.title = cauHinh.ten;
    $('#ten').textContent = cauHinh.ten;
    $('#khan').hidden = !cauHinh.khan_cap;
    if (cauHinh.tam_dung) datThe('', 'Tạm dừng', 'Quản lý đang đăng ký người mới');
    else if (!cauHinh.san_sang) datThe('', 'Đang khởi động', 'Model đang được nạp');
  } catch { datThe('cho', 'Mất kết nối', 'Kiểm tra cửa sổ đang chạy hệ thống'); }
}
setInterval(docCauHinh, 2000); docCauHinh();
function dongHo() {
  const d = new Date();
  $('#gio').textContent = d.toLocaleTimeString(MA_VUNG);
  $('#ngay').textContent = d.toLocaleDateString(MA_VUNG, {weekday: 'long', day: 'numeric', month: 'long'});
}
setInterval(dongHo, 1000); dongHo();

function noi(chu) {
  if (!cauHinh.giong_noi || !window.speechSynthesis) return;
  const u = new SpeechSynthesisUtterance(dich(chu));
  u.lang = MA_VUNG;
  const g = speechSynthesis.getVoices().find(v => v.lang.startsWith(GD.ngon_ngu));
  if (g) u.voice = g;
  speechSynthesis.speak(u);
}

function datThe(kieu, lon, phu) {
  if ($('#the').className !== 'the_chao ' + kieu) $('#the').className = 'the_chao ' + kieu;   // chỉ chạy hiệu ứng khi đổi trạng thái
  $('#lon').textContent = lon; $('#phu').textContent = phu;
}

// Ô vuông bám mặt: máy chủ chỉ trả vị trí vài chục ms một lần và luôn trễ một chút,
// nên ta đoán chỗ mặt đang ở NGAY BÂY GIỜ từ tốc độ di chuyển của hai lần trả lời gần nhất.
let dichKhung = [], rongVe = 1, caoVe = 1, viTri = new Map(), cu = new Map(), luc = performance.now();
function veKhung(ds, rong, cao, tc = performance.now()) {
  const moi = new Map();
  for (const m of ds) {
    const t = cu.get(m.ma); let v = [0, 0, 0, 0];
    if (t && tc > t.tc) {
      const dt = tc - t.tc; v = m.box.map((b, i) => (b - t.box[i]) / dt);
      if (t.v) v = v.map((x, i) => (x + t.v[i]) / 2);       // làm mượt tốc độ để khỏi giật
    }
    m._v = v; m._tc = tc; moi.set(m.ma, {box: m.box, tc, v});
  }
  cu = moi; dichKhung = ds; rongVe = rong; caoVe = cao; if (!ds.length) viTri.clear();
}
function hoatHoa(bay_gio) {
  const k = 1 - Math.exp(-(bay_gio - luc) / 20); luc = bay_gio;
  if (ve.width !== rongVe || ve.height !== caoVe) { ve.width = rongVe; ve.height = caoVe; }
  const g = ve.getContext('2d');
  g.clearRect(0, 0, ve.width, ve.height); g.lineWidth = 3;
  const con = new Set();
  for (const m of dichKhung) {
    con.add(m.ma);
    const tre = Math.min(bay_gio - m._tc, 250), dich = m.box.map((b, i) => b + m._v[i] * tre);
    const p = viTri.get(m.ma);
    if (!p) viTri.set(m.ma, [...dich]); else for (let i = 0; i < 4; i++) p[i] += (dich[i] - p[i]) * k;
    const [x0, y, w, h] = viTri.get(m.ma), x = dungVideo ? x0 : rongVe - x0 - w, d = w * .22;     // camera hiển thị kiểu soi gương
    g.strokeStyle = m.trang_thai === 'chao' ? '#35d39a' : m.trang_thai === 'cho' ? '#ff7a45' : '#f2bd00';
    g.beginPath();
    for (const [px, py, dx, dy] of [[x, y, 1, 1], [x + w, y, -1, 1], [x, y + h, 1, -1], [x + w, y + h, -1, -1]]) {
      g.moveTo(px + dx * d, py); g.lineTo(px, py); g.lineTo(px, py + dy * d);
    }
    g.stroke();
  }
  for (const ma of viTri.keys()) if (!con.has(ma)) viTri.delete(ma);
  requestAnimationFrame(hoatHoa);
}
requestAnimationFrame(hoatHoa);

function hien(ds) {
  const gio = Date.now();
  const chao = ds.filter(m => m.trang_thai === 'chao'), cho = ds.find(m => m.trang_thai === 'cho');
  for (const m of chao) {
    if (gio - (daNoi.get(m.ten) || 0) > 60000) {
      noi(m.chu);
      if (!m.chu.startsWith('Bảo vệ')) {
        vuaVao.unshift({ten: m.ten, phu: m.phu, gio: new Date().toLocaleTimeString(MA_VUNG, {hour: '2-digit', minute: '2-digit'})});
        vuaVao.length = Math.min(vuaVao.length, 4);
        $('#vua_vao').innerHTML = vuaVao.map(n => `<div class="dong_nguoi"><span class="hinh">${an(n.ten.trim().split(' ').pop()[0])}</span><div><b>${an(n.ten)}</b><div class="mo">${an(n.phu)}</div></div><span class="day mo">${n.gio}</span></div>`).join('');
      }
    }
    daNoi.set(m.ten, gio);
  }
  if (cho && gio - (daNoi.get('_cho') || 0) > 15000) { noi(cho.chu); daNoi.set('_cho', gio); }
  if (cho) { datThe('cho', cho.chu, chao.length ? chao.map(m => m.chu).join(', ') : 'Vui lòng liên hệ bảo vệ'); giuDen = gio + 1500; }
  else if (chao.length) { datThe('chao', chao.map(m => m.chu).join(', '), chao.map(m => m.phu).filter(Boolean).join(', ') || 'Chúc bạn một ngày tốt lành'); giuDen = gio + 2500; }
  else if (gio > giuDen) {
    if (ds.length) datThe('', 'Đang nhận diện', ds[0].chu);
    else datThe('', 'Xin mời vào cổng', cauHinh.so_nguoi ? 'Nhìn thẳng vào camera' : 'Chưa có ai đăng ký. Đăng nhập quản lý để thêm người.');
  }
}

// Gửi liên tục, tối đa 2 khung đang bay cùng lúc (không chờ khung trước về mới gửi khung sau)
let dangBay = 0, soThu = 0, thuCuoi = 0;
async function guiMot(lan) {
  const k = chup(video, 960, .8); if (!k) return;
  const tc = performance.now(), thu = ++soThu; dangBay++;
  try {
    const r = await goi('/api/cong/khung', {anh: k.anh, diem: DIEM});
    if (!chay || lan !== lanChay || thu < thuCuoi) return;      // trả lời đến muộn, đã có bản mới hơn
    thuCuoi = thu;
    if (!r.tam_dung) datCua(r.cua_mo);
    veKhung(r.mat, k.rong, k.cao, tc);
    $('.khung').classList.toggle('dang_quet', r.mat.some(m => m.trang_thai === 'quet'));
    if (!r.tam_dung) hien(r.mat);
    if (r.ve) {                                   // vừa đưa mã QR vé khách vào camera
      datThe(r.ve.hop_le ? 'chao' : 'cho', r.ve.chu, r.ve.hop_le ? 'Khách có vé' : '');
      if (Date.now() - (daNoi.get(r.ve.chu) || 0) > 60000) noi(r.ve.chu);
      daNoi.set(r.ve.chu, Date.now()); giuDen = Date.now() + 2500;
    }
  } catch (e) { datThe('cho', 'Có lỗi', e.message); }
  finally { dangBay--; }
}
async function vong() {
  const lan = ++lanChay; dangBay = 0;
  while (chay && lan === lanChay) {
    if (cauHinh.san_sang && !cauHinh.tam_dung) { if (dangBay < 2) guiMot(lan); }
    else veKhung([], 1, 1);
    await new Promise(r => setTimeout(r, 30));
  }
}

function dungNguon() {
  chay = false; lanChay++; tatCamera(video); video.removeAttribute('src'); video.load(); veKhung([], 1, 1);
}
function manTat(chu) {
  dungNguon(); $('.khung').classList.remove('dang_quet');
  $('#giua').hidden = false; $('#giua h2').textContent = chu; $('#bat').hidden = false; $('#tat').hidden = true;
}
function batDauGui() { chay = true; $('#giua').hidden = true; $('#tat').hidden = false; vong(); }

async function batCamera() {
  if (chay) return;
  dungVideo = false; video.classList.add('guong'); $('#ve_camera').hidden = true;
  try {
    await moCamera(video);
    if (dungVideo) return;                 // trong lúc chờ quyền, người dùng đã chọn video
    // rút camera / thu hồi quyền: ngừng gửi hình -> máy chủ tự báo bảo vệ
    video.srcObject.getVideoTracks()[0].onended = () => manTat('Mất tín hiệu camera');
    batDauGui();
  } catch (e) { manTat('Chưa mở được camera'); bao('Hãy cho phép dùng camera rồi bấm Bật camera. ' + e.message, true); }
}
// điểm ra vào không có camera thật: phát một đoạn video quay sẵn làm nguồn hình
$('#tep_video').onchange = async e => {
  const tep = e.target.files[0]; if (!tep) return;
  dungNguon(); dungVideo = true; video.classList.remove('guong');
  video.src = URL.createObjectURL(tep); video.loop = true;
  try { await video.play(); batDauGui(); $('#ve_camera').hidden = false; }
  catch { manTat('Không phát được video này'); }
  e.target.value = '';
};
$('#ve_camera').onclick = () => { dungNguon(); batCamera(); };
$('#bat').onclick = batCamera;
$('#tat').onclick = async () => { manTat('Camera đã tắt'); datThe('', 'Cổng tạm đóng', ''); await goi('/api/cong/dung?diem=' + DIEM, {}).catch(() => {}); };
addEventListener('pagehide', () => { if (chay) navigator.sendBeacon('/api/cong/dung?diem=' + DIEM); });   // chủ động rời trang
// Trình duyệt chỉ cho đọc thành tiếng sau khi người dùng bấm vào trang ít nhất 1 lần
$('#tieng').hidden = !window.speechSynthesis || !!navigator.userActivation?.hasBeenActive;
document.addEventListener('click', () => { if (window.speechSynthesis) { speechSynthesis.speak(new SpeechSynthesisUtterance('')); $('#tieng').hidden = true; } }, {once: true});
batCamera();
