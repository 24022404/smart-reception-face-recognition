# Kiểm kê chức năng giao diện

Mỗi dòng là một phần tử người dùng bấm/nhập được: nó gọi API nào, kết quả mong đợi, hiển thị gì, và bằng chứng (test end-to-end trong `tests/e2e/` bấm thật trên Chromium, hoặc test API trong `tests/`).
Cột "Trạng thái": **Hoạt động** = đã chạy và thấy kết quả đúng. Không còn mục nào "không hoạt động".

Ký hiệu bằng chứng: `e2e1` = `tests/e2e/test_1_cong.py`, `e2e2` = `test_2_quan_tri.py`, `e2e3` = `test_3_dang_nhap_quyen.py`, `e2e4` = `test_4_khoa_dang_nhap.py`, `e2e5` = `test_5_webcam_mat_ket_noi.py`, `e2e6` = `test_6_giao_dien.py`, `e2e7` = `test_7_luong_vong_2.py`.

Vòng 2: giao diện là ứng dụng một trang. Mọi liên kết nội bộ (`/`, `/dang-nhap`, `/cong`, `/quan-tri/<mục>`) được bộ định tuyến `web/js/ung-dung.js` bắt lại, đổi màn hình không tải lại trang (e2e7 `test_chuyen_man_hinh_khong_tai_lai_va_giu_bo_loc`). Đường dẫn cũ `.html` chuyển 301 sang đường dẫn mới (`tests/test_quyen.py`).

## 1. Trang mở đầu `/` (`web/views/trang-chu.html`, `web/js/trang/trang-chu.js`)

| Phần tử | Gọi | Kết quả / hiển thị | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| Logo FaceGreet | `/` | Về trang chủ | e2e3 404 → trang chủ | Hoạt động |
| Menu "Tính năng", "Cách hoạt động", "Quyền riêng tư" | neo trong trang | Cuộn tới mục tương ứng | ảnh chụp giai đoạn 6 | Hoạt động |
| Nút "Đăng nhập" (đầu trang, hero) | `/dang-nhap` | Mở trang đăng nhập | e2e3 | Hoạt động |
| Nút "Mở màn hình cổng" | `/cong` | Chưa đăng nhập: chuyển về `/dang-nhap?tiep=%2Fcong` (máy chủ trả 303 khi mở thẳng địa chỉ); đăng nhập xong vào thẳng cổng | e2e3 `test_trang_mo_dau_tai_canh_3d_va_nut_mo_cong` | Hoạt động |
| Nút "Tạm dừng / Tiếp tục chuyển động" | (không gọi API) | Dừng/chạy cảnh 3D, `aria-pressed` đổi | e2e3 | Hoạt động |
| Cảnh 3D (Three.js) | tải lười `js/canh-3d.js` (có màn chờ), `vendor/three/*` | Cổng tự mở, lời chào hiện trên đầu người; máy yếu / giảm chuyển động / `?anh_tinh=1` → ảnh tĩnh, không tải Three.js | e2e3 (2 test) | Hoạt động |
| Liên kết cuối trang "Màn hình cổng", "Đăng nhập" | như trên | như trên | thủ công | Hoạt động |

## 2. Đăng nhập `/dang-nhap` (`web/views/dang-nhap.html`, `web/js/trang/dang-nhap.js`)

| Phần tử | Gọi | Kết quả / hiển thị | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| Ô "Tên đăng nhập", "Mật khẩu" + nút "Đăng nhập" | `POST /api/dang_nhap` | Đúng: đặt cookie `fg_phien` (HttpOnly, SameSite=Strict), chuyển tới trang theo vai trò hoặc `?tiep=`; sai: "Sai tên đăng nhập hoặc mật khẩu.", xóa ô mật khẩu; để trống: "Nhập đủ tên đăng nhập và mật khẩu." | e2e3, `tests/test_bao_mat.py` | Hoạt động |
| Sai 5 lần | `POST /api/dang_nhap` → 429 | "Đăng nhập sai quá 5 lần. Thử lại sau 15 phút.", nút bị vô hiệu kèm `title` giải thích; khóa theo tên và theo IP | e2e4, `test_bao_mat.py` | Hoạt động |
| Nút con mắt "Hiện mật khẩu" | (không gọi API) | Đổi `type` password/text, nhãn "Hiện/Ẩn mật khẩu" | e2e3 | Hoạt động |
| Tự chuyển trang khi đã đăng nhập | `GET /api/phien/kiem_tra` (công khai, không sinh 401) | Có phiên: chuyển thẳng tới trang của vai trò | e2e3 `test_da_dang_nhap_vao_trang_dang_nhap_tu_chuyen` | Hoạt động |
| "Về trang chủ", logo | `/` | Về trang chủ | thủ công | Hoạt động |

