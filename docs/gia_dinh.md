# Giả định và quyết định đã tự đặt

Các chi tiết hướng dẫn dự án không nói rõ. Mỗi mục ghi điều đã chọn và lý do. Muốn đổi thì sửa ở chỗ ghi trong ngoặc.

## Phạm vi
1. **Viết lại thay vì sửa bản cũ.** Bản trên main là đề tài "cổng khu đô thị" (vé QR, agent LLM, mô phỏng, giao diện tiếng Anh). Phạm vi mới là cổng văn phòng, nên các phần ngoài phạm vi bị bỏ: agent, mô phỏng, vé khách, theo dõi sự cố. Danh sách file cũ cần xóa nằm trong `XOA_TRUOC_KHI_GIAI_NEN.txt`.
2. **Giữ model nhận diện đã tinh chỉnh** (`model_tinh_chinh.onnx`, MobileNetV2, vector 512 chiều, ngưỡng khoảng cách cosin 0.57 lấy từ notebook `01.ipynb`). Chuyển sang thư mục `mo_hinh/` cùng hai model còn lại. Các notebook `00`, `01`, `02` giữ nguyên.
3. **Bỏ tensorflow và deepface.** Mọi model chạy bằng onnxruntime + OpenCV. Cài nhẹ hơn nhiều, và chạy được không cần mạng vì model nằm sẵn trong gói.

## Màn hình cổng và nhận diện
4. **Màn hình cổng cần đăng nhập** (bảo vệ hoặc quản trị), vì nó hiện ảnh người lạ và cho duyệt vào. Nút "Mở màn hình cổng" ở trang mở đầu sẽ chuyển tới đăng nhập nếu chưa đăng nhập.
5. **Lời chào theo giờ** (`backend/dich_vu.py`, hàm `loi_chao`): 4:00 đến trước 11:00 là "buổi sáng", 11:00 đến trước 13:00 là "buổi trưa", 13:00 đến trước 18:00 là "buổi chiều", còn lại là "buổi tối". Có danh xưng thì chào "chị Hà" (danh xưng viết thường + tên gọi là từ cuối của họ tên), không có thì gọi bằng họ tên đầy đủ.
6. **Xác nhận qua nhiều khung hình:** cần thấy cùng một kết luận ở 3 khung liên tiếp (chỉnh được trong Cài đặt) mới chào, đưa vào hàng chờ hoặc báo giả mạo.
7. **Không ghi lặp:** cùng một nhân viên trong 5 phút chỉ ghi một lượt (chỉnh được). Cùng một người lạ (vector gần nhau) trong **60 phút** chỉ tạo một mục hàng chờ và tăng "Camera thấy N lần" (hằng số `PHUT_GOP_NGUOI_LA` trong `dich_vu.py`).
8. **Chống giả mạo** dùng model ONNX phân loại 3 lớp (thật / ảnh in / màn hình phát lại). Điểm "người thật" dưới ngưỡng 0.6 (chỉnh được) thì không chào, không ghi giờ, ghi nhật ký loại "Giả mạo" và báo lên màn hình bảo vệ.
9. **Đăng ký từ hàng chờ** dùng ảnh người lạ làm góc "Nhìn thẳng". Các góc còn lại chụp sau trong trang quản trị.
10. **Chụp 5 góc:** mỗi ảnh được kiểm tra: có đúng một mặt, mặt đủ lớn, không quá tối hay chói, không mờ, là người thật, và phải giống các góc đã chụp của cùng người (khoảng cách không vượt ngưỡng + 0.1). Một khuôn mặt đã thuộc nhân viên khác thì bị từ chối (409).

