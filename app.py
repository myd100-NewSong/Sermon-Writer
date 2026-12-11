"""설교문 쓰기 v0.0.4 (Streamlit + Google AI Studio의 Gemini 무료 키, 또는 프롬프트 복사)
- 에레우나오 연동 + BibleHub 원어 링크 + 주석 팝업/번역 + 절별 노트
- 스크리브너식 글 모으기 이중창 + 노트 .txt 내보내기
- 원고는 .txt / .rtf(Pages·워드에서 열림)로 저장 + 원클릭 .zip 백업
"""
import os, re, io, ssl, sys, html, json, zipfile, datetime, subprocess
from html.parser import HTMLParser
from urllib.parse import urlparse, quote
from urllib.request import Request, urlopen
from pathlib import Path
import streamlit as st

APP_VERSION = "0.0.4"
ICLOUD = Path.home() / "Library/Mobile Documents/com~apple~CloudDocs"
DEFAULT_ROOT = (ICLOUD if ICLOUD.exists() else Path.home()) / "SermonApp"
CONFIG_PATH = Path.home() / ".sermonapp_config.json"
MAX_CHARS = 400_000
DEFAULT_MODEL = "gemini-2.5-flash"  # 모델 목록을 못 가져올 때만 쓰는 예비값
SECTIONS = ["도입", "대지 1", "대지 2", "대지 3", "결론"]
HELLOAO_API = "https://bible.helloao.org/api/"

# 66권 한글(전체/약칭) → (BibleHub 슬러그, USFM 코드)
BOOKS = {
    "창세기": ("genesis", "GEN"), "창": ("genesis", "GEN"),
    "출애굽기": ("exodus", "EXO"), "출": ("exodus", "EXO"),
    "레위기": ("leviticus", "LEV"), "레": ("leviticus", "LEV"),
    "민수기": ("numbers", "NUM"), "민": ("numbers", "NUM"),
    "신명기": ("deuteronomy", "DEU"), "신": ("deuteronomy", "DEU"),
    "여호수아": ("joshua", "JOS"), "수": ("joshua", "JOS"),
    "사사기": ("judges", "JDG"), "삿": ("judges", "JDG"),
    "룻기": ("ruth", "RUT"), "룻": ("ruth", "RUT"),
    "사무엘상": ("1_samuel", "1SA"), "삼상": ("1_samuel", "1SA"),
    "사무엘하": ("2_samuel", "2SA"), "삼하": ("2_samuel", "2SA"),
    "열왕기상": ("1_kings", "1KI"), "왕상": ("1_kings", "1KI"),
    "열왕기하": ("2_kings", "2KI"), "왕하": ("2_kings", "2KI"),
    "역대상": ("1_chronicles", "1CH"), "대상": ("1_chronicles", "1CH"),
    "역대하": ("2_chronicles", "2CH"), "대하": ("2_chronicles", "2CH"),
    "에스라": ("ezra", "EZR"), "스": ("ezra", "EZR"),
    "느헤미야": ("nehemiah", "NEH"), "느": ("nehemiah", "NEH"),
    "에스더": ("esther", "EST"), "에": ("esther", "EST"),
    "욥기": ("job", "JOB"), "욥": ("job", "JOB"),
    "시편": ("psalms", "PSA"), "시": ("psalms", "PSA"),
    "잠언": ("proverbs", "PRO"), "잠": ("proverbs", "PRO"),
    "전도서": ("ecclesiastes", "ECC"), "전": ("ecclesiastes", "ECC"),
    "아가": ("songs", "SNG"), "아": ("songs", "SNG"),
    "이사야": ("isaiah", "ISA"), "사": ("isaiah", "ISA"),
    "예레미야": ("jeremiah", "JER"), "렘": ("jeremiah", "JER"),
    "예레미야애가": ("lamentations", "LAM"), "애": ("lamentations", "LAM"),
    "에스겔": ("ezekiel", "EZK"), "겔": ("ezekiel", "EZK"),
    "다니엘": ("daniel", "DAN"), "단": ("daniel", "DAN"),
    "호세아": ("hosea", "HOS"), "호": ("hosea", "HOS"),
    "요엘": ("joel", "JOL"), "욜": ("joel", "JOL"),
    "아모스": ("amos", "AMO"), "암": ("amos", "AMO"),
    "오바댜": ("obadiah", "OBA"), "옵": ("obadiah", "OBA"),
    "요나": ("jonah", "JON"), "욘": ("jonah", "JON"),
    "미가": ("micah", "MIC"), "미": ("micah", "MIC"),
    "나훔": ("nahum", "NAM"), "나": ("nahum", "NAM"),
    "하박국": ("habakkuk", "HAB"), "합": ("habakkuk", "HAB"),
    "스바냐": ("zephaniah", "ZEP"), "습": ("zephaniah", "ZEP"),
    "학개": ("haggai", "HAG"), "학": ("haggai", "HAG"),
    "스가랴": ("zechariah", "ZEC"), "슥": ("zechariah", "ZEC"),
    "말라기": ("malachi", "MAL"), "말": ("malachi", "MAL"),
    "마태복음": ("matthew", "MAT"), "마": ("matthew", "MAT"),
    "마가복음": ("mark", "MRK"), "막": ("mark", "MRK"),
    "누가복음": ("luke", "LUK"), "눅": ("luke", "LUK"),
    "요한복음": ("john", "JHN"), "요": ("john", "JHN"),
    "사도행전": ("acts", "ACT"), "행": ("acts", "ACT"),
    "로마서": ("romans", "ROM"), "롬": ("romans", "ROM"),
    "고린도전서": ("1_corinthians", "1CO"), "고전": ("1_corinthians", "1CO"),
    "고린도후서": ("2_corinthians", "2CO"), "고후": ("2_corinthians", "2CO"),
    "갈라디아서": ("galatians", "GAL"), "갈": ("galatians", "GAL"),
    "에베소서": ("ephesians", "EPH"), "엡": ("ephesians", "EPH"),
    "빌립보서": ("philippians", "PHP"), "빌": ("philippians", "PHP"),
    "골로새서": ("colossians", "COL"), "골": ("colossians", "COL"),
    "데살로니가전서": ("1_thessalonians", "1TH"), "살전": ("1_thessalonians", "1TH"),
    "데살로니가후서": ("2_thessalonians", "2TH"), "살후": ("2_thessalonians", "2TH"),
    "디모데전서": ("1_timothy", "1TI"), "딤전": ("1_timothy", "1TI"),
    "디모데후서": ("2_timothy", "2TI"), "딤후": ("2_timothy", "2TI"),
    "디도서": ("titus", "TIT"), "딛": ("titus", "TIT"),
    "빌레몬서": ("philemon", "PHM"), "몬": ("philemon", "PHM"),
    "히브리서": ("hebrews", "HEB"), "히": ("hebrews", "HEB"),
    "야고보서": ("james", "JAS"), "약": ("james", "JAS"),
    "베드로전서": ("1_peter", "1PE"), "벧전": ("1_peter", "1PE"),
    "베드로후서": ("2_peter", "2PE"), "벧후": ("2_peter", "2PE"),
    "요한일서": ("1_john", "1JN"), "요일": ("1_john", "1JN"),
    "요한이서": ("2_john", "2JN"), "요이": ("2_john", "2JN"),
    "요한삼서": ("3_john", "3JN"), "요삼": ("3_john", "3JN"),
    "유다서": ("jude", "JUD"), "유": ("jude", "JUD"),
    "요한계시록": ("revelation", "REV"), "계": ("revelation", "REV"),
}