## 3. Màn hình cổng `/cong` (bảo vệ và quản trị; `web/views/cong.html`, `web/js/trang/cong.js`, `web/js/bam-mat/`)

| Phần tử | Gọi | Kết quả / hiển thị | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| Truy cập trang | máy chủ kiểm phiên | Chưa đăng nhập → 303 về đăng nhập | e2e3 | Hoạt động |
| Camera trực tiếp + khung bám mặt | không gọi mạng: MediaPipe trong Web Worker, Kalman, canvas vẽ mỗi khung hình | Khung bám mặt kể cả khi chạy nhanh; nhãn "Đang nhận diện…" rồi đổi thành tên; mất dấu thì mờ dần | e2e1, e2e7 `test_khung_bam_mat_ve_moi_khung_hinh`, `danh_gia/do_khung_bam.py` | Hoạt động |
| Luồng nhận diện | `POST /api/cong/nhan_dien?may=&vet=` (ảnh mặt đã cắt, chỉ khi vết mới, chưa chắc hoặc định kỳ), `POST /api/cong/vet` (vị trí các vết cho luật bất thường) | Tên, lời chào theo giờ ("Chào buổi sáng, chị Hà!"), trạng thái chống giả mạo, trạng thái cửa | e2e1, e2e5, `tests/test_cong.py` | Hoạt động |
| Nhãn "Bộ theo mặt" và số đo (hình/giây, lần tìm mặt/giây, thời gian nhận diện) | — | "Bộ theo mặt: sẵn sàng" / lỗi nạp bộ phát hiện kèm lý do | e2e1 | Hoạt động |
| Nhãn trạng thái camera | — | "Webcam đang chạy" / "Đang dùng CAMERA GIẢ (DEMO)" kèm lý do / "Mất camera" | e2e1, e2e5 | Hoạt động |
| Ô chọn "Cảnh mẫu" (chỉ khi camera giả) | `GET /api/camera_gia`, `GET /api/camera_gia/anh/{ten}` (ảnh mặt tổng hợp, khung dựng ở trình duyệt) | Đổi cảnh: tổng hợp, nhân viên, người lạ, ảnh trên điện thoại, di chuyển nhanh, đi kèm, lảng vảng, người mới xoay mặt, không người | e2e1 | Hoạt động |
| Nút "Thử lại webcam" (khi đang camera giả) | `getUserMedia` | Mở lại webcam thật nếu có | e2e5 | Hoạt động |
| Nút "Dùng camera giả" (khi đang webcam) | — | Chuyển sang camera giả, ghi rõ "Bạn đã chọn dùng camera giả." | e2e5 | Hoạt động |
| Nút "Mở lại camera" (lớp "Mất camera") | như trên | Mở lại nguồn đang dùng; camera giả cũng tự hồi khi máy chủ lên lại | e2e5 `test_mat_ket_noi...` | Hoạt động |
| Nhãn kết nối thời gian thực | WebSocket `/ws` | "Đã kết nối thời gian thực" / "Mất kết nối máy chủ, thử lại sau N giây" / tự nối lại | e2e5 | Hoạt động |
| Nhãn "Nhận diện" | kết quả `POST /api/cong/nhan_dien` (200 = sẵn sàng, 503 = lỗi model kèm lý do), trạng thái WebSocket | "Nhận diện: sẵn sàng" / lỗi cụ thể / "Mất kết nối tới máy chủ: chưa nhận diện được tên. Khung bám mặt vẫn chạy." | e2e1, `tests/test_loi_he_thong.py` | Hoạt động |
| Tab "Người lạ" / "Yêu cầu, cảnh báo" / "Đã xử lý" (chuột và phím mũi tên) | `GET /api/nguoi_la?trang_thai=cho_duyet|tat_ca`, `GET /api/yeu_cau?trang_thai=cho_xu_ly|da_xu_ly_het` | Danh sách, số đếm, trạng thái trống | e2e1, e2e5, e2e7 | Hoạt động |
| Nút "Nhập mã nhân viên" + hộp thoại (Mã nhân viên, "Gửi cho bảo vệ", "Hủy", "×") | `POST /api/cong/nhap_ma` | Tạo yêu cầu để bảo vệ đối chiếu mặt trên camera rồi duyệt (mã một mình không mở cửa); mã không có hoặc bị khóa: báo lỗi tại chỗ; lời chào đổi thành "Đang chờ bảo vệ xác nhận" | e2e7 `test_nhap_ma_nhan_vien_bao_ve_mo_cua`, `tests/test_yeu_cau_bat_thuong.py` | Hoạt động |
| Nút "Gọi bảo vệ" | `POST /api/cong/goi_bao_ve` | Tạo yêu cầu, bảo vệ nhận thông báo thời gian thực, lời chào "Đã gọi bảo vệ" | e2e7 `test_goi_bao_ve_va_danh_dau_da_xu_ly` | Hoạt động |
| Ảnh trong yêu cầu (yêu cầu "chờ bảo vệ duyệt" do nhận ra nhưng chưa đủ độ giống để tự mở cửa) | `GET /api/yeu_cau/{id}/anh` | Ảnh mặt lúc tạo yêu cầu; yêu cầu không có ảnh hiện "Không có ảnh" hoặc "Cảnh báo" | `tests/test_yeu_cau_bat_thuong.py` | Hoạt động |
| Nút "Mở cửa" / "Từ chối" (yêu cầu nhập mã) | `POST /api/yeu_cau/{id}/mo_cua`, `/tu_choi` | Mở cửa: ghi nhật ký giờ đến cho nhân viên đó; chuyển sang tab Đã xử lý | e2e7 | Hoạt động |
| Nút "Đã xử lý" (gọi bảo vệ, cảnh báo đi kèm/lảng vảng) | `POST /api/yeu_cau/{id}/da_xu_ly` | Đánh dấu đã xử lý, ghi người xử lý | e2e7 `test_goi_bao_ve_va_danh_dau_da_xu_ly`, `test_canh_bao_di_kem_hien_cho_bao_ve` | Hoạt động |
| Ảnh người lạ | `GET /api/nguoi_la/{id}/anh` | Ảnh giải mã từ dữ liệu đã mã hóa; ảnh đã quá hạn → 410 và hiện "Không tải được ảnh" | e2e1, `tests/test_nguoi_la.py` | Hoạt động |
| Nút "Cho vào" | `POST /api/nguoi_la/{id}/cho_vao` | Ghi nhật ký "Khách được duyệt", thông báo "Đã cho người lạ #N vào." | e2e1 | Hoạt động |
| Nút "Từ chối" | `POST /api/nguoi_la/{id}/tu_choi` | Ghi nhật ký "Bị từ chối", thông báo | e2e5 | Hoạt động |
| Nút "Đăng ký nhân viên" | (mở hộp thoại) | Bảo vệ: nút bị vô hiệu, `title` "Chỉ tài khoản quản trị được đăng ký nhân viên."; máy chủ cũng chặn (403) | e2e1, e2e3 | Hoạt động |
| Hộp thoại đăng ký: Mã, Họ tên, Danh xưng, Phòng ban, "Đăng ký", "Hủy", "×" | `POST /api/nguoi_la/{id}/dang_ky` | Tạo nhân viên từ ảnh người lạ; cổng chào bằng tên mới ở các khung sau; lỗi hiện tại chỗ | e2e1 | Hoạt động |
| Liên kết "Trang quản trị" | `/quan-tri` | Chỉ hiện với quản trị | e2e1 | Hoạt động |
| Nút "Đăng xuất" | `POST /api/dang_xuat` | Hủy phiên ở máy chủ, về đăng nhập với "Bạn đã đăng xuất."; mất mạng thì báo lỗi, không giả vờ đã đăng xuất | e2e3 | Hoạt động |

