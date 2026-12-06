# Tiến độ hoàn thiện FaceGreet

Quy ước trạng thái: `XONG` (có bằng chứng), `DANG LAM`, `CHUA`, `LOI` (đã thấy lỗi, chưa sửa).
Mỗi mục ghi bằng chứng: lệnh đã chạy và kết quả in ra, hoặc đường dẫn ảnh chụp.

## Giai đoạn 0: Khảo sát bản hiện tại (main, commit 71458a4) — XONG

Môi trường khảo sát: Linux trên đám mây, Python 3.11.15, không có webcam, không có Windows.

| Việc | Kết quả | Bằng chứng |
|---|---|---|
| Cài `requirements.txt` cũ | Chạy được, nhưng nặng: tensorflow 2.21 + deepface + 3 bản opencv chồng nhau (opencv-python, opencv-contrib-python, opencv-contrib-python-headless) | `pip install -r requirements.txt` thoát mã 0 |
| Test cũ `python tests/kiem_thu.py` | 62/62 tình huống đạt. Đây là test luật (agent, mô phỏng, mã hóa), không có test API, quyền, đường lỗi | dòng cuối: `Kết quả: 62/62 tình huống đạt` |
| Chạy `python app.py` | Lên sau khoảng 7 giây. Lần đầu **phải có mạng**: tự tải YuNet từ media.githubusercontent.com và 2 model MiniFASNet (.h5) từ github.com vào `~/.deepface`. Không có mạng thì chống giả mạo tắt | log khởi động có dòng `Downloading... 2.7_80x80_MiniFASNetV2.h5` |
| Trang `/`, `/cong.html`, `/quantri.html` | Đều trả 200, không lỗi console | ảnh `docs/anh/khao_sat/*.png` |
| Đăng nhập `admin/admin123` | Trả 200 | `curl /api/dang_nhap` |

### Khác biệt so với phạm vi yêu cầu
1. Đề tài bản cũ là "cổng khu đô thị" (cư dân, vé khách QR, mô phỏng sự cố, agent LLM, giao diện tiếng Anh). Phạm vi mới là cổng văn phòng, nhân viên, hàng chờ người lạ.
2. Không có hàng chờ người lạ: README cũ ghi rõ "web không tạo vụ việc và không lưu ảnh người lạ".
3. Không có trang mở đầu 3D (Three.js), không có màn chờ, không có bản dự phòng.
4. Phiên đăng nhập giữ trong bộ nhớ (khởi động lại là mất), giới hạn sai tính chung cho mọi người (5 lần/phút toàn hệ thống: một người gõ sai làm khóa cả bảo vệ), không có mã CSRF (chỉ kiểm tra header Origin).
5. Mật khẩu ban đầu nằm cứng trong mã (`TAI_KHOAN` trong may_chu.py).
6. Không có migration: bảng tạo bằng `CREATE TABLE IF NOT EXISTS` rải rác trong 2 file cơ sở dữ liệu (`danh_ba.db`, `vu_viec.db`) cộng file `cai_dat.json`.
7. Không có camera giả bật bằng biến môi trường (chỉ có nút chọn file video thủ công).
8. `chay.sh` đòi đúng Python 3.11 (`py -3.11`), máy có 3.10 hoặc 3.12 sẽ dừng.
9. File khóa mã hóa nằm ngoài thư mục dữ liệu, ở thư mục gốc repo (`khoa_du_lieu.key`).
10. Lỗi giao diện thấy ngay: ở màn hình cổng, thông báo lỗi che mất hai nút bên dưới; câu lỗi lẫn tiếng Anh ("Requested device not found") — ảnh `docs/anh/khao_sat/cong.png`.

### Quyết định sau khảo sát
Viết lại phần lớn theo phạm vi mới, giữ lại model nhận diện đã tinh chỉnh (`model_tinh_chinh.onnx`, ngưỡng 0.57 từ notebook 01) và ý tưởng xác nhận qua nhiều khung hình. Bỏ tensorflow và deepface: mọi model chạy bằng onnxruntime và OpenCV. Lý do và các giả định ghi ở `docs/gia_dinh.md`.
