# Trợ lý trực cổng khu đô thị

Bài cuối kỳ môn Thực tập doanh nghiệp: **nhận diện khuôn mặt qua camera và chào hỏi được tên**.
Phạm vi mở rộng tham khảo đề SC-20 (giám sát ra vào và kiểm soát cửa).

## Trang web
Mở http://127.0.0.1:8000 sẽ vào trang chủ giới thiệu. Từ đó mở màn hình cổng hoặc đăng nhập trang quản lý (`quantri.html`).

Trang quản lý có menu đặt ở cạnh trái với 4 mục (mục con hiện ngay bên dưới; trên điện thoại menu chuyển lên trên):

| Mục | Bên trong |
|---|---|
| Trực cổng | hai camera nhận diện, người vừa vào |
| Cư dân và khách | hồ sơ đã đăng ký, vé khách QR |
| Nhật ký | lượt vào, báo cáo, thử sự cố |
| Cài đặt | giao diện (ngôn ngữ, chế độ, màu), hệ thống |

Bảo vệ chỉ thấy phần được phép; mục Cài đặt có ổ khóa và không bấm được.

Cài đặt giao diện: tiếng Việt hoặc tiếng Anh; sáng, tối hoặc trung tính; ba màu. Lựa chọn lưu trong trình duyệt. Bản tiếng Anh chỉ đổi chữ trên trang (từ điển ở `web/tu_dien.js`); file tải về (CSV, biên bản), câu trả lời của AI và dữ liệu tự nhập vẫn là tiếng Việt, ô gõ cho trợ lý chỉ hiểu tiếng Việt. Hiệu ứng chuyển mục cần Chrome hoặc Edge bản mới.

## Chạy
```bash
bash chay.sh
```
Cần Python 3.11. Lần đầu cài thư viện và tải model nên lâu. Trình duyệt tự mở http://127.0.0.1:8000.
Dừng bằng `Ctrl + C`.

## Tài khoản ban đầu
| Tên đăng nhập | Mật khẩu | Vai trò |
|---|---|---|
| `admin` | `admin123` | Quản lý an ninh: toàn bộ chức năng |
| `baove` | `baove123` | Bảo vệ trực: xem camera, lượt vào, vé khách |

Đổi mật khẩu ở **Cài đặt → Hệ thống**. Đổi rồi thì nút đăng nhập nhanh của tài khoản đó biến mất.

## Màn hình cổng
- Màn hình cổng: `http://127.0.0.1:8000/cong.html`

Một laptop một webcam: một điểm dùng camera, điểm kia bấm **Dùng video mô phỏng** và chọn file mp4/webm.
Mở mỗi điểm trong một **cửa sổ** riêng (tab bị ẩn có thể ngừng gửi hình).

## Kịch bản demo
1. Đăng nhập `admin`, vào **Cư dân và khách**, chụp 5 ảnh của mình.
2. Mở cổng 1: được chào tên.
3. Bấm "Dùng video mô phỏng" ở màn hình cổng, chọn video có người lạ: màn hình báo chưa nhận ra, liên hệ bảo vệ.
4. Cư dân đã đăng ký đứng trước camera: được chào đúng tên và cửa mở.
5. Tạo **Vé khách**, đưa mã QR (trên điện thoại) vào camera cổng 1: được chào tên.
6. Giơ ảnh trên điện thoại: kiểm tra chống giả mạo.

Người lạ do bảo vệ tại cổng xử lý: web không tạo vụ việc và không lưu ảnh người lạ.

## Mô phỏng và thống kê
- Trang **Mô phỏng**: 7 kịch bản (ngày thường, ban đêm, cố mở cửa, khói nhiễu, cháy, mất điện, mất kết nối).
  Khóa cửa theo luật ưu tiên và liệt kê xung đột; đèn chọn theo tổng chi phí điện, tiện nghi, an toàn (chỉnh được trọng số).
- **Báo cáo**: lượt vào theo điểm, theo ngày, theo giờ và thời gian xử lý.
- Trang **Lượt vào** lọc theo tên, điểm, loại và tải file CSV. Mất kết nối máy chủ thì trang quản lý hiện cảnh báo và tự nối lại.

