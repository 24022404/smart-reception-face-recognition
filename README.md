# FaceGreet: nhận diện khuôn mặt ở cổng văn phòng

Đồ án môn Thực tập doanh nghiệp. Camera ở cổng nhận ra nhân viên, chào theo tên và danh xưng ("Chào buổi sáng, chị Hà!"), ghi giờ đến. Người lạ bị chụp ảnh và vào hàng chờ để bảo vệ cho vào, từ chối, hoặc quản trị đăng ký thành nhân viên. Ảnh in và ảnh trên màn hình điện thoại bị phát hiện, không được chào.

![Màn hình cổng](docs/anh/cong_1280.jpg)

Mọi thứ chạy trên một máy trong mạng nội bộ, **không cần Internet** khi chạy (chỉ cần mạng lần đầu để cài thư viện Python).

## 1. Cài đặt và chạy trên Windows

Cần có:
- **Python 3.10, 3.11 hoặc 3.12** (tải ở https://www.python.org, khi cài đánh dấu "Add python.exe to PATH").
- **Git Bash** (đi kèm Git for Windows, https://git-scm.com).
- Trình duyệt Chrome, Edge hoặc Firefox bản mới. Webcam là tùy chọn: không có webcam thì hệ thống dùng camera giả.

Mở Git Bash ở thư mục repo rồi chạy đúng một lệnh:

```bash
./chay.sh
```

Lệnh này tự làm hết, chạy lại bao nhiêu lần cũng được (bước nào xong rồi thì bỏ qua):
1. tìm Python 3.10 đến 3.12 (`py -3.12`, `py -3.11`, `py -3.10`, rồi `python3`, `python`) và tạo môi trường riêng `.venv`;
2. cài thư viện trong `requirements.txt` (lần đầu vài phút, **cần mạng**);
3. kiểm tra 3 model ONNX trong `mo_hinh/` (có sẵn trong gói; thiếu hoặc hỏng mới tải lại, khi đó báo rõ cần mạng);
4. tạo cơ sở dữ liệu `du_lieu/facegreet.db`, chạy migration, tạo tài khoản demo và 3 nhân viên DEMO;
5. chạy máy chủ, tự mở trình duyệt vào trang mở đầu, in địa chỉ và tài khoản demo.

Dừng: bấm `Ctrl + C` trong cửa sổ Git Bash. Cổng 8000 bị chương trình khác chiếm thì tự chuyển sang cổng trống kế tiếp và in ra cổng mới.

Linux và macOS chạy cùng lệnh `./chay.sh`.

### Tài khoản demo

| Vai trò | Tên đăng nhập | Mật khẩu | Được làm |
|---|---|---|---|
| Quản trị | `quantri` | `quantri123` | mọi chức năng |
| Bảo vệ | `baove` | `baove123` | màn hình cổng: xem camera, cho vào, từ chối người lạ |

Đổi mật khẩu (hỏi mật khẩu mới, không hiện khi gõ, đăng xuất mọi phiên cũ):

```bash
.venv/Scripts/python -m backend.khoi_tao --dat-mat-khau quantri     # Windows
.venv/bin/python -m backend.khoi_tao --dat-mat-khau quantri         # Linux, macOS
```

### Camera giả (không cần webcam, không dùng mặt thật)

```bash
FACEGREET_CAMERA_GIA=1 ./chay.sh
```

Màn hình cổng phát khung hình mẫu DEMO dựng từ 5 ảnh mặt tổng hợp (người không có thật, xem `mau_demo/NGUON.md`) và có ô "Cảnh mẫu" để chọn: nhân viên đi vào, người lạ đi vào, giơ ảnh trên điện thoại, người mới xoay mặt (để thử đăng ký), không có ai. Không bật biến này mà trình duyệt không có webcam hoặc bị từ chối quyền camera thì trang tự chuyển sang camera giả và ghi rõ lý do.

## 2. Dùng thử từng tính năng

| Tính năng | Cách thử |
|---|---|
| Trang mở đầu 3D | Mở `http://127.0.0.1:8000`. Máy yếu, bật "giảm chuyển động" của hệ điều hành, hoặc thêm `?anh_tinh=1` thì thấy ảnh tĩnh |
| Chào nhân viên | Đăng nhập `baove`, chọn cảnh "Nhân viên DEMO đi vào": sau khoảng 1 giây hiện "Chào buổi …, chị Hà!", nhật ký có lượt mới |
| Chống giả mạo | Chọn cảnh "Giơ ảnh nhân viên trên màn hình điện thoại": hiện "Phát hiện giả mạo: màn hình", không chào |
| Người lạ | Chọn "Người lạ DEMO đi vào": hiện trong "Hàng chờ người lạ" kèm ảnh; bấm "Cho vào" hoặc "Từ chối" |
| Đăng ký từ hàng chờ | Đăng nhập `quantri`, mở Màn hình cổng, cảnh "Người mới DEMO xoay mặt", bấm "Đăng ký nhân viên" ở mục hàng chờ. Vài giây sau cổng chào bằng tên mới |
| Thêm nhân viên, chụp 5 góc | Quản trị → Nhân viên → "Thêm nhân viên" → hộp chụp: bấm "Chụp góc này" 5 lần |
| Sửa, bật/tắt, xóa | Các nút trên từng dòng của bảng Nhân viên |
| Nhật ký, lọc, CSV | Quản trị → Nhật ký: lọc theo ngày, loại, tên; "Xuất CSV" xuất đúng bộ lọc (mở được bằng Excel, đúng dấu tiếng Việt) |
| Thống kê | Quản trị → Tổng quan |
| Ngưỡng nhận diện | Quản trị → Cài đặt (có giới hạn hợp lệ cho từng ô) |
| Sao lưu, khôi phục | Quản trị → Sao lưu: tải `.zip`, rồi chọn file và "Khôi phục" |
| Phân quyền | Đăng nhập `baove` rồi mở `/quan-tri.html`: trang "Không đủ quyền". Gọi thẳng API quản trị cũng bị từ chối (403) |
| Khóa đăng nhập | Gõ sai mật khẩu 5 lần: tạm khóa 15 phút |
| Mất kết nối | Đang mở màn hình cổng thì dừng máy chủ: hiện "Mất kết nối máy chủ, thử lại sau N giây" và "Mất camera"; chạy lại `./chay.sh` thì trang tự nối lại |

Danh sách đầy đủ từng nút, API nó gọi và kết quả: [docs/kiem_ke_chuc_nang.md](docs/kiem_ke_chuc_nang.md).

## 3. Cấu hình (biến môi trường)

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `FACEGREET_CONG` | `8000` | cổng web (bận thì tự thử 19 cổng kế tiếp) |
| `FACEGREET_HOST` | `127.0.0.1` | địa chỉ lắng nghe; `0.0.0.0` để máy khác trong mạng nội bộ mở được (nên đặt sau HTTPS) |
| `FACEGREET_CAMERA_GIA` | `0` | `1`: bắt buộc dùng camera giả |
| `FACEGREET_MO_TRINH_DUYET` | `1` | `0`: không tự mở trình duyệt |
| `FACEGREET_DU_LIEU` | `du_lieu/` | thư mục cơ sở dữ liệu, khóa mã hóa, log, sao lưu tự động |
| `FACEGREET_MO_HINH` | `mo_hinh/` | thư mục model ONNX |
| `FACEGREET_NGAY_GIU_ANH` | `7` | số ngày giữ ảnh người lạ (giá trị khởi đầu; sau đó chỉnh trong Cài đặt) |
| `FACEGREET_PHUT_PHIEN` | `480` | phiên đăng nhập hết hạn sau ngần này phút |
| `FACEGREET_SO_LAN_SAI`, `FACEGREET_PHUT_KHOA` | `5`, `15` | số lần đăng nhập sai và số phút khóa |
| `FACEGREET_KHUNG_TOI_DA_KB` | `1536` | dung lượng tối đa một ảnh gửi lên (KB) |
| `FACEGREET_SAO_LUU_TOI_DA_MB` | `200` | dung lượng tối đa file khôi phục (MB) |
| `FACEGREET_GIAY_CHO_CSDL` | `3` | số giây chờ khi cơ sở dữ liệu đang bận |
| `FACEGREET_LOG` | `INFO` | mức log (`DEBUG`, `INFO`, `WARNING`) |

Log ghi ở `du_lieu/log/facegreet.log` (xoay vòng) và in ra cửa sổ.

## 4. Kiến trúc

```
Trình duyệt (HTML + JS thuần, Three.js)          Máy chủ FastAPI (app.py)
  web/index.html     trang mở đầu 3D               backend/may_chu.py    API, phân quyền, CSRF, WebSocket /ws
  web/dang-nhap.html                                backend/dich_vu.py    nghiệp vụ: nhân viên, cổng, hàng chờ, nhật ký
  web/cong.html  --- POST ảnh JPEG mỗi 0,2 s -->    backend/nhan_dien.py  YuNet (tìm mặt) -> căn mặt -> model tinh chỉnh (vector 512)
                 <-- kết quả + sự kiện WebSocket --                       + model chống giả mạo (thật / ảnh in / màn hình)
  web/quan-tri.html                                 backend/bao_mat.py    mật khẩu scrypt, phiên trong CSDL, khóa đăng nhập
                                                    backend/ma_hoa.py     mã hóa Fernet ảnh và vector khuôn mặt
                                                    backend/csdl.py       SQLite (WAL) + migrations/*.sql
                                                    backend/sao_luu.py    sao lưu / khôi phục có kiểm tra
                                                    backend/camera_gia.py camera giả DEMO
```

- **Nhận diện:** mỗi khung hình, YuNet tìm mặt và 5 điểm mốc; mặt được căn về 112×112 và đưa qua `model_tinh_chinh.onnx` (MobileNetV2 tinh chỉnh ở notebook `01.ipynb`) để lấy vector 512 chiều; so khoảng cách cosin với các vector đã đăng ký (ngưỡng mặc định 0.57). Kết luận chỉ đưa ra khi 3 khung liên tiếp giống nhau.
- **Chống giả mạo:** model ONNX 3 lớp trên vùng mặt mở rộng 1,5 lần; điểm "người thật" dưới 0.6 thì coi là giả mạo.
- **Dữ liệu:** `du_lieu/facegreet.db` (SQLite). Ảnh và vector khuôn mặt mã hóa bằng khóa `du_lieu/khoa_ma_hoa.key`. Ảnh người lạ tự xóa sau N ngày.
- **Thời gian thực:** WebSocket `/ws` đẩy sự kiện (người lạ mới, đã xử lý, giả mạo, chào) tới mọi màn hình; mất kết nối thì tự nối lại với thời gian chờ tăng dần.

### Thư mục

| Đường dẫn | Nội dung |
|---|---|
| `app.py`, `chay.sh` | chạy máy chủ / cài đặt và chạy |
| `backend/` | mã máy chủ, `migrations/` |
| `web/` | giao diện; `vendor/three/` (Three.js r172, MIT); `font/` (Be Vietnam Pro, OFL) |
| `mo_hinh/` | 3 model ONNX |
| `mau_demo/mat/` | 5 ảnh mặt tổng hợp cho camera giả |
| `tests/` | pytest cho API; `tests/e2e/` Playwright |
| `docs/` | tiến độ, giả định, kiểm kê, ảnh chụp, bằng chứng chạy test |
| `00_tai_du_lieu.ipynb`, `01.ipynb`, `02.ipynb` | notebook huấn luyện và đánh giá model (giữ từ bản trước) |
| `du_lieu/` | tạo khi chạy, **không** đưa lên git |

## 5. API

Mọi API trả JSON; lỗi có dạng `{"loi": "câu tiếng Việt nói rõ cách xử lý"}`. Yêu cầu thay đổi dữ liệu (POST, PUT, PATCH, DELETE) cần cookie phiên, header `X-CSRF-Token` (nhận khi đăng nhập) và cùng nguồn (`Origin`).

| Phương thức và đường dẫn | Quyền | Việc |
|---|---|---|
| `GET /api/suc_khoe` | công khai | máy chủ và model đã sẵn sàng chưa |
| `POST /api/dang_nhap` | công khai | `{ten_dang_nhap, mat_khau}` → đặt cookie, trả vai trò và mã CSRF |
| `GET /api/phien/kiem_tra` | công khai | phiên hiện tại hoặc `null` |
| `POST /api/dang_xuat` | đã đăng nhập | hủy phiên |
| `POST /api/cong/khung?may=` | bảo vệ, quản trị | gửi một ảnh JPEG, nhận các mặt, tên, lời chào, điểm người thật |
| `GET /api/cong/trang_thai` | bảo vệ, quản trị | máy cổng nào đang gửi hình, model |
| `GET /api/nguoi_la?trang_thai=cho_duyet\|tat_ca` | bảo vệ, quản trị | hàng chờ người lạ |
| `GET /api/nguoi_la/{id}/anh` | bảo vệ, quản trị | ảnh người lạ (410 nếu đã quá hạn và bị xóa) |
| `POST /api/nguoi_la/{id}/cho_vao`, `/tu_choi` | bảo vệ, quản trị | xử lý người lạ |
| `POST /api/nguoi_la/{id}/dang_ky` | quản trị | tạo nhân viên từ ảnh người lạ |
| `GET`, `POST /api/nhan_vien` | quản trị | danh sách (`?tim=`), thêm |
| `PATCH`, `DELETE /api/nhan_vien/{id}` | quản trị | sửa, bật/tắt, xóa |
| `GET /api/nhan_vien/{id}/anh` | quản trị | ảnh đại diện |
| `PUT`, `DELETE /api/nhan_vien/{id}/khuon_mat/{goc}` | quản trị | chụp / xóa một góc (`thang`, `trai`, `phai`, `tren`, `duoi`), thân là ảnh JPEG |
| `DELETE /api/du_lieu_demo` | quản trị | xóa nhân viên DEMO |
| `GET /api/ra_vao?tu=&den=&loai=&tim=&trang=` | quản trị | nhật ký, 50 dòng một trang |
| `GET /api/ra_vao.csv` | quản trị | nhật ký dạng CSV (cùng bộ lọc) |
| `GET /api/thong_ke` | quản trị | số liệu tổng quan |
| `GET`, `PATCH /api/cai_dat` | quản trị | ngưỡng nhận diện và các cài đặt khác |
| `GET /api/sao_luu`, `POST /api/khoi_phuc` | quản trị | tải bản sao lưu, khôi phục (thân là file zip) |
| `GET /api/camera_gia`, `GET /api/camera_gia/{canh}/{i}` | bảo vệ, quản trị | thông tin và khung hình camera giả |
| `WS /ws` | đã đăng nhập | sự kiện thời gian thực |

## 6. Kiểm thử

```bash
.venv/Scripts/python -m pip install -r requirements-dev.txt      # Windows (Linux/macOS: .venv/bin/python)
.venv/Scripts/python -m playwright install chromium               # một lần, cho test end-to-end
.venv/Scripts/python -m pytest                                    # toàn bộ: API + end-to-end + bố cục
.venv/Scripts/python -m pytest tests --ignore=tests/e2e           # chỉ API (khoảng 3 phút)
```

- `tests/test_*.py`: API, quyền của từng đường dẫn, đường lỗi (dữ liệu sai, thiếu quyền, camera mất, model lỗi, CSDL bị khóa, upload quá lớn, đăng nhập sai nhiều lần, sao lưu hỏng).
- `tests/e2e/test_1..5`: Playwright bấm thật trên Chromium với máy chủ thật: các luồng chính, webcam giả lập, mất kết nối.
- `tests/e2e/test_6_giao_dien.py`: kiểm bố cục ở 360, 768, 1280, 1920 px (tràn, cắt chữ, đè nhau, tương phản, bàn phím). Đặt `FACEGREET_LUU_ANH=1` để lưu ảnh chụp vào `docs/anh/`.

Lần chạy gần nhất: 198 test qua, xem [docs/bang_chung/pytest_toan_bo.txt](docs/bang_chung/pytest_toan_bo.txt).

## 7. Ảnh chụp

| | |
|---|---|
| Trang mở đầu ![](docs/anh/trang_chu_1280.jpg) | Đăng nhập ![](docs/anh/dang_nhap_1280.jpg) |
| Phát hiện giả mạo ![](docs/anh/cong_gia_mao_1280.jpg) | Quản trị: tổng quan ![](docs/anh/quan_tri_tong-quan_1280.jpg) |
| Nhân viên ![](docs/anh/quan_tri_nhan-vien_1280.jpg) | Chụp 5 góc ![](docs/anh/quan_tri_hop_chup_1280.jpg) |
| Điện thoại 360 px ![](docs/anh/cong_360.jpg) | Nhật ký ![](docs/anh/quan_tri_nhat-ky_1280.jpg) |

Đủ mọi trang ở 4 cỡ màn hình: thư mục `docs/anh/`.

## 8. Model, phông chữ, ảnh mẫu và giấy phép

| Thành phần | Nguồn | Giấy phép |
|---|---|---|
| `mo_hinh/face_detection_yunet_2023mar.onnx` | OpenCV Zoo (YuNet) | MIT |
| `mo_hinh/model_tinh_chinh.onnx` | tinh chỉnh trong đồ án (notebook `01.ipynb`) | của đồ án |
| `mo_hinh/chong_gia_mao_print_replay_128.onnx` | github.com/hairymax/Face-AntiSpoofing (`AntiSpoofing_print-replay_1.5_128.onnx`) | **repo gốc không ghi giấy phép**: chỉ dùng cho học tập, cần hỏi tác giả trước khi dùng thương mại |
| Three.js r172 | threejs.org | MIT (`web/vendor/three/LICENSE`) |
| Be Vietnam Pro | Google Fonts | SIL OFL 1.1 (`web/font/LICENSE`) |
| `mau_demo/mat/*.png` | ảnh mặt tổng hợp do StyleGAN sinh, người không có thật | xem `mau_demo/NGUON.md` |

## 9. Gặp lỗi

| Hiện tượng | Cách xử lý |
|---|---|
| "Không tìm thấy Python 3.10, 3.11 hoặc 3.12" | Cài Python từ python.org, đánh dấu "Add python.exe to PATH", mở lại Git Bash |
| "Cài thư viện thất bại" | Kiểm tra mạng (lần đầu cần Internet), chạy lại `./chay.sh` |
| `./chay.sh: Permission denied` | `bash chay.sh` |
| `DLL load failed` khi nạp onnxruntime hoặc cv2 (Windows) | Cài "Microsoft Visual C++ Redistributable" bản x64 mới nhất từ trang của Microsoft rồi chạy lại |
| "Trình duyệt chỉ cho dùng webcam trên https hoặc http://127.0.0.1" | Trang đang mở bằng địa chỉ mạng (ví dụ `http://192.168.1.5:8000`). Mở trên chính máy chạy FaceGreet, hoặc đặt máy chủ sau https |
| Trang không mở webcam | Bấm biểu tượng camera trên thanh địa chỉ để cho phép; hoặc dùng camera giả |
| "Bản sao lưu được tạo bằng khóa mã hóa khác" | Chép `du_lieu/khoa_ma_hoa.key` của máy cũ sang rồi khởi động lại |
| Quên mật khẩu quản trị | `python -m backend.khoi_tao --dat-mat-khau quantri` (dùng python trong `.venv`) |
