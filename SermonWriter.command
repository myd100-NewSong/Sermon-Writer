#!/bin/bash
cd "$(dirname "$0")" || exit 1
LSOF=$(command -v lsof || echo /usr/sbin/lsof)
if [ -x "$LSOF" ] && "$LSOF" -i :8501 -sTCP:LISTEN >/dev/null 2>&1; then
  open "http://localhost:8501"
  exit 0
fi
if [ -x ".venv/bin/python" ]; then
  PY=".venv/bin/python"
elif [ -x "venv/bin/python" ]; then
  PY="venv/bin/python"
elif python3 -c "import streamlit" >/dev/null 2>&1; then
  PY="python3"
else
  echo "처음 실행: 가상환경(.venv) 생성 및 패키지 설치 중..."
  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt || {
    echo "설치에 실패했습니다. python3와 인터넷 연결을 확인해 주세요."
    read -r -p "엔터를 누르면 닫힙니다..."
    exit 1
  }
  PY=".venv/bin/python"
fi
echo "설교문 쓰기를 시작합니다... (종료하려면 Ctrl+C 또는 창 닫기)"
"$PY" -m streamlit run app.py --server.port 8501 --browser.gatherUsageStats false || {
  echo ""
  read -r -p "실행이 중단되었습니다. 엔터를 누르면 닫힙니다..."
}