## 4. Quản trị `/quan-tri/<mục>` (chỉ quản trị; `web/views/quan-tri.html`, `web/js/trang/quan-tri.js`, `web/js/trang/danh-gia.js`)

| Phần tử | Gọi | Kết quả / hiển thị | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| Truy cập trang | máy chủ kiểm vai trò (mọi API quản trị trả 403 cho bảo vệ) | Bảo vệ → trang "Không đủ quyền" (HTTP 403 khi mở thẳng), nút "Về màn hình cổng", "Đăng nhập tài khoản khác" | e2e3, `tests/test_quyen.py` | Hoạt động |
| Menu Tổng quan / Nhân viên / Nhật ký / Cài đặt / Sao lưu / Đánh giá | `/quan-tri/<mục>` (không tải lại trang) | Hiện mục có chuyển cảnh, `aria-current`, tiêu đề tab theo mục, nút Quay lại của trình duyệt về mục trước và đóng hộp thoại đang mở, giữ bộ lọc nhật ký | e2e2, e2e7 | Hoạt động |
| Tổng quan: 7 ô số liệu (có "Yêu cầu, cảnh báo chờ xử lý"), số đếm lên, 2 biểu đồ, giờ đến hôm nay, thiết bị | `GET /api/thong_ke`, `GET /api/cong/trang_thai` | Số liệu thật từ CSDL; tự cập nhật khi có sự kiện WebSocket | e2e2, `tests/test_nhat_ky_cai_dat.py` | Hoạt động |
| Nút "Tải lại" (tổng quan) | như trên | Tải lại số liệu | e2e2 | Hoạt động |
| Ô "Tìm theo tên, mã hoặc phòng ban" | `GET /api/nhan_vien?tim=` | Lọc ngay khi gõ; không khớp: "Không có nhân viên nào khớp từ khóa." | e2e2 | Hoạt động |
| Nút "Thêm nhân viên" + hộp thoại (Mã, Họ tên, Danh xưng, Phòng ban, công tắc Đang hoạt động, "Thêm và chụp ảnh", "Hủy", "×") | `POST /api/nhan_vien` | Lỗi thiếu/sai hiện tại chỗ; xong thì mở hộp chụp 5 góc | e2e2 | Hoạt động |
| Nút "Sửa" | `PATCH /api/nhan_vien/{id}` | "Đã lưu …", bảng cập nhật | e2e2 | Hoạt động |
| Công tắc "Hoạt động" | `PATCH /api/nhan_vien/{id}` | Tắt: cổng không chào người này; lỗi thì công tắc trả lại vị trí cũ | e2e2, `tests/test_cong.py` | Hoạt động |
| Nút "Xóa" + hộp xác nhận ("Hủy" / "Xóa") | `DELETE /api/nhan_vien/{id}` | Hủy: không đổi; Xóa: xóa cả ảnh khuôn mặt, nhật ký cũ giữ tên | e2e2 | Hoạt động |
| Ảnh đại diện trong bảng | `GET /api/nhan_vien/{id}/anh` | Ảnh góc thẳng (giải mã); chưa có ảnh → chữ cái đầu | e2e2 | Hoạt động |
| Nút "Chụp ảnh" → hộp chụp 5 góc: chọn góc, "Chụp góc này"/"Chụp lại góc này", "Xóa ảnh" từng góc, "Cảnh mẫu", "Mở lại camera", "Xong", "×" | `PUT` / `DELETE /api/nhan_vien/{id}/khuon_mat/{goc}` | Chỉ chặn ảnh không dùng được (không mặt, nhiều mặt cùng cỡ, mặt < 40 px, tối đen, trắng xóa, nhòe hẳn, rõ là ảnh giả) và chụp nhầm người khác; ảnh hơi tối, hơi mờ, mặt hơi nhỏ vẫn lưu kèm lời nhắc màu vàng; "Đã đủ 5 góc" | e2e2 (2 test), `tests/test_nhan_vien.py` | Hoạt động |
| Nút "Xóa dữ liệu DEMO" (chỉ hiện khi còn DEMO) + xác nhận | `DELETE /api/du_lieu_demo` | Xóa 3 nhân viên DEMO, chạy lại `./chay.sh` không nạp lại | e2e2 | Hoạt động |
| Bộ lọc nhật ký: Từ ngày, Đến ngày, Loại, Tên, "Lọc", "Xóa lọc" | `GET /api/ra_vao?tu=&den=&loai=&tim=&trang=` | Bảng lọc; ngày ngược: "\"Từ ngày\" phải trước hoặc bằng \"đến ngày\"."; trống: "Không có lượt ra vào nào khớp bộ lọc." | e2e2 | Hoạt động |
| "Trang trước" / "Trang sau" | `GET /api/ra_vao?trang=` | 50 dòng/trang, nút vô hiệu kèm lý do ở trang đầu/cuối | e2e2 (vô hiệu), `test_nhat_ky_cai_dat.py::test_loc_va_phan_trang` | Hoạt động |
| "Xuất CSV" | `GET /api/ra_vao.csv?<bộ lọc hiện tại>` | File `nhat_ky_ra_vao_YYYYMMDD_HHMM.csv`, có BOM UTF-8 (Excel đọc đúng dấu), chống chèn công thức | e2e2 | Hoạt động |
| Cài đặt: các ô số (có ngưỡng tự mở cửa, giây lảng vảng, giây đi kèm), "Lưu cài đặt", "Điền giá trị mặc định" | `GET` / `PATCH /api/cai_dat` | Kiểm tra khoảng ở cả giao diện và máy chủ; cổng dùng ngay giá trị mới | e2e2, `test_nhat_ky_cai_dat.py` | Hoạt động |
| "Tải bản sao lưu (.zip)" | `GET /api/sao_luu` | Tải zip gồm `facegreet.db` (không tài khoản, không phiên) + `thong_tin.json` | e2e2, `tests/test_sao_luu.py` | Hoạt động |
| "Chọn file .zip sao lưu" + "Khôi phục" + xác nhận | `POST /api/khoi_phuc` | Nút vô hiệu đến khi chọn file; file hỏng: "Không khôi phục được: …"; đúng: thay dữ liệu, tự lưu bản cũ vào `du_lieu/sao_luu_tu_dong`, phiên đăng nhập giữ nguyên | e2e2, `test_sao_luu.py` | Hoạt động |
| Đánh giá: nút "Tải lại", bảng và đường ROC | `GET /api/danh_gia` | Số đo mục I đọc từ `danh_gia/ket_qua/*.json`; phần chưa đo hiện "Chưa đo" kèm lệnh chạy; file hỏng báo rõ | e2e7 `test_trang_danh_gia_chat_luong`, `tests/test_danh_gia.py` | Hoạt động |
| Nhãn kết nối, "Màn hình cổng", "Đăng xuất" | như trang cổng | như trang cổng | e2e2, e2e3 | Hoạt động |

