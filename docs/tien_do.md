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

## Giai đoạn 1: Nền tảng — XONG

| Việc | Kết quả | Bằng chứng |
|---|---|---|
| `./chay.sh` trên thư mục sạch | Tìm Python 3.10 đến 3.12 (thử `py -3.12/-3.11/-3.10` rồi `python3.x`, `python`), tạo `.venv`, cài thư viện ghim phiên bản, kiểm tra 3 model ONNX (sha256), migration, tạo tài khoản demo, nạp 3 nhân viên DEMO, chạy máy chủ, mở trình duyệt, in địa chỉ và tài khoản | chạy ở `/tmp/sach1` (Python 3.12): log không có dòng WARNING/ERROR |
| Chạy lại lần 2 | Bỏ qua các bước đã xong ("Thư viện: đã cài đủ", "Tài khoản demo: đã có sẵn") | như trên |
| Cổng bị chiếm | Tự chuyển cổng và in "Cổng 8900 đang bị chương trình khác dùng -> chuyển sang cổng 8902" | chạy thử khi 8900, 8901 đang bận |
| Camera giả `FACEGREET_CAMERA_GIA=1` | Máy chủ dựng khung hình từ 5 ảnh mặt tổng hợp (không có người thật), 6 cảnh: tổng hợp, nhân viên, người lạ, ảnh trên điện thoại, người mới xoay mặt, không người | `tests/test_cong.py`, `tests/e2e/test_1_cong.py` |
| Thư viện Windows | Mọi gói trong `requirements.txt` có bánh xe cho win_amd64, Python 3.10/3.11/3.12 | `pip download --only-binary=:all: --platform win_amd64 --python-version 3.1x -r requirements.txt` thoát mã 0 |

## Giai đoạn 2: Backend — XONG

FastAPI, SQLite có migration (`backend/migrations/*.sql`, bảng `schema_migrations`), phân quyền ở backend, CSRF, mã hóa dữ liệu khuôn mặt, log xoay vòng ở `du_lieu/log/facegreet.log`, cấu hình bằng biến môi trường `FACEGREET_*`.
Test đường lỗi có đủ: dữ liệu sai (422 tiếng Việt), thiếu quyền (401/403 cho từng API), camera mất (`test_cong.py::test_mat_camera_duoc_bao` + e2e mất kết nối), model lỗi (503, `test_loi_he_thong.py`), CSDL bị khóa (503 "đang bận"), upload quá lớn (413), đăng nhập sai nhiều lần (429), sao lưu hỏng/khác khóa (422).
Bằng chứng: `docs/bang_chung/pytest_toan_bo.txt` (130 test backend qua).

## Giai đoạn 3: Frontend — XONG
Trang mở đầu 3D (tải lười, ảnh tĩnh dự phòng), đăng nhập, cổng, quản trị, 403, 404. CSP chặt (không script/style nội tuyến). Không lỗi console: mọi test e2e đều hỏng nếu có lỗi/cảnh báo console hoặc phản hồi HTTP lỗi ngoài dự kiến.

## Giai đoạn 4: Kiểm kê nút — XONG
`docs/kiem_ke_chuc_nang.md`. Quét hai chiều tìm ra 2 API mồ côi (`GET /api/phien`, `GET /api/nhan_vien/{id}`), đã xóa. Không có `href="#"`, TODO, alert.

## Giai đoạn 5: End-to-end — XONG
24 test Playwright bấm thật trên Chromium với máy chủ thật (`tests/e2e/test_1..5`): đăng nhập, cổng chào đúng tên, giả mạo, người lạ vào hàng chờ, cho vào, từ chối, đăng ký từ hàng chờ, thêm nhân viên + chụp 5 góc, sửa, bật/tắt, xóa, nhật ký lọc + CSV, cài đặt, sao lưu + xóa DEMO + khôi phục (cả file hỏng), đăng xuất, trái quyền (giao diện và gọi thẳng API), thiếu CSRF, khóa đăng nhập, webcam (thiết bị giả lập của Chromium phát video DEMO), không webcam → camera giả, mất kết nối máy chủ rồi tự nối lại, bấm đúp.

## Giai đoạn 6: Giao diện — XONG
`tests/e2e/test_6_giao_dien.py`: 44 test ở 360/768/1280/1920 px tự kiểm tràn ngang, cắt chữ, phần tử bấm được đè nhau, khung camera méo, tương phản WCAG AA, nhãn cho nút chỉ có biểu tượng, phông chữ đã tải, Tab qua từng phần tử có viền tập trung. Dữ liệu khắc nghiệt: tên 80 ký tự, 30 người lạ, 130 lượt nhật ký. Ảnh chụp: `docs/anh/*.jpg` (chạy với `FACEGREET_LUU_ANH=1`), đã tự xem lại.

