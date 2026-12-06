"""Hàng đợi xử lý nền cho luồng nhận diện: không chặn vòng lặp sự kiện của máy chủ.

Mỗi máy cổng có một chỗ chờ DUY NHẤT (hàng đợi dài tối đa 1). Ảnh mới tới khi ảnh cũ còn đang chờ thì ảnh
cũ bị bỏ (trả kết quả "bo_qua") và ảnh mới thế chỗ, nên máy chủ luôn xử lý ảnh mới nhất, không bị dồn hàng
khi máy yếu. Việc nặng (model ONNX) chạy ở một luồng riêng."""
import logging
import threading
from collections import OrderedDict
from concurrent.futures import Future

log = logging.getLogger('facegreet.xu_ly_nen')


class BoQua(Exception):
    """Ảnh bị bỏ vì đã có ảnh mới hơn của cùng máy cổng."""


class HangDoiMoiNhat:
    def __init__(self, ten='nhan-dien'):
        self._cho = OrderedDict()          # khóa (máy cổng) -> (Future, hàm, tham số)
        self._dieu_kien = threading.Condition()
        self._dung = False
        self.so_bi_bo = 0
        self.so_da_xu_ly = 0
        self._luong = threading.Thread(target=self._chay, name=ten, daemon=True)
        self._luong.start()

    def gui(self, khoa, ham, *tham_so):
        tuong_lai = Future()
        with self._dieu_kien:
            cu = self._cho.pop(khoa, None)
            if cu is not None:
                self.so_bi_bo += 1
                cu[0].set_exception(BoQua())
            self._cho[khoa] = (tuong_lai, ham, tham_so)
            self._dieu_kien.notify()
        return tuong_lai

    def so_dang_cho(self):
        with self._dieu_kien:
            return len(self._cho)

    def _chay(self):
        while True:
            with self._dieu_kien:
                while not self._cho and not self._dung:
                    self._dieu_kien.wait()
                if self._dung:
                    return
                _, (tuong_lai, ham, tham_so) = self._cho.popitem(last=False)
            if not tuong_lai.set_running_or_notify_cancel():
                continue
            try:
                tuong_lai.set_result(ham(*tham_so))
            except BaseException as loi:  # chuyển lỗi về cho yêu cầu HTTP đang chờ
                tuong_lai.set_exception(loi)
            self.so_da_xu_ly += 1

    def dung(self):
        with self._dieu_kien:
            self._dung = True
            for tuong_lai, _, _ in self._cho.values():
                tuong_lai.set_exception(BoQua())
            self._cho.clear()
            self._dieu_kien.notify_all()