## 5. Màn hình lỗi (dựng trong ứng dụng, `manHinhLoi` trong `ung-dung.js`)

| Phần tử | Gọi | Kết quả | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| 404 "Về trang chủ" | `/` | Địa chỉ không có trả HTTP 404 kèm màn hình tiếng Việt | e2e3, e2e6 | Hoạt động |
| 403 "Về màn hình cổng", "Đăng nhập tài khoản khác" | `/cong`, `/dang-nhap?doi=1` | Bảo vệ mở trang quản trị: nói rõ cần tài khoản nào | e2e3, e2e6 | Hoạt động |
| "Không mở được trang": "Thử lại", "Về trang chủ" | tải lại màn hình | Hiện khi không tải được phần giao diện (mất mạng) | đọc mã `ung-dung.js` | Hoạt động |

## 6. Quét hai chiều API ↔ giao diện (làm lại ở vòng 2)

Cách quét (chạy lại được):

```bash
grep -noE "@app\.(get|post|put|patch|delete|websocket)\(['\"][^'\"]*" backend/may_chu.py      # API máy chủ khai báo
grep -rnoE "(api|fetch)\(\`[^\`]*\`|(api|fetch)\('[^']*'|['\`]/api/[^'\`]*['\`]|/ws\b" web/js web/views   # lời gọi từ giao diện
```