Lỗi tìm thấy và đã sửa trong giai đoạn 6:
1. Màn hình cổng ở 360 px tràn ngang 42 px (ô chọn cảnh mẫu dài). Sửa: cột lưới `minmax(0, 1fr)`.
2. Trang quản trị ở 360 px tràn ngang 290 px (phần tử ẩn cho trình đọc màn hình trong bảng cuộn). Sửa: `.bang-cuon { position: relative }`.
3. Nhãn giờ của biểu đồ theo giờ bị cắt; số trên 24 cột đè nhau ở màn hẹp. Sửa: bỏ `overflow: hidden`, ẩn số dưới 600 px (số liệu vẫn có trong `aria-label`).
4. Giờ đến "08:19" bị bẻ thành 4 dòng cạnh tên rất dài. Sửa: giờ không xuống dòng.
5. Bảng nhân viên và nhật ký bẻ chữ giữa từ ("Nguy-ễn", "DEM-O") vì `overflow-wrap: anywhere` toàn trang. Sửa: `break-word` + độ rộng tối thiểu cho bảng, màn hẹp thì cuộn ngang trong khung bảng.
6. Hàng chờ 30 người làm trang cổng dài 6.000 px trên máy tính. Sửa: danh sách cuộn bên trong, cao tối đa theo màn hình.
7. Menu quản trị ở 360 px bị cắt chữ "Cài đặt" (cuộn ngang). Sửa: cho xuống dòng.

## Lỗi phát hiện ở phần khác khi đang làm (luật A7) — đã sửa hết
| Lỗi | Phát hiện khi | Sửa |
|---|---|---|
| 2 giờ sáng chào "buổi trưa" | test lời chào | khung giờ tường minh |
| Ảnh tối bị báo "mờ" | test chụp ảnh | kiểm tra độ sáng trước độ nét |
| `True`/`2.5` lọt qua kiểm tra số nguyên ở Cài đặt | test dữ liệu sai | kiểu chặt `StrictInt/StrictFloat` |
| Khởi động lại nhanh thì máy chủ nhảy sang cổng khác (cổng cũ còn TIME_WAIT) | e2e mất kết nối | kiểm tra cổng giống uvicorn (`SO_REUSEADDR` trên Linux/macOS, `SO_EXCLUSIVEADDRUSE` trên Windows) |
| Mất mạng khi bấm Đăng xuất vẫn báo "Bạn đã đăng xuất" dù phiên còn | rà mã | báo lỗi, không chuyển trang |
| Thông báo thiếu quyền chung chung | e2e trái quyền | nói rõ cần tài khoản nào và cách xử lý |
| Tab hàng chờ không đúng mẫu bàn phím ARIA (tab không chọn vẫn nằm trong thứ tự Tab) | kiểm kê | `tabindex` luân phiên |
| Mật khẩu demo in ra kể cả khi đã đổi | viết giả định | chỉ in khi mật khẩu demo còn đúng; thêm lệnh `--dat-mat-khau` |

## Giai đoạn 7: Phản biện độc lập — XONG

### Vòng 1: môi trường sạch, làm theo README từng chữ
- `git clone -b hoan-thien` vào `/tmp/pb1` (không .venv, không du_lieu), chạy `./chay.sh`: tự chọn Python 3.12.3, cài thư viện, migration, tạo tài khoản và 3 nhân viên DEMO, in địa chỉ; `GET /api/suc_khoe` trả `{"trang_thai":"ok", ... "mo_hinh":{"trang_thai":"san_sang"}}`. Log 0 dòng WARNING/ERROR.
- Cài `requirements-dev.txt` vào `.venv` của bản sao, chạy `pytest`: **198 passed in 315.34s** (Python 3.12; lần chạy ở máy phát triển dùng Python 3.11 cũng 198 passed).

