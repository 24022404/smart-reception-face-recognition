# Kiểm kê chức năng giao diện

Mỗi dòng là một phần tử người dùng bấm/nhập được: nó gọi API nào, kết quả mong đợi, hiển thị gì, và bằng chứng (test end-to-end trong `tests/e2e/` bấm thật trên Chromium, hoặc test API trong `tests/`).
Cột "Trạng thái": **Hoạt động** = đã chạy và thấy kết quả đúng. Không còn mục nào "không hoạt động".

Ký hiệu bằng chứng: `e2e1` = `tests/e2e/test_1_cong.py`, `e2e2` = `test_2_quan_tri.py`, `e2e3` = `test_3_dang_nhap_quyen.py`, `e2e4` = `test_4_khoa_dang_nhap.py`, `e2e5` = `test_5_webcam_mat_ket_noi.py`.

## 1. Trang mở đầu `/` (index.html)

| Phần tử | Gọi | Kết quả / hiển thị | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| Liên kết "Bỏ qua phần giới thiệu" | neo `#noi-dung` | Nhảy tới nội dung chính (hiện khi nhấn Tab) | kiểm bằng bàn phím, giai đoạn 6 | Hoạt động |
| Logo FaceGreet | `/` | Về trang chủ | e2e3 404 → trang chủ | Hoạt động |
| Menu "Tính năng", "Cách hoạt động", "Quyền riêng tư" | neo trong trang | Cuộn tới mục tương ứng | ảnh chụp giai đoạn 6 | Hoạt động |
| Nút "Đăng nhập" (đầu trang, hero) | `/dang-nhap.html` | Mở trang đăng nhập | e2e3 | Hoạt động |
| Nút "Mở màn hình cổng" | `/cong.html` | Chưa đăng nhập: máy chủ trả 303 về `/dang-nhap.html?tiep=/cong.html`; đăng nhập xong vào thẳng cổng | e2e3 `test_trang_mo_dau_tai_canh_3d_va_nut_mo_cong` | Hoạt động |
| Nút "Tạm dừng / Tiếp tục chuyển động" | (không gọi API) | Dừng/chạy cảnh 3D, `aria-pressed` đổi | e2e3 | Hoạt động |
| Cảnh 3D (Three.js) | tải lười `js/canh-3d.js`, `vendor/three/*` | Cổng tự mở, lời chào hiện trên đầu người; máy yếu / giảm chuyển động / `?anh_tinh=1` → ảnh tĩnh, không tải Three.js | e2e3 (2 test) | Hoạt động |
| Liên kết cuối trang "Màn hình cổng", "Đăng nhập" | như trên | như trên | thủ công | Hoạt động |

## 2. Đăng nhập `/dang-nhap.html`

| Phần tử | Gọi | Kết quả / hiển thị | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| Ô "Tên đăng nhập", "Mật khẩu" + nút "Đăng nhập" | `POST /api/dang_nhap` | Đúng: đặt cookie `fg_phien` (HttpOnly, SameSite=Strict), chuyển tới trang theo vai trò hoặc `?tiep=`; sai: "Sai tên đăng nhập hoặc mật khẩu.", xóa ô mật khẩu; để trống: "Nhập đủ tên đăng nhập và mật khẩu." | e2e3, `tests/test_bao_mat.py` | Hoạt động |
| Sai 5 lần | `POST /api/dang_nhap` → 429 | "Đăng nhập sai quá 5 lần. Thử lại sau 15 phút.", nút bị vô hiệu kèm `title` giải thích; khóa theo tên và theo IP | e2e4, `test_bao_mat.py` | Hoạt động |
| Nút con mắt "Hiện mật khẩu" | (không gọi API) | Đổi `type` password/text, nhãn "Hiện/Ẩn mật khẩu" | e2e3 | Hoạt động |
| Tự chuyển trang khi đã đăng nhập | `GET /api/phien/kiem_tra` (công khai, không sinh 401) | Có phiên: chuyển thẳng tới trang của vai trò | e2e3 `test_da_dang_nhap_vao_trang_dang_nhap_tu_chuyen` | Hoạt động |
| "Về trang chủ", logo | `/` | Về trang chủ | thủ công | Hoạt động |

## 3. Màn hình cổng `/cong.html` (bảo vệ và quản trị)

