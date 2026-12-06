# Đánh giá chất lượng (mục I)

Mọi số ở đây do các lệnh trong `danh_gia/` sinh ra, ghi ở `danh_gia/ket_qua/*.json`, và hiện ở trang **Quản trị → Đánh giá** (`/quan-tri/danh-gia`). Không có số nào gõ tay. Số nào chưa đo được thì ghi "chưa đo" kèm lý do.

Dữ liệu thử không nằm trong git:
- **LFW** (ảnh báo chí công khai) được tải lúc chạy vào `danh_gia/du_lieu/` (đã có trong `.gitignore`).
- Video thử của bài đo khung bám và bài đo bất thường được dựng từ ảnh **mặt tổng hợp** trong `mau_demo/mat/` (người không có thật).

Môi trường đo: Linux trên đám mây, không GPU, Python 3.11, Chromium không màn hình (Playwright). **Chưa đo trên Windows và chưa đo với webcam thật.**

| Phần | Lệnh | File kết quả |
|---|---|---|
| 1, 4. Nhận diện, nhận diện bền | `python -m danh_gia.do_nhan_dien` | `nhan_dien.json`, `ben_vung.json` |
| 2. Khung bám mặt | `python -m danh_gia.do_khung_bam --nhan sau --lan 5` | `khung_bam_sau.json` (bản cũ: `khung_bam_truoc.json`) |
| 3. Chống giả mạo | `python -m danh_gia.do_chong_gia_mao` | `chong_gia_mao.json` |
| 5. Hành vi bất thường | `python -m danh_gia.do_bat_thuong` | `bat_thuong.json` |

## 1. Độ chính xác nhận diện: model gốc và model tinh chỉnh

**Bộ dữ liệu:**
- **Người quen:** 30 người trong LFW, mỗi người 5 ảnh đăng ký và 300 ảnh thử.
- **Người lạ:** 634 ảnh của 221 người khác, không đăng ký.
- **Cách chia:** ngưỡng chọn trên một nửa dữ liệu, số đo tính trên nửa còn lại (150 ảnh quen, 318 ảnh lạ).
- **Hạt giống ngẫu nhiên:** 42.

**Model:**
- **Model gốc:** bản cũ dùng ArcFace qua deepface/TensorFlow. Dự án đã bỏ TensorFlow nên không chạy lại được model đó. Mốc đối chứng là **SFace** (OpenCV Zoo), cùng loại model mà notebook 01/02 của đồ án đã so.

| Model | Ngưỡng (khoảng cách) | Nhận đúng | FRR (bỏ sót nhân viên) | Gọi sai tên | FAR (nhận nhầm người lạ) | AUC | EER |
|---|---|---|---|---|---|---|---|
| SFace (gốc) | 0,575 | 100 % | 0 % | 0 % | 0,31 % | 0,9977 | 0,48 % |
| MobileNetV2 tinh chỉnh (đang dùng) | 0,605 | 99,33 % | 0,67 % | 0 % | 1,26 % | 0,9975 | 0,74 % |
| Tinh chỉnh, ngưỡng hệ thống 0,57 | 0,57 | 98,67 % | 1,33 % | 0 % | 0,63 % | | |

**Đường ROC:** vẽ trên trang Đánh giá, tính từ 3.765 cặp cùng người và 29.801 cặp khác người.

**Kết luận thẳng:**
- Trên LFW, model tinh chỉnh **không tốt hơn** SFace. AUC gần bằng nhau, nhưng EER và FAR của model tinh chỉnh cao hơn.
- Hệ thống vẫn dùng model tinh chỉnh vì đó là kết quả của đồ án và đủ tốt ở ngưỡng chặt.
- Đổi sang SFace chỉ cần thay file model và ngưỡng. Việc này ghi ở mục "việc còn thiếu" của báo cáo, chưa làm.

**Ngưỡng đã chọn và vì sao:**
- **Ngưỡng nhận diện 0,57:** chặt hơn mức FAR 1 % (0,605). Đổi lại nhận đúng giảm từ 99,3 % xuống 98,7 %, nhưng nhận nhầm người lạ giảm từ 1,26 % xuống 0,63 %. Ở cổng văn phòng, cho nhầm người lạ vào tệ hơn việc bắt nhân viên nhìn lại camera.
- **Ngưỡng tự mở cửa** (độ giống 0,55, tức khoảng cách 0,45): 92,7 % lượt nhân viên được tự mở cửa, FAR 0 % trên nửa kiểm tra. Các lượt nhận ra nhưng độ giống thấp hơn chờ bảo vệ duyệt.
- **Giới hạn của phép đo:** mức FAR 0,1 % không đo tin cậy được. Nửa kiểm tra chỉ có 318 ảnh người lạ, nên một ảnh nhận nhầm đã là 0,31 %.

## 2. Khung bám mặt: trước và sau (mục J)