UI_CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Gowun+Dodum&display=swap');
:root, html, body, .stApp {
    --font: "Gowun Dodum", -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", sans-serif;
    font-family: "Gowun Dodum", -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", sans-serif !important;
}
.stApp,
.stApp *:not([data-testid="stIconMaterial"]):not([class*="material-symbols"]),
[data-testid="stDialog"] *:not([data-testid="stIconMaterial"]):not([class*="material-symbols"]),
[data-baseweb="popover"] *:not([data-testid="stIconMaterial"]),
[role="listbox"] *:not([data-testid="stIconMaterial"]),
input::placeholder,
textarea::placeholder {
    font-family: "Gowun Dodum", -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", sans-serif !important;
}
[data-testid="stIconMaterial"],
[data-testid="stIconMaterial"] *,
[class*="material-symbols"],
span.material-symbols-rounded,
span.material-symbols-outlined {
    font-family: "Material Symbols Rounded", "Material Symbols Outlined" !important;
}
[data-testid="stDecoration"],
[data-testid="stToolbarActions"],
[data-testid="stAppDeployButton"],
[data-testid="stMainMenu"],
#MainMenu {
    display: none !important;
}
footer { visibility: hidden; }
[data-testid="stHeader"] {
    height: 2.2rem !important;
    background: transparent !important;
    pointer-events: none !important;
}
[data-testid="stHeader"] button {
    pointer-events: auto !important;
}
[data-testid="stSidebarHeader"] {
    height: 2.2rem !important;
    min-height: 2.2rem !important;
    padding: 0.35rem 1rem 0 1rem !important;
}
[data-testid="stSidebarUserContent"] {
    padding-top: 0.35rem !important;
}
.block-container {
    padding-top: 2.25rem !important;
    padding-left: 2rem !important;
    padding-right: 2rem !important;
    padding-bottom: 4.5rem !important;
    max-width: 780px !important;
    margin: 0 auto !important;
    box-sizing: border-box !important;
}
[data-testid="stMain"],
[data-testid="stMainBlockContainer"],
[data-testid="stVerticalBlock"],
[data-testid="stColumn"],
.stElementContainer,
[data-testid="stExpander"] {
    min-width: 0 !important;
    max-width: 100% !important;
    box-sizing: border-box !important;
}
.app-brand {
    margin: 0 0 0.9rem 0;
}
.app-title,
h3.page-title {
    margin: 0 !important;
    padding: 0 !important;
    font-size: 1.55rem !important;
    font-weight: 700 !important;
    line-height: 1.28 !important;
    letter-spacing: -0.01em !important;
}
.app-ver {
    font-size: 0.72rem;
    opacity: 0.55;
    margin-top: 2px;
    line-height: 1.2;
}
div:has(> .stMarkdown .tiny-btn-flag),
div:has(> .stMarkdown .verse-header-flag),
div:has(> .stMarkdown .verse-row-flag),
div:has(> .stMarkdown .sb-file-flag),
div:has(> .stMarkdown .sec-header-flag) {
    display: none !important;
    margin: 0 !important;
}
[data-testid="stHorizontalBlock"]:has(.tiny-btn-flag):not(:has([data-testid="stHorizontalBlock"])) {
    width: fit-content !important;
    gap: 6px !important;
    margin-bottom: 0.35rem !important;
}
[data-testid="stHorizontalBlock"]:has(.tiny-btn-flag):not(:has([data-testid="stHorizontalBlock"])) > [data-testid="stColumn"] {
    width: auto !important;
    flex: 0 0 auto !important;
    min-width: 0 !important;
}
[data-testid="stHorizontalBlock"]:has(.sec-header-flag):not(:has([data-testid="stHorizontalBlock"])) {
    display: flex !important;
    flex-wrap: wrap !important;
    align-items: center !important;
    gap: 10px !important;
    margin-bottom: 0.85rem !important;
    width: 100% !important;
}
[data-testid="stHorizontalBlock"]:has(.sec-header-flag):not(:has([data-testid="stHorizontalBlock"])) > [data-testid="stColumn"]:first-child {
    flex: 1 1 auto !important;
    width: auto !important;
    min-width: 120px !important;
}
[data-testid="stHorizontalBlock"]:has(.sec-header-flag):not(:has([data-testid="stHorizontalBlock"])) > [data-testid="stColumn"]:not(:first-child) {
    flex: 0 0 auto !important;
    width: auto !important;
    min-width: 0 !important;
}
[data-testid="stHorizontalBlock"]:has(.sb-file-flag):not(:has([data-testid="stHorizontalBlock"])) {
    display: flex !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    gap: 6px !important;
    margin-bottom: 0.35rem !important;
    width: 100% !important;
}
[data-testid="stHorizontalBlock"]:has(.sb-file-flag):not(:has([data-testid="stHorizontalBlock"])) > [data-testid="stColumn"]:first-child {
    flex: 1 1 auto !important;
    width: auto !important;
    min-width: 0 !important;
}
[data-testid="stHorizontalBlock"]:has(.sb-file-flag):not(:has([data-testid="stHorizontalBlock"])) > [data-testid="stColumn"]:not(:first-child) {
    flex: 0 0 auto !important;
    width: auto !important;
    min-width: 0 !important;
}
[data-testid="stHorizontalBlock"]:has(.sb-file-flag):not(:has([data-testid="stHorizontalBlock"])) .stButton button {
    min-height: 22px !important;
    padding: 0.1rem 0.48rem !important;
    font-size: 0.72rem !important;
    border-radius: 6px !important;
    opacity: 0.75 !important;
}
[data-testid="stHorizontalBlock"]:has(.sb-file-flag):not(:has([data-testid="stHorizontalBlock"])) .stButton button:hover {
    opacity: 1 !important;
    border-color: #ef4444 !important;
    color: #dc2626 !important;
}
.sb-file-name {
    font-size: 0.86rem;
    line-height: 1.4;
    word-break: break-all;
}
[data-testid="stHorizontalBlock"]:has(.verse-header-flag):not(:has([data-testid="stHorizontalBlock"])) {
    display: flex !important;
    flex-wrap: wrap !important;
    align-items: center !important;
    gap: 6px !important;
    margin-bottom: 0.7rem !important;
    width: 100% !important;
}
[data-testid="stHorizontalBlock"]:has(.verse-header-flag):not(:has([data-testid="stHorizontalBlock"])) > [data-testid="stColumn"]:first-child {
    flex: 1 1 auto !important;
    width: auto !important;
    min-width: 140px !important;
}
[data-testid="stHorizontalBlock"]:has(.verse-header-flag):not(:has([data-testid="stHorizontalBlock"])) > [data-testid="stColumn"]:not(:first-child) {
    flex: 0 0 auto !important;
    width: auto !important;
    min-width: 0 !important;
}
[data-testid="stHorizontalBlock"]:has(.verse-header-flag):not(:has([data-testid="stHorizontalBlock"])) .stButton button {
    min-height: 26px !important;
    padding: 0.18rem 0.62rem !important;
    font-size: 0.76rem !important;
    border-radius: 999px !important;
    background: rgba(37, 99, 235, 0.10) !important;
    border: 1px solid rgba(37, 99, 235, 0.24) !important;
    color: #1d4ed8 !important;
}
[data-testid="stHorizontalBlock"]:has(.verse-header-flag):not(:has([data-testid="stHorizontalBlock"])) .stButton button:hover {
    background: rgba(37, 99, 235, 0.18) !important;
}
[data-testid="stHorizontalBlock"]:has(.verse-header-flag):not(:has([data-testid="stHorizontalBlock"])) [data-testid="stBaseButton-primary"] {
    background: #2563eb !important;
    border: 1px solid #2563eb !important;
    color: #ffffff !important;
}
[data-testid="stHorizontalBlock"]:has(.verse-header-flag):not(:has([data-testid="stHorizontalBlock"])) [data-testid="stBaseButton-primary"]:hover {
    background: #1d4ed8 !important;
}
[data-testid="stHorizontalBlock"]:has(.verse-header-flag):not(:has([data-testid="stHorizontalBlock"])) .stLinkButton a {
    min-height: 26px !important;
    padding: 0.18rem 0.62rem !important;
    font-size: 0.76rem !important;
    border-radius: 999px !important;
    background: rgba(124, 58, 237, 0.10) !important;
    border: 1px solid rgba(124, 58, 237, 0.24) !important;
    color: #6d28d9 !important;
}
[data-testid="stHorizontalBlock"]:has(.verse-header-flag):not(:has([data-testid="stHorizontalBlock"])) .stLinkButton a:hover {
    background: rgba(124, 58, 237, 0.18) !important;
}
[data-testid="stHorizontalBlock"]:has(.verse-row-flag):not(:has([data-testid="stHorizontalBlock"])) {
    display: flex !important;
    flex-wrap: nowrap !important;
    align-items: flex-start !important;
    gap: 5px !important;
    margin: 1.05rem 0 0.45rem 0 !important;
    width: 100% !important;
}
[data-testid="stHorizontalBlock"]:has(.verse-row-flag):not(:has([data-testid="stHorizontalBlock"])) > [data-testid="stColumn"]:first-child {
    flex: 1 1 auto !important;
    width: auto !important;
    min-width: 0 !important;
}
[data-testid="stHorizontalBlock"]:has(.verse-row-flag):not(:has([data-testid="stHorizontalBlock"])) > [data-testid="stColumn"]:not(:first-child) {
    flex: 0 0 auto !important;
    width: auto !important;
    min-width: 0 !important;
    padding-top: 2px !important;
}
[data-testid="stHorizontalBlock"]:has(.verse-row-flag):not(:has([data-testid="stHorizontalBlock"])) .stLinkButton a,
[data-testid="stHorizontalBlock"]:has(.verse-row-flag):not(:has([data-testid="stHorizontalBlock"])) .stButton button {
    min-height: 24px !important;
    padding: 0.12rem 0.54rem !important;
    font-size: 0.74rem !important;
    border-radius: 999px !important;
    opacity: 0.76 !important;
}
[data-testid="stHorizontalBlock"]:has(.verse-row-flag):not(:has([data-testid="stHorizontalBlock"])) .stLinkButton a:hover,
[data-testid="stHorizontalBlock"]:has(.verse-row-flag):not(:has([data-testid="stHorizontalBlock"])) .stButton button:hover {
    opacity: 1 !important;
}
[data-testid="stHorizontalBlock"]:has(.verse-row-flag):not(:has([data-testid="stHorizontalBlock"])) .stButton button {
    background: rgba(37, 99, 235, 0.08) !important;
    border: 1px solid rgba(37, 99, 235, 0.22) !important;
    color: #1d4ed8 !important;
}
@media (prefers-color-scheme: dark) {
    [data-testid="stHorizontalBlock"]:has(.verse-header-flag):not(:has([data-testid="stHorizontalBlock"])) .stButton button,
    [data-testid="stHorizontalBlock"]:has(.verse-row-flag):not(:has([data-testid="stHorizontalBlock"])) .stButton button {
        background: rgba(59, 130, 246, 0.18) !important;
        border-color: rgba(96, 165, 250, 0.35) !important;
        color: #93c5fd !important;
    }
    [data-testid="stHorizontalBlock"]:has(.verse-header-flag):not(:has([data-testid="stHorizontalBlock"])) [data-testid="stBaseButton-primary"] {
        background: #2563eb !important;
        border-color: #3b82f6 !important;
        color: #ffffff !important;
    }
    [data-testid="stHorizontalBlock"]:has(.verse-header-flag):not(:has([data-testid="stHorizontalBlock"])) .stLinkButton a {
        background: rgba(139, 92, 246, 0.18) !important;
        border-color: rgba(167, 139, 250, 0.35) !important;
        color: #c4b5fd !important;
    }
}
.stButton button, .stLinkButton a, .stDownloadButton button {
    min-height: 30px !important;
    padding: 0.24rem 0.72rem !important;
    font-size: 0.84rem !important;
    font-weight: 500 !important;
    border-radius: 8px !important;
    white-space: nowrap !important;
}
.stTextArea,
.stTextArea > div,
.stTextArea [data-baseweb="textarea"],
.stTextArea [data-baseweb="base-input"] {
    width: 100% !important;
    max-width: 100% !important;
    min-width: 0 !important;
    box-sizing: border-box !important;
}
textarea {
    width: 100% !important;
    max-width: 100% !important;
    min-width: 0 !important;
    box-sizing: border-box !important;
    white-space: pre-wrap !important;
    overflow-wrap: anywhere !important;
    word-break: keep-all !important;
    line-height: 1.78 !important;
    font-size: 0.99rem !important;
    border-radius: 10px !important;
    padding: 0.8rem 0.95rem 1.85rem 0.95rem !important;
    resize: vertical !important;
}
input[type="text"], input[type="password"] {
    border-radius: 8px !important;
}
.verse-head {
    margin: 0;
    line-height: 1.8;
    font-size: 1.04rem;
    word-break: keep-all;
}
.verse-head-solo {
    margin: 1.05rem 0 0.5rem 0;
    line-height: 1.8;
    font-size: 1.04rem;
    word-break: keep-all;
}
.verse-num {
    display: inline-block;
    font-size: 0.82rem;
    font-weight: 700;
    padding: 1px 7px;
    margin-right: 7px;
    border-radius: 6px;
    background: rgba(128, 128, 128, 0.12);
    vertical-align: 1px;
}
.verse-sep {
    border: none;
    border-top: 1px solid rgba(128, 128, 128, 0.14);
    margin: 1.25rem 0 0.25rem 0;
}
.note-sum-verse {
    font-weight: 700;
    font-size: 0.98rem;
    line-height: 1.72;
    margin-bottom: 0.45rem;
    word-break: keep-all;
}
.note-sum-body {
    white-space: pre-wrap;
    font-size: 0.94rem;
    line-height: 1.72;
    opacity: 0.88;
    margin-bottom: 1.25rem;
    word-break: keep-all;
}
.ai-links {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 14px;
    margin: 0.35rem 0 0.7rem 0;
    font-size: 0.88rem;
}
.ai-links span {
    opacity: 0.65;
}
.ai-links a {
    text-decoration: none;
    font-weight: 600;
}
.ai-links a:hover {
    text-decoration: underline;
}
</style>"""

DEFAULT_STYLE = """당신은 한국어 설교 원고 작성을 돕는 조력자입니다.
설교자의 절별 메모, 섹션 초안, 자료를 바탕으로 강단에서 그대로 읽을 설교 원고를 작성하세요.