| Phần tử | Gọi | Kết quả / hiển thị | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| Truy cập trang | máy chủ kiểm phiên | Chưa đăng nhập → 303 về đăng nhập | e2e3 | Hoạt động |
| Camera trực tiếp + vòng nhận diện | `GET /api/camera_gia` (thông tin), `POST /api/cong/khung?may=` mỗi 0,2 giây (chờ 2 giây sau lỗi) | Khung quanh mặt, tên, lời chào theo giờ ("Chào buổi sáng, chị Hà!"), trạng thái chống giả mạo | e2e1, e2e5 (webcam giả lập của Chromium) | Hoạt động |
| Nhãn trạng thái camera | — | "Webcam đang chạy" / "Đang dùng CAMERA GIẢ (DEMO)" kèm lý do / "Mất camera" | e2e1, e2e5 | Hoạt động |
| Ô chọn "Cảnh mẫu" (chỉ khi camera giả) | `GET /api/camera_gia/{canh}/{i}` | Đổi cảnh: nhân viên, người lạ, ảnh trên điện thoại, người mới xoay mặt, không người | e2e1 | Hoạt động |
| Nút "Thử lại webcam" (khi đang camera giả) | `getUserMedia` | Mở lại webcam thật nếu có | e2e5 | Hoạt động |
| Nút "Dùng camera giả" (khi đang webcam) | — | Chuyển sang camera giả, ghi rõ "Bạn đã chọn dùng camera giả." | e2e5 | Hoạt động |
| Nút "Mở lại camera" (lớp "Mất camera") | như trên | Mở lại nguồn đang dùng; camera giả cũng tự hồi khi máy chủ lên lại | e2e5 `test_mat_ket_noi...` | Hoạt động |
| Nhãn kết nối thời gian thực | WebSocket `/ws` | "Đã kết nối thời gian thực" / "Mất kết nối máy chủ, thử lại sau N giây" / tự nối lại | e2e5 | Hoạt động |
| Nhãn "Model nhận diện" | kết quả `POST /api/cong/khung` (200 = sẵn sàng, 503 = lỗi model kèm lý do) | "sẵn sàng" / lỗi cụ thể / mất máy chủ | e2e1, `tests/test_loi_he_thong.py` | Hoạt động |
| Tab "Chờ duyệt" / "Đã xử lý" (chuột và phím mũi tên) | `GET /api/nguoi_la?trang_thai=cho_duyet|tat_ca` | Danh sách, số đếm chờ duyệt, trạng thái trống | e2e1, e2e5 | Hoạt động |
| Ảnh người lạ | `GET /api/nguoi_la/{id}/anh` | Ảnh giải mã từ dữ liệu đã mã hóa; ảnh đã quá hạn → 410 và hiện "Không tải được ảnh" | e2e1, `tests/test_nguoi_la.py` | Hoạt động |
| Nút "Cho vào" | `POST /api/nguoi_la/{id}/cho_vao` | Ghi nhật ký "Khách được duyệt", thông báo "Đã cho người lạ #N vào." | e2e1 | Hoạt động |
| Nút "Từ chối" | `POST /api/nguoi_la/{id}/tu_choi` | Ghi nhật ký "Bị từ chối", thông báo | e2e5 | Hoạt động |
| Nút "Đăng ký nhân viên" | (mở hộp thoại) | Bảo vệ: nút bị vô hiệu, `title` "Chỉ tài khoản quản trị được đăng ký nhân viên."; máy chủ cũng chặn (403) | e2e1, e2e3 | Hoạt động |
| Hộp thoại đăng ký: Mã, Họ tên, Danh xưng, Phòng ban, "Đăng ký", "Hủy", "×" | `POST /api/nguoi_la/{id}/dang_ky` | Tạo nhân viên từ ảnh người lạ; cổng chào bằng tên mới ở các khung sau; lỗi hiện tại chỗ | e2e1 | Hoạt động |
| Liên kết "Trang quản trị" | `/quan-tri.html` | Chỉ hiện với quản trị | e2e1 | Hoạt động |
| Nút "Đăng xuất" | `POST /api/dang_xuat` | Hủy phiên ở máy chủ, về đăng nhập với "Bạn đã đăng xuất."; mất mạng thì báo lỗi, không giả vờ đã đăng xuất | e2e3 | Hoạt động |
| "Tới hàng chờ người lạ" (bỏ qua) | neo `#hang-cho` | Nhảy tới hàng chờ | bàn phím, giai đoạn 6 | Hoạt động |

## 4. Quản trị `/quan-tri.html` (chỉ quản trị)

