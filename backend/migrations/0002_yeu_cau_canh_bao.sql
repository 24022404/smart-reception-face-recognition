-- Vòng 2: yêu cầu mở cửa gửi bảo vệ (độ tin cậy thấp, nhập mã nhân viên, gọi bảo vệ)
-- và cảnh báo hành vi bất thường (đi kèm, lảng vảng). Cùng một danh sách việc cần bảo vệ xử lý.
CREATE TABLE yeu_cau (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    loai TEXT NOT NULL CHECK (loai IN ('tin_cay_thap', 'nhap_ma', 'goi_bao_ve', 'di_kem', 'lang_vang')),
    trang_thai TEXT NOT NULL DEFAULT 'cho_xu_ly'
        CHECK (trang_thai IN ('cho_xu_ly', 'da_mo_cua', 'tu_choi', 'da_xu_ly')),
    may TEXT NOT NULL DEFAULT '',
    nhan_vien_id INTEGER REFERENCES nhan_vien(id) ON DELETE SET NULL,
    ten_hien_thi TEXT NOT NULL DEFAULT '',
    noi_dung TEXT NOT NULL DEFAULT '',
    do_giong REAL,
    anh_ma_hoa BLOB,
    luc TEXT NOT NULL,
    nguoi_xu_ly TEXT,
    thoi_diem_xu_ly TEXT
);
CREATE INDEX ix_yeu_cau_trang_thai ON yeu_cau (trang_thai, luc);
