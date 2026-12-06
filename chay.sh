#!/usr/bin/env bash
# FaceGreet: cài đặt (lần đầu) và chạy. Dùng được trong Git Bash trên Windows, Linux và macOS.
#   ./chay.sh                       chạy bình thường
#   FACEGREET_CAMERA_GIA=1 ./chay.sh   bắt buộc dùng camera giả (video mẫu DEMO)
#   FACEGREET_CONG=9000 ./chay.sh      chạy ở cổng khác
# Chạy lại nhiều lần không sao: bước nào đã xong thì bỏ qua.
set -u
cd "$(dirname "$0")" || exit 1
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8

bao_loi() { echo; echo "LỖI: $*"; echo "Hãy chụp lại toàn bộ chữ phía trên nếu cần hỗ trợ."; exit 1; }

# Python trong .venv: Windows là Scripts/python.exe, Linux/macOS là bin/python
python_venv() {
  if [ -x .venv/Scripts/python.exe ]; then echo .venv/Scripts/python.exe
  elif [ -x .venv/bin/python ]; then echo .venv/bin/python
  fi
}

# Tìm Python 3.10, 3.11 hoặc 3.12 trên máy (thử py launcher của Windows trước)
tim_python() {
  local ung_vien
  for ung_vien in "py -3.12" "py -3.11" "py -3.10" python3.12 python3.11 python3.10 python3 python; do
    if $ung_vien -c 'import sys; sys.exit(0 if (3, 10) <= sys.version_info[:2] <= (3, 12) else 1)' >/dev/null 2>&1; then
      echo "$ung_vien"; return 0
    fi
  done
  return 1
}

# 1) Môi trường Python riêng (.venv)
PY="$(python_venv)"
if [ -d .venv ] && [ ! -f .venv/facegreet_venv ]; then
  # .venv của bản cũ (có tensorflow, nhiều bản opencv chồng nhau) hoặc tạo dở: cài đè dễ xung đột -> tạo mới
  echo "Thư mục .venv không phải do bản này tạo (hoặc tạo chưa xong) -> xóa và tạo lại."
  rm -rf .venv || bao_loi "Không xóa được .venv. Đóng mọi cửa sổ đang chạy FaceGreet rồi chạy lại."
  PY=""
fi
if [ -n "$PY" ] && ! "$PY" -c 'import sys' >/dev/null 2>&1; then
  echo "Thư mục .venv bị hỏng (có thể do đổi bản Python) -> tạo lại."
  rm -rf .venv
  PY=""
fi
if [ -z "$PY" ]; then
  GOC_PY="$(tim_python)" || bao_loi "Không tìm thấy Python 3.10, 3.11 hoặc 3.12. Cài Python từ https://www.python.org (đánh dấu 'Add python.exe to PATH') rồi mở lại Git Bash."
  echo "Tạo môi trường Python (.venv) bằng: $GOC_PY"
  $GOC_PY -m venv .venv || bao_loi "Không tạo được .venv."
  PY="$(python_venv)"
  [ -n "$PY" ] || bao_loi "Đã tạo .venv nhưng không thấy python bên trong."
  echo "FaceGreet" > .venv/facegreet_venv
fi
echo "Python: $("$PY" -c 'import sys; print(sys.version.split()[0])')"

# 2) Thư viện: cài lại khi requirements.txt thay đổi
if ! cmp -s requirements.txt .venv/da_cai_requirements.txt; then
  echo "Cài thư viện (lần đầu mất vài phút, CẦN MẠNG INTERNET)..."
  "$PY" -m pip install --disable-pip-version-check --no-input -q -r requirements.txt \
    || bao_loi "Cài thư viện thất bại. Kiểm tra mạng rồi chạy lại ./chay.sh."
  cp requirements.txt .venv/da_cai_requirements.txt
else
  echo "Thư viện: đã cài đủ."
fi

# 3) Model ONNX: có sẵn trong gói; thiếu hoặc hỏng thì tải lại (cần mạng)
"$PY" -m backend.tai_mo_hinh || bao_loi "Thiếu model nhận diện."

# 4) Cơ sở dữ liệu, migration, tài khoản demo, nhân viên DEMO
"$PY" -m backend.khoi_tao || bao_loi "Không chuẩn bị được cơ sở dữ liệu."

# 5) Chạy máy chủ (tự chọn cổng khác nếu cổng đang bận, tự mở trình duyệt)
"$PY" app.py
ma=$?
if [ $ma -ne 0 ] && [ $ma -ne 130 ]; then
  bao_loi "Máy chủ dừng với mã $ma."
fi
