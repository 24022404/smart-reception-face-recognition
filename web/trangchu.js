veBieu();

// Minh họa một lượt vào: quét -> nhận ra -> mở cửa
const CANH = [['Đang nhận diện', 'Giữ mặt trong khung', 'Cửa đóng', ''], ['Xin chào anh Minh', 'Cư dân đã đăng ký', 'Cửa đóng', ''], ['Xin chào anh Minh', 'Chúc anh một ngày tốt lành', 'Cửa đang mở', 'n-thap']];
let buoc = 0;
function canh(n) {
  const [lon, phu, cua, lop] = CANH[n];
  $('#mh').dataset.buoc = n; $('#mh_lon').textContent = lon; $('#mh_phu').textContent = phu;
  $('#mh_tt').textContent = cua; $('#mh_tt').className = 'nhan ' + lop;
}
if (matchMedia('(prefers-reduced-motion: reduce)').matches) canh(2);
else setInterval(() => canh(buoc = (buoc + 1) % 3), 2600);

// Tình trạng thật của hệ thống đang chạy
async function tinhTrang() {
  try {
    const ds = await Promise.all([1].map(so => goi('/api/cong?diem=' + so)));
    ds.forEach((c, i) => {
      $(`#d${i + 1}`).textContent = c.ten;
      const o = $(`#d${i + 1}t`);
      o.textContent = c.khan_cap ? 'Đang khẩn cấp' : !c.san_sang ? 'Đang nạp model' : c.cua_mo ? 'Sẵn sàng, cửa đang mở' : 'Sẵn sàng, cửa đang đóng';
      o.className = 'nhan ' + (c.khan_cap ? 'n-cao' : c.san_sang ? 'n-thap' : 'n-vua');
    });
    $('#so').textContent = ds[0].so_nguoi ? `${ds[0].so_nguoi} người` : 'Chưa có ai';
  } catch { for (const o of [$('#d1t')]) { o.textContent = 'Mất kết nối'; o.className = 'nhan n-cao'; } }
}
tinhTrang(); setInterval(tinhTrang, 5000);