**Video thử:**
- 640x480, 30 hình/giây, dài 14 giây, mặt tổng hợp.
- Có đoạn đứng yên, lắc ngang nhanh tới khoảng 1.250 điểm ảnh/giây, nhảy vị trí tức thì, đi vòng tròn và đổi cỡ, không có mặt, đi vào, rung nhanh.
- Mỗi khung mang số thứ tự mã hóa ở mép dưới, nên biết chính xác khung nào đang hiện.
- **Khung chuẩn** là vị trí mặt thật theo quỹ đạo.

**Cách đo:** chạy máy chủ thật, dùng Chromium với video làm webcam. Trước là bản vòng 1 (commit `de1b89d`, 3 lần đo), sau là bản hiện tại (5 lần đo); mỗi chỉ số lấy trung vị.

| Chỉ số | Trước (vòng 1) | Sau (vòng 2) | Mục tiêu J |
|---|---|---|---|
| Độ trễ khung, trung vị | 136 ms | -32 ms (khung đi trước một chút nhờ dự đoán) | < 50 ms |
| Độ trễ khung, p90 | 176 ms | 12 ms | < 50 ms |
| Độ trễ theo đối chiếu quỹ đạo | 156 ms | -16 ms | |
| Số lần vẽ khung mỗi giây | 4,7 | 56,8 | ≥ 30 |
| Hình video mỗi giây | 30,0 | 30,0 | 30 |
| IoU trung bình khung với mặt thật | 0,314 | 0,666 | |
| Tỉ lệ thời gian khung rơi khỏi mặt (IoU < 0,3) | 61,2 % | 1,0 % | không rơi |
| Sai lệch tâm khi mặt chuyển động | 86,2 px | 11,1 px | |

Theo từng đoạn video (trung vị IoU, tỉ lệ rơi khỏi mặt):

| Đoạn | Trước | Sau |
|---|---|---|
| Đứng yên | 0,816 / 0 % | 0,687 / 0 % |
| Lắc ngang nhanh | 0,109 / 85 % | 0,656 / 0 % |
| Nhảy vị trí tức thì | 0,517 / 44,8 % | 0,666 / 4,6 % |
| Đi vòng tròn, đổi cỡ | 0,060 / 94 % | 0,651 / 0,5 % |
| Đi vào | 0,543 / 29,2 % | 0,690 / 0,8 % |
| Rung nhanh | 0,339 / 50,4 % | 0,664 / 0 % |
| Không có mặt: phần thời gian khung còn hiện | 13,1 % | 23,3 % |

**Đọc bảng cho đúng:**
- **IoU khi đứng yên:** bản mới thấp hơn (0,69 so với 0,82) vì bộ phát hiện trong trình duyệt (BlazeFace của MediaPipe) vẽ khung to và thấp hơn YuNet dùng làm chuẩn. Đây là lệch cố định, không phải trễ, và được trừ ra khi tính độ trễ.
- **Đoạn không có mặt:** khung bản mới giữ chỗ dự đoán 100 ms rồi mờ dần 150 ms, theo mục J6: biến mất mượt, không đứng yên. Trên 1 giây không có mặt, khoảng 250 ms còn thấy khung, tức 23 %.
- **Độ trễ âm:** bộ lọc Kalman dự đoán vị trí tới đúng lúc khung video hiện ra.
- **Sai số cách đo:** khoảng ±1 chu kỳ làm tươi màn hình (16,7 ms).

**Thay đổi chính tạo ra kết quả:**
- Bản cũ gửi cả khung 640px lên máy chủ và chờ nhận diện xong mới vẽ khung.
- Bản mới tách hai luồng:
  - **Luồng theo mặt:** MediaPipe chạy trong Web Worker, đọc khung bằng `requestVideoFrameCallback`, Kalman dự đoán, canvas vẽ mỗi lần trình duyệt vẽ.
  - **Luồng nhận diện:** máy chủ nhận ảnh mặt đã cắt theo mã vết, hàng đợi 1 chỗ và bỏ ảnh cũ.

**Giới hạn:** chưa đo trên Windows, trên máy yếu và với webcam thật.

## 3. Chống giả mạo

**Cách thử:**
- Model: CNN ảnh in / phát lại 128x128, ngưỡng điểm người thật 0,60.
- Thử trên 240 ảnh LFW của 240 người khác nhau.
- Ảnh tấn công là **mô phỏng bằng xử lý ảnh**: in, màn hình điện thoại, video phát lại trên màn lớn. Không phải chụp ảnh in hay điện thoại thật trước camera.

| Loại | Số mẫu | Tỉ lệ bị chặn | Ý nghĩa |
|---|---|---|---|
| Người thật | 240 | 0,83 % | chặn nhầm người thật (càng thấp càng tốt) |
| Ảnh in (mô phỏng) | 240 | 33,3 % | càng cao càng tốt |
| Màn hình điện thoại (mô phỏng) | 237 | 29,5 % | |
| Video phát lại (mô phỏng) | 227 | 31,3 % | |
| Cảnh DEMO "ảnh trên điện thoại" của camera giả | 48 | 100 % | |

**Kết luận thẳng:**
- Với tấn công mô phỏng, model chỉ chặn được khoảng **30 %**. Đây là điểm yếu.
- Hệ thống giảm rủi ro bằng hai lớp:
  - Cần nhiều khung liên tiếp cùng kết quả mới kết luận.
  - Mở cửa khu vực hạn chế cần độ giống cao, ca không chắc thì chuyển cho bảo vệ duyệt.