### 15 chỗ nhiều khả năng vẫn hỏng, đã kiểm tra từng chỗ
| # | Chỗ nghi hỏng | Kiểm tra | Kết quả |
|---|---|---|---|
| 1 | Giải nén đè lên repo cũ còn `.venv` của bản cũ (tensorflow, 3 bản opencv chồng nhau): cài đè gây xung đột `cv2` | đọc `chay.sh` cũ: đánh dấu bằng `.venv/da_cai.txt`, khác bản mới | **Hỏng, đã sửa**: `chay.sh` chỉ dùng `.venv` có dấu `facegreet_venv`, còn lại xóa và tạo mới; `.venv` cũng nằm trong danh sách xóa |
| 2 | Dữ liệu cũ trong `du_lieu/` (danh_ba.db, vu_viec.db, khóa cũ) làm bản mới lỗi | kiểm tra gói (giai đoạn 8) có đặt file giả của bản cũ | Bản mới bỏ qua; ghi hướng dẫn cất/xóa trong `XOA_TRUOC_KHI_GIAI_NEN.txt` |
| 3 | Mở màn hình cổng bằng địa chỉ mạng (`http://192.168.x.x`): trình duyệt chặn webcam, giao diện báo sai lý do "không hỗ trợ webcam" | mở qua `http://192.0.2.2:8977` bằng Chromium có thiết bị camera giả lập | **Hỏng, đã sửa**: báo đúng lý do và cách xử lý |
| 4 | Máy chỉ có lệnh `python` là bản giả của Microsoft Store | đọc `tim_python`: kiểm tra phiên bản bằng mã thoát | Không nhận nhầm; không có bản hợp lệ thì báo cách cài |
| 5 | Windows thiếu Visual C++ runtime làm `onnxruntime` lỗi DLL | không thử được trên Windows | Thêm dòng xử lý vào README mục 9 |
| 6 | Đường dẫn repo có dấu cách và chữ có dấu | kiểm tra gói chạy trong thư mục `kiem tra goi/Đồ án` (giai đoạn 8) | xem giai đoạn 8 |
| 7 | Cổng 8000 bận / khởi động lại ngay sau khi tắt | test e2e mất kết nối, thử cổng bận | Đã sửa ở giai đoạn 5 (TIME_WAIT); cổng bận thì tự chuyển |
| 8 | Phiên hết hạn khi màn hình cổng đang mở | đọc `chung.js`: 401 → về đăng nhập, WebSocket đóng mã 4401 → về đăng nhập | Đúng |
| 9 | Máy chủ test bị bỏ lại chạy ngầm sau khi chạy test | thấy 1 tiến trình `app.py` mồ côi sau một lần chạy | **Hỏng, đã sửa**: tắt máy chủ test chắc chắn (chờ rồi kill), kiểm tra lại: 0 tiến trình sót |
| 10 | Notebook chứa ảnh mặt người thật (vi phạm F6) | trích ảnh trong output 3 notebook | **Hỏng, đã sửa**: gỡ 4 hình mặt LFW, giữ biểu đồ |
| 11 | Bí mật trong git (khóa API, mật khẩu thật, khóa mã hóa) | quét `ghp_`, `sk-`, `PRIVATE KEY`, `api_key`, `token`; `git ls-files` không có `.key`, `.db` | Không có |
| 12 | Tài khoản demo in ra sai sau khi đổi mật khẩu | chạy `app.py` sau khi đổi mật khẩu `baove` | **Hỏng, đã sửa** (chỉ in tài khoản còn đúng mật khẩu demo) |
| 13 | Bấm đúp gửi hai lần | e2e `test_bam_dup_chi_gui_mot_lan` | Đúng 1 yêu cầu |
| 14 | `.sh` bị đổi sang CRLF hoặc mất quyền chạy khi giải nén | `.gitattributes` ép LF; gói đặt quyền 755; kiểm tra gói | xem giai đoạn 8 |
| 15 | Trình duyệt không có WebGL2 làm trang mở đầu trắng | đọc `trang-chu.js`: lỗi nạp cảnh 3D → ảnh tĩnh kèm lý do; e2e `?anh_tinh=1` và giảm chuyển động | Đúng |

### Vòng 2
Sau khi sửa các mục trên, chạy lại toàn bộ e2e: **68 passed**; test API đã chạy trên bản sao sạch. Vòng rà thứ hai (đọc lại `chay.sh`, `app.py`, đường lỗi của `camera.js`, `chung.js`) không tìm thêm lỗi mới.

## Giai đoạn 8: Đóng gói — XONG
- Gói `facegreet-hoan-thien.zip` ở thư mục gốc repo, tạo từ đúng các file git đang theo dõi trên nhánh `hoan-thien` + `XOA_TRUOC_KHI_GIAI_NEN.txt`. Không có `.venv`, `__pycache__`, `du_lieu/`, `.db`, `.key`, `.git` (trình tạo gói tự kiểm và dừng nếu gặp). `chay.sh` quyền 755, mọi `.sh`/`.py` dùng LF.
- Kiểm tra theo H4: `docs/bang_chung/kiem_tra_goi.md` (repo main + .venv và dữ liệu cũ giả lập, giải nén đè, chạy đúng lệnh xóa trong file, `./chay.sh` lần 1 và lần 2, bấm các luồng chính, bỏ qua bước xóa .venv, cổng bận).

