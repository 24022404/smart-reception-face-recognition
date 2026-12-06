# Bằng chứng kiểm tra gói (mục H4)

Môi trường: Linux trên đám mây, Python 3.12.3, thư mục có dấu cách và chữ có dấu: `/tmp/kiem tra goi/Đồ án`. Ngày 06/12/2026.

## Bước 1 đến 3: repo cũ (main) + .venv và dữ liệu cũ giả lập + giải nén đè + làm theo danh sách xóa
```
== 1. Lấy bản repo cũ (main) vào thư mục có dấu cách và chữ có dấu
71458a4 Tái cấu trúc: tách backend, web, thêm tests
== 1b. Giả lập máy đã dùng bản cũ: .venv cũ + dữ liệu cũ
backend: __init__.py agent.py cau_hinh.py dich_vu.py face_core.py kho.py ma_hoa.py may_chu.py mo_hinh.py model_tinh_chinh.onnx theo_doi.py  web: chung.js cong.html cong.js cong.svg font giao_dien.js hinh.js index.html pho.svg pho_nho.svg quantri.html quantri.js style.css trangchu.js tu_dien.js 
== 2. Giải nén đè
giải nén xong
== 3. Làm theo XOA_TRUOC_KHI_GIAI_NEN.txt (đúng lệnh trong file)
lệnh: while IFS= read -r f; do case "$f" in ""|"#"*) ;; *) rm -rf -- "$f" ;; esac; done < <(sed -n '/^--- BẮT ĐẦU ---$/,/^--- HẾT ---$/p' XOA_TRUOC_KHI_GIAI_NEN.txt | sed '1d;$d')
đã xóa: backend/agent.py
đã xóa: backend/face_core.py
đã xóa: backend/model_tinh_chinh.onnx
đã xóa: web/quantri.html
đã xóa: web/style.css
đã xóa: .venv
git status (file cũ còn sót, ngoài du_lieu):
48
== 4. Chạy ./chay.sh lần 1
So sánh thư mục với nội dung gói: không thừa file nào, không thiếu file nào (comm giữa unzip -Z1 và find).
```

## Bước 4: ./chay.sh lần 1
```
Tạo môi trường Python (.venv) bằng: python3.12
Python: 3.12.3
Cài thư viện (lần đầu mất vài phút, CẦN MẠNG INTERNET)...
2026-12-06 08:44:12 INFO facegreet.csdl: Đã chạy migration 0001_khoi_tao.sql
2026-12-06 08:44:12 INFO facegreet.khoi_tao: Cơ sở dữ liệu: /tmp/kiem tra goi/Đồ án/du_lieu/facegreet.db (migration mới chạy: 0001_khoi_tao.sql)
2026-12-06 08:44:13 INFO facegreet.khoi_tao: Tài khoản demo: vừa tạo quantri, baove
2026-12-06 08:44:13 INFO facegreet.nhan_dien: Nạp model nhận diện xong trong 0.2 giây
2026-12-06 08:44:13 INFO facegreet.dich_vu: Tạo nhân viên #1 (DEMO-01)
2026-12-06 08:44:13 INFO facegreet.dich_vu: Tạo nhân viên #2 (DEMO-02)
2026-12-06 08:44:14 INFO facegreet.dich_vu: Tạo nhân viên #3 (DEMO-03)
2026-12-06 08:44:15 INFO facegreet.khoi_tao: Nhân viên DEMO: vừa nạp 3 người
2026-12-06 08:44:16 INFO facegreet.nhan_dien: Nạp model nhận diện xong trong 0.2 giây

================================================================
  FaceGreet đã chạy:  http://127.0.0.1:8000
  Tài khoản demo (quản trị):  quantri / quantri123
  Tài khoản demo (bảo vệ):  baove / baove123
  Dừng máy chủ: bấm Ctrl + C trong cửa sổ này.
================================================================

2026-12-06 08:44:33 INFO facegreet.may_chu: Đăng nhập: baove (bao_ve)
2026-12-06 08:44:37 INFO facegreet.dich_vu: Người lạ mới #1 vào hàng chờ
2026-12-06 08:44:38 INFO facegreet.may_chu: Đăng nhập: quantri (quan_tri)
2026-12-06 08:44:38 INFO facegreet.sao_luu: Tạo bản sao lưu sao_luu_facegreet_20261206_084438.zip
2026-12-06 08:44:38 INFO facegreet.sao_luu: Đã khôi phục từ bản sao lưu tạo lúc 2026-12-06 08:44:38; bản cũ lưu ở /tmp/kiem tra goi/Đồ án/du_lieu/sao_luu_tu_dong/truoc_khoi_phuc_20261206_084438_335179.db
2026-12-06 08:44:38 INFO facegreet.may_chu: quantri đã khôi phục dữ liệu
```
Bấm các luồng chính bằng Playwright (`luong_chinh.py`):
```
  ĐẠT: trang mở đầu mở được
  ĐẠT: đăng nhập bảo vệ
  ĐẠT: không có webcam -> camera giả, lý do: Không tìm thấy webcam trên máy này.
  ĐẠT: cổng chào: Chào buổi sáng, chị Hà!
  ĐẠT: người lạ vào hàng chờ
  ĐẠT: bảo vệ duyệt cho vào
  ĐẠT: đăng xuất
  ĐẠT: đăng nhập quản trị
  ĐẠT: danh sách nhân viên DEMO
  ĐẠT: nhật ký có lượt của chị Hà: Trang 1/1 · 2 lượt
  ĐẠT: xuất CSV: nhat_ky_ra_vao_20261206_0844.csv
  ĐẠT: sao lưu: sao_luu_facegreet_20261206_084438.zip
  ĐẠT: khôi phục: Đã khôi phục bản sao lưu tạo lúc 06/12/2026 08:44: 3 nhân viên, 2 lượt ra vào. Bản trước đ
Lỗi console: không có
```