- Con số thật phải đo bằng webcam với ảnh in và điện thoại thật. **Chưa đo**, vì môi trường đám mây không có camera.
- **Giấy phép:** file model chống giả mạo (hairymax) lấy từ kho không ghi giấy phép. Cần hỏi tác giả trước khi dùng thương mại.

## 4. Nhận diện bền

**Theo điều kiện ảnh** (tỉ lệ nhận đúng, 150 ảnh thử của 30 người quen):

| Điều kiện | SFace (gốc) | Tinh chỉnh |
|---|---|---|
| Ảnh gốc | 100 % | 99,33 % |
| Thiếu sáng (độ sáng 22 %, có nhiễu) | 98,67 % | 94,00 % |
| Mờ (Gaussian sigma 2,5) | 99,33 % | 96,67 % |
| Mặt nhỏ (khoảng 28 px) | 100 % | 96,00 % |
| Khẩu trang tổng hợp | 100 % | 93,33 % |
| Mặt nhìn thẳng (127 ảnh) | 100 % | 99,21 % |
| Mặt nghiêng (23 ảnh) | 100 % | 100 % |

- Khẩu trang ở đây là hình vẽ tổng hợp, không phải ảnh người đeo khẩu trang thật.
- Mặt nghiêng được ước theo vị trí mũi. Chỉ có 23 ảnh nên con số này không chắc.

**Nhiều ảnh đăng ký, lấy vector trung bình:**
- Mỗi cách chọn lại ngưỡng riêng sao cho cùng mức nhận nhầm người lạ 1 % trên nửa chọn ngưỡng.
- Sau đó so trên nửa kiểm tra.

| Cách đăng ký | Ngưỡng | Nhận đúng | FRR | FAR |
|---|---|---|---|---|
| 1 ảnh mỗi người | 0,67 | 99,33 % | 0,67 % | 0,94 % |
| 5 ảnh, so ảnh gần nhất (cách cũ) | 0,605 | 99,33 % | 0,67 % | 1,26 % |
| 5 ảnh, so vector trung bình (cách mới) | 0,63 | 100 % | 0 % | 1,57 % |

**Kết luận:**
- Vector trung bình sửa được lượt bỏ sót duy nhất: FRR giảm từ 0,67 % xuống 0 %.
- Đổi lại, FAR trên nửa kiểm tra tăng từ 1,26 % lên 1,57 % (thêm 1 ảnh nhận nhầm trên 318).
- Với cỡ mẫu này, cải thiện chỉ là 1 ảnh. Không đủ để khẳng định cách nào tốt hơn rõ rệt.
- Vì vậy hệ thống **giữ cách so với ảnh gần nhất**. Đổi sang vector trung bình chỉ nên làm khi đo được trên ảnh camera thật của nhân viên.

## 5. Hành vi bất thường (luật đơn giản)

**Luật:**
- **Đi kèm:** cửa mở cho một nhân viên. Người khác đang đứng trước camera lúc đó, hoặc xuất hiện trong 4 giây sau, mà không tự xác thực được trước khi hết 4 giây, thì báo "đi kèm". Người đã rời khỏi hình trước khi cửa mở không tính.
- **Lảng vảng:** người chưa được nhận ra là nhân viên có mặt liên tục trước cổng từ 20 giây trở lên thì báo một lần.
- Cả hai ngưỡng (20 giây, 4 giây) chỉnh được ở trang Cài đặt.

**Cách thử:** chạy luồng xử lý thật của máy chủ trên 9 cảnh video giả.

| Cảnh | Cảnh báo mong đợi | Cảnh báo nhận được | Đúng |
|---|---|---|---|
| Tổng hợp (nhân viên, người lạ, ảnh trên điện thoại) | không | không | ✓ |
| Nhân viên đi vào | không | không | ✓ |
| Người lạ đi vào | không | không | ✓ |
| Ảnh nhân viên trên điện thoại | không | không | ✓ |
| Nhân viên di chuyển nhanh | không | không | ✓ |
| Nhân viên và người lạ đi cùng | đi kèm | đi kèm (giây 5,75) | ✓ |
| Người lạ đứng lảng vảng | lảng vảng | lảng vảng (giây 20,0) | ✓ |
| Người mới xoay mặt | không | không | ✓ |
| Không có ai | không | không | ✓ |

**Kết quả:** 9/9 cảnh đúng. Có test đơn vị cho cả hai luật (`tests/test_yeu_cau_bat_thuong.py`) và e2e hiện cảnh báo cho bảo vệ (`tests/e2e/test_7_luong_vong_2.py`).

**Giới hạn:**
- Cảnh là video giả với quỹ đạo đơn giản, chưa thử với người thật đi qua cổng.
- Ở cảnh "di chuyển nhanh", cửa không mở trong luồng xử lý Python: mặt chạy nhanh làm số khung xác nhận liên tiếp không đủ. Đây là hành vi thận trọng (người đó dừng lại thì cửa mở), không phải cảnh báo nhầm.
