# Bằng chứng kiểm tra gói (mục H4), vòng 2

Môi trường: Linux trên đám mây, Python 3.12.3, locale UTF-8 (như Git Bash), thư mục có dấu cách và chữ có dấu: `/tmp/kiem tra goi v2/Đồ án`. Ngày 06/12/2026.
Script kiểm tra nằm ngoài repo (không đưa vào gói). Gói tạo bằng `git archive` từ commit của nhánh `hoan-thien`, tự kiểm không có `.venv`, `__pycache__`, `du_lieu/`, `.db`, `.key`, `.git`, `danh_gia/du_lieu/`, và không có file `.sh`/`.py` xuống dòng CRLF.

Ghi chú: lần thử đầu chạy trong locale C, lệnh `unzip` của Linux đặt sai tên file `Đề tài.txt` (thành `#U0110#U1ec1 t#U00e0i.txt`). Gói đúng (cờ UTF-8 đã bật, Python đọc ra đúng tên). Git Bash, Windows Explorer và 7-Zip đều đọc cờ này. Lần thử dưới đây dùng locale UTF-8 và không còn khác biệt.

## Bước 1 đến 4: repo cũ (main) + .venv, dữ liệu cũ và trang vòng 1 giả lập + giải nén đè + lệnh xóa + `./chay.sh` lần 1
```
== 1. Lấy bản repo cũ (main) vào thư mục có dấu cách và chữ có dấu: /tmp/kiem tra goi v2/Đồ án
71458a4 Tái cấu trúc: tách backend, web, thêm tests
== 1b. Giả lập máy đã dùng bản cũ: .venv cũ (đánh dấu kiểu cũ) + dữ liệu cũ + trang .html của vòng 1
== 2. Giải nén đè
giải nén xong
== 3. Làm theo XOA_TRUOC_KHI_GIAI_NEN.txt (đúng lệnh trong file)
lệnh: while IFS= read -r f; do case "$f" in ""|"#"*) ;; *) rm -rf -- "$f" ;; esac; done < <(sed -n '/^--- BẮT ĐẦU ---$/,/^--- HẾT ---$/p' XOA_TRUOC_KHI_GIAI_NEN.txt | sed '1d;$d')
So sánh thư mục với nội dung gói (ngoài .git, du_lieu):
(hết danh sách khác)
-rwxr-xr-x
== 4. Chạy ./chay.sh lần 1
Tạo môi trường Python (.venv) bằng: python3.12
Python: 3.12.3
Cài thư viện (lần đầu mất vài phút, CẦN MẠNG INTERNET)...
2026-12-06 11:15:09 INFO facegreet.csdl: Đã chạy migration 0001_khoi_tao.sql
2026-12-06 11:15:09 INFO facegreet.csdl: Đã chạy migration 0002_yeu_cau_canh_bao.sql
2026-12-06 11:15:09 INFO facegreet.khoi_tao: Cơ sở dữ liệu: /tmp/kiem tra goi v2/Đồ án/du_lieu/facegreet.db (migration mới chạy: 0001_khoi_tao.sql, 0002_yeu_cau_canh_bao.sql)
2026-12-06 11:15:09 INFO facegreet.khoi_tao: Tài khoản demo: vừa tạo quantri, baove
2026-12-06 11:15:09 INFO facegreet.nhan_dien: Nạp model nhận diện xong trong 0.2 giây
2026-12-06 11:15:09 INFO facegreet.dich_vu: Tạo nhân viên #1 (DEMO-01)
2026-12-06 11:15:10 INFO facegreet.dich_vu: Tạo nhân viên #2 (DEMO-02)
2026-12-06 11:15:11 INFO facegreet.dich_vu: Tạo nhân viên #3 (DEMO-03)
2026-12-06 11:15:11 INFO facegreet.khoi_tao: Nhân viên DEMO: vừa nạp 3 người
Cổng 8900 đang bị chương trình khác dùng -> chuyển sang cổng 8901.
2026-12-06 11:15:13 INFO facegreet.nhan_dien: Nạp model nhận diện xong trong 0.3 giây

================================================================
  FaceGreet đã chạy:  http://127.0.0.1:8901
  Tài khoản demo (quản trị):  quantri / quantri123
  Tài khoản demo (bảo vệ):  baove / baove123
  Dừng máy chủ: bấm Ctrl + C trong cửa sổ này.
================================================================

```
Sau bước 3: `web/js/cong.js`, `web/dang-nhap.html` (vòng 1) và `.venv` cũ đã bị xóa; thư mục khớp đúng nội dung gói (197 file), chỉ thêm `.git` và `du_lieu/`. Log lần 1 và lần 2: 0 dòng WARNING/ERROR.