[내용 원칙]
- 성경 본문에 충실하고, 자료·메모에 없는 내용을 지어내지 마세요. 출처가 불분명한 인용은 쓰지 마세요.
- 구조: 도입 - 대지 3개 - 결론. 설교자가 쓴 섹션 초안이 있으면 그 뜻과 어조를 살리세요.
- 도입이 이야기·장면으로 시작되면 결론에서 같은 장면/이미지로 돌아와 마무리하세요(수미쌍관).
- 추상적 원리 나열로 끝내지 말고 삶의 적용과 결단으로 마무리하세요.

[출력 형식: 프롬프터식 플레인 텍스트]
- 마크다운 기호(#, *, - 등)를 쓰지 마세요.
- 한 줄은 짧은 호흡 단위로 끊어 줄바꿈하고, 의미 단위 사이에는 빈 줄 한 줄을 넣으세요.
- 성경 낭독은 【성경 낭독】 【낭독 끝】으로 감싸고, 핵심 단어는 『』로 감싸세요.
- 구분 표시: ━━━ 도입 ━━━, ━━━ 대지 1 ━━━ … ━━━ 결론 ━━━
"""
SIMPLE_SYS = """설교자의 메모를 청중(일반 성도)이 한 번 듣고 이해할 수 있는 쉬운 구어체 문장으로 다듬으세요.
- 원래 뜻을 바꾸거나 새 주장·인용·예화를 덧붙이지 마세요.
- 어려운 신학 용어는 풀어 쓰고, 문장은 짧게, 3~5문장 이내로 쓰세요.
- 설명 없이 다듬은 문장만 출력하세요."""
QA_SYS = """당신은 제공된 자료만 근거로 답하는 연구 도우미입니다.
- 답은 반드시 자료에서 찾은 내용으로만 하세요. 자료에 없으면 '자료에서 찾을 수 없습니다'라고 하세요.
- 각 주장 뒤에 (파일명, p.쪽수) 형식으로 출처를 붙이세요. 쪽수 표시가 없으면 파일명만 쓰세요.
- 한국어로 간결하게 답하세요."""
TRANSLATE_SYS = """당신은 영어로 된 성경 주석을 한국어로 옮기는 전문 번역가입니다. 아래 [원문]은 19세기 이전의 영어 주석이며, 설교를 준비하는 목회자가 읽습니다. 다음 규칙에 따라 번역하세요.

[문체 목표]
절제되고 담백한 해설체. 번역투 없이 처음부터 한국어로 쓴 글처럼 읽혀야 함. 옛 영어 특유의 길고 복잡한 문장은 한국어 호흡에 맞게 풀어 쓴다.

[규칙]
1. 서술은 평서형 "-다"로 통일하고, 해설의 시제는 원문을 따른다(일반 진리와 해설은 현재형, 성경 사건은 과거형). "~하여졌다", "~것이다" 같은 번역투를 피한다.
2. 영어 어순을 따르지 말고 한국어 어순으로 재배열한다. 관계절과 분사구문은 연결어미로 풀고, 너무 긴 문장은 나눈다.
3. 수동태는 능동으로 바꾸고, 문맥상 분명한 주어는 생략한다. "he/him"이 하나님이나 그리스도를 가리키면 "그" 대신 하나님, 예수님, 주님으로 쓴다.
4. 성경 인명·지명은 개역개정 표기를 쓴다(Abraham→아브라함, Capernaum→가버나움).
5. 원문에 인용된 성경 구절은 개역개정의 어투와 용어에 맞춰 옮긴다. 확실하지 않으면 뜻에 충실하게 직역한다.
6. 구절 참조는 "요한복음 5:17" 형식으로 쓴다.
7. 신학 용어는 한국 교회에서 통용되는 표현을 쓴다(justification→칭의, atonement→속죄, covenant→언약). 헬라어·히브리어 단어는 음역과 원어를 병기한다.
8. 원문에 없는 내용을 더하거나 빼지 않는다. 의미와 뉘앙스, 정보량을 유지한다.
9. 같은 용어와 이름은 끝까지 같은 표기로 통일한다.
10. 원문의 번호 매김(I., II., 1., 2.)과 문단 구분은 그대로 유지한다.

[출력]
번역문만 출력한다. 설명, 주석, 원문 병기는 하지 않는다."""

ss = st.session_state


# ---------- 로컬 설정 (API 키·기본 폴더) ----------
def load_config() -> dict:
    try:
        if CONFIG_PATH.exists():
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def save_config(patch: dict):
    cfg = load_config()
    cfg.update(patch)
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        os.chmod(CONFIG_PATH, 0o600)
    except Exception:
        pass


def pick_folder():
    """운영체제 기본 '폴더 선택' 창을 띄워 경로를 가져옵니다."""
    try:
        if sys.platform == "win32":
            r = subprocess.run(
                [sys.executable, "-c",
                 "import tkinter as tk, tkinter.filedialog as fd;"
                 "root=tk.Tk(); root.withdraw(); root.attributes('-topmost', True);"
                 "print(fd.askdirectory(title='설교 자료를 모아둘 폴더를 선택하세요'))"],
                capture_output=True, text=True, timeout=300)
            path = r.stdout.strip()
        else:
            r = subprocess.run(
                ["osascript", "-e",
                 'POSIX path of (choose folder with prompt "설교 자료를 모아둘 폴더를 선택하세요")'],
                capture_output=True, text=True, timeout=300)
            path = r.stdout.strip().rstrip("/")
        if r.returncode == 0 and path:
            ss["root_path"] = path
            save_config({"root_path": path})
    except Exception:
        pass


def read_clipboard() -> str:
    """클립보드 텍스트 읽기 (맥 / 윈도우)"""
    try:
        if sys.platform == "win32":
            r = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; Get-Clipboard -Raw"],
                capture_output=True, text=True, encoding="utf-8", timeout=5)
        else:
            r = subprocess.run(["pbpaste"], capture_output=True, text=True, timeout=5)
        return r.stdout if r.returncode == 0 else ""
    except Exception:
        return ""


def copy_clipboard(text: str) -> bool:
    """클립보드에 텍스트 복사 (맥 / 윈도우)"""
    try:
        if sys.platform == "win32":
            r = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "[Console]::InputEncoding = [System.Text.Encoding]::UTF8; "
                 "$t = [Console]::In.ReadToEnd(); Set-Clipboard -Value $t"],
                input=text, text=True, encoding="utf-8", timeout=5)
        else:
            r = subprocess.run(["pbcopy"], input=text, text=True, timeout=5)
        return r.returncode == 0
    except Exception:
        return False


def safe_name(s: str) -> str:
    return re.sub(r'[\\/:*?"<>|\r\n]+', " ", s).strip()[:60] or "자료"


def auto_height(text: str, min_h: int = 170, max_h: int = 1000, cols: int = 56) -> int:
    """입력된 글 길이에 맞춰 입력칸 높이를 넉넉하게 계산"""
    if not text:
        return min_h
    lines = sum(max(1, (len(line) + cols - 1) // cols) for line in text.splitlines())
    return min(max_h, max(min_h, lines * 29 + 72))


def page_heading(title: str):
    st.markdown(f'<h3 class="page-title">{html.escape(title)}</h3>', unsafe_allow_html=True)


def _go_view(v: str):
    ss["view_mode"] = v


def _ssl_ctx():
    """Python SSL 인증서 오류 방지용 컨텍스트"""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        pass
    for ca in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt"):
        if Path(ca).exists():
            return ssl.create_default_context(cafile=ca)
    return ssl.create_default_context()


def make_backup_zip(root: Path):
    """현재 자료 폴더 전체를 .zip 바이트로 묶어 반환 (API 키 제외)"""
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    fname = f"설교백업_{stamp}.zip"
    buf = io.BytesIO()
    skip_parts = {".DS_Store", ".git"}
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(root.rglob("*")):
            if not p.is_file():
                continue
            if any(part in skip_parts for part in p.parts):
                continue
            if p.suffix.lower() == ".zip":
                continue
            rel = p.relative_to(root)
            zf.write(p, arcname=str(Path(root.name) / rel))
    return fname, buf.getvalue()


# ---------- 성경 참조 파싱 & 주석(HelloAO) ----------
def parse_ref(ref_str: str):
    """'요한복음 5:25-29 개역개정' → (bh_slug, usfm, chapter, v1, v2) 또는 None"""
    s = re.sub(r"^\[|\]$", "", (ref_str or "").strip())
    if not s:
        return None
    matched_key, rest = "", ""
    for k in sorted(BOOKS, key=len, reverse=True):
        if s.startswith(k):
            tail = s[len(k):].lstrip()
            if tail and (tail[0].isdigit() or tail.startswith("제")):
                matched_key, rest = k, tail
                break
    if not matched_key:
        return None
    rest = rest.replace("：", ":").replace("；", ":").replace(".", ":")
    m = re.match(r"^(?:제\s*)?(\d+)\s*(?:[:장편]\s*(\d+)(?:\s*[-~]\s*(\d+))?)?", rest)
    if not m:
        return None
    ch = int(m.group(1))
    v1 = int(m.group(2)) if m.group(2) else 1
    v2 = int(m.group(3)) if m.group(3) else v1
    if v2 < v1:
        v1, v2 = v2, v1
    bh_slug, usfm = BOOKS[matched_key]
    return bh_slug, usfm, ch, v1, v2


def _fetch_json(url: str):
    req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(req, timeout=15, context=_ssl_ctx()) as r:
        return json.loads(r.read(5_000_000).decode("utf-8", errors="ignore"))


@st.cache_data(ttl=86400, show_spinner=False)
def list_commentaries():
    data = _fetch_json(HELLOAO_API + "available_commentaries.json")
    arr = data if isinstance(data, list) else data.get("commentaries", [])
    groups = [["matthew henry", "matthew-henry"], ["calvin"], ["gill"], ["keil"]]

    def grp(c):
        txt = " ".join(str(c.get(k) or "") for k in ("name", "englishName", "commonName", "shortName", "id")).lower()
        for idx, ws in enumerate(groups):
            if any(w in txt for w in ws):
                return idx
        return 99

    valid = [c for c in arr if isinstance(c, dict) and c.get("id")]
    picked = [c for c in valid if grp(c) < 99] or valid
    picked.sort(key=grp)
    return [(c["id"], c.get("englishName") or c.get("name") or c.get("commonName") or c["id"])
            for c in picked]


def _flatten_cmt(node) -> str:
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, list):
        parts = [_flatten_cmt(x) for x in node]
        parts = [p for p in parts if p.strip()]
        return ("\n\n" if all(isinstance(x, str) for x in node) else "").join(parts)
    if isinstance(node, dict):
        if isinstance(node.get("text"), str):
            return node["text"]
        if node.get("content") is not None:
            return _flatten_cmt(node["content"])
    return ""


@st.cache_data(ttl=86400, show_spinner=False)
def fetch_commentary_entries(cmt_id: str, usfm: str, ch: int, v1: int, v2: int):
    url = f"{HELLOAO_API}c/{quote(cmt_id)}/{usfm}/{ch}.json"
    data = _fetch_json(url)
    raw = (data.get("chapter") or {}).get("content") or data.get("content") or []
    items = sorted(
        (x for x in raw if isinstance(x, dict) and x.get("type") == "verse" and isinstance(x.get("number"), int)),
        key=lambda x: x["number"],
    )
    out = []
    for i, it in enumerate(items):
        start = it["number"]
        end = max(start, items[i + 1]["number"] - 1) if i + 1 < len(items) else None
        if start <= v2 and (end is None or end >= v1):
            txt = _flatten_cmt(it.get("content")).strip()
            if txt:
                lbl = f"{start}절 ~" if end is None else (f"{start}–{end}절" if end > start else f"{start}절")
                out.append((lbl, txt))
    return out


# ---------- 자료 ----------
@st.cache_data(show_spinner=False)
def read_cached(path: str, mtime: float) -> str:
    p, ext = Path(path), Path(path).suffix.lower()
    try:
        if ext in {".txt", ".md"}:
            return p.read_text(encoding="utf-8", errors="ignore")
        if ext == ".pdf":
            from pypdf import PdfReader
            return "\n".join(f"[p.{i}]\n{pg.extract_text() or ''}"
                             for i, pg in enumerate(PdfReader(str(p)).pages, 1))
        if ext == ".docx":
            from docx import Document
            return "\n".join(x.text for x in Document(str(p)).paragraphs)
    except Exception as e:
        return f"[읽기 실패: {e}]"
    return ""


def list_files(folder: Path):
    return sorted(f for f in folder.iterdir()
                  if f.is_file() and f.suffix.lower() in {".txt", ".md", ".pdf", ".docx"})


def materials_text(files):
    parts, total, skipped = [], 0, []
    for f in files:
        raw = read_cached(str(f), f.stat().st_mtime).strip()
        if not raw:
            continue
        rem = max(0, MAX_CHARS - total)
        if rem == 0:
            skipped.append(f.name)
            continue
        t = raw[:rem]
        if len(raw) > rem:
            skipped.append(f"{f.name}(일부 잘림)")
        total += len(t)
        parts.append(f'<자료 파일명="{f.name}">\n{t}\n</자료>')
    return "\n\n".join(parts), total, skipped


# ---------- 프로젝트 저장 ----------
def persist():
    folder_p = Path(ss.folder)
    p = folder_p / "project.json"
    data = json.dumps(ss.db, ensure_ascii=False, indent=1)
    p.write_text(data, encoding="utf-8")
    ss.db_mtime = p.stat().st_mtime
    # 하루 1회 자동 안전 사본 보관 (최근 7일치 유지)
    try:
        hdir = folder_p / ".history"
        today_snap = hdir / f"{datetime.date.today().isoformat()}.json"
        if not today_snap.exists() and ss.db:
            hdir.mkdir(exist_ok=True)
            today_snap.write_text(data, encoding="utf-8")
            for old in sorted(hdir.glob("*.json"))[:-7]:
                old.unlink(missing_ok=True)
    except Exception:
        pass


def _sync(k, wk_sfx=""):
    ss.db[k] = ss[f"w|{ss.name}|{k}{wk_sfx}"]
    persist()


def field(label, k, height=None, ph="", default="", label_vis="visible", wk_sfx=""):
    wk = f"w|{ss.name}|{k}{wk_sfx}"
    val = ss.db.get(k, default)
    if height is None:
        st.text_input(label, value=val, key=wk, placeholder=ph,
                      label_visibility=label_vis, on_change=_sync, args=(k, wk_sfx))
    else:
        st.text_area(label, value=val, key=wk, height=height,
                     placeholder=ph, label_visibility=label_vis, on_change=_sync, args=(k, wk_sfx))


def set_field(k, v):
    ss.db[k] = v
    for key in [x for x in ss if str(x).startswith(f"w|{ss.name}|{k}")]:
        del ss[key]
    persist()


def extract_ereunao(raw: str):
    """'[요한복음 5:25-29 개역개정]\\n25절. ...' 형태에서 제목(ref)과 본문 분리"""
    lines = [l.strip() for l in raw.strip().splitlines() if l.strip()]
    ref = ""
    if lines and re.match(r"^\[(.+?)\]$", lines[0]) and not re.match(r"^\[\d+\]$", lines[0]):
        ref = lines[0][1:-1].strip()
        lines = lines[1:]
    return ref, "\n".join(lines)


def parse_verses(text):
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if not out and re.match(r"^\[(.+?)\]$", line) and not re.match(r"^\[\d+\]$", line):
            continue
        m = (
            re.match(r"^(?:[가-힣A-Za-z]+\s*)?\d+\s*:\s*(\d+)\s*[\.\)]?\s*(.*)$", line)
            or re.match(r"^\[(\d+)\]\s*(.*)$", line)
            or re.match(r"^(\d+)\s*절[\.\)]?\s*(.*)$", line)
            or re.match(r"^(\d+)[\.\)]\s*(.*)$", line)
            or re.match(r"^(\d+)\s+(.+)$", line)
            or re.match(r"^(\d+)$", line)
        )
        if m:
            n = int(m.group(1))
            body = m.group(2).strip() if m.lastindex >= 2 else ""
            raw_prefix = line[:m.start(2)] if m.lastindex >= 2 else line
            is_explicit = any(ch in raw_prefix for ch in (":", "절", ".", ")", "["))
            if is_explicit or 1 <= n <= 176:
                out.append({"n": n, "text": body})
                continue
        if out:
            out[-1]["text"] = (out[-1]["text"] + " " + line).strip()
        else:
            out.append({"n": 1, "text": line})
    return out


# ---------- AI (Gemini / 프롬프트 복사) ----------
gem_key, gem_model, gem_models, mode = "", DEFAULT_MODEL, [], "copy"
BAD = ("image", "tts", "audio", "live", "embed", "robotics", "computer", "vision", "customtools")


def _rank(name):
    """원고용 텍스트 모델만 골라 순위 매기기: 일반 flash > 안정 버전 > 높은 버전"""
    m = re.match(r"^gemini-(\d+(?:\.\d+)?)-(flash|pro)(-lite)?(.*)$", name)
    if not m or any(b in name for b in BAD):
        return None
    return (m.group(2) == "flash" and not m.group(3), m.group(4) == "", float(m.group(1)))


@st.cache_data(ttl=3600, show_spinner=False)
def available_models(key):
    from google import genai
    client = genai.Client(api_key=key)  # 목록을 다 읽을 때까지 client를 살려 둬야 합니다
    names = []
    for m in client.models.list():
        acts = getattr(m, "supported_actions", None) or []
        n = (m.name or "").replace("models/", "")
        if (not acts or "generateContent" in acts) and _rank(n):
            names.append(n)
    return sorted(set(names), key=_rank, reverse=True)


def call_gemini(system, prompt):
    if not gem_key:
        st.error("사이드바에 Gemini API 키를 입력해 주세요. (AI Studio에서 무료 발급)")
        return None
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        st.error("google-genai 가 설치되지 않았습니다. `pip install -r requirements.txt` 를 실행하세요.")
        return None
    client = genai.Client(api_key=gem_key)
    tries = [gem_model] + [m for m in gem_models if m != gem_model][:3]
    last = ""
    for name in tries:
        try:
            with st.spinner(f"Gemini({name})가 작업 중… (길면 1~2분)"):
                r = client.models.generate_content(
                    model=name, contents=prompt,
                    config=types.GenerateContentConfig(system_instruction=system))
            text = (r.text or "").strip()
            if text:
                ss.last_model = name
                return text
            last = "빈 응답"
        except Exception as e:
            last = str(e)
            if not any(c in last for c in ("404", "NOT_FOUND", "429", "RESOURCE_EXHAUSTED",
                                           "503", "UNAVAILABLE")):
                break
    st.error(f"Gemini 호출 실패: {last[:400]}\n\n무료 사용 한도를 넘었을 수 있습니다. "
             "잠시 뒤 다시 하거나 '외부 AI용' 버튼을 쓰세요.")
    return None


def apply(kind, arg, text):
    text = text.strip()
    if kind == "sec":
        ss.db[f"sec.{arg}.sug"] = text
        persist()
    elif kind == "qa":
        ss.db.setdefault("qa", []).insert(0, {"q": arg, "a": text})
        persist()
    elif kind == "build":
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M")
        out = Path(ss.folder) / "원고"
        out.mkdir(exist_ok=True)
        (out / f"{stamp}.txt").write_text(text, encoding="utf-8")
        rtf = to_rtf(arg, text)
        (out / f"{stamp}.rtf").write_text(rtf, encoding="utf-8")
        ss.result = (arg, text, rtf, stamp)


def submit(kind, arg, system, prompt, force_copy=False):
    """성공(또는 붙여넣기 대기)이면 True"""
    if mode == "api" and not force_copy:
        res = call_gemini(system, prompt)
        if not res:
            return False
        apply(kind, arg, res)
        return True
    ss.pending = {"kind": kind, "arg": arg, "text": f"{system}\n\n---\n\n{prompt}"}
    return True


def pending_panel():
    p = ss.get("pending")
    if not p:
        return
    with st.container(border=True):
        st.markdown("**① 프롬프트를 복사해 원하는 AI에 붙여넣기 → ② 받은 답변을 아래에 붙여넣고 [적용]**")
        c_copy, _ = st.columns([1.6, 5], gap="small")
        with c_copy:
            st.markdown('<span class="tiny-btn-flag"></span>', unsafe_allow_html=True)
            if st.button("📋 클립보드에 복사", key="copy_pending_btn"):
                if copy_clipboard(p["text"]):
                    st.toast("클립보드에 복사했습니다!")
                else:
                    st.warning("아래 '프롬프트 내용 보기'의 복사 아이콘을 눌러 주세요.")
        st.markdown(
            '<div class="ai-links">'
            '<span>붙여넣을 곳</span>'
            '<a href="https://gemini.google.com/app" target="_blank" rel="noopener">Gemini ↗</a>'
            '<a href="https://chatgpt.com/" target="_blank" rel="noopener">ChatGPT ↗</a>'
            '<a href="https://claude.ai/new" target="_blank" rel="noopener">Claude ↗</a>'
            '</div>',
            unsafe_allow_html=True,
        )
        with st.expander("프롬프트 내용 보기", expanded=False):
            st.code(p["text"], language=None, wrap_lines=True)
        ans = st.text_area("AI의 답변 붙여넣기", key="paste", height=160)
        c1, c2, _ = st.columns([1, 1, 5], gap="small")
        with c1:
            st.markdown('<span class="tiny-btn-flag"></span>', unsafe_allow_html=True)
            ok = st.button("적용", type="primary", key="apply_pending")
        with c2:
            cancel = st.button("취소", key="cancel_pending")
        if ok and ans.strip():
            apply(p["kind"], p["arg"], ans)
            ss.pop("pending")
            st.rerun()
        if cancel:
            ss.pop("pending")
            st.rerun()


def incoming_panel(root: Path, has_sermons: bool):
    inc = ss.get("incoming")
    if not inc:
        return
    with st.container(border=True):
        st.markdown(f"**에레우나오에서 본문이 도착했습니다** — `{inc['ref'] or '제목 없음'}`")
        st.text_area("미리보기", inc["passage"], height=120, disabled=True, key="inc_preview")
        if has_sermons:
            if st.button(f"현재 설교({ss.name})에 바로 적용", type="primary"):
                set_field("ref", inc["ref"])
                set_field("passage", inc["passage"])
                ss.pop("incoming", None)
                ss.goto_view = "notes"
                st.rerun()
        default_folder = safe_name(f"{datetime.date.today().isoformat()} {inc['ref'] or '새 설교'}")
        new_name = st.text_input("또는 새 설교 폴더 만들어서 적용", value=default_folder, key="inc_new_name")
        c1, c2 = st.columns(2)
        if c1.button("새 폴더 만들고 본문 적용", type="primary" if not has_sermons else "secondary"):
            fn = safe_name(new_name)
            target = root / fn
            target.mkdir(exist_ok=True)
            pj = target / "project.json"
            try:
                db = json.loads(pj.read_text(encoding="utf-8")) if pj.exists() else {}
            except Exception:
                db = {}
            db["ref"] = inc["ref"]
            db["passage"] = inc["passage"]
            pj.write_text(json.dumps(db, ensure_ascii=False, indent=1), encoding="utf-8")
            ss.pop("incoming", None)
            ss.goto_sermon = fn
            ss.goto_view = "notes"
            st.rerun()
        if c2.button("닫기", key="inc_cancel"):
            ss.pop("incoming", None)
            st.rerun()


def to_rtf(title, text):
    def esc(s):
        o = []
        for ch in s:
            c = ord(ch)
            if ch in "\\{}":
                o.append("\\" + ch)
            elif c < 128:
                o.append(ch)
            else:
                units = [c] if c <= 0xFFFF else [0xD800 + ((c - 0x10000) >> 10),
                                                 0xDC00 + ((c - 0x10000) & 0x3FF)]
                o.append("".join(f"\\u{u - 65536 if u > 32767 else u}?" for u in units))
        return "".join(o)
    body = "\\par\n".join(esc(l) for l in text.split("\n"))
    font = "Malgun Gothic" if sys.platform == "win32" else "Apple SD Gothic Neo"
    return ("{\\rtf1\\ansi\\uc1\\deff0{\\fonttbl{\\f0 " + font + ";}}\\fs34 "
            + esc(title) + "\\par\\par\n" + body + "}")


# ---------- 자료 추가 (붙여넣기 / 파일 / 링크) ----------
class _TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "nav", "footer", "header", "svg", "form"}
    BREAK = {"p", "br", "div", "li", "h1", "h2", "h3", "h4", "tr", "section", "article"}

    def __init__(self):
        super().__init__()
        self.out, self.title, self.skip, self.in_title = [], "", 0, False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        if tag == "title":
            self.in_title = True
        if tag in self.BREAK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        if tag == "title":
            self.in_title = False
        if tag in self.BREAK:
            self.out.append("\n")

    def handle_data(self, d):
        if self.in_title:
            self.title += d
        elif not self.skip and d.strip():
            self.out.append(d.strip() + " ")


def fetch_link(url):
    """('pdf', bytes, '') 또는 ('txt', 본문, 제목)"""
    req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(req, timeout=20, context=_ssl_ctx()) as r:
        ctype = r.headers.get_content_type()
        charset = r.headers.get_content_charset() or "utf-8"
        data = r.read(20_000_000)
    if ctype == "application/pdf":
        return "pdf", data, ""
    p = _TextExtractor()
    p.feed(data.decode(charset, errors="ignore"))
    text = re.sub(r"\n\s*\n+", "\n\n", "".join(p.out)).strip()
    return "txt", text, re.sub(r"\s+", " ", p.title).strip()


def unique_path(stem, ext):
    p = folder / f"{stem}{ext}"
    i = 2
    while p.exists():
        p = folder / f"{stem} ({i}){ext}"
        i += 1
    return p


def _intake_body():
    st.caption(f"저장 위치: {folder}")
    for kind, msg in ss.pop("intake_msgs", []):
        getattr(st, kind)(msg)
    n = ss.get("intake_n", 0)
    t1, t2, t3 = st.tabs(["✏️ 붙여넣기", "📎 파일 첨부", "🔗 링크"])
    with t1:
        title = st.text_input("자료 제목", key=f"pt|{ss.name}|{n}",
                              placeholder="예) 칼빈 주석 요한복음 3장 메모")
        body = st.text_area("내용 붙여넣기", height=240, key=f"pb|{ss.name}|{n}")
        if st.button("붙여넣은 내용 저장", key=f"ps|{n}"):
            if body.strip():
                stem = safe_name(title) if title.strip() else \
                    datetime.datetime.now().strftime("메모 %Y%m%d-%H%M")
                unique_path(stem, ".txt").write_text(body, encoding="utf-8")
                ss.intake_msgs = [("success", f"저장했습니다: {stem}.txt")]
                ss.intake_n = n + 1
                st.rerun()
            else:
                st.warning("내용을 붙여넣어 주세요.")
    with t2:
        ups = st.file_uploader("txt, md, pdf, docx (여러 개 가능)", accept_multiple_files=True,
                               type=["txt", "md", "pdf", "docx"], key=f"fu|{ss.name}|{n}")
        if st.button("선택한 파일 저장", key=f"fs|{n}"):
            if ups:
                for u in ups:
                    unique_path(safe_name(Path(u.name).stem),
                                Path(u.name).suffix.lower()).write_bytes(u.getvalue())
                ss.intake_msgs = [("success", f"{len(ups)}개 파일을 저장했습니다.")]
                ss.intake_n = n + 1
                st.rerun()
            else:
                st.warning("먼저 파일을 선택해 주세요.")
    with t3:
        urls = st.text_area("링크 (한 줄에 하나)", height=110, key=f"lu|{ss.name}|{n}",
                            placeholder="https://...")
        if st.button("링크 내용 가져와 저장", key=f"ls|{n}"):
            msgs = []
            for url in [u.strip() for u in urls.splitlines() if u.strip()]:
                host = urlparse(url).netloc
                if urlparse(url).scheme not in ("http", "https") or not host:
                    msgs.append(("warning", f"주소 형식이 아닙니다: {url}"))
                    continue
                try:
                    with st.spinner(f"가져오는 중… {url}"):
                        kind, content, ptitle = fetch_link(url)
                except Exception as e:
                    unique_path(safe_name(f"링크 {host}"), ".txt").write_text(
                        f"출처: {url}\n\n(내용을 가져오지 못했습니다: {e})\n", encoding="utf-8")
                    msgs.append(("warning", f"가져오지 못해 링크만 저장했습니다: {url}"))
                    continue
                if kind == "pdf":
                    stem = safe_name(Path(urlparse(url).path).stem or host)
                    unique_path(stem, ".pdf").write_bytes(content)
                    msgs.append(("success", f"PDF로 저장했습니다: {stem}.pdf"))
                else:
                    stem = safe_name(ptitle) if ptitle else safe_name(host)
                    unique_path(stem, ".txt").write_text(
                        f"출처: {url}\n제목: {ptitle}\n\n{content}\n", encoding="utf-8")
                    if len(content) < 200:
                        msgs.append(("warning", f"내용이 거의 없습니다(로그인 필요, 유튜브 등): {url} "
                                                 "— '붙여넣기' 탭에 직접 복사해 넣어 주세요."))
                    else:
                        msgs.append(("success", f"저장했습니다: {stem}.txt"))
            if msgs:
                ss.intake_msgs = msgs
                ss.intake_n = n + 1
                st.rerun()
            else:
                st.warning("링크를 입력해 주세요.")


def _qa_body(pfx: str):
    names = [f.name for f in files]
    if not names:
        st.info("먼저 '자료 추가' 탭에서 자료를 넣어 주세요.")
        return
    sel = st.multiselect("질문할 자료", names, default=names, key=f"{pfx}sel|{ss.name}")
    q = st.text_input("질문", key=f"{pfx}q|{ss.name}", placeholder="예) 이 자료에서 '중생'을 어떻게 설명하나요?")
    text, _, skipped = materials_text([f for f in files if f.name in sel])
    if skipped:
        st.warning(f"자료 분량 한도({MAX_CHARS:,}자) 초과로 제외/잘림: {', '.join(skipped)}")
    if st.button("질문하기", key=f"{pfx}go|{ss.name}") and q.strip():
        if submit("qa", q, QA_SYS, f"{text}\n\n질문: {q}"):
            st.rerun()
    for item in ss.db.get("qa", [])[:10]:
        with st.container(border=True):
            st.markdown(f"**Q. {item['q']}**")
            st.markdown(item["a"])


def materials_view():
    mh1, mh2 = st.columns([4, 1.4], gap="small", vertical_alignment="center")
    with mh1:
        page_heading("자료 · 질문")
    with mh2:
        st.markdown('<span class="sec-header-flag"></span>', unsafe_allow_html=True)
        st.button("← 본문 노트", key="back_m", on_click=_go_view, args=("notes",))
    tab1, tab2 = st.tabs(["📎 자료 추가", "💬 자료에 질문"])
    with tab1:
        _intake_body()
    with tab2:
        _qa_body("M")


def _toggle_cmt_whole():
    ss.cmt_whole = not ss.get("cmt_whole", False)
    ss.cmt_trans_text = ""


@st.dialog("주석 보기", width="large")
def open_cmt_dialog(usfm: str, ch: int, v_num: int, ref_label: str):
    st.markdown(f"**{html.escape(ref_label)} · {ch}:{v_num} 주석**")
    try:
        cmts = list_commentaries()
    except Exception as e:
        st.error(f"주석 목록을 불러오지 못했습니다. 인터넷 연결을 확인하세요. ({str(e)[:140]})")
        return

    names = [name for _, name in cmts]
    id_by_name = {name: cid for cid, name in cmts}
    saved_cid = load_config().get("last_cmt_id")
    default_name = next((n for cid, n in cmts if cid == saved_cid), names[0])

    if hasattr(st, "pills"):
        picked_name = st.pills("주석 선택", names, default=default_name,
                               label_visibility="collapsed", key="dlg_cmt_pills")
        if not picked_name:
            picked_name = default_name
    else:
        picked_name = st.radio("주석 선택", names, index=names.index(default_name),
                               horizontal=True, label_visibility="collapsed", key="dlg_cmt_radio")

    cid = id_by_name[picked_name]
    if ss.get("cmt_last_cid") != cid:
        ss.cmt_last_cid = cid
        ss.cmt_trans_text = ""
        if cid != saved_cid:
            save_config({"last_cmt_id": cid})

    whole = ss.get("cmt_whole", False)
    sv1, sv2 = (1, 200) if whole else (v_num, v_num)
    try:
        entries = fetch_commentary_entries(cid, usfm, ch, sv1, sv2)
    except Exception:
        entries = []

    if not entries:
        st.info(f"이 주석에는 {ch}:{v_num}에 대한 설명이 없습니다. 다른 주석 탭을 누르거나 '이 장 전체 보기'를 눌러 보세요.")
    else:
        with st.container(height=360, border=False):
            for lbl, txt in entries:
                st.markdown(f"**{html.escape(lbl)}**")
                st.markdown(txt)
                st.write("")

    full_cmt = f"[{picked_name} · {ch}장 {'전체' if whole else f'{v_num}절'}]\n\n" + "\n\n".join(
        f"({lbl})\n{txt}" for lbl, txt in entries
    )

    c1, c2 = st.columns(2, gap="small")
    if c1.button("📋 복사", type="primary", use_container_width=True, disabled=not entries):
        if copy_clipboard(full_cmt):
            st.toast("✅ 주석 복사 완료!")
        else:
            st.warning("복사에 실패했습니다.")
    c2.button("이 구절만 보기" if whole else "이 장 전체 보기",
              use_container_width=True, on_click=_toggle_cmt_whole)

    if gem_key:
        b_tr1, b_tr2 = st.columns(2, gap="small")
        if b_tr1.button("🌐 번역용 복사 (프롬프트 + 주석)", use_container_width=True, disabled=not entries):
            if copy_clipboard(f"{TRANSLATE_SYS}\n\n[원문]\n{full_cmt}"):
                st.toast("✅ 번역용으로 복사했어요. 아래 AI에 붙여넣으세요")
            ss.cmt_show_ai = True
        if b_tr2.button("✨ 바로 한글 번역", use_container_width=True, disabled=not entries):
            res = call_gemini(TRANSLATE_SYS, f"[원문]\n{full_cmt}")
            if res:
                ss.cmt_trans_text = res
    else:
        if st.button("🌐 번역용 복사 (프롬프트 + 주석)", use_container_width=True, disabled=not entries):
            if copy_clipboard(f"{TRANSLATE_SYS}\n\n[원문]\n{full_cmt}"):
                st.toast("✅ 번역용으로 복사했어요. 아래 AI에 붙여넣으세요")
            ss.cmt_show_ai = True

    if ss.get("cmt_show_ai"):
        st.markdown(
            '<div class="ai-links" style="justify-content:center;">'
            '<span>붙여넣을 곳</span>'
            '<a href="https://gemini.google.com/app" target="_blank" rel="noopener">Gemini ↗</a>'
            '<a href="https://chatgpt.com/" target="_blank" rel="noopener">ChatGPT ↗</a>'
            '<a href="https://claude.ai/new" target="_blank" rel="noopener">Claude ↗</a>'
            '</div>',
            unsafe_allow_html=True,
        )
    if ss.get("cmt_trans_text"):
        st.divider()
        st.markdown("**한글 번역**")
        st.markdown(ss.cmt_trans_text)
        if st.button("이 설교 자료(.txt)로 저장", key="dlg_save_trans"):
            stem = safe_name(f"주석 {picked_name} {ch}_{v_num}")
            unique_path(stem, ".txt").write_text(ss.cmt_trans_text, encoding="utf-8")
            st.success(f"자료로 저장했습니다: {stem}.txt")


def _migrate_subnotes(verses):
    """이전 관·해·연·적 분리 메모가 있다면 단일 메모(v{n}.note)로 안전하게 통합"""
    merged = False
    for v in verses:
        vn = v["n"]
        sub_parts = []
        for short, full in [("관", "관찰"), ("해", "해설"), ("연", "연구"), ("적", "적용")]:
            val = ss.db.pop(f"v{vn}.note_{short}", "").strip()
            if val:
                sub_parts.append(val if short == "관" and not sub_parts else f"[{full}]\n{val}")
        if sub_parts:
            cur = ss.db.get(f"v{vn}.note", "").strip()
            ss.db[f"v{vn}.note"] = "\n\n".join(([cur] if cur else []) + sub_parts)
            for key in [x for x in ss if str(x).startswith(f"w|{ss.name}|v{vn}.note")]:
                del ss[key]
            merged = True
    if merged:
        persist()


def verse_view():
    h_title, h_c1, h_c2, h_c3 = st.columns([4, 1, 1, 1], gap="small", vertical_alignment="center")
    with h_title:
        page_heading("본문 · 절별 노트")
    with h_c1:
        st.markdown('<span class="verse-header-flag"></span>', unsafe_allow_html=True)
        st.link_button(
            "🔎 에레우나오",
            "https://myd100-newsong.github.io/ereunao/index.html",
            help="에레우나오에서 검색 후 [✍️ 설교]를 누르면 바로 연결됩니다.",
        )
    with h_c2:
        st.button("📎 자료", key="go_mat_top", on_click=_go_view, args=("materials",),
                  help="자료 추가 및 자료 질문")
    with h_c3:
        st.button("📚 글 모으기", type="primary", key="gather_top", on_click=_go_view, args=("write",),
                  help="절별 메모를 한곳에 모아 보며 설교문을 작성합니다.")

    passage_txt = ss.db.get("passage", "")
    ref_txt = ss.db.get("ref", "").strip()
    has_passage = bool(passage_txt.strip())

    if has_passage and ref_txt:
        st.markdown(f"**{html.escape(ref_txt)}**")

    with st.expander("본문 입력 · 수정", expanded=not has_passage):
        field("본문 (예: 요 3:1-16)", "ref")
        field("본문 붙여넣기 (절 번호 포함, 한 줄에 한 절)", "passage", 140,
              "1 태초에 말씀이 계시니라…\n2 이 말씀이 태초에…")

    parsed_ref = parse_ref(ref_txt)
    verses = parse_verses(passage_txt)
    _migrate_subnotes(verses)

    for idx, v in enumerate(verses):
        n = v["n"]
        if parsed_ref:
            bh_slug, usfm, ch, _, _ = parsed_ref
            il_url = f"https://biblehub.com/interlinear/{bh_slug}/{ch}-{n}.htm"
            v_txt, v_il, v_cm = st.columns([8, 1, 1], gap="small", vertical_alignment="top")
            with v_txt:
                st.markdown(
                    f'<div class="verse-head"><span class="verse-num">{n}절</span>'
                    f'{html.escape(v["text"])}</div>',
                    unsafe_allow_html=True,
                )
            with v_il:
                st.markdown('<span class="verse-row-flag"></span>', unsafe_allow_html=True)
                st.link_button("원어", il_url)
            with v_cm:
                if st.button("주석", key=f"cmt_btn|{ss.name}|{idx}|{n}"):
                    ss.cmt_whole = False
                    ss.cmt_show_ai = False
                    ss.cmt_trans_text = ""
                    open_cmt_dialog(usfm, ch, n, ref_txt)
        else:
            st.markdown(
                f'<div class="verse-head-solo"><span class="verse-num">{n}절</span>'
                f'{html.escape(v["text"])}</div>',
                unsafe_allow_html=True,
            )

        note_val = ss.db.get(f"v{n}.note", "")
        field(
            "관찰 · 해설 · 연구 · 적용",
            f"v{n}.note",
            auto_height(note_val, min_h=170, cols=56),
            "이 절에서 발견한 관찰, 해설, 연구, 적용을 한곳에 자유롭게 기록하세요.",
            wk_sfx=f"|{idx}",
        )
        if idx < len(verses) - 1:
            st.markdown('<hr class="verse-sep">', unsafe_allow_html=True)

    st.write("")
    st.button("📚 글 모으기", type="primary", key="gather_bottom",
              on_click=_go_view, args=("write",),
              help="절별 메모를 한곳에 모아 보며 설교문을 작성합니다.")


def notes_summary_view():
    """스크리브너식 왼쪽 참고 창: 절별 노트 모아보기 + 하단 플레인 텍스트 저장"""
    st.markdown("**절별 노트 모아보기**")
    ref_txt = ss.db.get("ref", "").strip()
    if ref_txt:
        st.caption(ref_txt)

    verses = parse_verses(ss.db.get("passage", ""))
    _migrate_subnotes(verses)

    plain_lines = []
    if ref_txt:
        plain_lines.extend([ref_txt, ""])

    if not verses:
        st.info("아직 입력된 본문이 없습니다.")
    else:
        with st.container(height=540, border=True):
            for v in verses:
                n = v["n"]
                verse_line = f"{n}절 {v['text']}"
                note = (ss.db.get(f"v{n}.note") or "").strip()
                st.markdown(
                    f'<div class="note-sum-verse">{html.escape(verse_line)}</div>',
                    unsafe_allow_html=True,
                )
                if note:
                    st.markdown(
                        f'<div class="note-sum-body">{html.escape(note)}</div>',
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown('<div style="margin-bottom:0.85rem;"></div>', unsafe_allow_html=True)

                plain_lines.append(verse_line)
                plain_lines.append("")
                if note:
                    plain_lines.append(note)
                    plain_lines.append("")
                plain_lines.append("")

    plain_txt = "\n".join(plain_lines).strip() + "\n"
    st.download_button(
        "💾 노트 저장 (.txt)",
        data=plain_txt,
        file_name=f"{safe_name(ss.name)}_절별노트.txt",
        mime="text/plain",
        disabled=not verses,
        key=f"dl_notes|{ss.name}",
    )


def _section_editor(sec: str):
    k = f"sec.{sec}"
    h = auto_height(ss.db.get(k, ""), min_h=440, max_h=1200, cols=42)
    field(f"{sec} 초안·메모", k, h, "왼쪽 노트를 참고하며 이 부분의 설교문을 작성하세요.")
    if st.button("✨ 쉬운 문장 제안 받기", key=f"ss|{ss.name}|{sec}"):
        txt = ss.db.get(k, "").strip()
        if txt:
            if submit("sec", sec, SIMPLE_SYS, txt):
                st.rerun()
        else:
            st.warning("먼저 내용을 입력해 주세요.")
    if ss.db.get(k + ".sug"):
        st.caption("제안 (복사해서 위 초안에 반영하세요)")
        st.code(ss.db[k + ".sug"], language=None, wrap_lines=True)


def _build_body():
    c1, c2 = st.columns([3, 1])
    with c1:
        field("설교 제목", "title", default=ss.name)
    with c2:
        st.number_input(
            "분량(분)", 5, 60,
            value=int(ss.db.get("minutes", 30)),
            key=f"w|{ss.name}|minutes",
            on_change=_sync, args=("minutes",),
        )
    field("추가 지시 (선택)", "extra", 90, "예) 청년부 대상, 도입은 지하철 장면으로")

    title = ss.db.get("title", ss.name)
    minutes = int(ss.db.get("minutes", 30))
    extra = ss.db.get("extra", "")

    mats, _, skipped = materials_text(files)
    if skipped:
        st.warning(f"자료 분량 한도({MAX_CHARS:,}자) 초과로 제외/잘림: {', '.join(skipped)}")

    if mode == "api":
        b1, b2, _ = st.columns([1.2, 1.8, 4], gap="small")
        with b1:
            st.markdown('<span class="tiny-btn-flag"></span>', unsafe_allow_html=True)
            go_build = st.button("원고 작성", type="primary")
        with b2:
            go_ext = st.button("외부 AI용 프롬프트", help="ChatGPT·Claude 등에 붙여넣어 원고를 만들고 싶을 때 누르세요.")
    else:
        go_build = st.button("원고 작성", type="primary")
        go_ext = False

    if go_build or go_ext:
        verses_in = parse_verses(ss.db.get("passage", ""))
        _migrate_subnotes(verses_in)
        verses = []
        for v in verses_in:
            n = v["n"]
            note = ss.db.get(f"v{n}.note")
            verses.append(f"{n}절 {v['text']}" + (f"\n  → 설교자 메모: {note}" if note else ""))
        secs = [f"[{s}]\n{ss.db[f'sec.{s}']}" for s in SECTIONS if ss.db.get(f"sec.{s}")]
        prompt = (f"설교 제목: {title}\n본문: {ss.db.get('ref', '')}\n분량: 약 {minutes}분\n"
                  f"추가 지시: {extra or '없음'}\n\n[본문과 절별 메모]\n" + "\n".join(verses)
                  + "\n\n[섹션 초안]\n" + ("\n\n".join(secs) or "없음")
                  + f"\n\n[자료]\n{mats or '없음'}")
        if submit("build", title, DEFAULT_STYLE, prompt, force_copy=go_ext):
            st.rerun()

    out_dir = Path(ss.folder) / "원고"
    saved_txts = sorted(out_dir.glob("*.txt"), reverse=True) if out_dir.exists() else []
    if "result" in ss:
        t, text, rtf, stamp = ss.result
        st.success(f"저장됨: {out_dir / f'{stamp}.txt'}, {stamp}.rtf (더블클릭하면 Pages로 열림)")
        st.code(text, language=None, wrap_lines=True)
        st.download_button("RTF 다운로드 (Pages용)", rtf, file_name=f"{t}.rtf", mime="application/rtf")
    elif saved_txts:
        with st.expander(f"저장된 이전 원고 {len(saved_txts)}개 보기"):
            pick_out = st.selectbox("원고 선택", [p.name for p in saved_txts], key=f"prev_out|{ss.name}")
            prev_txt = (out_dir / pick_out).read_text(encoding="utf-8", errors="ignore")
            st.code(prev_txt, language=None, wrap_lines=True)
            rtf_path = (out_dir / pick_out).with_suffix(".rtf")
            if rtf_path.exists():
                st.download_button(
                    "선택한 RTF 다운로드 (Pages용)",
                    rtf_path.read_text(encoding="utf-8", errors="ignore"),
                    file_name=rtf_path.name,
                    mime="application/rtf",
                    key=f"dl_prev|{ss.name}|{pick_out}",
                )


def write_view():
    """스크리브너식 이중창: 왼쪽 절별 노트 모아보기 + 오른쪽 설교문/원고 작성"""
    wh1, wh2, wh3 = st.columns([4, 1, 1.3], gap="small", vertical_alignment="center")
    with wh1:
        page_heading("글 모으기 · 설교 쓰기")
    with wh2:
        st.markdown('<span class="sec-header-flag"></span>', unsafe_allow_html=True)
        st.button("📎 자료", key="go_mat_w", on_click=_go_view, args=("materials",))
    with wh3:
        st.button("← 본문 노트", key="back_w", on_click=_go_view, args=("notes",))

    st.markdown(
        "<style>.block-container { max-width: 1240px !important; }</style>",
        unsafe_allow_html=True,
    )
    left, right = st.columns([1, 1.15], gap="large")
    with left:
        notes_summary_view()
    with right:
        tabs = st.tabs(SECTIONS + ["원고 만들기"])
        for i, sec in enumerate(SECTIONS):
            with tabs[i]:
                _section_editor(sec)
        with tabs[-1]:
            _build_body()


# ---------- 메인 ----------
st.set_page_config(page_title="설교문 쓰기", layout="wide")
st.markdown(UI_CSS, unsafe_allow_html=True)

cfg = load_config()

# 에레우나오에서 넘어온 URL 파라미터 수신
qp = st.query_params
if qp.get("passage") or qp.get("from") == "ereunao_clip":
    raw = qp.get("passage", "")
    if not raw and qp.get("from") == "ereunao_clip":
        raw = read_clipboard()
    parsed_ref, body = extract_ereunao(raw)
    ss.incoming = {
        "ref": qp.get("ref", "") or parsed_ref,
        "passage": body,
    }
    st.query_params.clear()

# 다른 화면으로 자동 전환 예약 처리
if "goto_sermon" in ss:
    ss["sermon_pick"] = ss.pop("goto_sermon")
if "goto_view" in ss:
    ss["view_mode"] = ss.pop("goto_view")
ss.setdefault("view_mode", "notes")

with st.sidebar:
    st.markdown(
        f'<div class="app-brand">'
        f'<div class="app-title">설교문 쓰기</div>'
        f'<div class="app-ver">v{APP_VERSION}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    env_key = os.getenv("GEMINI_API_KEY", "").strip()
    saved_key = cfg.get("gemini_api_key", "").strip()
    gem_key = env_key or saved_key
    mode = "api" if gem_key else "copy"

    if env_key:
        st.caption("🔑 환경변수 API 키 사용 중")
    elif saved_key:
        c_k1, c_k2 = st.columns([3, 1])
        c_k1.caption("🔑 Gemini API 키 저장됨")
        if c_k2.button("삭제", key="del_gem_key", help="저장된 API 키를 지웁니다"):
            save_config({"gemini_api_key": ""})
            st.rerun()
    else:
        entered_key = st.text_input(
            "Gemini API 키 (선택)",
            type="password",
            key="gem_key_input",
            placeholder="키 없이도 외부 AI 복사로 사용 가능",
            help="aistudio.google.com 에서 무료 발급. 입력 후 Enter를 누르면 자동 저장되고 화면에서 숨겨집니다.",
        )
        if entered_key.strip():
            save_config({"gemini_api_key": entered_key.strip()})
            ss.pop("gem_key_input", None)
            st.rerun()

    if gem_key:
        try:
            gem_models = available_models(gem_key)
        except Exception as e:
            st.warning(f"모델 목록을 가져오지 못했습니다. 키를 확인하세요. ({str(e)[:120]})")
        pick = st.selectbox("모델", ["자동 선택 (추천)"] + gem_models)
        if pick.startswith("자동"):
            gem_model = gem_models[0] if gem_models else DEFAULT_MODEL
        else:
            gem_model = pick

    ss.setdefault("root_path", cfg.get("root_path") or str(DEFAULT_ROOT))
    st.button("📁 자료 폴더 선택…", on_click=pick_folder,
              help=f"현재 폴더: {ss.root_path}\n클릭하면 폴더 선택 창이 열립니다.")
    root = Path(ss["root_path"]).expanduser()
    root.mkdir(parents=True, exist_ok=True)
    sermons = sorted(d.name for d in root.iterdir() if d.is_dir() and not d.name.startswith("."))
    new = st.text_input("새 설교 폴더", placeholder="예) 2026-12-14 요한복음 3장")
    if st.button("만들기") and new.strip():
        fn = safe_name(new)
        (root / fn).mkdir(exist_ok=True)
        ss.goto_sermon = fn
        st.rerun()

    if not sermons:
        st.info("설교 폴더를 먼저 만들어 주세요.")
        has_sermons = False
    else:
        has_sermons = True
        if ss.get("sermon_pick") not in sermons:
            ss["sermon_pick"] = sermons[0]
        ss.name = st.selectbox("설교", sermons, key="sermon_pick")
        folder = root / ss.name
        ss.folder = str(folder)
        pj = folder / "project.json"
        cur = pj.stat().st_mtime if pj.exists() else 0
        switched = ss.get("db_key") != ss.folder
        if switched or cur > ss.get("db_mtime", 0):
            try:
                ss.db = json.loads(pj.read_text(encoding="utf-8")) if pj.exists() else {}
            except Exception:
                ss.db = {}
            ss.db_key, ss.db_mtime = ss.folder, cur
            for k in [k for k in ss if str(k).startswith(f"w|{ss.name}|")]:
                del ss[k]
            if switched:
                ss.pop("result", None)
        st.divider()
        files = list_files(folder)
        with st.expander(f"자료 {len(files)}개"):
            if not files:
                st.caption("등록된 자료가 없습니다.")
            for f in files:
                fc1, fc2 = st.columns([4, 1], gap="small", vertical_alignment="center")
                with fc1:
                    st.markdown('<span class="sb-file-flag"></span>', unsafe_allow_html=True)
                    st.markdown(f'<div class="sb-file-name">• {html.escape(f.name)}</div>',
                                unsafe_allow_html=True)
                with fc2:
                    if st.button("삭제", key=f"sb_del_f|{ss.name}|{f.name}"):
                        f.unlink(missing_ok=True)
                        st.rerun()
        if ss.get("last_model"):
            st.caption(f"최근 사용 모델: {ss.last_model}")

    st.divider()
    if st.button("📦 전체 자료 백업 (.zip)", use_container_width=True,
                 help="현재 자료 폴더의 모든 설교 노트·첨부 자료·원고를 .zip 파일로 저장합니다."):
        fname, zbytes = make_backup_zip(root)
        dl_dir = Path.home() / "Downloads"
        if dl_dir.is_dir():
            (dl_dir / fname).write_bytes(zbytes)
            ss.backup_msg = f"다운로드 폴더에 저장됨: {fname}"
        else:
            ss.backup_msg = f"백업 준비 완료: {fname}"
        ss.backup_dl = (fname, zbytes)
        st.rerun()
    if ss.get("backup_msg"):
        st.caption(f"✅ {ss.backup_msg}")
    if ss.get("backup_dl"):
        bname, bdata = ss.backup_dl
        st.download_button("다른 위치로 내려받기", bdata, file_name=bname,
                           mime="application/zip", use_container_width=True, key="dl_backup_zip")

if not has_sermons:
    incoming_panel(root, has_sermons=False)
    st.stop()

incoming_panel(root, has_sermons=True)
pending_panel()

if ss.view_mode == "write":
    write_view()
elif ss.view_mode == "materials":
    materials_view()
else:
    verse_view()