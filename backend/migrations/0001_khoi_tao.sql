-- Lược đồ ban đầu của FaceGreet
CREATE TABLE tai_khoan (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ten_dang_nhap TEXT NOT NULL UNIQUE COLLATE NOCASE,
    mat_khau_bam TEXT NOT NULL,
    vai_tro TEXT NOT NULL CHECK (vai_tro IN ('quan_tri', 'bao_ve')),
    ho_ten TEXT NOT NULL DEFAULT '',
    ngay_tao TEXT NOT NULL
);

CREATE TABLE phien (
    ma_bam TEXT PRIMARY KEY,
    tai_khoan_id INTEGER NOT NULL REFERENCES tai_khoan(id) ON DELETE CASCADE,
    csrf TEXT NOT NULL,
    het_han REAL NOT NULL
);

CREATE TABLE dang_nhap_sai (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    khoa TEXT NOT NULL,
    thoi_diem REAL NOT NULL
);
CREATE INDEX ix_dang_nhap_sai ON dang_nhap_sai (khoa, thoi_diem);

CREATE TABLE nhan_vien (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ma_nv TEXT NOT NULL UNIQUE COLLATE NOCASE,
    ho_ten TEXT NOT NULL,
    danh_xung TEXT NOT NULL DEFAULT '',
    phong_ban TEXT NOT NULL DEFAULT '',
    dang_hoat_dong INTEGER NOT NULL DEFAULT 1,
    la_demo INTEGER NOT NULL DEFAULT 0,
    ngay_tao TEXT NOT NULL
);

CREATE TABLE khuon_mat (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nhan_vien_id INTEGER NOT NULL REFERENCES nhan_vien(id) ON DELETE CASCADE,
    goc TEXT NOT NULL,
    vector_ma_hoa BLOB NOT NULL,
    anh_ma_hoa BLOB,
    ngay_tao TEXT NOT NULL,
    UNIQUE (nhan_vien_id, goc)
);

CREATE TABLE nguoi_la (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trang_thai TEXT NOT NULL DEFAULT 'cho_duyet'
        CHECK (trang_thai IN ('cho_duyet', 'cho_vao', 'tu_choi', 'da_dang_ky')),
    anh_ma_hoa BLOB,
    vector_ma_hoa BLOB,
    diem_that REAL,
    lan_dau TEXT NOT NULL,
    lan_cuoi TEXT NOT NULL,
    so_lan_thay INTEGER NOT NULL DEFAULT 1,
    nguoi_xu_ly TEXT,
    thoi_diem_xu_ly TEXT,
    nhan_vien_id INTEGER REFERENCES nhan_vien(id) ON DELETE SET NULL
);
CREATE INDEX ix_nguoi_la_trang_thai ON nguoi_la (trang_thai, lan_cuoi);

CREATE TABLE ra_vao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    thoi_diem TEXT NOT NULL,
    loai TEXT NOT NULL CHECK (loai IN ('nhan_vien', 'khach_duoc_duyet', 'tu_choi', 'gia_mao')),
    nhan_vien_id INTEGER REFERENCES nhan_vien(id) ON DELETE SET NULL,
    ten_hien_thi TEXT NOT NULL DEFAULT '',
    nguoi_la_id INTEGER REFERENCES nguoi_la(id) ON DELETE SET NULL,
    do_giong REAL,
    diem_that REAL,
    ghi_chu TEXT NOT NULL DEFAULT ''
);
CREATE INDEX ix_ra_vao_thoi_diem ON ra_vao (thoi_diem);

CREATE TABLE cai_dat (
    khoa TEXT PRIMARY KEY,
    gia_tri TEXT NOT NULL
);
