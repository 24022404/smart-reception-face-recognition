"""Phát sự kiện thời gian thực tới các trình duyệt đang mở (WebSocket)."""
import asyncio
import json
import logging

log = logging.getLogger('facegreet.ws')


class TramPhat:
    def __init__(self):
        self.ket_noi = set()
        self.vong_lap = None

    def gan_vong_lap(self, vong_lap):
        self.vong_lap = vong_lap

    async def them(self, ws):
        self.ket_noi.add(ws)

    def bot(self, ws):
        self.ket_noi.discard(ws)

    async def _gui_tat_ca(self, goi):
        for ws in list(self.ket_noi):
            try:
                await ws.send_text(goi)
            except Exception:
                self.bot(ws)

    def phat(self, loai, du_lieu=None):
        """Gọi được từ luồng bất kỳ (kể cả luồng xử lý khung hình)."""
        if self.vong_lap is None or not self.ket_noi:
            return
        goi = json.dumps({'loai': loai, 'du_lieu': du_lieu or {}}, ensure_ascii=False)
        try:
            asyncio.run_coroutine_threadsafe(self._gui_tat_ca(goi), self.vong_lap)
        except RuntimeError:
            log.debug('Vòng lặp sự kiện đã đóng, bỏ qua sự kiện %s', loai)