## Bảo mật và dữ liệu
11. **Khóa đăng nhập:** sai 5 lần trong 15 phút thì khóa 15 phút, tính riêng **theo tên đăng nhập và theo địa chỉ IP** (một người gõ sai không khóa cả hệ thống, nhưng dò mật khẩu nhiều tài khoản từ một máy cũng bị chặn).
12. **Phiên đăng nhập** lưu trong CSDL (khởi động lại máy chủ không mất phiên), hết hạn sau 8 giờ. Cookie `fg_phien` HttpOnly + SameSite=Strict. Mọi yêu cầu thay đổi dữ liệu cần header `X-CSRF-Token` khớp với phiên và header `Origin` cùng nguồn.
13. **Cookie không đặt cờ Secure** vì hệ thống chạy HTTP trong mạng nội bộ (`127.0.0.1`). Khi đưa ra mạng cần đặt sau HTTPS.
14. **Mã hóa dữ liệu khuôn mặt:** vector và ảnh (nhân viên và người lạ) mã hóa Fernet (AES-128-CBC + HMAC) bằng khóa trong `du_lieu/khoa_ma_hoa.key`, tự tạo lần đầu.
15. **Xóa ảnh người lạ sau N ngày** (mặc định 7): xóa ảnh và vector, **giữ lại dòng** (giờ, trạng thái, ai xử lý) để nhật ký không bị thủng. Chạy lúc khởi động và mỗi giờ.
16. **Sao lưu không gồm tài khoản, phiên và file khóa.** Khôi phục giữ tài khoản hiện tại. Bản sao lưu chỉ khôi phục được trên máy có cùng file khóa; khác khóa thì báo rõ, không ghi đè.
17. **Tài khoản DEMO** `quantri/quantri123` và `baove/baove123` được `./chay.sh` tạo nếu chưa có, và in ra khi chạy. Đây là bản demo nên mật khẩu được công khai. Dùng thật thì đổi mật khẩu bằng `python -m backend.khoi_tao --dat-mat-khau quantri` (hỏi mật khẩu mới, hủy mọi phiên cũ). Phạm vi không có trang quản lý tài khoản, nên chỉ thêm lệnh này (vài dòng) thay vì một màn hình mới. Đổi rồi thì khi chạy không in mật khẩu demo của tài khoản đó nữa.
18. **Nhân viên DEMO** (DEMO-01 Lê Thu Hà, DEMO-02 Trần Quốc Bảo, DEMO-03 Phạm Văn Đức) gắn nhãn DEMO, chỉ nạp **một lần** (khóa `da_nap_demo` trong bảng `cai_dat`). Xóa bằng nút "Xóa dữ liệu DEMO" thì chạy lại `./chay.sh` không nạp lại.

## Camera
19. **Camera giả** bật bằng `FACEGREET_CAMERA_GIA=1`. Khi không bật mà trình duyệt không có webcam hoặc bị từ chối quyền, trang tự chuyển sang camera giả và ghi rõ lý do trên giao diện.
20. **Ảnh mặt mẫu** trong `mau_demo/mat/` là mặt tổng hợp do StyleGAN sinh (người không có thật), xem `mau_demo/NGUON.md`. Không có ảnh mặt người thật nào trong repo hay trong gói.
21. **Mất camera:** quá 10 giây không có khung hình mới thì trang quản trị hiện "Mất tín hiệu camera". Trang cổng hiện lớp "Mất camera" sau 3 lần lấy khung hình lỗi liên tiếp.

## Kiểm thử
22. **Cảnh báo "GPU stall due to ReadPixels"** xuất hiện khi Chromium chạy không màn hình (SwiftShader) với mọi trang WebGL, kể cả trang 5 dòng chỉ xóa màn hình. Đây là cảnh báo của môi trường kiểm thử, không phải lỗi ứng dụng, nên bộ lọc console trong test e2e bỏ qua đúng câu này (`tests/e2e/conftest.py`, `BO_QUA_CONSOLE`). Mọi lỗi và cảnh báo khác đều làm test hỏng.
23. **Test bố cục dùng dữ liệu riêng** (30 người lạ, 130 lượt nhật ký, tên 80 ký tự) ghi thẳng vào CSDL tạm của test. Dữ liệu này không bao giờ vào luồng thật.
24. **Môi trường đã kiểm thử:** Linux, Python 3.11 và 3.12, Chromium (Playwright 1.63). Chưa chạy được trên Windows thật. Các bánh xe (wheel) Windows của mọi thư viện đã được kiểm tra là tải được cho Python 3.10, 3.11 và 3.12 (`pip download --platform win_amd64`).

