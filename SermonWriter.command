#!/bin/bash
cd "$(dirname "$0")" || exit 1

# 이미 실행 중이면 브라우저만 엽니다.
LSOF=$(command -v lsof || echo /usr/sbin/lsof)
if [ -x "$LSOF" ] && "$LSOF" -i :8501 -sTCP:LISTEN >/dev/null 2>&1; then
  open "http://localhost:8501"
  exit 0
fi

# 가상환경은 맥마다 따로, iCloud 폴더 밖에 둡니다.
# (iCloud로 공유하면 다른 맥에서 python 연결이 깨집니다.)
VENV="$HOME/.sermon-writer-venv"

works() { [ -x "$1/bin/python" ] && "$1/bin/python" -c "import streamlit" >/dev/null 2>&1; }

if works "$VENV"; then
  PY="$VENV/bin/python"
elif works ".venv"; then
  PY=".venv/bin/python"
else
  echo "이 맥에서 처음 실행: 가상환경 생성 및 패키지 설치 중... (몇 분 걸릴 수 있습니다)"
  rm -rf "$VENV"
  python3 -m venv "$VENV" && "$VENV/bin/python" -m pip install -r requirements.txt || {
    echo "설치에 실패했습니다. python3와 인터넷 연결을 확인해 주세요."
    read -r -p "엔터를 누르면 닫힙니다..."
    exit 1
  }
  PY="$VENV/bin/python"
fi

# Streamlit 첫 실행 이메일 질문을 건너뜁니다.
mkdir -p "$HOME/.streamlit"
[ -f "$HOME/.streamlit/credentials.toml" ] || printf '[general]\nemail = ""\n' > "$HOME/.streamlit/credentials.toml"

echo "설교문 쓰기를 시작합니다... (종료하려면 Ctrl+C 또는 창 닫기)"
"$PY" -m streamlit run app.py --server.port 8501 --browser.gatherUsageStats false || {
  echo ""
  read -r -p "실행이 중단되었습니다. 엔터를 누르면 닫힙니다..."
}
