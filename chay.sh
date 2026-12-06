#!/usr/bin/env bash
# Chạy trong Git Bash:  bash chay.sh
cd "$(dirname "$0")" || exit 1
PY=.venv/Scripts/python.exe
[ -x "$PY" ] || PY=.venv/bin/python
if [ ! -x "$PY" ]; then
  echo "Tạo môi trường Python 3.11..."
  if command -v py >/dev/null 2>&1; then py -3.11 -m venv .venv; else python3.11 -m venv .venv; fi || {
    echo "Không tìm thấy Python 3.11. Hãy cài Python 3.11 rồi chạy lại."; exit 1; }
  PY=.venv/Scripts/python.exe
  [ -x "$PY" ] || PY=.venv/bin/python
fi
if ! cmp -s requirements.txt .venv/da_cai.txt; then
  echo "Cài thư viện (lần đầu mất vài phút)..."
  "$PY" -m pip install --disable-pip-version-check -q -r requirements.txt || exit 1
  cp requirements.txt .venv/da_cai.txt
fi
"$PY" app.py
ma=$?
[ $ma -eq 0 ] || [ $ma -eq 130 ] || echo "Hệ thống đã dừng (mã $ma). Hãy gửi toàn bộ chữ phía trên để được hỗ trợ."