---

# VÒNG 2 (nâng cấp): khung bám mặt, SPA + hiệu ứng, cải tiến có số liệu

Bắt đầu từ bản vòng 1 (commit `8b70063`). Ưu tiên của người dùng: khung bám mặt nhanh (mục J), điều hướng không tải lại trang + hiệu ứng (mục K), cải tiến có số liệu trước/sau (mục I).

## V2 - Giai đoạn 0: khảo sát lại — XONG
| Việc | Kết quả | Bằng chứng |
|---|---|---|
| Cài lại từ đầu (`python3.12 -m venv`, `requirements-dev.txt`) | OK | |
| Toàn bộ test của vòng 1 | **198 passed in 332.28s** | `pytest -q` |
| Đo khung bám mặt bản vòng 1 (số gốc) | khung cập nhật **4,6 lần/giây**, IoU trung bình với mặt thật **0,314**, **61,7 %** thời gian khung nằm lệch khỏi mặt (IoU < 0,3), độ trễ trung vị **136 ms**, p90 **176 ms** (lần đo đầu ghi 192 ms / 768 ms bằng cách đo cũ theo mốc thời gian không đồng bộ; đã đo lại cả bản cũ lẫn bản mới bằng cùng một cách đo theo quỹ đạo tâm, xem V2 - Giai đoạn 3) | `danh_gia/do_khung_bam.py --nhan truoc` (3 lần, lấy trung vị), `danh_gia/ket_qua/khung_bam_truoc.json` |

Nguyên nhân chậm (đọc mã): trình duyệt gửi NGUYÊN khung hình 640px lên máy chủ mỗi 200 ms, máy chủ tìm mặt + nhận diện + chống giả mạo xong mới trả khung, trình duyệt chỉ vẽ khi có kết quả. Khung vì vậy luôn chờ nhận diện, cập nhật ~5 lần/giây và đứng yên giữa hai lần.

Bài đo dùng video thử 30 hình/giây dựng từ ảnh mặt tổng hợp, mặt chạy nhanh tới ~1250 điểm ảnh/giây, có đoạn nhảy vị trí và đoạn không có mặt; số thứ tự khung mã hóa trong ảnh để biết chính xác khung nào đang hiện. Mô tả đầy đủ ở đầu file `danh_gia/do_khung_bam.py`.

## V2 - Giai đoạn 1-2: Backend tách luồng nhận diện — XONG
| Việc | Bằng chứng |
|---|---|
| `POST /api/cong/nhan_dien?vet=` nhận ảnh mặt đã cắt (không còn gửi cả khung), trả tên + độ tin cậy gắn theo mã vết | `tests/test_cong.py` |
| Xử lý nặng chạy ở luồng riêng, hàng đợi 1 chỗ, ảnh mới thay ảnh đang chờ | `test_hang_doi_chi_giu_anh_moi_nhat` |
| Chính sách mở cửa: tự mở khi độ giống vượt ngưỡng tự mở cửa và đủ số khung xác nhận; còn lại chờ bảo vệ | `tests/test_cong.py`, `tests/test_yeu_cau_bat_thuong.py` |
| Dự phòng khi nhận diện thất bại: nhập mã nhân viên, gọi bảo vệ (bảng `yeu_cau`, migration `0002`) | `tests/test_yeu_cau_bat_thuong.py`, e2e `test_7` |
| Luật đi kèm và lảng vảng, ngưỡng chỉnh ở Cài đặt | `tests/test_yeu_cau_bat_thuong.py` |
| Làm mờ mặt không liên quan trong ảnh người lạ được lưu | `test_nguoi_khong_lien_quan_bi_lam_mo_trong_anh_luu` |
| CSDL của bản vòng 1 được nâng cấp, giữ dữ liệu | `test_csdl_cua_ban_truoc_duoc_nang_cap` |

## V2 - Giai đoạn 3: Khung bám mặt (mục J) — XONG trên Chromium đám mây
- **Luồng theo mặt:** MediaPipe FaceDetector chạy trong Web Worker (`web/js/bam-mat/`), đọc khung bằng `requestVideoFrameCallback`.
- **Theo dõi:** ghép vết bằng IoU, Kalman vận tốc không đổi; mất dấu thì giữ 100 ms rồi mờ dần 150 ms.
- **Vẽ:** canvas phủ lên video. Nhãn "Đang nhận diện…" hiện ngay rồi đổi thành tên.