## Notebook và dữ liệu khuôn mặt
25. **Gỡ ảnh mặt người thật khỏi output của notebook.** `00_tai_du_lieu.ipynb`, `01.ipynb`, `02.ipynb` trên main có 4 hình chứa ảnh khuôn mặt từ bộ dữ liệu LFW (người thật, người của công chúng). Điều kiện F6 cấm dữ liệu khuôn mặt thật trong git, nên các hình đó được thay bằng một dòng chữ; mã và mọi output dạng chữ giữ nguyên, biểu đồ ngưỡng trong `02.ipynb` giữ nguyên. Cần lại hình cho báo cáo thì chạy lại ô tương ứng, hoặc lấy bản cũ: `git checkout 71458a4 -- 00_tai_du_lieu.ipynb 01.ipynb 02.ipynb`.
26. **Dữ liệu của bản cũ không được chuyển sang.** Bản cũ lưu ở `du_lieu/danh_ba.db`, `du_lieu/vu_viec.db` với định dạng khác. Bản mới tạo `du_lieu/facegreet.db` riêng và không đọc dữ liệu cũ. `XOA_TRUOC_KHI_GIAI_NEN.txt` hướng dẫn cất hoặc xóa dữ liệu cũ.

## Vòng 2
27. **Mốc "model gốc" khi so độ chính xác là SFace (OpenCV Zoo)**, không phải ArcFace qua deepface của bản cũ. Dự án đã bỏ TensorFlow nên không chạy lại được model cũ; SFace là model công khai cùng loại mà notebook 01/02 đã so. Kết quả: SFace tốt hơn model tinh chỉnh một chút trên LFW (`docs/danh_gia.md`).
28. **Giữ ngưỡng nhận diện 0,57 và ngưỡng tự mở cửa 0,55** sau khi đo: 0,57 chặt hơn mức nhận nhầm 1 % (0,605), đổi 0,6 điểm nhận đúng lấy nửa số người lạ bị nhận nhầm. Ở cổng văn phòng, cho nhầm người lạ vào tệ hơn bắt nhân viên nhìn lại camera.
29. **Giữ cách so với ảnh đăng ký gần nhất**, chưa đổi sang vector trung bình: trên dữ liệu thử, vector trung bình chỉ sửa 1 lượt bỏ sót và thêm 1 lượt nhận nhầm.
30. **Nhập mã nhân viên không tự mở cửa.** Ai cũng có thể biết mã của người khác, nên mã chỉ tạo yêu cầu để bảo vệ đối chiếu mặt trên camera rồi bấm "Mở cửa".
31. **Bộ phát hiện mặt ở trình duyệt là MediaPipe BlazeFace (tầm gần)**, chạy trong Web Worker, nằm sẵn trong `web/vendor/mediapipe/` để chạy không cần mạng. Khung của nó to và thấp hơn khung YuNet một chút (lệch cố định); máy chủ vẫn dùng YuNet trên ảnh cắt để căn mặt nên không ảnh hưởng nhận diện.
32. **Khi mất dấu mặt**, khung giữ vị trí dự đoán 100 ms (chịu được một hai khung hình bị rớt) rồi mờ dần 150 ms.
33. **Ảnh mặt gửi lên máy chủ** là ô vuông rộng gấp 2 lần khung mặt (để có chỗ cho bộ chống giả mạo nhìn vùng quanh mặt), cạnh tối đa 256 px, JPEG chất lượng 0,85. Mỗi lần chỉ gửi một ảnh; ưu tiên vết mới, rồi vết đang xác minh, rồi kiểm lại định kỳ vết đã kết luận.
34. **Luật đi kèm:** chỉ tính người còn trong hình lúc cửa mở hoặc xuất hiện trong N giây sau (mặc định 4). Người đã rời khỏi hình trước đó không thể đi qua cửa nên không tính.
35. **Đường dẫn cũ `.html`** (bản vòng 1) chuyển 301 sang đường dẫn mới để dấu trang cũ vẫn dùng được.
36. **Bộ kiểm bố cục bỏ qua cặp đè nhau giữa chân hộp thoại dính đáy và nội dung cuộn bên dưới nó**: đó là thiết kế (chân hộp thoại luôn thấy nút Lưu). Mọi cặp khác vẫn bị kiểm.
37. **Không khóa phơi sáng webcam** (lệch với gợi ý J4 "khóa phơi sáng nếu thiết bị cho phép"): khóa sau 2 giây làm webcam laptop kẹt ở hình tối. Ổn định hình tốt hơn nhờ bộ lọc Kalman của luồng theo mặt.
38. **Kiểm tra ảnh đăng ký hai mức** (`backend/nhan_dien.py`, `MAT_CHAN`, `SANG_CHAN`, `NET_CHAN`, `DIEM_THAT_CHAN`): chỉ chặn ảnh không dùng được, còn lại lưu kèm lời nhắc. Người đăng ký luôn có quản trị đứng cạnh, nên điểm "người thật" thấp chỉ nhắc (chặn khi dưới 0,15).