## Bước 5: dừng bằng Ctrl+C (SIGINT), chạy ./chay.sh lần 2
```
Python: 3.12.3
Thư viện: đã cài đủ.
2026-12-06 08:44:50 INFO facegreet.khoi_tao: Cơ sở dữ liệu: /tmp/kiem tra goi/Đồ án/du_lieu/facegreet.db (migration mới chạy: không có)
2026-12-06 08:44:50 INFO facegreet.khoi_tao: Tài khoản demo: đã có sẵn
2026-12-06 08:44:50 INFO facegreet.khoi_tao: Nhân viên DEMO: đã nạp từ trước (hoặc đã bị xóa có chủ ý)
2026-12-06 08:44:51 INFO facegreet.nhan_dien: Nạp model nhận diện xong trong 0.3 giây

================================================================
  FaceGreet đã chạy:  http://127.0.0.1:8000
  Tài khoản demo (quản trị):  quantri / quantri123
  Tài khoản demo (bảo vệ):  baove / baove123
  Dừng máy chủ: bấm Ctrl + C trong cửa sổ này.
================================================================

2026-12-06 08:44:53 INFO facegreet.may_chu: Đăng nhập: baove (bao_ve)
2026-12-06 08:45:09 INFO facegreet.may_chu: Đăng nhập: baove (bao_ve)
2026-12-06 08:45:13 INFO facegreet.may_chu: Đăng nhập: quantri (quan_tri)
2026-12-06 08:45:13 INFO facegreet.sao_luu: Tạo bản sao lưu sao_luu_facegreet_20261206_084513.zip
2026-12-06 08:45:13 INFO facegreet.sao_luu: Đã khôi phục từ bản sao lưu tạo lúc 2026-12-06 08:45:13; bản cũ lưu ở /tmp/kiem tra goi/Đồ án/du_lieu/sao_luu_tu_dong/truoc_khoi_phuc_20261206_084513_582608.db
2026-12-06 08:45:13 INFO facegreet.may_chu: quantri đã khôi phục dữ liệu
```
```
  ĐẠT: trang mở đầu mở được
  ĐẠT: đăng nhập bảo vệ
  ĐẠT: không có webcam -> camera giả, lý do: Không tìm thấy webcam trên máy này.
  ĐẠT: cổng chào: Chào buổi sáng, chị Hà!
  ĐẠT: người lạ này đã được duyệt trong 60 phút qua -> không vào hàng chờ lần nữa: "Bảo vệ đã cho vào. Mời bạn vào."
  ĐẠT: đăng xuất
  ĐẠT: đăng nhập quản trị
  ĐẠT: danh sách nhân viên DEMO
  ĐẠT: nhật ký có lượt của chị Hà: Trang 1/1 · 2 lượt
  ĐẠT: xuất CSV: nhat_ky_ra_vao_20261206_0845.csv
  ĐẠT: sao lưu: sao_luu_facegreet_20261206_084513.zip
  ĐẠT: khôi phục: Đã khôi phục bản sao lưu tạo lúc 06/12/2026 08:45: 3 nhân viên, 2 lượt ra vào. Bản trước đ
Lỗi console: không có
```

## Bước 6: bỏ qua danh sách xóa, để nguyên .venv của bản cũ
```
Thư mục .venv không phải do bản này tạo (hoặc tạo chưa xong) -> xóa và tạo lại.
Tạo môi trường Python (.venv) bằng: python3.12
Python: 3.12.3
Cài thư viện (lần đầu mất vài phút, CẦN MẠNG INTERNET)...
```

## Bước 7: chạy thêm một lần khi cổng 8000 đang bận
```
Cổng 8000 đang bị chương trình khác dùng -> chuyển sang cổng 8001.
  FaceGreet đã chạy:  http://127.0.0.1:8001
```