| Phần tử | Gọi | Kết quả / hiển thị | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| Truy cập trang | máy chủ kiểm vai trò | Bảo vệ → 403 trang "Không đủ quyền" | e2e3 | Hoạt động |
| Menu Tổng quan / Nhân viên / Nhật ký / Cài đặt / Sao lưu | neo `#...` | Hiện mục, `aria-current`, đổi tiêu đề tab | e2e2 | Hoạt động |
| Tổng quan: 6 ô số liệu, 2 biểu đồ, giờ đến hôm nay, thiết bị | `GET /api/thong_ke`, `GET /api/cong/trang_thai` | Số liệu thật từ CSDL; tự cập nhật khi có sự kiện WebSocket | e2e2, `tests/test_nhat_ky_cai_dat.py` | Hoạt động |
| Nút "Tải lại" (tổng quan) | như trên | Tải lại số liệu | e2e2 | Hoạt động |
| Ô "Tìm theo tên, mã hoặc phòng ban" | `GET /api/nhan_vien?tim=` | Lọc ngay khi gõ; không khớp: "Không có nhân viên nào khớp từ khóa." | e2e2 | Hoạt động |
| Nút "Thêm nhân viên" + hộp thoại (Mã, Họ tên, Danh xưng, Phòng ban, công tắc Đang hoạt động, "Thêm và chụp ảnh", "Hủy", "×") | `POST /api/nhan_vien` | Lỗi thiếu/sai hiện tại chỗ; xong thì mở hộp chụp 5 góc | e2e2 | Hoạt động |
| Nút "Sửa" | `PATCH /api/nhan_vien/{id}` | "Đã lưu …", bảng cập nhật | e2e2 | Hoạt động |
| Công tắc "Hoạt động" | `PATCH /api/nhan_vien/{id}` | Tắt: cổng không chào người này; lỗi thì công tắc trả lại vị trí cũ | e2e2, `tests/test_cong.py` | Hoạt động |
| Nút "Xóa" + hộp xác nhận ("Hủy" / "Xóa") | `DELETE /api/nhan_vien/{id}` | Hủy: không đổi; Xóa: xóa cả ảnh khuôn mặt, nhật ký cũ giữ tên | e2e2 | Hoạt động |
| Ảnh đại diện trong bảng | `GET /api/nhan_vien/{id}/anh` | Ảnh góc thẳng (giải mã); chưa có ảnh → chữ cái đầu | e2e2 | Hoạt động |
| Nút "Chụp ảnh" → hộp chụp 5 góc: chọn góc, "Chụp góc này"/"Chụp lại góc này", "Xóa ảnh" từng góc, "Cảnh mẫu", "Mở lại camera", "Xong", "×" | `PUT` / `DELETE /api/nhan_vien/{id}/khuon_mat/{goc}` | Kiểm tra chất lượng (không mặt, nhiều mặt, nhỏ, tối, chói, mờ, giả mạo) và chống chụp nhầm người khác; "Đã đủ 5 góc" | e2e2 (2 test), `tests/test_nhan_vien.py` | Hoạt động |
| Nút "Xóa dữ liệu DEMO" (chỉ hiện khi còn DEMO) + xác nhận | `DELETE /api/du_lieu_demo` | Xóa 3 nhân viên DEMO, chạy lại `./chay.sh` không nạp lại | e2e2 | Hoạt động |
| Bộ lọc nhật ký: Từ ngày, Đến ngày, Loại, Tên, "Lọc", "Xóa lọc" | `GET /api/ra_vao?tu=&den=&loai=&tim=&trang=` | Bảng lọc; ngày ngược: "\"Từ ngày\" phải trước hoặc bằng \"đến ngày\"."; trống: "Không có lượt ra vào nào khớp bộ lọc." | e2e2 | Hoạt động |
| "Trang trước" / "Trang sau" | `GET /api/ra_vao?trang=` | 50 dòng/trang, nút vô hiệu kèm lý do ở trang đầu/cuối | e2e2 (vô hiệu), `test_nhat_ky_cai_dat.py::test_loc_va_phan_trang` | Hoạt động |
| "Xuất CSV" | `GET /api/ra_vao.csv?<bộ lọc hiện tại>` | File `nhat_ky_ra_vao_YYYYMMDD_HHMM.csv`, có BOM UTF-8 (Excel đọc đúng dấu), chống chèn công thức | e2e2 | Hoạt động |
| Cài đặt: 5 ô số, "Lưu cài đặt", "Điền giá trị mặc định" | `GET` / `PATCH /api/cai_dat` | Kiểm tra khoảng ở cả giao diện và máy chủ; cổng dùng ngay giá trị mới | e2e2, `test_nhat_ky_cai_dat.py` | Hoạt động |
| "Tải bản sao lưu (.zip)" | `GET /api/sao_luu` | Tải zip gồm `facegreet.db` (không tài khoản, không phiên) + `thong_tin.json` | e2e2, `tests/test_sao_luu.py` | Hoạt động |
| "Chọn file .zip sao lưu" + "Khôi phục" + xác nhận | `POST /api/khoi_phuc` | Nút vô hiệu đến khi chọn file; file hỏng: "Không khôi phục được: …"; đúng: thay dữ liệu, tự lưu bản cũ vào `du_lieu/sao_luu_tu_dong`, phiên đăng nhập giữ nguyên | e2e2, `test_sao_luu.py` | Hoạt động |
| Nhãn kết nối, "Màn hình cổng", "Đăng xuất" | như trang cổng | như trang cổng | e2e2, e2e3 | Hoạt động |