## Bước 5: bấm các luồng chính (Chromium, sau lần chạy 1)
```
trang chủ: FaceGreet · Cổng văn phòng nhận diện khuôn mặt
camera: Đang dùng CAMERA GIẢ (DEMO) | Bộ theo mặt: sẵn sàng | Nhận diện: sẵn sàng
lời chào: Chào buổi trưa, chị Hà!
số đo: Video 29 hình/giây · tìm mặt 30 lần/giây, 8 ms · nhận diện 130 ms
lời chào: Xin chào, hệ thống chưa nhận ra bạn | chờ: 1
nhan-vien -> http://127.0.0.1:8901/quan-tri/nhan-vien | Nhân viên · Quản trị · FaceGreet
nhat-ky -> http://127.0.0.1:8901/quan-tri/nhat-ky | Nhật ký · Quản trị · FaceGreet
cai-dat -> http://127.0.0.1:8901/quan-tri/cai-dat | Cài đặt · Quản trị · FaceGreet
sao-luu -> http://127.0.0.1:8901/quan-tri/sao-luu | Sao lưu · Quản trị · FaceGreet
danh-gia -> http://127.0.0.1:8901/quan-tri/danh-gia | Đánh giá · Quản trị · FaceGreet
tong-quan -> http://127.0.0.1:8901/quan-tri/tong-quan | Tổng quan · Quản trị · FaceGreet
nhật ký dòng: 1
LỖI: không có
```

## Bước 6: `./chay.sh` lần 2 (lần 1 vẫn đang chạy nên cổng bận) và bấm các luồng còn lại
```
Python: 3.12.3
Thư viện: đã cài đủ.
2026-12-06 11:16:08 INFO facegreet.khoi_tao: Cơ sở dữ liệu: /tmp/kiem tra goi v2/Đồ án/du_lieu/facegreet.db (migration mới chạy: không có)
2026-12-06 11:16:08 INFO facegreet.khoi_tao: Tài khoản demo: đã có sẵn
2026-12-06 11:16:08 INFO facegreet.khoi_tao: Nhân viên DEMO: đã nạp từ trước (hoặc đã bị xóa có chủ ý)
Cổng 8900 đang bị chương trình khác dùng -> chuyển sang cổng 8902.
2026-12-06 11:16:09 INFO facegreet.nhan_dien: Nạp model nhận diện xong trong 0.3 giây

================================================================
  FaceGreet đã chạy:  http://127.0.0.1:8902
  Tài khoản demo (quản trị):  quantri / quantri123
  Tài khoản demo (bảo vệ):  baove / baove123
  Dừng máy chủ: bấm Ctrl + C trong cửa sổ này.
================================================================

2026-12-06 11:16:13 INFO facegreet.may_chu: Đăng nhập: baove (bao_ve)
2026-12-06 11:16:16 INFO facegreet.dich_vu: Yêu cầu/cảnh báo #1 loại goi_bao_ve ở baove:cong-chinh
2026-12-06 11:16:18 INFO facegreet.may_chu: Đăng nhập: quantri (quan_tri)
2026-12-06 11:16:21 INFO facegreet.sao_luu: Tạo bản sao lưu sao_luu_facegreet_20261206_111621.zip
2026-12-06 11:16:21 INFO facegreet.sao_luu: Đã khôi phục từ bản sao lưu tạo lúc 2026-12-06 11:16:21; bản cũ lưu ở /tmp/kiem tra goi v2/Đồ án/du_lieu/sao_luu_tu_dong/truoc_khoi_phuc_20261206_111621_720091.db
2026-12-06 11:16:21 INFO facegreet.may_chu: quantri đã khôi phục dữ liệu
Terminated

LỖI: Máy chủ dừng với mã 143.
Hãy chụp lại toàn bộ chữ phía trên nếu cần hỗ trợ.
  ĐẠT: người lạ vào hàng chờ, bảo vệ bấm Cho vào
  ĐẠT: Gọi bảo vệ
  bảo vệ mở /quan-tri: Không đủ quyền
  ĐẠT: xuất CSV: nhat_ky_ra_vao_20261206_1116.csv
  ĐẠT: sao lưu: sao_luu_facegreet_20261206_111621.zip
  ĐẠT: khôi phục
  ĐẠT: đăng xuất
LỖI: ['error: Failed to load resource: the server responded with a status of 403 (Forbidden)']
```
Dòng lỗi console 403 là do script cố ý mở `/quan-tri` bằng tài khoản bảo vệ (kiểm tra trái quyền): máy chủ trả HTTP 403 kèm màn hình "Không đủ quyền", Chromium ghi lại mã 403 của trang. Đây là hành vi đúng.

## Chưa kiểm được
- Windows thật với Git Bash, `py` launcher.
- Webcam thật.
- Trình duyệt khác Chromium.
