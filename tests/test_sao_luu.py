"""Sao lưu và khôi phục."""
import io
import json
import zipfile

from backend.ma_hoa import BoMaHoa

NV = {'ma_nv': 'NV100', 'ho_ten': 'Vũ Thị Lan', 'danh_xung': 'Chị'}


def test_sao_luu_roi_khoi_phuc(ung_dung_demo, quan_tri):
    r = quan_tri.get('/api/sao_luu')
    assert r.status_code == 200 and r.headers['content-type'] == 'application/zip'
    ban = r.content
    z = zipfile.ZipFile(io.BytesIO(ban))
    assert sorted(z.namelist()) == ['facegreet.db', 'thong_tin.json']
    tt = json.loads(z.read('thong_tin.json'))
    assert tt['so_dong']['nhan_vien'] == 3 and tt['so_dong']['khuon_mat'] == 15
    # thay đổi dữ liệu sau khi sao lưu
    quan_tri.post('/api/nhan_vien', json=NV)
    quan_tri.delete('/api/du_lieu_demo')
    quan_tri.patch('/api/cai_dat', json={'nguong_nhan_dien': 0.4})
    assert [n['ma_nv'] for n in quan_tri.get('/api/nhan_vien').json()['muc']] == ['NV100']
    # khôi phục
    r = quan_tri.post('/api/khoi_phuc', content=ban, headers={'Content-Type': 'application/zip'})
    assert r.status_code == 200, r.text
    assert r.json()['so_dong']['nhan_vien'] == 3 and r.json()['ban_truoc'].startswith('truoc_khoi_phuc_')
    ma = sorted(n['ma_nv'] for n in quan_tri.get('/api/nhan_vien').json()['muc'])
    assert ma == ['DEMO-01', 'DEMO-02', 'DEMO-03']
    assert ung_dung_demo.state.dv.cai_dat()['nguong_nhan_dien'] == 0.57
    # phiên đăng nhập hiện tại vẫn còn, bộ nhớ đệm khuôn mặt đã nạp lại
    assert quan_tri.get('/api/phien/kiem_tra').json()['phien']['ten_dang_nhap'] == 'quantri'
    assert ung_dung_demo.state.dv._mat_ma_tran.shape[0] == 15
    # bản trước khi khôi phục được giữ lại
    assert list(ung_dung_demo.state.ch.thu_muc_sao_luu_tu_dong.glob('truoc_khoi_phuc_*.db'))


def test_sao_luu_khong_chua_tai_khoan(quan_tri, tmp_path):
    z = zipfile.ZipFile(io.BytesIO(quan_tri.get('/api/sao_luu').content))
    (tmp_path / 'x.db').write_bytes(z.read('facegreet.db'))
    import sqlite3
    kn = sqlite3.connect(tmp_path / 'x.db')
    assert kn.execute('SELECT COUNT(*) FROM tai_khoan').fetchone()[0] == 0
    assert kn.execute('SELECT COUNT(*) FROM phien').fetchone()[0] == 0


def _zip(**tep):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        for ten, nd in tep.items():
            z.writestr(ten, nd)
    return buf.getvalue()


def test_khoi_phuc_file_sai(quan_tri, ung_dung, tmp_path):
    def gui(nd):
        return quan_tri.post('/api/khoi_phuc', content=nd, headers={'Content-Type': 'application/zip'})
    r = gui(b'khong phai zip')
    assert r.status_code == 422 and 'không phải file .zip' in r.json()['loi']
    r = gui(_zip(**{'a.txt': 'x'}))
    assert r.status_code == 422 and 'không đúng cấu trúc' in r.json()['loi']
    that = zipfile.ZipFile(io.BytesIO(quan_tri.get('/api/sao_luu').content))
    tt = json.loads(that.read('thong_tin.json'))
    r = gui(_zip(**{'facegreet.db': that.read('facegreet.db'), 'thong_tin.json': json.dumps({**tt, 'khoa': 'khac'})}))
    assert r.status_code == 422 and 'khóa mã hóa khác' in r.json()['loi']
    r = gui(_zip(**{'facegreet.db': b'SQLite format 3\x00' + b'\x00' * 200, 'thong_tin.json': json.dumps(tt)}))
    assert r.status_code == 422 and ('không phải cơ sở dữ liệu' in r.json()['loi'] or 'bị hỏng' in r.json()['loi'])
    r = gui(_zip(**{'facegreet.db': that.read('facegreet.db'), 'thong_tin.json': '{hong'}))
    assert r.status_code == 422 and 'bị hỏng' in r.json()['loi']
    # dữ liệu cũ vẫn nguyên sau các lần khôi phục thất bại
    assert quan_tri.get('/api/nhan_vien').status_code == 200


def test_khoi_phuc_file_qua_lon(quan_tri, ung_dung):
    ung_dung.state.ch.sao_luu_toi_da_mb = 1
    r = quan_tri.post('/api/khoi_phuc', content=b'0' * (1024 * 1024 + 10), headers={'Content-Type': 'application/zip'})
    assert r.status_code == 413 and 'quá lớn' in r.json()['loi']


def test_khoi_phuc_khac_khoa_ma_hoa(ung_dung, quan_tri, tmp_path):
    ban = quan_tri.get('/api/sao_luu').content
    ung_dung.state.ma_hoa.__init__(tmp_path / 'khoa_khac.key')     # mô phỏng máy khác có khóa khác
    r = quan_tri.post('/api/khoi_phuc', content=ban, headers={'Content-Type': 'application/zip'})
    assert r.status_code == 422 and 'khoa_ma_hoa.key' in r.json()['loi']
    assert BoMaHoa(tmp_path / 'khoa_khac.key').dau_van_tay != json.loads(
        zipfile.ZipFile(io.BytesIO(ban)).read('thong_tin.json'))['khoa']