| API | Được gọi bởi |
|---|---|
| `GET /api/suc_khoe` | `app.py` (chờ máy chủ sẵn sàng rồi mở trình duyệt), test e2e, giám sát. Không phải nút giao diện, giữ lại có chủ đích |
| `POST /api/dang_nhap` | trang/dang-nhap.js |
| `POST /api/dang_xuat` | chung.js `dangXuat` (cổng, quản trị) |
| `GET /api/phien/kiem_tra` | chung.js `layPhien` (bộ định tuyến, mọi màn hình) |
| `POST /api/cong/nhan_dien` | trang/cong.js (luồng nhận diện) |
| `POST /api/cong/vet` | trang/cong.js (vị trí vết cho luật bất thường) |
| `POST /api/cong/nhap_ma`, `POST /api/cong/goi_bao_ve` | trang/cong.js |
| `GET /api/yeu_cau`, `GET /api/yeu_cau/{id}/anh`, `POST /api/yeu_cau/{id}/{mo_cua,tu_choi,da_xu_ly}` | trang/cong.js |
| `GET /api/cong/trang_thai` | trang/cong.js, trang/quan-tri.js (Tổng quan) |
| `GET /api/nguoi_la`, `GET /api/nguoi_la/{id}/anh` | trang/cong.js |
| `POST /api/nguoi_la/{id}/cho_vao`, `/tu_choi`, `/dang_ky` | trang/cong.js |
| `GET`, `POST /api/nhan_vien`; `PATCH`, `DELETE /api/nhan_vien/{id}`; `GET /api/nhan_vien/{id}/anh` | trang/quan-tri.js |
| `PUT`, `DELETE /api/nhan_vien/{id}/khuon_mat/{goc}` | trang/quan-tri.js (hộp chụp) |
| `DELETE /api/du_lieu_demo` | trang/quan-tri.js |
| `GET /api/ra_vao`, `GET /api/ra_vao.csv` | trang/quan-tri.js |
| `GET /api/thong_ke` | trang/quan-tri.js |
| `GET /api/danh_gia` | trang/quan-tri.js (mục Đánh giá) |
| `GET`, `PATCH /api/cai_dat` | trang/quan-tri.js |
| `GET /api/sao_luu`, `POST /api/khoi_phuc` | trang/quan-tri.js |
| `GET /api/camera_gia`, `GET /api/camera_gia/anh/{ten}` | camera.js, camera-gia.js |
| WebSocket `/ws` | chung.js `ketNoiThoiGianThuc` |
| `GET /{đường dẫn}` | trả `index.html` cho các tuyến của ứng dụng, file tĩnh, 301 cho đường dẫn `.html` cũ |

Kết quả quét vòng 2: 37 tuyến máy chủ khai báo (35 API, WebSocket `/ws`, tuyến chung `/{đường dẫn}`), mỗi tuyến có ít nhất một nơi gọi; mọi lời gọi từ giao diện trúng một API có thật (mọi test e2e hỏng nếu có phản hồi 404/500 ngoài dự kiến). API bỏ ở vòng 2: `POST /api/cong/khung` (gửi cả khung, thay bằng `nhan_dien` + `vet`), `GET /api/camera_gia/{canh}/{i}` (khung camera giả nay dựng ở trình duyệt). Không có API mồ côi.

Quét phần tử chết: `grep -rn 'href="#"\|TODO\|alert(\|onclick=""' web` (trừ `vendor/`) không ra kết quả nào.