## Đối chiếu đề SC-20
| Yêu cầu | Trạng thái |
|---|---|
| Web 2 vai trò, một cổng ra vào mô phỏng | Có |
| Phân biệt cư dân, khách, người lạ | Có |
| Từ 2 hành vi bất thường | Không có trên web (chỉ còn trong mô phỏng) |
| Đề xuất mở cửa, cảnh báo, người duyệt | Không có trên web |
| Nhật ký ra vào, làm mờ khuôn mặt | Có |
| Khách mời bằng QR | Có |
| Rủi ro theo giờ và khu | Không có trên web |
| Dự phòng khi nhận diện thất bại | Có: vé QR, bảo vệ tại cổng |
| Thống kê lưu lượng, báo cáo sự cố | Có thống kê lưu lượng, không có báo cáo sự cố |
| Kiểm tra xung đột luật, đa mục tiêu, mô hình số | Có ở mức đơn giản |
| Deploy lên mạng, Docker | Chưa |
| Công nghệ gợi ý (YOLO, LangGraph, Postgres, React, vector DB) | Không dùng: thay bằng YuNet + model nhận diện tự tinh chỉnh (MobileNetV2), luồng agent viết tay, SQLite, JavaScript thuần |

## Cấu trúc
| File | Việc |
|---|---|
| `backend/face_core.py` | Tìm mặt, tạo vector, danh sách người. Model mặc định: `model_tinh_chinh.onnx` (notebook 01), đặt `MO_HINH=arcface` để dùng bản cũ |
| `backend/model_tinh_chinh.onnx` | Model MobileNetV2 đã tinh chỉnh cho ảnh tối / mờ / nhỏ (xem notebook 01). Ngưỡng nằm ở `NGUONG_THEO_MO_HINH` trong `face_core.py` |
| `backend/theo_doi.py` | Xét nhiều khung hình rồi mới kết luận |

Mỗi khung hình: luồng nhanh chỉ tìm vị trí mặt (YuNet, vài chục ms) để ô vuông bám theo; luồng nền nhận ra tên và quyết định chào. Đăng ký người cũng dùng YuNet nên mất khoảng 0,1 giây mỗi ảnh.

| `backend/dich_vu.py` | Cổng ra vào, cửa, vé khách (phần vụ việc đang tắt) |
| `backend/mo_hinh.py` | Mô hình số: luật khóa cửa, đèn, kịch bản sự cố |
| `backend/agent.py` | Đánh giá mức độ, đề xuất, hiểu câu trả lời |
| `backend/kho.py` | Cơ sở dữ liệu SQLite |
| `backend/ma_hoa.py` | Mã hóa dữ liệu khuôn mặt |
| `backend/may_chu.py` | API, đăng nhập |
| `web/` | Giao diện (HTML, CSS, JavaScript) |

Kiểm tra quy tắc: `.venv/Scripts/python tests/kiem_thu.py` (không đo độ chính xác nhận diện).

## Dữ liệu và quyền riêng tư
- Dữ liệu ở `du_lieu/`, khóa mã hóa ở `khoa_du_lieu.key`. **Mất file khóa thì mất dữ liệu khuôn mặt.** Cả hai không đưa lên GitHub.
- Mã hóa chỉ bảo vệ khi riêng thư mục dữ liệu bị chép đi; ai lấy được cả máy vẫn đọc được.
- Cơ sở dữ liệu không mã hóa họ tên và thông tin hồ sơ.
- Chỉ đăng ký người đã đồng ý.

## Hạn chế
- Chạy trên một máy; cửa là mô phỏng, chưa nối khóa thật.
- Lảng vảng và đi kèm là quy tắc theo thời gian và số khuôn mặt trong một camera, chưa phân tích hành vi hay hướng đi.
- Cố mở cửa, cháy, mất điện chỉ có trong mô phỏng, chưa nối cảm biến thật. Mô hình số ở mức đơn giản.
- Vé QR xác nhận người cầm mã, không xác nhận khuôn mặt.
- Chưa đo độ chính xác trên webcam thật; chống giả mạo chưa được đo.