| Chỉ số (trung vị) | Trước | Sau | Mục tiêu |
|---|---|---|---|
| Độ trễ khung | 136 ms | -32 ms | < 50 ms ✓ |
| p90 | 176 ms | 12 ms | ✓ |
| Lần vẽ mỗi giây | 4,7 | 56,8 | ≥ 30 ✓ |
| Thời gian khung rơi khỏi mặt | 61,2 % | 1,0 % | ✓ |

Chi tiết theo đoạn: `docs/danh_gia.md` mục 2, file `danh_gia/ket_qua/khung_bam_*.json`.

**Cách đo đã sửa trong quá trình làm:**
- Lần đầu đo độ trễ theo mốc thời gian giữa lần vẽ và khung video. Cách này bị răng cưa vì hai đồng hồ lệch nhau. Đổi sang đối chiếu quỹ đạo tâm có hiệu chỉnh chu kỳ làm tươi.
- Đo lại cả bản cũ bằng cùng cách, nên số "trước" đổi từ 192 ms thành 136 ms.

**Giới hạn:** chưa đo trên Windows, máy yếu, webcam thật.

## V2 - Giai đoạn 4: Frontend ứng dụng một trang + hiệu ứng (mục K) — XONG
- **Định tuyến:** History API trong `web/js/ung-dung.js`. Các trang là `web/views/*.html` cộng module `web/js/trang/*.js`.
- **Đường dẫn mới:** `/`, `/dang-nhap`, `/cong`, `/quan-tri/<mục>`. Đường dẫn cũ `.html` chuyển 301 sang đường dẫn mới.
- **Kiểm quyền ở máy chủ:** chưa đăng nhập thì chuyển 303 sang `/dang-nhap?tiep=`. Sai vai trò thì trả 403, trang không có thì trả 404.
- **Hiệu ứng** (`web/css/hieu-ung.css`, `web/js/hieu-ung.js`):
  - Chuyển trang 150 đến 300 ms, dùng transform và opacity, tuân theo prefers-reduced-motion.
  - Khung chờ (skeleton), số đếm lên, thanh tiến trình.
  - Hộp thoại và thông báo hiện, ẩn mượt; danh sách thêm, bớt có chuyển động.
- **Bằng chứng (e2e `test_7_luong_vong_2.py`):**
  - `test_chuyen_man_hinh_khong_tai_lai_va_giu_bo_loc`: đổi màn hình không tải lại trang, giữ bộ lọc khi quay lại, tiêu đề đúng.
  - `test_bam_lien_tuc_khong_treo_hop_thoai`: bấm liên tục không để hộp thoại mở sai.

## V2 - Giai đoạn 5: Cải tiến có số liệu (mục I) — XONG
- Kết quả đầy đủ ở `docs/danh_gia.md` và trang Quản trị → Đánh giá.
- **Điểm yếu báo thẳng:**
  - Model tinh chỉnh không tốt hơn SFace trên LFW.
  - Chống giả mạo chỉ chặn khoảng 30 % tấn công mô phỏng.

## V2 - Giai đoạn 6: Kiểm kê nút — XONG
- `docs/kiem_ke_chuc_nang.md` đã thêm các phần tử mới. Quét hai chiều lại, kết quả ghi ở cuối file đó.

## V2 - Giai đoạn 7: End-to-end — XONG
Các test cũ đổi theo đường dẫn mới. Mọi thay đổi test kèm lý do:

| Test | Đổi gì | Vì sao (không nới điều kiện) |
|---|---|---|
| `test_quyen.py` | kỳ vọng đường dẫn `/cong`, `/quan-tri/...`, 301 từ `.html`, 303 khi chưa đăng nhập | thiết kế URL đổi sang ứng dụng một trang; vẫn kiểm đủ ba trường hợp: chưa đăng nhập, sai vai trò, đúng vai trò |
| e2e `cho='**/cong.html'` thành `'**/cong'` | đường dẫn mới | như trên |
| `test_cong.py`: `/api/cong/khung` thành `/api/cong/nhan_dien?vet=` | API cũ gửi cả khung đã bỏ | thêm test tham số sai, ảnh không có mặt |
| `test_loi_he_thong.py` | migration có thêm `0002` | thêm test nâng cấp CSDL vòng 1 |
| e2e mất kết nối máy chủ | trước: kỳ vọng lớp "Mất camera"; nay: kỳ vọng "Mất kết nối tới máy chủ" ở trạng thái nhận diện, bộ theo mặt và camera vẫn chạy, nối lại thì "Nhận diện: sẵn sàng" | hình và khung bám giờ chạy ở trình duyệt, không phụ thuộc máy chủ (mục J1); lớp "Mất camera" chỉ còn cho mất camera thật |
| `test_6` tổng quan | 6 thẻ thành 7 thẻ | thêm thẻ "Yêu cầu, cảnh báo chờ xử lý" |
| `test_6` bộ kiểm đè nhau | bỏ qua cặp phần tử chỉ đè nhau vì chân hộp thoại dính đáy (sticky) khi hộp thoại cuộn | chân dính đáy cố ý nằm trên nội dung đang cuộn; vẫn kiểm mọi cặp khác, kể cả đầu trang dính |

