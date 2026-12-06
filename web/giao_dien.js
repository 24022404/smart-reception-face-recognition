// Lựa chọn giao diện (ngôn ngữ, chế độ, màu), lưu trên trình duyệt. Nạp trước khi vẽ trang để không nháy màu.
const GD = {ngon_ngu: 'vi', che_do: 'sang', mau: 'vang'};
try { Object.assign(GD, JSON.parse(localStorage.getItem('giao_dien') || '{}')); } catch {}
function datGiaoDien(khoa, gia_tri) {
  if (khoa) GD[khoa] = gia_tri;
  const g = document.documentElement;
  g.dataset.che_do = GD.che_do; g.dataset.mau = GD.mau; g.lang = GD.ngon_ngu;
  if (khoa) try { localStorage.setItem('giao_dien', JSON.stringify(GD)); } catch {}
}
datGiaoDien();
addEventListener('storage', e => { if (e.key === 'giao_dien') location.reload(); });     // tab khác đổi thì tab này đổi theo
const MA_VUNG = GD.ngon_ngu === 'en' ? 'en-GB' : 'vi-VN';

/* ===== Dịch sang tiếng Anh: đổi chữ trên trang theo từ điển. Tên người, ghi chú tự gõ giữ nguyên. ===== */
// câu có phần thay đổi (số, tên) thì dịch theo mẫu; d() dịch tiếp phần bên trong
const MAU = [
  [/^BÁO CÁO NGÀY (\S+) — (.+)$/, (m, d) => `REPORT FOR ${m[1]}: ${d(m[2])}`],
  [/^Lượt vào hợp lệ: (\d+) \((\d+) người\)\.$/, m => `Valid entries: ${m[1]} (${m[2]} people).`],
  [/^Vụ việc: (\d+), trong đó mức cao (\d+), còn chờ (\d+), báo nhầm (\d+)\.$/, m => `Incidents: ${m[1]}; high severity ${m[2]}, pending ${m[3]}, false alarms ${m[4]}.`],
  [/^- #(\d+) (.+) lúc (.+)$/, (m, d) => `- #${m[1]} ${d(m[2])} at ${m[3]}`],
  [/^- (.+): (\d+)$/, (m, d) => `- ${d(m[1])}: ${m[2]}`],
  [/^Chưa xử lý:$/, () => 'Not yet handled:'], [/^Nhận xét \(AI\):$/, () => 'AI remarks (Vietnamese):'],
  [/^(.+): (khách|nhân viên dịch vụ) không có ngày hết hạn\.$/, m => `${m[1]}: ${m[2] === 'khách' ? 'guest' : 'service staff'} with no expiry date.`],
  [/^(.+): chưa có ảnh nên không thể nhận diện\.$/, m => `${m[1]}: no photo, cannot be recognised.`],
  [/^Case (\d+), (.+?): (.+?), (.+?)\.(.*)$/, (m, d) => `Case ${m[1]}, ${m[2]}: ${d(m[3])}, ${m[4] === 'chưa xử lý' ? 'not yet handled' : d(m[4])}.${m[5]}`],
  [/^Vụ (\d+), (.+?): (.+?), (.+?)\.(.*)$/, (m, d) => `Case ${m[1]}, ${m[2]}: ${d(m[3])}, ${m[4] === 'chưa xử lý' ? 'not yet handled' : d(m[4])}.${m[5]}`],
  [/^(Người lạ|Người bị cấm|Nghi giả mạo khuôn mặt|Cư dân đã chuyển đi|Hết hạn ra vào|Không có quyền vào khu này|Đi kèm người hợp lệ|Lảng vảng|Cố mở cửa): (.+)$/, (m, d) => `${d(m[1])}: ${m[2]}`],
  [/^Hãy cho phép dùng camera rồi bấm Bật camera\.(.*)$/, m => `Allow camera access, then press “Turn camera on”.${m[1]}`],
  [/^Xin chào (.+)$/, m => `Hello, ${m[1]}`],
  [/^(Cư dân|Nhân viên dịch vụ|Khách), (.+)$/, (m, d) => `${d(m[1])}, ${d(m[2])}`],
  [/^(.+?), (\d\d:\d\d \d\d\/\d\d)(.*)$/, (m, d) => `${d(m[1])}, ${m[2]}${m[3].replace(/(\d+) lần/, '$1 times').replace('chờ quản lý', 'waiting for manager')}`],
  [/^(\d\d:\d\d \d\d\/\d\d), (.*)$/, (m, d) => `${m[1]}, ${m[2].replace(/(\d+) lần/, '$1 times').replace('chờ quản lý', 'waiting for manager')}`],
  [/^Vụ (\d+) tại (.+), lúc (.+), ghi nhận (\d+) lần$/, (m, d) => `Case ${m[1]} at ${d(m[2])}, ${m[3]}, recorded ${m[4]} time(s)`],
  [/^Vụ việc mới: (.+) \(mức (.+)\)$/, (m, d) => `New incident: ${d(m[1])} (${d(m[2])})`],
  [/^Vụ (\d+), (.+)$/, (m, d) => `Case ${m[1]}, ${d(m[2])}`],
  [/^Vụ (\d+): (.+)$/, (m, d) => `Case ${m[1]}: ${d(m[2])}`],
  [/^Vụ #?(\d+)$/, m => `Case ${m[1]}`],
  [/^Vụ #(\d+):? (.+)$/, (m, d) => `Case ${m[1]}: ${d(m[2])}`],
  [/^(Quản lý|Bảo vệ) xử lý lúc (.+?)\. ?(.*)$/, (m, d) => `Handled by ${d(m[1])} at ${m[2]}. ${m[3]}`],
  [/^Đã thực hiện: (.+)$/, (m, d) => `Done: ${d(m[1])}`],
  [/^Ghi nhận lại, tổng (\d+) lần \(gộp vào vụ này\)$/, m => `Recorded again, ${m[1]} times in total (merged)`],
  [/^Hạn ra vào đã hết từ ngày (.+)\.$/, m => `Access expired on ${m[1]}.`],
  [/^Trước đây do (.+) tiếp\.$/, m => `Previously hosted by ${m[1]}.`],
  [/^Người chưa được phép xuất hiện cùng lúc với (.+)\.$/, (m, d) => `An unauthorised person appeared together with ${d(m[1])}.`],
  [/^Người chưa được phép đứng trước cửa hơn (\d+) giây\.$/, m => `An unauthorised person has stood at the door over ${m[1]} seconds.`],
  [/^Đang đi cùng người có đăng ký \((.+)\), cần xác nhận có phải khách\.$/, m => `With a registered person (${m[1]}); confirm whether a guest.`],
  [/^Đã xuất hiện (\d+) lần trước đây\.$/, m => `Seen ${m[1]} time(s) before.`],
  [/^(\d+) người$/, m => `${m[1]} people`], [/^(\d+) đang chờ$/, m => `${m[1]} pending`], [/^(\d+) lượt$/, m => `${m[1]} entries`],
  [/^(\d+)–(\d+) giờ$/, m => `${m[1]}–${m[2]} h`], [/^(\d+) giờ: (\d+) lượt$/, m => `${m[1]} h: ${m[2]} entries`],
  [/^Bước (\d+)\/(\d+), giây (\d+)$/, m => `Step ${m[1]}/${m[2]}, second ${m[3]}`],
  [/^(ngày|đêm), (\d+) người(.*)$/, (m, d) => [d(m[1]), `${m[2]} people`, ...m[3].split(', ').filter(Boolean).map(d)].join(', ')],
  [/^Sơ đồ: cửa .*$/, () => 'Floor plan'],
  [/^"(.+)" \((.+)\) thắng "(.+)" \((.+)\)$/, (m, d) => `"${d(m[1])}" (${d(m[2])}) overrides "${d(m[3])}" (${d(m[4])})`],
  [/^Có tín hiệu khói (\d+)\/(\d+), chờ xác nhận thêm$/, m => `Smoke signal ${m[1]}/${m[2]}, awaiting confirmation`],
  [/^Hết khói (\d+)\/(\d+), vẫn giữ trạng thái cháy$/, m => `Smoke cleared ${m[1]}/${m[2]}, still treated as fire`],
  [/^Gửi “(.+)” sang Trực cổng$/, (m, d) => `Send “${d(m[1])}” to Gate watch`], [/^Đã tạo vụ (\d+)$/, m => `Case ${m[1]} created`],
  [/^Hồ sơ: (.+)$/, m => `Profile: ${m[1]}`], [/^Chụp: (.+)$/, (m, d) => `Capture: ${d(m[1])}`], [/^Đã lưu (.+)$/, m => `Saved ${m[1]}`],
  [/^Xóa (.+) và toàn bộ ảnh\?$/, m => `Delete ${m[1]} and all photos?`], [/^Mã QR vé số (\d+)$/, m => `QR code of pass ${m[1]}`],
  [/^Đăng nhập để (.+)$/, m => `Sign in to ${m[1]}`], [/^Mở màn hình cổng (\d)$/, m => `Open gate screen ${m[1]}`],
  [/^(Tạo vé khách|Hủy vé khách|Đăng ký người|Thêm ảnh cho người|Sửa hồ sơ) #(\d+)$/, m => ({'Tạo vé khách': 'Created guest pass', 'Hủy vé khách': 'Cancelled guest pass', 'Đăng ký người': 'Registered person', 'Thêm ảnh cho người': 'Added photos to person', 'Sửa hồ sơ': 'Edited profile'})[m[1]] + ' #' + m[2]],
  [/^Xóa người #(\d+) và toàn bộ ảnh$/, m => `Deleted person #${m[1]} and all photos`], [/^Xóa ảnh khuôn mặt của (\d+) vụ việc$/, m => `Deleted face photos of ${m[1]} incidents`],
  [/^Đổi mật khẩu tài khoản (.+)$/, m => `Changed password of ${m[1]}`], [/^Vé khách #(\d+) được dùng tại điểm (\d)$/, m => `Guest pass #${m[1]} used at entrance ${m[2]}`],
  [/^Mở cửa thủ công: (.+)$/, (m, d) => `Door opened manually: ${d(m[1])}`],
];
function dich(chuoi) {
  if (GD.ngon_ngu !== 'en') return chuoi;
  const mot = x => {
    x = x.trim();
    if (!x) return x;
    if (Object.hasOwn(TU_DIEN, x)) return TU_DIEN[x];
    // lời đánh giá gồm nhiều câu ghép lại
    const cau = x.split(/(?<=[.\]]) (?=[\p{Lu}\[])/u);
    if (cau.length > 1) return cau.map(mot).join(' ');
    for (const [mau, ra] of MAU) { const m = x.match(mau); if (m) return ra(m, mot); }
    return x;
  };
  return chuoi.split('\n').map(d => { const x = d.trim(); if (!x) return d; const k = mot(x); return k === x ? d : d.replace(x, () => k); }).join('\n');
}
if (GD.ngon_ngu === 'en') {
  const THUOC_TINH = ['placeholder', 'title', 'aria-label', 'alt'];
  const sua = n => {
    if (n.nodeType === 3) { if (!n.parentElement?.closest('script, style, textarea')) { const k = dich(n.nodeValue); if (k !== n.nodeValue) n.nodeValue = k; } return; }
    if (n.nodeType !== 1) return;
    for (const a of THUOC_TINH) if (n.hasAttribute(a)) { const k = dich(n.getAttribute(a)); if (k !== n.getAttribute(a)) n.setAttribute(a, k); }
    n.childNodes.forEach(sua);
  };
  new MutationObserver(ds => ds.forEach(d => d.type === 'childList' ? d.addedNodes.forEach(sua) : sua(d.target)))
    .observe(document.documentElement, {subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: THUOC_TINH});
  const hoiGoc = window.confirm.bind(window); window.confirm = c => hoiGoc(dich(c));
}