## 5. Trang lỗi

| Phần tử | Gọi | Kết quả | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| 404 "Về trang chủ" | `/` | Trang không tồn tại trả 404 kèm trang tiếng Việt | e2e3 | Hoạt động |
| 403 "Mở màn hình cổng", "Đăng nhập tài khoản khác" | `/cong.html`, `/dang-nhap.html?het_phien=1&tiep=/quan-tri.html` | Bảo vệ vào trang quản trị | e2e3 | Hoạt động |

## 6. Quét hai chiều API ↔ giao diện

Cách quét (chạy lại được):

```bash
grep -no "@app\.\(get\|post\|put\|patch\|delete\|websocket\)('[^']*'" backend/may_chu.py   # API máy chủ khai báo
grep -no "api(\`[^\`]*\`\|api('[^']*'\|fetch(\`[^\`]*\`\|src: \`/api[^\`]*\`\|href=\"/api[^\"]*\"" web/js/*.js web/*.html  # lời gọi từ giao diện
```

| API | Được gọi bởi |
|---|---|
| `GET /api/suc_khoe` | `app.py` (chờ máy chủ sẵn sàng rồi mở trình duyệt), test e2e, giám sát. Không phải nút giao diện, giữ lại có chủ đích |
| `POST /api/dang_nhap` | dang-nhap.js |
| `POST /api/dang_xuat` | chung.js `dangXuat` (cổng, quản trị) |
| `GET /api/phien/kiem_tra` | chung.js `layPhien` (mọi trang) |
| `POST /api/cong/khung` | cong.js |
| `GET /api/cong/trang_thai` | quan-tri.js (Tổng quan, Thiết bị) |
| `GET /api/nguoi_la` | cong.js |
| `GET /api/nguoi_la/{id}/anh` | cong.js (thẻ ảnh hàng chờ, hộp đăng ký) |
| `POST /api/nguoi_la/{id}/cho_vao`, `/tu_choi`, `/dang_ky` | cong.js |
| `GET`, `POST /api/nhan_vien` | quan-tri.js |
| `PATCH`, `DELETE /api/nhan_vien/{id}` | quan-tri.js |
| `GET /api/nhan_vien/{id}/anh` | quan-tri.js (ảnh trong bảng) |
| `PUT`, `DELETE /api/nhan_vien/{id}/khuon_mat/{goc}` | quan-tri.js (hộp chụp) |
| `DELETE /api/du_lieu_demo` | quan-tri.js |
| `GET /api/ra_vao`, `GET /api/ra_vao.csv` | quan-tri.js |
| `GET /api/thong_ke` | quan-tri.js |
| `GET`, `PATCH /api/cai_dat` | quan-tri.js |
| `GET /api/sao_luu`, `POST /api/khoi_phuc` | quan-tri.js |
| `GET /api/camera_gia`, `GET /api/camera_gia/{canh}/{i}` | camera.js |
| WebSocket `/ws` | chung.js `ketNoiThoiGianThuc` |

Kết quả quét: mọi lời gọi từ giao diện đều trúng một API có thật (test e2e không có phản hồi 404 nào ngoài các test cố ý). Hai API mồ côi tìm thấy khi quét, **đã xóa**: `GET /api/phien` (giao diện dùng `/api/phien/kiem_tra`) và `GET /api/nhan_vien/{id}` (giao diện dùng danh sách). Test liên quan đã đổi sang API còn dùng, không nới điều kiện.

Quét phần tử chết: `grep -rn 'href="#"\|TODO\|alert(\|onclick=""' web` (trừ `vendor/`) không ra kết quả nào.