Test mới (`test_7`, 7 test):
- Nhập mã nhân viên, gọi bảo vệ, cảnh báo đi kèm hiện cho bảo vệ.
- Ứng dụng một trang không tải lại trang.
- Bấm liên tục và hộp thoại.
- Khung bám mặt vẽ ≥ 50 lần trong 2 giây và chạy ngang > 150 px.
- Trang Đánh giá.

## V2 - Giai đoạn 8: Giao diện 4 cỡ — XONG
- `test_6_giao_dien.py`: **48 passed** ở 360, 768, 1280, 1920 px.
- Thêm kiểm trang Đánh giá, tab Yêu cầu và hộp nhập mã.
- Ảnh: `docs/anh/*.jpg`, đã tự xem lại.

Lỗi tìm thấy và đã sửa:
1. Ô chọn cảnh tràn ở hộp chụp ảnh 5 góc (360 px). Sửa: `min-width: 0` cho ô chọn.
2. Ở 360 px, đầu trang dính của màn hình cổng cao khoảng 170 px và che lời chào khi cuộn. Sửa: đầu trang không dính ở màn dưới 480 px.
3. Tab "Yêu cầu, cảnh báo" bị bẻ chữ và cắt chữ "Đã xử lý" ở 360 px. Sửa: tab xuống dòng nguyên khối.

## V2 - Lỗi phát hiện khi đang làm (luật A7) — đã sửa
| Lỗi | Phát hiện khi | Sửa |
|---|---|---|
| Console đầy log INFO của MediaPipe | e2e kiểm console | lọc đúng mẫu log INFO/W của MediaPipe trong Worker |
| Báo "đi kèm" nhầm khi người lạ đã rời hình trước lúc cửa mở | bài đo bất thường, cảnh tổng hợp | chỉ tính người còn trong hình lúc cửa mở; thêm test |
| Chụp đăng ký báo "không thấy mặt" ở camera giả | e2e đăng ký | camera giả thiếu ảnh góc thẳng `moi01_thang` |
| Hộp thoại đang mờ đi vẫn bấm được (nút "Khôi phục" trùng) | e2e sao lưu | `inert` khi đang đóng, mở lại thì hủy lệnh đóng |
| Lỗi trang "Cannot read properties of null (reading 'dung')" khi đổi cảnh camera giả nhanh | e2e bấm liên tục | chặn đua trong `batGia` |
| Bấm Quay lại trong trình duyệt ở trang quản trị: hộp thoại vẫn mở | e2e ứng dụng một trang | đổi mục thì đóng hộp thoại |
| Tiêu đề tab trình duyệt hiện "Quản trị" thay vì tên mục | e2e ứng dụng một trang | tiêu đề tính theo mục hiện tại |

## V2 - Giai đoạn 9: Phản biện độc lập — XONG

### Vòng 1: bản sao sạch, làm theo README từng chữ
- `git clone -b hoan-thien` vào `/tmp/pb2` (không có .venv, không có du_lieu), chạy `./chay.sh`:
  - Tự chọn Python 3.12.3, cài thư viện, chạy migration `0001` và `0002`, tạo tài khoản và 3 nhân viên DEMO.
  - In địa chỉ; `GET /api/suc_khoe` trả `"trang_thai":"ok"`.
  - Log 0 dòng WARNING/ERROR.
- Bấm thử bằng Chromium (script ngoài repo), không lỗi console, không phản hồi HTTP lỗi:
  - Trang chủ → "Mở màn hình cổng" → đăng nhập bảo vệ → cổng tự dùng camera giả vì không có webcam.
  - Cảnh nhân viên: "Chào buổi trưa, chị Hà!", số đo "Video 30 hình/giây · tìm mặt 29 lần/giây".
  - Cảnh người lạ: hàng chờ có 1.
  - Đăng xuất → đăng nhập quản trị → đi qua 6 mục quản trị, đúng địa chỉ và tiêu đề.

### 15 chỗ nhiều khả năng vẫn hỏng (vòng 2), đã kiểm tra từng chỗ
| # | Chỗ nghi hỏng | Kiểm tra | Kết quả |
|---|---|---|---|
| 1 | Máy sạch chạy `./chay.sh` lỗi vì file mới (MediaPipe, migration 0002) | bản sao sạch ở trên | Đúng |
| 2 | Chạy `./chay.sh` lần hai khi lần một còn chạy | chạy lần hai | Bỏ qua bước đã xong, "Cổng 8810 đang bị chương trình khác dùng -> chuyển sang cổng 8811" |
| 3 | Không có mạng: MediaPipe tự tải wasm hoặc model từ CDN | chặn mọi yêu cầu ra ngoài `127.0.0.1` rồi mở cổng | 0 yêu cầu ra ngoài; "Bộ theo mặt: sẵn sàng" |
| 4 | Windows khai báo sai kiểu file `.js`/`.mjs`/`.wasm` làm module và wasm bị chặn | đọc mã: `mimetypes.add_type` ghi đè registry; xem header | `text/javascript`, `application/wasm`. Chưa thử được trên Windows thật |
| 5 | Trình duyệt giữ bản JS/khuôn cũ sau khi nâng cấp từ vòng 1 | xem header | `Cache-Control: no-store` cho JS và khuôn màn hình |
| 6 | Giải nén đè lên bản vòng 1 còn sót `web/cong.html`, `web/js/cong.js`… | so danh sách file vòng 1 và main với bản này | **Hỏng, đã sửa**: danh sách xóa thiếu 9 file của vòng 1, đã thêm. Để sót cũng không hỏng vì đường dẫn `.html` chuyển 301 |
| 7 | CSDL tạo bởi vòng 1 không chạy được với bản này | `test_csdl_cua_ban_truoc_duoc_nang_cap` | Thêm bảng mới, giữ dữ liệu |
| 8 | Chuyển qua lại cổng và quản trị liên tục làm rò camera hoặc Worker | 12 lần tới lui nhanh rồi mở cổng | Không lỗi; Worker bị `terminate`, camera `stop` khi rời màn hình; khung vẫn 30 hình/giây |
| 9 | Bấm Quay lại sau khi đăng xuất vẫn thấy màn hình cổng | thử | Về `/dang-nhap?tiep=%2Fcong` |
| 10 | Trình duyệt cũ không có module Worker hoặc WASM | đọc mã | Báo "Bộ theo mặt: lỗi" và chỉ nút "Nhập mã nhân viên", "Gọi bảo vệ". Chưa thử trên Firefox, Safari (môi trường chỉ có Chromium) |
| 11 | Mất máy chủ làm đứng khung bám mặt | e2e5 | Khung vẫn chạy, chỉ nhận diện báo mất kết nối, tự nối lại |
| 12 | Tài liệu nói khác mã | đối chiếu README và kiểm kê với mã | **Hỏng, đã sửa**: README ghi so vector trung bình, mã so ảnh gần nhất; kiểm kê ghi "nhập mã kèm ảnh", mã không kèm ảnh. Sửa tài liệu theo mã, ghi giả định 29, 30 |
| 13 | Màn hình cổng ở 360 px | test_6 | **Hỏng, đã sửa**: đầu trang dính che lời chào, tab bị cắt chữ |
| 14 | Trang Đánh giá khi thiếu hoặc hỏng file kết quả | `tests/test_danh_gia.py` | "Chưa đo" kèm lệnh chạy; file hỏng báo rõ tên file |
| 15 | Chống giả mạo yếu với tấn công thật | bài đo mô phỏng | Chỉ chặn khoảng 30 % ảnh mô phỏng: **giới hạn, chưa sửa được** trong phạm vi (cần model tốt hơn hoặc camera có độ sâu). Ghi ở báo cáo |

Sau khi sửa: code chỉ đổi CSS ở bước 13, lần chạy toàn bộ test sau đó: **246 passed** (`docs/bang_chung/pytest_toan_bo.txt`). Các sửa ở 6 và 12 chỉ là tài liệu.

### Vòng 2
Đọc lại `chay.sh`, `ung-dung.js` (quyền, 403/404), `luong-theo-mat.js` (dừng, khởi động lại), `cong.js` (mất kết nối, lỗi bộ theo mặt), và chạy lại script bấm thử trên bản sao sạch: không tìm thêm lỗi mới.

## V2 - Giai đoạn 10: Đóng gói — XONG
- **Gói:** `facegreet-hoan-thien.zip` ở thư mục gốc repo, tạo bằng `git archive` từ nhánh `hoan-thien`, tự kiểm không có file cấm. `chay.sh` quyền 755.
- **Danh sách xóa:** `XOA_TRUOC_KHI_GIAI_NEN.txt` có thêm các trang `.html` của vòng 1.
- **Kiểm tra theo H4:** `docs/bang_chung/kiem_tra_goi.md`. Thư mục có dấu cách và chữ có dấu, các bước:
  - Lấy repo main, giả lập `.venv` cũ, dữ liệu cũ và trang vòng 1.
  - Giải nén đè, chạy đúng lệnh xóa trong file.
  - `./chay.sh` lần 1 rồi lần 2.
  - Bấm các luồng: chào nhân viên, người lạ vào hàng chờ, cho vào, gọi bảo vệ, trái quyền, CSV, sao lưu, khôi phục, đăng xuất, 6 mục quản trị.

## V2 - Sửa sau giao hàng: chụp đăng ký bị chặn với webcam thật — XONG
**Người dùng báo:** chạy với webcam laptop thì chụp đăng ký luôn bị từ chối ("ảnh quá tối", "mờ"…), không đăng ký được ai.

**Nguyên nhân gốc:** ngưỡng kiểm tra ảnh đăng ký được chỉnh trên ảnh mẫu tổng hợp rất nét, không hợp ảnh webcam. Đo lại bằng ảnh mẫu biến đổi giống webcam (tối hơn, nhiễu hạt, mềm do khử nhiễu, JPEG 75):

| | Ảnh mẫu | Kiểu webcam | Ngưỡng cũ (chặn) |
|---|---|---|---|
| Độ sáng vùng mặt | 94 | 27 đến 66 | < 45 |
| Độ nét | 0,77 đến 1,11 | 0,02 đến 0,08 | < 0,10 |
| Cạnh mặt (điểm ảnh) | 66 đến 78 | như bên trái | < 80 |

Kết quả cũ: 20/20 ảnh thử đều bị chặn. Thêm ba nguyên nhân:
- Phơi sáng bị khóa 2 giây sau khi mở camera, lúc webcam laptop có thể chưa tự chỉnh xong, nên hình tối mãi.
- Mỗi góc phải giống MỌI góc đã chụp trong khoảng ngưỡng + 0,1, quá gắt với mặt quay trái so với quay phải.
- Hình tối làm YuNet bỏ sót mặt.

**Sửa:**
- **Hai mức kiểm tra.** Chỉ CHẶN khi ảnh thật sự không dùng được: mặt < 40 px, gần như đen hoặc trắng xóa, nhòe hoàn toàn, điểm người thật < 0,15. Các trường hợp hơi tối, hơi mờ, mặt hơi nhỏ, điểm người thật hơi thấp vẫn lưu, kèm lời nhắc màu vàng nói cách cải thiện.
- **Nhiều mặt:** lấy mặt to nhất nếu các mặt khác nhỏ hơn hẳn (người đi qua phía sau).
- **Kiểm cùng người:** chỉ cần giống MỘT góc đã chụp trong khoảng ngưỡng + 0,25. Người khác thực tế cách khoảng 0,98.
- **Phơi sáng:** bỏ khóa, để webcam tự chỉnh liên tục.
- **Tìm mặt:** không thấy mặt mà hình tối thì tìm lại trên bản đã cân sáng (gamma). Vector vẫn tính trên ảnh gốc.

**Bằng chứng:** `tests/test_nhan_vien.py::test_dang_ky_duoc_voi_anh_kieu_webcam_thuong`. 5 góc kiểu webcam (tối 0,3 đến 0,7, mờ, nhiễu) đều lưu được, có lời nhắc; sau đó ảnh cổng tối được nhận ra đúng tên và mở cửa (độ giống 0,87).

**Test đổi và lý do:**
- `test_dang_ky_anh_khong_dung_duoc`: mặt quá nhỏ đổi từ hệ số 0,45 (khoảng 58 px) sang 0,25 (khoảng 30 px); tối đổi từ ×0,15 sang ×0,05. Lý do: mức chặn mới cố ý thấp hơn, các mức cũ nay chỉ nhắc và đã có test nhắc riêng.
- `test_goc_sau_la_nguoi_khac_bi_chan`: đổi câu chữ thông báo; vẫn chặn người khác.
- `test_canh_di_kem_sinh_canh_bao` và `test_xu_ly_canh_bao`: hỏng cả trước khi sửa vì luật lảng vảng tính theo giờ thật, mà máy chậm phát cảnh 9 giây mất 21 giây. Nay đặt ngưỡng lảng vảng 600 giây trong hai test chỉ kiểm đi kèm; lảng vảng vẫn có test riêng.

Toàn bộ test: **247 passed**.

**Chưa kiểm:** webcam thật (môi trường không có camera).
