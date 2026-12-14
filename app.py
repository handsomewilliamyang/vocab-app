import base64
import csv
import difflib
import hashlib
import hmac
import html
import inspect
import io
import json
import random
import re
import secrets
import zlib

import gspread
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from google.oauth2.service_account import Credentials


def _wide(fn):
    """新版 Streamlit 改用 width="stretch"，舊版用 use_container_width=True；自動挑對的。"""
    try:
        if "width" in inspect.signature(fn).parameters:
            return {"width": "stretch"}
    except (TypeError, ValueError):
        pass
    return {"use_container_width": True}


W_BTN = _wide(st.button)
W_FORM = _wide(st.form_submit_button)
W_EDIT = _wide(st.data_editor)

st.set_page_config(
    page_title="我愛背單字",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="collapsed"
)

def _init_ui_prefs():
    if "eye_care_mode" not in st.session_state:
        try:
            v = st.query_params.get("eye", "")
            v = v[0] if isinstance(v, list) else str(v or "")
            st.session_state["eye_care_mode"] = (v == "1")
        except Exception:
            st.session_state["eye_care_mode"] = False
    if "ui_lang" not in st.session_state:
        try:
            lg = st.query_params.get("lang", "")
            lg = lg[0] if isinstance(lg, list) else str(lg or "")
            st.session_state["ui_lang"] = "en" if lg.lower() == "en" else "zh"
        except Exception:
            st.session_state["ui_lang"] = "zh"


_init_ui_prefs()
EYE_CARE_MODE = bool(st.session_state.get("eye_care_mode", False))
UI_LANG = st.session_state.get("ui_lang", "zh")
IS_EN = (UI_LANG == "en")


def tr(zh, en):
    """依目前介面語言回傳繁體中文或英文。"""
    return en if IS_EN else zh

_THEME_VARS = (
    """
  /* 風格四・護眼模式（暖炭灰＋琥珀金＋柔霧青綠，去藍光與散光光暈） */
  --bg:#1C1B19;
  --bg-grad:radial-gradient(circle at 86% 8%, rgba(111,168,142,.08), transparent 44%),
            radial-gradient(circle at 12% 88%, rgba(212,163,89,.08), transparent 46%), #1C1B19;
  --card:#262421;
  --card-solid:#262421;
  --card-inset:rgba(221,214,201,.04);
  --text:#DDD6C9;
  --muted:#9E978B;
  --acc:#D4A359; --acc-hover:#BE8E46; --acc-soft:rgba(212,163,89,.17); --acc-btn-text:#1C1B19;
  --sec:#6FA88E; --sec-soft:rgba(111,168,142,.17);
  --ok:#6FA88E;  --ok-soft:rgba(111,168,142,.16);
  --warn:#D4A359; --warn-soft:rgba(212,163,89,.17);
  --bad:#CF766D; --bad-soft:rgba(207,118,109,.16);
  --line:rgba(212,163,89,.28);
  --line-subtle:rgba(158,151,139,.25);
  --rule:rgba(158,151,139,.15);
  --card-shadow:0 6px 22px rgba(0,0,0,.32);
  --btn-glow:none;
  --card-blur:none;
  --r:12px; --r-sm:8px;
"""
    if EYE_CARE_MODE
    else """
  /* 風格四・標準模式（深色霓虹科技風：午夜黑藍＋霧面玻璃＋電光青／極光紫） */
  --bg:#070B14;
  --bg-grad:radial-gradient(circle at 88% 6%, rgba(168,85,247,.18), transparent 42%),
            radial-gradient(circle at 10% 88%, rgba(56,189,248,.16), transparent 44%), #070B14;
  --card:rgba(17,24,39,.84);
  --card-solid:#111827;
  --card-inset:rgba(248,250,252,.04);
  --text:#F8FAFC;
  --muted:#94A3B8;
  --acc:#38BDF8; --acc-hover:#0EA5E9; --acc-soft:rgba(56,189,248,.16); --acc-btn-text:#070B14;
  --sec:#A855F7; --sec-soft:rgba(168,85,247,.18);
  --ok:#34D399;  --ok-soft:rgba(52,211,153,.15);
  --warn:#FBBF24; --warn-soft:rgba(251,191,36,.16);
  --bad:#FB7185; --bad-soft:rgba(251,113,133,.16);
  --line:rgba(56,189,248,.34);
  --line-subtle:rgba(148,163,184,.24);
  --rule:rgba(56,189,248,.13);
  --card-shadow:0 10px 30px rgba(0,0,0,.48), 0 0 0 1px rgba(56,189,248,.08);
  --btn-glow:0 0 14px rgba(56,189,248,.42);
  --card-blur:blur(12px);
  --r:12px; --r-sm:8px;
"""
)

st.markdown(f"""
<style>
:root {{
{_THEME_VARS}
}}

/* ---------- 基礎與全域深色科技背景 ---------- */
html, body, .stApp, [data-testid="stAppViewContainer"] {{
  background:var(--bg-grad) !important;
  color:var(--text) !important;
}}
[data-testid="stHeader"] {{
  background:transparent !important;
}}
.stApp, .stApp button, .stApp input, .stApp textarea {{
  font-family:"PingFang TC","Microsoft JhengHei","Noto Sans TC",system-ui,-apple-system,"Segoe UI",sans-serif;
}}
.stApp {{ font-size:16px; line-height:1.65; letter-spacing:.02em; }}
.stApp p, .stApp li, .stApp label, .stApp span {{ color:inherit; }}
.stApp [data-testid="stCaptionContainer"], .stApp small {{ color:var(--muted) !important; opacity:1 !important; }}
.block-container, [data-testid="stMainBlockContainer"] {{ padding-top:2.8rem; max-width:1040px; }}
hr {{ margin:1.1rem 0 !important; border:none !important; border-top:1px solid var(--line-subtle) !important; opacity:.85; }}
h1 {{
  font-size:clamp(24px,6vw,30px) !important; font-weight:800 !important; line-height:1.35 !important;
  padding:.15rem 0 .25rem !important; letter-spacing:.03em; color:var(--text) !important;
}}
h2, h3 {{ font-size:18px !important; line-height:1.4 !important; color:var(--text) !important; }}
[data-testid="stMetricValue"] {{
  font-size:clamp(20px,4.6vw,24px) !important; font-weight:700 !important; line-height:1.4 !important;
  overflow:visible !important; color:var(--acc) !important;
  font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
}}
[data-testid="stMetricLabel"] {{ font-size:13px !important; color:var(--muted) !important; letter-spacing:.04em; }}
[data-testid="stMetricValue"] > div, [data-testid="stMetricLabel"] > div {{ overflow:visible !important; text-overflow:clip !important; }}

/* 收掉隱形 iframe（發音初始化、暱稱記住）佔用的空白縫隙 */
[data-testid="stElementContainer"]:has(> iframe[height="0"]),
.element-container:has(> iframe[height="0"]) {{
  display:none !important; height:0 !important; margin:0 !important; padding:0 !important;
}}

/* ---------- 風格四：深色霓虹科技毛玻璃卡片（護眼模式自動轉暖炭灰無眩光） ---------- */
[data-testid="stVerticalBlockBorderWrapper"] {{
  position:relative !important;
  overflow:visible !important;
  border-radius:var(--r) !important;
  border:1px solid var(--line) !important;
  border-top:2px solid var(--acc) !important;
  background:var(--card) !important;
  backdrop-filter:var(--card-blur) !important;
  -webkit-backdrop-filter:var(--card-blur) !important;
  padding:20px 22px !important;
  margin-bottom:16px !important;
  box-shadow:var(--card-shadow) !important;
}}
[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stVerticalBlockBorderWrapper"] {{
  border-top:1px solid var(--line-subtle) !important;
  box-shadow:none !important;
  background:var(--card-inset) !important;
  backdrop-filter:none !important;
  padding:14px !important;
  margin-bottom:0 !important;
}}
[data-testid="stMetric"] {{
  border-radius:var(--r) !important;
  border:1px solid var(--line) !important;
  border-left:4px solid var(--acc) !important;
  background:var(--card) !important;
  padding:12px 16px;
}}
[data-testid="stExpander"], div[data-testid="stForm"], div[data-testid="stAlert"] {{
  border-radius:var(--r) !important;
  border-color:var(--line-subtle) !important;
  background:var(--card) !important;
}}
[data-testid="stProgressBar"] > div > div {{ background-color:var(--acc) !important; }}

/* ---------- 頂部護眼與語言切換鈕、使用者狀態標籤 ---------- */
.st-key-btn_eye_toggle button, .st-key-btn_lang_toggle button {{
  min-height:38px !important;
  border-radius:999px !important;
  border:1px solid var(--sec) !important;
  background:var(--sec-soft) !important;
  color:var(--text) !important;
  font-size:13px !important;
  font-weight:700 !important;
  letter-spacing:.03em;
  white-space:nowrap;
  padding:0 10px !important;
}}
.st-key-btn_lang_toggle button {{
  border-color:var(--line) !important;
  background:var(--acc-soft) !important;
}}
.st-key-btn_eye_toggle button p, .st-key-btn_lang_toggle button p {{ color:var(--text) !important; font-weight:700 !important; }}
.st-key-btn_eye_toggle button:hover, .st-key-btn_lang_toggle button:hover {{
  border-color:var(--acc) !important;
  background:var(--acc-soft) !important;
  color:var(--acc) !important;
}}
.st-key-btn_eye_toggle button:hover p, .st-key-btn_lang_toggle button:hover p {{ color:var(--acc) !important; }}

.user-pill {{
  display:inline-flex; align-items:center; gap:6px;
  padding:4px 12px; border-radius:999px;
  border:1px solid var(--line); background:var(--acc-soft); color:var(--text);
  font-size:13px; font-weight:700; letter-spacing:.03em;
}}
.admin-pill {{
  display:inline-flex; align-items:center; gap:4px; margin-left:6px;
  padding:3px 9px; border-radius:999px;
  border:1px solid var(--sec); background:var(--sec-soft); color:var(--text);
  font-size:12px; font-weight:700;
}}
.user-dot {{ width:7px; height:7px; border-radius:50%; background:var(--ok); display:inline-block; }}
.user-dot.dirty {{ background:var(--bad); }}

/* ---------- 按鈕（科技霓虹發光／護眼暖金手感） ---------- */
.stButton button, .stFormSubmitButton button, .stDownloadButton button {{
  border-radius:var(--r-sm) !important; min-height:44px; font-weight:600; letter-spacing:.03em;
  transition:border-color .15s, background .15s, color .15s, box-shadow .15s, transform .08s;
}}
.stButton button:active, .stFormSubmitButton button:active {{ transform:translateY(1px); }}
.stButton button:not([kind="primary"]), .stDownloadButton button {{
  border:1px solid var(--line-subtle); background:var(--card-solid); color:var(--text);
}}
.stButton button:not([kind="primary"]) p, .stDownloadButton button p {{ color:var(--text); }}
.stButton button:not([kind="primary"]):hover, .stDownloadButton button:hover {{
  border-color:var(--acc); color:var(--acc); background:var(--acc-soft);
}}
.stButton button:not([kind="primary"]):hover p, .stDownloadButton button:hover p {{ color:var(--acc); }}

/* 主要按鈕：高對比深字配電光青／護眼琥珀金 */
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"],
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {{
  background:var(--acc) !important; border:1px solid var(--acc) !important;
  color:var(--acc-btn-text) !important; box-shadow:var(--btn-glow) !important;
}}
.stButton button[kind="primary"] p, .stFormSubmitButton button[kind="primary"] p,
[data-testid="stBaseButton-primary"] p, [data-testid="stBaseButton-primaryFormSubmit"] p {{
  color:var(--acc-btn-text) !important; font-weight:700 !important;
}}
.stButton button[kind="primary"]:hover, .stFormSubmitButton button[kind="primary"]:hover,
[data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:hover {{
  background:var(--acc-hover) !important; border-color:var(--acc-hover) !important;
}}
.stButton button:focus-visible, .stFormSubmitButton button:focus-visible {{
  outline:none !important; box-shadow:0 0 0 3px var(--acc-soft) !important;
}}

/* 背誦與口說王底部動作鍵 */
.st-key-btn_know button {{
  min-height:52px; font-size:16px; letter-spacing:.04em; white-space:nowrap;
  background:var(--ok-soft) !important; border:1.5px solid var(--ok) !important; color:var(--ok) !important;
}}
.st-key-btn_know button p {{ color:var(--ok) !important; font-weight:700; }}
.st-key-btn_know button:hover {{ background:var(--ok) !important; color:var(--acc-btn-text) !important; }}
.st-key-btn_know button:hover p {{ color:var(--acc-btn-text) !important; }}

.st-key-btn_forget button {{
  min-height:52px; font-size:16px; letter-spacing:.04em; white-space:nowrap;
  background:var(--bad-soft) !important; border:1.5px solid var(--bad) !important; color:var(--bad) !important;
}}
.st-key-btn_forget button p {{ color:var(--bad) !important; font-weight:700; }}
.st-key-btn_forget button:hover {{ background:var(--bad) !important; color:#fff !important; }}
.st-key-btn_forget button:hover p {{ color:#fff !important; }}

.st-key-btn_prev button, .st-key-btn_next button,
.st-key-btn_sync_now button, .st-key-btn_switch_user button,
.st-key-btn_reset_prog button, .st-key-btn_admin_logout button {{
  background:var(--card-inset) !important; border:1px solid var(--line-subtle) !important;
  color:var(--muted) !important; font-size:13px; min-height:36px;
}}
.st-key-btn_prev button p, .st-key-btn_next button p,
.st-key-btn_sync_now button p, .st-key-btn_switch_user button p,
.st-key-btn_reset_prog button p, .st-key-btn_admin_logout button p {{ color:var(--muted) !important; }}
.st-key-btn_prev button:hover, .st-key-btn_next button:hover,
.st-key-btn_sync_now button:hover, .st-key-btn_switch_user button:hover,
.st-key-btn_reset_prog button:hover, .st-key-btn_admin_logout button:hover {{
  border-color:var(--acc) !important; background:var(--acc-soft) !important; color:var(--acc) !important;
}}
.st-key-btn_prev button:hover p, .st-key-btn_next button:hover p,
.st-key-btn_sync_now button:hover p, .st-key-btn_switch_user button:hover p,
.st-key-btn_reset_prog button:hover p, .st-key-btn_admin_logout button:hover p {{ color:var(--acc) !important; }}

/* 手機維持並排 */
.st-key-app_hdr [data-testid="stHorizontalBlock"],
.st-key-fc_actions [data-testid="stHorizontalBlock"],
.st-key-user_bar [data-testid="stHorizontalBlock"],
[class*="st-key-quiz_form"] [data-testid="stHorizontalBlock"] {{
  flex-direction:row !important; flex-wrap:nowrap !important; gap:.55rem !important; align-items:center;
}}
.st-key-app_hdr [data-testid="stColumn"], .st-key-app_hdr [data-testid="column"],
.st-key-fc_actions [data-testid="stColumn"], .st-key-fc_actions [data-testid="column"],
.st-key-user_bar [data-testid="stColumn"], .st-key-user_bar [data-testid="column"],
[class*="st-key-quiz_form"] [data-testid="stColumn"], [class*="st-key-quiz_form"] [data-testid="column"] {{ min-width:0 !important; }}

/* ---------- 輸入框與選單 ---------- */
.stTextInput input, .stTextArea textarea, [data-baseweb="select"] > div {{
  border-radius:var(--r-sm) !important; line-height:1.5 !important;
  background-color:var(--card-solid) !important; color:var(--text) !important;
  border-color:var(--line-subtle) !important;
}}
div[data-baseweb="input"]:focus-within, div[data-baseweb="textarea"]:focus-within, [data-baseweb="select"]:focus-within > div {{
  border-color:var(--acc) !important; box-shadow:0 0 0 3px var(--acc-soft) !important;
}}
[data-baseweb="popover"] ul, [data-baseweb="menu"] {{
  background-color:var(--card-solid) !important; color:var(--text) !important;
}}

/* ---------- 頂部選單（科技膠囊分頁） ---------- */
.st-key-menu_sel, .st-key-level_sel {{ overflow-x:auto; scrollbar-width:none; -webkit-overflow-scrolling:touch; }}
.st-key-menu_sel::-webkit-scrollbar, .st-key-level_sel::-webkit-scrollbar {{ display:none; }}
.st-key-menu_sel > div, .st-key-level_sel > div {{ min-width:max-content; }}
.st-key-menu_sel button {{ min-height:44px; white-space:nowrap; font-weight:700; border-radius:var(--r-sm) !important; }}
.st-key-level_sel button {{ min-height:34px; font-size:13px !important; white-space:nowrap; opacity:.92; border-radius:var(--r-sm) !important; }}
.st-key-menu_sel button[aria-pressed="true"], .st-key-level_sel button[aria-pressed="true"] {{
  background:var(--acc) !important; color:var(--acc-btn-text) !important;
  border-color:var(--acc) !important; box-shadow:var(--btn-glow) !important;
}}
.st-key-menu_sel button[aria-pressed="true"] p, .st-key-level_sel button[aria-pressed="true"] p {{
  color:var(--acc-btn-text) !important; font-weight:700 !important;
}}

/* ---------- 單字卡內部結構（科技儀表質感） ---------- */
.fc-head {{
  padding-bottom:12px;
  border-bottom:1px solid var(--line);
  margin-bottom:6px;
}}
.fc-meta {{
  display:flex; justify-content:space-between; align-items:center;
  font-size:13px; color:var(--muted); letter-spacing:.05em; margin-bottom:6px;
  font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
}}
.fc-retry {{
  display:inline-block; margin-left:8px; padding:1px 7px; border-radius:999px;
  font-size:11px; font-weight:700; color:var(--bad);
  border:1px solid var(--bad); background:var(--bad-soft);
}}
.fc-stars {{ letter-spacing:2px; font-size:14px; }}
.fc-stars .on {{ color:var(--acc); }}
.fc-stars .off {{ opacity:.28; }}

.fc-word-row {{
  display:flex; flex-wrap:wrap; align-items:baseline; justify-content:space-between; gap:10px;
}}
.fc-word {{
  font-size:clamp(32px,9.2vw,44px); font-weight:800; line-height:1.22;
  word-break:break-word; letter-spacing:.01em; color:var(--text);
}}
.fc-pos {{
  display:inline-block; vertical-align:middle; margin-left:10px;
  padding:2px 9px; border-radius:6px;
  border:1px solid var(--sec); background:var(--sec-soft);
  font-size:13px; font-weight:700; letter-spacing:.04em;
  color:var(--text); font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
}}

.fc-ruled {{
  padding:10px 4px 8px;
  border-top:1px solid var(--rule);
  margin-top:8px;
}}
.fc-def {{
  font-size:clamp(20px,5vw,24px); font-weight:700; line-height:1.55;
  margin:0 0 8px; padding:0 2px; color:var(--text);
}}
.fc-def span {{
  background:linear-gradient(transparent 62%, var(--acc-soft) 62%);
  padding:0 5px 2px; border-radius:4px;
}}
.fc-def-center {{ text-align:center; }}

.fc-line {{
  font-size:16px; line-height:1.75; margin:6px 0; padding:0 2px; color:var(--text);
}}
.fc-tag {{
  display:inline-block; font-size:12px; font-weight:700; letter-spacing:.05em;
  color:var(--acc); border:1px solid var(--line); border-radius:6px;
  padding:1px 7px; line-height:20px; margin-right:8px; vertical-align:1px;
  background:var(--acc-soft);
}}
.fc-passage {{
  font-size:17px; line-height:1.9;
  padding:6px 6px 10px; color:var(--text);
}}

/* 專家模式文內批改標記 */
.ex-ok {{
  display:inline-block; padding:0 8px; border-radius:6px; line-height:26px;
  background:var(--ok-soft); border:1px solid var(--ok); color:var(--ok); font-weight:700;
}}
.ex-bad {{
  display:inline-block; padding:0 8px; border-radius:6px; line-height:26px;
  background:var(--bad-soft); border:1px solid var(--bad);
}}
.ex-bad s {{ color:var(--bad); opacity:.9; }}
.ex-bad b {{ color:var(--ok); }}

/* 拼字王字母比對高亮 */
.sp-diff {{
  margin:8px 0 12px; padding:10px 14px; border-radius:var(--r-sm);
  border:1px solid var(--bad); background:var(--bad-soft);
  font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:15px; line-height:1.9;
}}
.sp-diff-lbl {{
  display:inline-block; min-width:4.8em; font-family:inherit; font-size:13px;
  color:var(--muted); font-weight:600;
}}
.sp-err {{ background:var(--bad); color:#fff; padding:1px 4px; border-radius:4px; font-weight:700; }}
.sp-fix {{ background:var(--ok); color:var(--acc-btn-text); padding:1px 4px; border-radius:4px; font-weight:700; }}

/* 發音按鈕 */
.vsp-wrap {{ display:flex; gap:8px; align-items:center; margin:10px 0 4px; flex-wrap:wrap; }}
.vsp-btn {{
  background:var(--card-inset); color:var(--text);
  border:1px solid var(--line-subtle); border-radius:var(--r-sm);
  padding:5px 12px; font-size:13px; font-weight:600; letter-spacing:.03em;
  cursor:pointer; transition:all .14s;
  font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
}}
.vsp-btn:hover {{ border-color:var(--acc); color:var(--acc); background:var(--acc-soft); }}
.vsp-btn:active {{ transform:translateY(1px); }}

/* ---------- 拼字提示：科技字母格 ---------- */
.fc-hint {{ display:flex; flex-wrap:wrap; justify-content:center; gap:7px; margin:16px 0 18px; }}
.slot {{
  width:clamp(22px,6.5vw,30px); height:clamp(30px,8vw,38px);
  border:1px solid var(--line-subtle); border-bottom:3px solid var(--acc);
  border-radius:6px; background:var(--card-inset);
}}
.slot-gap {{ width:14px; }}

/* ---------- 口說王（先聽示範 ＋ 說完馬上評分） ---------- */
.spk-root {{ margin-top:6px; }}
.spk-stats {{
  display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:8px;
  padding:8px 13px; margin-bottom:12px; border-radius:var(--r-sm);
  border:1px solid var(--line-subtle); background:var(--card-inset);
  font-size:13px; letter-spacing:.02em; color:var(--muted);
  font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
}}
.spk-stats-items {{ display:flex; flex-wrap:wrap; gap:12px; align-items:center; }}
.spk-stats b {{ color:var(--acc); font-weight:700; }}
.spk-stats-reset {{
  background:transparent; color:var(--muted); border:1px solid var(--line-subtle); border-radius:6px;
  padding:2px 9px; font-size:12px; cursor:pointer;
}}
.spk-stats-reset:hover {{ border-color:var(--acc); color:var(--acc); }}

.spk-target-sent {{
  font-size:clamp(20px,5.2vw,26px); font-weight:700; line-height:1.68;
  padding:10px 6px 8px; letter-spacing:.01em; word-break:break-word; color:var(--text);
}}
.spk-kw {{
  background:linear-gradient(transparent 58%, var(--acc-soft) 58%);
  border-bottom:2px solid var(--acc);
  padding:0 4px 1px; border-radius:4px;
}}
.spk-phonetic {{
  font-size:15px; color:var(--muted); font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  margin-top:2px; letter-spacing:.02em;
}}

.spk-status {{
  display:flex; align-items:center; gap:9px;
  padding:10px 14px; margin:12px 0 10px; border-radius:var(--r-sm);
  border:1px solid var(--line-subtle); background:var(--card-inset);
  font-size:14px; font-weight:600; line-height:1.45; color:var(--text);
  transition:border-color .15s, background .15s;
}}
.spk-status.is-speaking {{ border-color:var(--acc); background:var(--acc-soft); color:var(--acc); }}
.spk-status.is-listening {{ border-color:var(--bad); background:var(--bad-soft); color:var(--bad); }}
.spk-status.is-done {{ border-color:var(--ok); background:var(--ok-soft); color:var(--ok); }}
.spk-status.is-warn {{ border-color:var(--warn); background:var(--warn-soft); color:var(--warn); }}

.spk-dot {{
  width:9px; height:9px; border-radius:50%; background:currentColor; flex-shrink:0;
}}
.spk-status.is-listening .spk-dot,
.spk-status.is-speaking .spk-dot {{
  animation:spk-pulse 1.1s ease-in-out infinite;
}}
@keyframes spk-pulse {{
  0%, 100% {{ transform:scale(1); opacity:1; }}
  50% {{ transform:scale(1.55); opacity:.4; }}
}}

.spk-controls {{
  display:flex; flex-wrap:wrap; gap:8px; align-items:center; margin:10px 0 6px;
}}
.spk-btn {{
  display:inline-flex; align-items:center; justify-content:center; gap:6px;
  min-height:46px; padding:8px 15px; border-radius:var(--r-sm);
  border:1px solid var(--line-subtle); background:var(--card-inset); color:var(--text);
  font-size:15px; font-weight:700; letter-spacing:.03em; cursor:pointer;
  transition:all .14s; flex:1 1 auto;
}}
.spk-btn:hover {{ border-color:var(--acc); color:var(--acc); background:var(--acc-soft); }}
.spk-btn:active {{ transform:translateY(1px); }}
.spk-btn-primary {{
  background:var(--acc); border:1px solid var(--acc); color:var(--acc-btn-text);
  box-shadow:var(--btn-glow); flex:1.6 1 210px;
}}
.spk-btn-primary:hover {{ background:var(--acc-hover); border-color:var(--acc-hover); color:var(--acc-btn-text); }}
.spk-btn-mic {{
  border:1.5px solid var(--ok); color:var(--ok); background:var(--ok-soft);
  flex:1.3 1 170px;
}}
.spk-btn-mic:hover {{ background:var(--ok); color:var(--acc-btn-text); }}
.spk-btn-mic.listening {{
  border:2px solid var(--bad); background:var(--bad); color:#fff;
  box-shadow:0 0 0 4px var(--bad-soft);
}}
.spk-btn-mic.listening:hover {{ opacity:.92; color:#fff; }}

.spk-interim {{
  display:none; margin:10px 0 4px; padding:10px 14px; border-radius:var(--r-sm);
  border:1px solid var(--bad); background:var(--bad-soft);
  font-size:16px; line-height:1.55; color:var(--text);
}}
.spk-interim.show {{ display:block; }}
.spk-interim-lbl {{ font-size:12px; font-weight:700; color:var(--bad); letter-spacing:.05em; margin-bottom:2px; }}

.spk-result {{
  display:none; margin-top:14px; padding:14px 16px; border-radius:var(--r);
  border:1px solid var(--line); background:var(--card-inset);
}}
.spk-result.show {{ display:block; animation:spk-fade .22s ease-out; }}
@keyframes spk-fade {{ from {{ opacity:0; transform:translateY(4px); }} to {{ opacity:1; transform:none; }} }}

.spk-score-head {{
  display:flex; align-items:center; gap:14px; flex-wrap:wrap;
  padding-bottom:12px; border-bottom:1px solid var(--line-subtle); margin-bottom:12px;
}}
.spk-stamp {{
  min-width:86px; padding:8px 12px; text-align:center; border-radius:var(--r-sm);
  font-weight:800; line-height:1.15; flex-shrink:0;
  font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
}}
.spk-stamp-num {{ font-size:28px; letter-spacing:-.02em; }}
.spk-stamp-unit {{ font-size:12px; opacity:.85; }}
.spk-stamp.grade-high {{ border:1.5px solid var(--ok); background:var(--ok-soft); color:var(--ok); }}
.spk-stamp.grade-mid {{ border:1.5px solid var(--acc); background:var(--acc-soft); color:var(--acc); }}
.spk-stamp.grade-warn {{ border:1.5px solid var(--warn); background:var(--warn-soft); color:var(--warn); }}
.spk-stamp.grade-low {{ border:1.5px solid var(--bad); background:var(--bad-soft); color:var(--bad); }}

.spk-grade-info {{ flex:1; min-width:180px; }}
.spk-grade-title {{ font-size:18px; font-weight:700; line-height:1.35; color:var(--text); }}
.spk-grade-stars {{ font-size:15px; letter-spacing:2px; margin:2px 0; color:var(--acc); }}
.spk-grade-msg {{ font-size:14px; color:var(--muted); }}

.spk-diff-wrap {{ margin:6px 0 10px; }}
.spk-diff-hint {{ font-size:12px; color:var(--muted); margin-bottom:6px; }}
.spk-chips {{ display:flex; flex-wrap:wrap; gap:6px; align-items:center; }}
.spk-chip {{
  display:inline-flex; flex-direction:column; align-items:center;
  padding:4px 10px; border-radius:6px; font-size:16px; font-weight:700;
  cursor:pointer; transition:transform .1s, opacity .1s; background:transparent; color:inherit;
}}
.spk-chip:hover {{ transform:translateY(-1px); }}
.spk-chip:active {{ transform:translateY(0); }}
.spk-chip.w-ok {{ border:1px solid var(--ok); background:var(--ok-soft); color:var(--ok); }}
.spk-chip.w-near {{ border:1px solid var(--warn); background:var(--warn-soft); color:var(--warn); }}
.spk-chip.w-miss {{ border:1px solid var(--bad); background:var(--bad-soft); color:var(--bad); }}
.spk-chip-sub {{ font-size:11px; font-weight:600; opacity:.85; line-height:1.2; margin-top:1px; }}

.spk-heard {{
  margin-top:8px; padding:8px 11px; border-radius:6px;
  border:1px solid var(--line-subtle); background:var(--card-inset);
  font-size:14px; line-height:1.5; color:var(--text);
}}
.spk-heard-lbl {{ font-weight:700; color:var(--muted); margin-right:6px; }}
.spk-unsupported {{
  margin-top:10px; padding:10px 13px; border-radius:var(--r-sm);
  border:1px solid var(--warn); background:var(--warn-soft); color:var(--text);
  font-size:14px; line-height:1.55;
}}

/* 隱藏 Streamlit Cloud 右下角徽章與頭像 */
[class*="viewerBadge"], [class*="_profileContainer_"], [class*="_profilePreview"],
[data-testid="appCreatorAvatar"], [data-testid="manage-app-button"], .stDeployButton {{ display:none !important; }}

/* ---------- 手機與觸控 ---------- */
@media (max-width:640px) {{
  .block-container, [data-testid="stMainBlockContainer"] {{ padding:2.6rem .8rem 1rem !important; }}
  [data-testid="stVerticalBlock"] {{ gap:.75rem !important; }}
  [data-testid="stVerticalBlockBorderWrapper"] {{ padding:16px !important; }}
  [data-testid="stMetric"] {{ padding:8px 12px !important; }}
  .st-key-menu_sel button {{ padding:0 12px !important; font-size:14px !important; }}
  .st-key-btn_know button, .st-key-btn_forget button {{ font-size:15px !important; }}
  .st-key-app_hdr h1 {{ font-size:20px !important; }}
  .st-key-btn_eye_toggle button, .st-key-btn_lang_toggle button {{ font-size:12px !important; padding:0 7px !important; min-height:34px !important; }}
  .spk-btn {{ font-size:14px; padding:8px 11px; }}
}}
@media (min-width:900px) {{ .stApp {{ font-size:17px; }} .fc-line {{ font-size:17px; }} }}
@media (pointer:coarse) {{ [data-baseweb="select"] > div, .stTextInput input {{ min-height:44px; }} }}
@media (prefers-reduced-motion:reduce) {{ * {{ transition:none !important; }} }}
</style>
""", unsafe_allow_html=True)


def render_app_header(title_zh="📚 我愛背單字", title_en="📚 Vocab Master"):
    """頁面標題列 ＋ 護眼模式切換 ＋ 英文／中文介面切換按鈕。"""
    with st.container(key="app_hdr"):
        h1, h2, h3 = st.columns([2.8, 1.15, 0.95])
        h1.title(tr(title_zh, title_en))
        eye_on = bool(st.session_state.get("eye_care_mode", False))
        lbl = tr("⚡ 標準霓虹", "⚡ Cyber") if eye_on else tr("🌿 護眼模式", "🌿 Eye Care")
        tip = (
            tr("目前已開啟護眼暖暗色，點此切回深色霓虹科技風", "Eye Care is ON. Click to switch back to Dark Cyber mode.")
            if eye_on else
            tr("切換為低藍光暖炭灰＋琥珀金護眼模式", "Switch to low-blue-light warm dark Eye Care mode.")
        )
        if h2.button(lbl, key="btn_eye_toggle", **W_BTN, help=tip):
            nxt = not eye_on
            st.session_state["eye_care_mode"] = nxt
            try:
                if nxt:
                    st.query_params["eye"] = "1"
                else:
                    st.query_params.pop("eye", None)
            except Exception:
                pass
            st.rerun()

        lang_lbl = "🌐 中文" if IS_EN else "🌐 EN"
        lang_tip = "切換介面回繁體中文" if IS_EN else "Switch interface to English"
        if h3.button(lang_lbl, key="btn_lang_toggle", **W_BTN, help=lang_tip):
            nxt_lang = "zh" if IS_EN else "en"
            st.session_state["ui_lang"] = nxt_lang
            try:
                if nxt_lang == "en":
                    st.query_params["lang"] = "en"
                else:
                    st.query_params.pop("lang", None)
            except Exception:
                pass
            st.rerun()


# ---------------------------------------------------------------------
# 常數設定
# ---------------------------------------------------------------------
STUDENT_MENUS = ["背誦單字", "我是拼字王", "口說王"]
ADMIN_MENUS = ["背誦單字", "我是拼字王", "口說王", "新增單字", "字彙管理", "文章管理", "學生管理"]
LEVELS = ["國中部", "高中部", "TOEIC"]
SHORT_LABEL = {"我是拼字王": "拼字王"}
LABEL_EN = {
    "背誦單字": "Flashcards",
    "我是拼字王": "Spelling",
    "口說王": "Speaking",
    "新增單字": "Add Words",
    "字彙管理": "Vocab",
    "文章管理": "Passages",
    "學生管理": "Students",
    "國中部": "Junior High",
    "高中部": "Senior High",
    "TOEIC": "TOEIC",
    "不熟的優先": "Needs Review",
    "隨機": "Random",
    "依編號順序": "In Order",
    "標準模式 (中文提示 + 發音)": "Standard (Audio + Hint)",
    "進階挑戰模式 (聽英文解釋拼單字)": "Advanced (English Def.)",
    "專家模式 (文意選填／克漏字)": "Expert (Cloze Passage)",
    "單字跟讀": "Words",
    "例句跟讀": "Sentences",
    "自由練習": "Free Practice",
    "US 美式": "US",
    "GB 英式": "UK",
    "AU 澳洲": "AU",
    "全部單字": "All Words",
    "全部單元": "All Units",
    "全部": "All",
    "（選擇）": "(Select)",
}
SEM_EN = {
    "國一上": "J1-1", "國一下": "J1-2", "國二上": "J2-1", "國二下": "J2-2", "國三上": "J3-1", "國三下": "J3-2",
    "高一上": "S1-1", "高一下": "S1-2", "高二上": "S2-1", "高二下": "S2-2", "高三上": "S3-1", "高三下": "S3-2",
    "旅館篇": "Hotel", "旅遊篇": "Travel", "交通篇": "Transport", "公司篇": "Office", "醫療篇": "Medical",
}


def lbl_opt(v):
    """將內部標準選項值轉為目前語言的顯示標籤（不影響雲端與 session key）。"""
    if IS_EN:
        return LABEL_EN.get(v, v)
    return SHORT_LABEL.get(v, v)


FLASH_ORDERS = ["不熟的優先", "隨機", "依編號順序"]
GAME_MODES = ["標準模式 (中文提示 + 發音)", "進階挑戰模式 (聽英文解釋拼單字)", "專家模式 (文意選填／克漏字)"]
SPEAK_MODES = ["單字跟讀", "例句跟讀", "自由練習"]
SPEAK_ACCENTS = ["US 美式", "GB 英式", "AU 澳洲"]
SPEAK_ACCENT_LANG = {"US 美式": "en-US", "GB 英式": "en-GB", "AU 澳洲": "en-AU"}

ALL_SEM = "全部單字"
ALL_UNIT = "全部單元"

def _cn_num(n):
    d = ["", "一", "二", "三", "四", "五", "六", "七", "八", "九"]
    if n < 10:
        return d[n]
    tens, ones = divmod(n, 10)
    return ("" if tens == 1 else d[tens]) + "十" + d[ones]


MAX_LESSONS = 50  # 預留充裕課數空間（目前高中部最高 34 課、TOEIC 最高 19 課）
CN_NUMS = [_cn_num(i) for i in range(1, MAX_LESSONS + 1)]
LESSONS = [f"第{c}課" for c in CN_NUMS]
LESSON_NO = {name: i + 1 for i, name in enumerate(LESSONS)}

HEADERS = ['id', 'word', 'phonetic', 'part_of_speech', 'definition',
           'advanced_sentence', 'basic_sentence', 'collocations', 'unit_tag', 'srs_stage']
EDIT_COLS = ['word', 'part_of_speech', 'definition',
             'advanced_sentence', 'basic_sentence', 'collocations']
PAGE_SIZE = 100

SEM_ORDER = [
    "國一上", "國一下", "國二上", "國二下", "國三上", "國三下",
    "高一上", "高一下", "高二上", "高二下", "高三上", "高三下",
    "旅館篇", "旅遊篇", "交通篇", "公司篇", "醫療篇",
]

# 雲端個人進度分頁設定：每位暱稱獨立一列，互不覆蓋、跨手機／電腦自動同步（A:E 進度與熟練度，F 欄存 4 碼 PIN 雜湊）
USER_SHEET_NAME = "使用者進度"
USER_HEADERS = ["nickname", "progress_json"] + [f"srs_{lv}" for lv in LEVELS] + ["pin_hash"]
NICK_LS_KEY = "vocab_app_nick_v1"
TOKEN_LS_KEY = "vocab_app_tok_v2"
TOKEN_BOOT_KEY = "vocab_app_tok_boot_v2"
AUTO_SYNC_EVERY = 3

# ---------------------------------------------------------------------
# 輕量發音 ＋ 背誦單字鍵盤快捷鍵（只在瀏覽器安裝一次，不重複綁定）
# ---------------------------------------------------------------------
SPEECH_INIT_HTML = """
<script>
(function () {
  var p = window.parent;
  if (!p || p.__vspVer === 2) return;
  try {
    p.__vspVer = 2;
    var s = p.document.createElement('script');
    s.textContent = '(' + function () {
      if (!window.__vspClickBound) {
        window.__vspClickBound = true;
        document.addEventListener('click', function (e) {
          var b = e.target && e.target.closest ? e.target.closest('.vsp-btn') : null;
          if (!b) return;
          var t = b.getAttribute('data-t');
          if (!t) return;
          speechSynthesis.cancel();
          var u = new SpeechSynthesisUtterance(t);
          u.lang = b.getAttribute('data-l') || 'en-US';
          u.rate = 0.9;
          speechSynthesis.speak(u);
        }, true);
      }
      if (!window.__vspKeyBound) {
        window.__vspKeyBound = true;
        document.addEventListener('keydown', function (e) {
          if (e.metaKey || e.ctrlKey || e.altKey) return;
          var el = document.activeElement;
          if (el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT' || el.isContentEditable)) return;
          var sel = null;
          if (e.code === 'Space') sel = '.st-key-btn_reveal button';
          else if (e.key === '1') sel = '.st-key-btn_forget button';
          else if (e.key === '2') sel = '.st-key-btn_know button';
          else if (e.key === 'ArrowLeft') sel = '.st-key-btn_prev button';
          else if (e.key === 'ArrowRight') sel = '.st-key-btn_next button';
          else if (e.key === 'r' || e.key === 'R') sel = '.vsp-btn';
          if (!sel) return;
          var target = document.querySelector(sel);
          if (target) {
            e.preventDefault();
            target.click();
          }
        });
      }
    }.toString() + ')();';
    p.document.head.appendChild(s);
  } catch (err) {
    p.__vspVer = 0;
  }
})();
</script>
"""


def speech_init():
    components.html(SPEECH_INIT_HTML, height=0)


def speech_buttons(text, justify="flex-start"):
    t = html.escape(str(text), quote=True)
    st.markdown(
        f'<div class="vsp-wrap" style="justify-content:{justify}">'
        f'<button type="button" class="vsp-btn" data-t="{t}" data-l="en-US">{tr("US 美式", "US")}</button>'
        f'<button type="button" class="vsp-btn" data-t="{t}" data-l="en-GB">{tr("GB 英式", "UK")}</button>'
        f'<button type="button" class="vsp-btn" data-t="{t}" data-l="en-AU">{tr("AU 澳洲", "AU")}</button>'
        f'</div>',
        unsafe_allow_html=True
    )


# ---------------------------------------------------------------------
# 口說王：示範朗讀（先念一次）＋ 瀏覽器即時語音辨識與評分引擎
# ---------------------------------------------------------------------
SPEAKING_CLIENT_JS = r"""
(function () {
  var VER = 4;
  var MAX_LISTEN_SEC = 60;
  if (window.__vspkVer === VER) return;
  if (typeof window.__vspkTeardown === "function") {
    try { window.__vspkTeardown(); } catch (e) {}
  }
  window.__vspkVer = VER;

  var SR = window.SpeechRecognition || window.webkitSpeechRecognition || null;
  var state = window.__vspkState = {
    rec: null,
    listening: false,
    speaking: false,
    recSeq: 0,
    speakSeq: 0,
    speakTimer: null,
    autoWatchdog: null,
    comboTimer: null,
    startDelayTimer: null,
    listenTimer: null,
    listenTick: null,
    restartTimer: null,
    finishListening: null,
    lastCardId: "",
    lastAutoId: "",
    audioCtx: null,
    obs: null
  };

  function isEn(root) {
    var r = root || document.getElementById("spk-root");
    return !!(r && r.getAttribute("data-ui-lang") === "en");
  }

  function L(root, zh, en) {
    return isEn(root) ? en : zh;
  }

  function escHtml(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function playChime(kind) {
    try {
      var AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      if (!state.audioCtx) state.audioCtx = new AC();
      var ctx = state.audioCtx;
      if (ctx.state === "suspended") ctx.resume();
      var now = ctx.currentTime;
      var notes = kind === "good" ? [523.25, 659.25, 783.99] : [740];
      notes.forEach(function (freq, idx) {
        var osc = ctx.createOscillator();
        var gain = ctx.createGain();
        osc.type = "sine";
        osc.frequency.setValueAtTime(freq, now + idx * 0.08);
        gain.gain.setValueAtTime(0.001, now + idx * 0.08);
        gain.gain.exponentialRampToValueAtTime(0.075, now + idx * 0.08 + 0.012);
        gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.08 + 0.09);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(now + idx * 0.08);
        osc.stop(now + idx * 0.08 + 0.1);
      });
    } catch (e) {}
  }

  function pickVoice(lang) {
    try {
      var voices = speechSynthesis.getVoices() || [];
      if (!voices.length) return null;
      var want = String(lang || "en-US").toLowerCase();
      var prefix = want.split("-")[0];
      var exact = voices.filter(function (v) { return (v.lang || "").toLowerCase() === want; });
      var pool = exact.length ? exact : voices.filter(function (v) {
        return (v.lang || "").toLowerCase().indexOf(prefix) === 0;
      });
      if (!pool.length) return null;
      var score = function (v) {
        var n = (v.name || "").toLowerCase();
        var s = 0;
        if (n.indexOf("natural") >= 0 || n.indexOf("neural") >= 0) s += 5;
        if (n.indexOf("google") >= 0) s += 4;
        if (n.indexOf("samantha") >= 0 || n.indexOf("daniel") >= 0 || n.indexOf("karen") >= 0 || n.indexOf("aria") >= 0 || n.indexOf("jenny") >= 0) s += 3;
        if (v.localService) s += 1;
        return s;
      };
      pool.sort(function (a, b) { return score(b) - score(a); });
      return pool[0];
    } catch (e) {
      return null;
    }
  }

  function clearTimers() {
    if (state.speakTimer) { clearTimeout(state.speakTimer); state.speakTimer = null; }
    if (state.autoWatchdog) { clearTimeout(state.autoWatchdog); state.autoWatchdog = null; }
    if (state.comboTimer) { clearTimeout(state.comboTimer); state.comboTimer = null; }
    if (state.startDelayTimer) { clearTimeout(state.startDelayTimer); state.startDelayTimer = null; }
    if (state.listenTimer) { clearTimeout(state.listenTimer); state.listenTimer = null; }
    if (state.listenTick) { clearInterval(state.listenTick); state.listenTick = null; }
    if (state.restartTimer) { clearTimeout(state.restartTimer); state.restartTimer = null; }
  }

  function setMicBtnUI(root, listening, remainSec) {
    if (!root) return;
    var btn = root.querySelector('[data-spk-act="mic"]');
    if (!btn) return;
    if (listening) {
      btn.classList.add("listening");
      var secTxt = typeof remainSec === "number" ? " (" + remainSec + "s)" : "";
      btn.textContent = L(root, "⏹️ 說完了，馬上評分", "⏹️ Done — Score Now") + secTxt;
    } else {
      btn.classList.remove("listening");
      btn.textContent = L(root, "🎙️ 直接開念", "🎙️ Speak Now");
    }
  }

  function setStatus(root, cls, msg) {
    if (!root) return;
    var el = root.querySelector(".spk-status");
    if (!el) return;
    el.className = "spk-status" + (cls ? " " + cls : "");
    el.innerHTML = '<span class="spk-dot"></span><span>' + escHtml(msg) + '</span>';
  }

  function setInterim(root, show, text) {
    if (!root) return;
    var box = root.querySelector(".spk-interim");
    if (!box) return;
    if (!show) {
      box.classList.remove("show");
      return;
    }
    box.classList.add("show");
    var txtEl = box.querySelector(".spk-interim-text");
    if (txtEl) txtEl.textContent = text || L(root, "請開始大聲念出來…", "Speak clearly now…");
  }

  function clearResult(root) {
    if (!root) return;
    var box = root.querySelector(".spk-result");
    if (!box) return;
    box.classList.remove("show");
    box.innerHTML = "";
    box.removeAttribute("data-scored-cid");
  }

  function abortAll(alsoClearResult) {
    clearTimers();
    state.speakSeq++;
    state.recSeq++;
    state.speaking = false;
    state.finishListening = null;
    var hadRec = !!state.rec;
    try { speechSynthesis.cancel(); } catch (e) {}
    if (state.rec) {
      var oldRec = state.rec;
      state.rec = null;
      try { oldRec.onstart = oldRec.onresult = oldRec.onerror = oldRec.onend = null; } catch (e) {}
      try { oldRec.abort(); } catch (e) {}
    }
    state.listening = false;
    var root = document.getElementById("spk-root");
    setMicBtnUI(root, false);
    setInterim(root, false, "");
    if (alsoClearResult) clearResult(root);
    return hadRec;
  }

  // ---------- 英文正規化與即時發音評分演算法 ----------
  var CONTRACTIONS = {
    "i'm": "i am", "you're": "you are", "we're": "we are", "they're": "they are",
    "he's": "he is", "she's": "she is", "it's": "it is", "that's": "that is",
    "there's": "there is", "here's": "here is", "what's": "what is", "who's": "who is",
    "where's": "where is", "let's": "let us",
    "don't": "do not", "doesn't": "does not", "didn't": "did not",
    "can't": "cannot", "cannot": "can not", "won't": "will not",
    "wouldn't": "would not", "couldn't": "could not", "shouldn't": "should not",
    "isn't": "is not", "aren't": "are not", "wasn't": "was not", "weren't": "were not",
    "haven't": "have not", "hasn't": "has not", "hadn't": "had not",
    "i've": "i have", "you've": "you have", "we've": "we have", "they've": "they have",
    "i'll": "i will", "you'll": "you will", "he'll": "he will", "she'll": "she will",
    "we'll": "we will", "they'll": "they will", "it'll": "it will",
    "i'd": "i would", "you'd": "you would", "he'd": "he would", "she'd": "she would",
    "we'd": "we would", "they'd": "they would", "mustn't": "must not", "needn't": "need not"
  };

  var UK_TO_US = {
    "colour": "color", "colours": "colors", "favourite": "favorite", "favourites": "favorites",
    "favour": "favor", "centre": "center", "centres": "centers", "theatre": "theater",
    "travelling": "traveling", "travelled": "traveled", "traveller": "traveler",
    "organise": "organize", "organised": "organized", "realise": "realize", "realised": "realized",
    "apologise": "apologize", "recognise": "recognize", "defence": "defense", "licence": "license",
    "practise": "practice", "programme": "program", "cheque": "check", "grey": "gray",
    "behaviour": "behavior", "neighbour": "neighbor", "humour": "humor", "honour": "honor",
    "labour": "labor", "flavour": "flavor", "harbour": "harbor", "rumour": "rumor",
    "catalogue": "catalog", "dialogue": "dialog", "analyse": "analyze", "fulfil": "fulfill",
    "jewellery": "jewelry", "aeroplane": "airplane", "maths": "math", "tyre": "tire"
  };

  var NUM_MAP = {
    "0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five",
    "6": "six", "7": "seven", "8": "eight", "9": "nine", "10": "ten",
    "11": "eleven", "12": "twelve", "13": "thirteen", "14": "fourteen", "15": "fifteen",
    "16": "sixteen", "17": "seventeen", "18": "eighteen", "19": "nineteen", "20": "twenty",
    "30": "thirty", "40": "forty", "50": "fifty", "60": "sixty", "70": "seventy",
    "80": "eighty", "90": "ninety", "100": "hundred", "1000": "thousand",
    "1st": "first", "2nd": "second", "3rd": "third", "4th": "fourth", "5th": "fifth"
  };

  var HOMOPHONE_GROUPS = [
    ["right", "write", "rite"], ["see", "sea"], ["hear", "here"], ["know", "no"],
    ["new", "knew"], ["pair", "pear", "pare"], ["peace", "piece"], ["plain", "plane"],
    ["son", "sun"], ["tail", "tale"], ["wait", "weight"], ["weak", "week"],
    ["wear", "where"], ["weather", "whether"], ["whole", "hole"], ["wood", "would"],
    ["flour", "flower"], ["bare", "bear"], ["break", "brake"], ["buy", "by", "bye"],
    ["cell", "sell"], ["cent", "sent", "scent"], ["dear", "deer"], ["die", "dye"],
    ["fair", "fare"], ["feat", "feet"], ["for", "four", "fore"], ["heal", "heel"],
    ["hour", "our"], ["knight", "night"], ["knot", "not"], ["mail", "male"],
    ["main", "mane"], ["meat", "meet"], ["one", "won"], ["pale", "pail"],
    ["passed", "past"], ["pray", "prey"], ["rain", "reign", "rein"], ["read", "red"],
    ["road", "rode"], ["role", "roll"], ["root", "route"], ["sail", "sale"],
    ["scene", "seen"], ["sight", "site", "cite"], ["some", "sum"], ["stair", "stare"],
    ["steal", "steel"], ["sweet", "suite"], ["their", "there"], ["threw", "through"],
    ["to", "too", "two"], ["toe", "tow"], ["vain", "vein", "vane"], ["waist", "waste"],
    ["way", "weigh"], ["which", "witch"], ["aloud", "allowed"], ["blew", "blue"],
    ["board", "bored"], ["cite", "site", "sight"], ["coarse", "course"], ["desert", "dessert"],
    ["eye", "i"], ["flu", "flew"], ["grate", "great"], ["groan", "grown"],
    ["guessed", "guest"], ["hair", "hare"], ["hall", "haul"], ["higher", "hire"],
    ["idle", "idol"], ["loan", "lone"], ["made", "maid"], ["minor", "miner"],
    ["morning", "mourning"], ["none", "nun"], ["patience", "patients"], ["principal", "principle"],
    ["profit", "prophet"], ["raise", "rays"], ["ring", "wring"], ["sew", "so", "sow"],
    ["sole", "soul"], ["stationary", "stationery"], ["tide", "tied"], ["warn", "worn"]
  ];
  var HOMOPHONE_ID = {};
  HOMOPHONE_GROUPS.forEach(function (grp, idx) {
    grp.forEach(function (w) { HOMOPHONE_ID[w] = idx + 1; });
  });

  function normalizeTextToTokens(raw) {
    var s = String(raw || "")
      .toLowerCase()
      .replace(/[\u2018\u2019\u02BC]/g, "'")
      .replace(/[\u2013\u2014\-/]/g, " ")
      .replace(/[^a-z0-9'\s]/g, " ")
      .replace(/\s+/g, " ")
      .trim();
    if (!s) return [];
    var rawWords = s.split(" ");
    var out = [];
    rawWords.forEach(function (w) {
      w = w.replace(/^'+|'+$/g, "");
      if (!w) return;
      if (CONTRACTIONS[w]) {
        CONTRACTIONS[w].split(" ").forEach(function (p) { out.push(p); });
        return;
      }
      w = w.replace(/'s$/, "");
      w = w.replace(/'/g, "");
      if (!w) return;
      if (NUM_MAP[w]) { out.push(NUM_MAP[w]); return; }
      if (UK_TO_US[w]) { out.push(UK_TO_US[w]); return; }
      out.push(w);
    });
    return out;
  }

  function displayWordsFromTarget(raw) {
    var parts = String(raw || "").trim().split(/\s+/).filter(Boolean);
    var out = [];
    parts.forEach(function (tok) {
      var norm = normalizeTextToTokens(tok);
      if (!norm.length) return;
      if (norm.length === 1) {
        out.push({ display: tok, clean: norm[0] });
      } else {
        norm.forEach(function (n, idx) {
          out.push({ display: idx === 0 ? tok : n, clean: n });
        });
      }
    });
    return out;
  }

  function phonKey(w) {
    var s = String(w || "").toLowerCase().replace(/[^a-z]/g, "");
    if (!s) return "";
    s = s
      .replace(/^kn/, "n")
      .replace(/^wr/, "r")
      .replace(/^wh/, "w")
      .replace(/^ps/, "s")
      .replace(/tion|sion/g, "shn")
      .replace(/ough/g, "o")
      .replace(/igh/g, "i")
      .replace(/ph/g, "f")
      .replace(/ck/g, "k")
      .replace(/tch/g, "ch")
      .replace(/qu/g, "kw")
      .replace(/c([eiy])/g, "s$1")
      .replace(/c/g, "k")
      .replace(/x/g, "ks")
      .replace(/ee|ea/g, "i")
      .replace(/oo/g, "u")
      .replace(/ow|ou/g, "au")
      .replace(/mb$/, "m")
      .replace(/e$/, "")
      .replace(/(.)\1+/g, "$1");
    return s || w;
  }

  function levDist(a, b) {
    var m = a.length, n = b.length;
    if (!m) return n;
    if (!n) return m;
    var prev = new Array(n + 1);
    var curr = new Array(n + 1);
    for (var j = 0; j <= n; j++) prev[j] = j;
    for (var i = 1; i <= m; i++) {
      curr[0] = i;
      for (var j2 = 1; j2 <= n; j2++) {
        var cost = a[i - 1] === b[j2 - 1] ? 0 : 1;
        curr[j2] = Math.min(prev[j2] + 1, curr[j2 - 1] + 1, prev[j2 - 1] + cost);
      }
      var tmp = prev; prev = curr; curr = tmp;
    }
    return prev[n];
  }

  function levSim(a, b) {
    if (a === b) return 1;
    var mx = Math.max(a.length, b.length);
    if (!mx) return 1;
    return Math.max(0, 1 - levDist(a, b) / mx);
  }

  function wordSim(a, b) {
    if (!a || !b) return 0;
    if (a === b) return 1;
    if (HOMOPHONE_ID[a] && HOMOPHONE_ID[a] === HOMOPHONE_ID[b]) return 1;
    var cs = levSim(a, b);
    var ps = levSim(phonKey(a), phonKey(b));
    return 0.6 * cs + 0.4 * ps;
  }

  function alignAndScoreOne(targetText, spokenText, confidence, altIndex) {
    var tItems = displayWordsFromTarget(targetText);
    var sTokens = normalizeTextToTokens(spokenText);
    if (!tItems.length) {
      return { score: 0, items: [], spoken: spokenText, exact: false };
    }
    if (!sTokens.length) {
      return {
        score: 0,
        items: tItems.map(function (t) { return { display: t.display, clean: t.clean, status: "miss", heard: "", sim: 0 }; }),
        spoken: spokenText,
        exact: false
      };
    }

    // 單字模式特化：若說出的片語中剛好包含完全一致的目標字（且不超過 2 字），給予合理評分
    if (tItems.length === 1) {
      var tw = tItems[0].clean;
      var bestSim = 0, bestTok = sTokens[0];
      sTokens.forEach(function (st) {
        var sm = wordSim(tw, st);
        if (sm > bestSim) { bestSim = sm; bestTok = st; }
      });
      // 若整串拼起來更像（例如複合字 "ice cream" vs "icecream"）
      var joinedSpoken = sTokens.join("");
      var joinedSim = wordSim(tw, joinedSpoken);
      if (joinedSim > bestSim) { bestSim = joinedSim; bestTok = joinedSpoken; }

      var extraPen = Math.max(0, sTokens.length - 1) * 8;
      var score, status;
      if (bestSim >= 0.999) {
        var c = confidence > 0 ? Math.min(1, confidence) : 0.9;
        var base = altIndex === 0 ? Math.round(90 + 10 * c) : Math.max(90, Math.round(88 + 10 * c));
        score = Math.max(70, Math.min(100, base - extraPen));
        status = "ok";
      } else if (bestSim >= 0.62) {
        score = Math.max(0, Math.min(92, Math.round(bestSim * 92) - extraPen));
        status = "near";
      } else {
        score = Math.max(0, Math.min(58, Math.round(bestSim * 85) - extraPen));
        status = "miss";
      }
      return {
        score: score,
        items: [{ display: tItems[0].display, clean: tw, status: status, heard: bestTok, sim: bestSim }],
        spoken: spokenText,
        exact: status === "ok" && extraPen === 0
      };
    }

    // 多字／句子模式：Needleman-Wunsch 動態規劃對齊
    var m = tItems.length, n = sTokens.length;
    var dp = [], bt = [];
    var GAP = -0.7;
    for (var i = 0; i <= m; i++) {
      dp[i] = new Array(n + 1);
      bt[i] = new Array(n + 1);
      dp[i][0] = i * GAP;
      bt[i][0] = 1; // up (miss target word)
    }
    for (var j = 0; j <= n; j++) {
      dp[0][j] = j * GAP;
      bt[0][j] = 2; // left (extra spoken word)
    }
    bt[0][0] = 0;

    for (var i2 = 1; i2 <= m; i2++) {
      for (var j2 = 1; j2 <= n; j2++) {
        var sim = wordSim(tItems[i2 - 1].clean, sTokens[j2 - 1]);
        var matchVal = sim >= 0.999 ? 2.0 : (sim >= 0.65 ? sim * 1.4 : -0.65);
        var d = dp[i2 - 1][j2 - 1] + matchVal;
        var u = dp[i2 - 1][j2] + GAP;
        var l = dp[i2][j2 - 1] + GAP;
        if (d >= u && d >= l) { dp[i2][j2] = d; bt[i2][j2] = 0; }
        else if (u >= l) { dp[i2][j2] = u; bt[i2][j2] = 1; }
        else { dp[i2][j2] = l; bt[i2][j2] = 2; }
      }
    }

    var aligned = [];
    var extraCount = 0;
    var ci = m, cj = n;
    while (ci > 0 || cj > 0) {
      var dir = bt[ci][cj];
      if (ci > 0 && cj > 0 && dir === 0) {
        var sm2 = wordSim(tItems[ci - 1].clean, sTokens[cj - 1]);
        var st2 = sm2 >= 0.999 ? "ok" : (sm2 >= 0.65 ? "near" : "miss");
        aligned.push({
          display: tItems[ci - 1].display,
          clean: tItems[ci - 1].clean,
          status: st2,
          heard: sTokens[cj - 1],
          sim: sm2
        });
        ci--; cj--;
      } else if (ci > 0 && (cj === 0 || dir === 1)) {
        aligned.push({
          display: tItems[ci - 1].display,
          clean: tItems[ci - 1].clean,
          status: "miss",
          heard: "",
          sim: 0
        });
        ci--;
      } else {
        extraCount++;
        cj--;
      }
    }
    aligned.reverse();

    var credit = 0;
    var allOk = true;
    aligned.forEach(function (it) {
      if (it.status === "ok") credit += 1.0;
      else if (it.status === "near") { credit += it.sim * 0.78; allOk = false; }
      else allOk = false;
    });

    var acc = credit / m;
    var score2;
    if (allOk && extraCount <= 1) {
      var c2 = confidence > 0 ? Math.min(1, confidence) : 0.9;
      score2 = Math.round(92 + 8 * c2) - (extraCount === 1 ? 2 : 0);
    } else {
      var extraPen2 = Math.min(12, Math.max(0, extraCount - 1) * 3);
      score2 = Math.round(acc * 100 - extraPen2);
    }
    score2 = Math.max(0, Math.min(100, score2));
    return { score: score2, items: aligned, spoken: spokenText, exact: allOk && extraCount === 0 };
  }

  function evaluateBest(variants, candidates) {
    var best = null;
    variants.forEach(function (v) {
      candidates.forEach(function (cand, idx) {
        var r = alignAndScoreOne(v, cand.transcript, cand.confidence || 0, idx);
        if (!best || r.score > best.score || (r.score === best.score && r.exact && !best.exact)) {
          best = r;
        }
      });
    });
    return best;
  }

  function gradeInfo(score, root) {
    if (score >= 90) return {
      cls: "grade-high",
      title: L(root, "🏆 S 級・發音超標準！", "🏆 Grade S · Spot-on!"),
      stars: 5,
      msg: L(root, "咬字非常清楚自然，可以蓋章過關挑戰下一題囉！", "Crystal clear pronunciation! Tap Passed to move on.")
    };
    if (score >= 80) return {
      cls: "grade-high",
      title: L(root, "🌟 A 級・念得很流暢！", "🌟 Grade A · Very fluent!"),
      stars: 4,
      msg: L(root, "已經達標了！想衝滿分可以再念一次看看。", "Great job! Try once more if you want a perfect 100.")
    };
    if (score >= 65) return {
      cls: "grade-mid",
      title: L(root, "👍 B 級・不錯喔，快完美了！", "👍 Grade B · Almost there!"),
      stars: 3,
      msg: L(root, "點一下下方標記橘色／紅色的字聽發音，再跟讀一次會更棒！", "Tap any orange or red word below to hear it, then try again!")
    };
    if (score >= 45) return {
      cls: "grade-warn",
      title: L(root, "💪 C 級・多聽一次示範再試試", "💪 Grade C · Listen & retry"),
      stars: 2,
      msg: L(root, "先按「🐢 慢速聽」抓清楚重音和音節，再大聲念出來。", "Tap '🐢 Slow' to catch the stress and syllables, then speak clearly.")
    };
    return {
      cls: "grade-low",
      title: L(root, "🎧 再試一次！別害羞大聲念", "🎧 Try again! Speak up clearly"),
      stars: 1,
      msg: L(root, "建議先按「🎧 先聽再念」跟著示範發音慢慢念一次。", "Tap '🎧 Listen & Repeat' and follow the model pronunciation.")
    };
  }

  // ---------- Session 統計（sessionStorage，不耗雲端額度） ----------
  function loadStats(key) {
    try {
      var raw = window.sessionStorage.getItem(key);
      var obj = raw ? JSON.parse(raw) : null;
      if (obj && typeof obj === "object" && obj.cardBest) return obj;
    } catch (e) {}
    return { cardBest: {}, attempts: 0 };
  }

  function saveStats(key, obj) {
    try { window.sessionStorage.setItem(key, JSON.stringify(obj)); } catch (e) {}
  }

  function renderStats(root) {
    if (!root) return;
    var el = root.querySelector(".spk-stats");
    if (!el) return;
    var key = root.getAttribute("data-stats-key") || "vspk_stats";
    var st = loadStats(key);
    var scores = Object.keys(st.cardBest).map(function (k) { return st.cardBest[k]; });
    var count = scores.length;
    var avg = count ? Math.round(scores.reduce(function (a, b) { return a + b; }, 0) / count) : 0;
    var passed = scores.filter(function (s) { return s >= 80; }).length;
    if (isEn(root)) {
      el.innerHTML =
        '<div class="spk-stats-items">' +
          '<span>📊 Practiced <b>' + count + '</b></span>' +
          '<span>Avg <b>' + (count ? avg + ' pts' : '—') + '</b></span>' +
          '<span>Passed(≥80) <b>' + passed + '</b></span>' +
        '</div>' +
        (count ? '<button type="button" class="spk-stats-reset" data-spk-act="reset-stats">Reset</button>' : '');
    } else {
      el.innerHTML =
        '<div class="spk-stats-items">' +
          '<span>📊 本次練習 <b>' + count + '</b> 題</span>' +
          '<span>平均 <b>' + (count ? avg + ' 分' : '—') + '</b></span>' +
          '<span>達標(≥80) <b>' + passed + '</b> 題</span>' +
        '</div>' +
        (count ? '<button type="button" class="spk-stats-reset" data-spk-act="reset-stats">歸零統計</button>' : '');
    }
  }

  function recordScore(root, score) {
    var key = root.getAttribute("data-stats-key") || "vspk_stats";
    var cid = root.getAttribute("data-card-id") || "default";
    var st = loadStats(key);
    st.attempts = (st.attempts || 0) + 1;
    var prev = st.cardBest[cid];
    if (typeof prev !== "number" || score > prev) {
      st.cardBest[cid] = score;
    }
    saveStats(key, st);
    renderStats(root);
  }

  function renderResult(root, res) {
    var box = root.querySelector(".spk-result");
    if (!box) return;
    var g = gradeInfo(res.score, root);
    var starsHtml = "";
    for (var s = 1; s <= 5; s++) {
      starsHtml += s <= g.stars ? "★" : "☆";
    }
    var en = isEn(root);
    var chipsHtml = res.items.map(function (it) {
      var cls = it.status === "ok" ? "w-ok" : (it.status === "near" ? "w-near" : "w-miss");
      var sub = "";
      if (it.status === "near" && it.heard) {
        sub = '<span class="spk-chip-sub">' + (en ? 'heard ' : '聽到 ') + escHtml(it.heard) + '</span>';
      } else if (it.status === "miss") {
        sub = '<span class="spk-chip-sub">' + (en ? 'tap' : '點我聽') + '</span>';
      }
      var speakWord = escHtml(it.display.replace(/[^a-zA-Z0-9'\-]/g, "") || it.clean);
      var tip = en ? "Tap to hear this word" : "點一下聽這個字的發音";
      return '<button type="button" class="spk-chip ' + cls + '" data-spk-word="' + speakWord + '" title="' + tip + '">' +
        '<span>' + escHtml(it.display) + '</span>' + sub + '</button>';
    }).join("");

    box.innerHTML =
      '<div class="spk-score-head">' +
        '<div class="spk-stamp ' + g.cls + '">' +
          '<div class="spk-stamp-num">' + res.score + '</div>' +
          '<div class="spk-stamp-unit">' + (en ? 'pts' : '分') + '</div>' +
        '</div>' +
        '<div class="spk-grade-info">' +
          '<div class="spk-grade-title">' + escHtml(g.title) + '</div>' +
          '<div class="spk-grade-stars">' + starsHtml + '</div>' +
          '<div class="spk-grade-msg">' + escHtml(g.msg) + '</div>' +
        '</div>' +
      '</div>' +
      '<div class="spk-diff-wrap">' +
        '<div class="spk-diff-hint">' + (en
          ? 'Word check (Green = Exact, Orange = Close, Red = Missed — tap any word to hear it):'
          : '逐字檢核（綠＝標準、橘＝接近、紅＝漏念或誤念；點擊任一單字可單獨聽發音）：') + '</div>' +
        '<div class="spk-chips">' + chipsHtml + '</div>' +
      '</div>' +
      '<div class="spk-heard"><span class="spk-heard-lbl">' + (en ? '🎙️ Heard:' : '🎙️ 系統聽到：') + '</span>' +
        escHtml(res.spoken || (en ? "(none)" : "（無）")) + '</div>';
    box.setAttribute("data-scored-cid", root.getAttribute("data-card-id") || "");
    box.classList.add("show");
    setStatus(root, res.score >= 80 ? "is-done" : "is-warn", en
      ? ("Scored: " + res.score + " pts! Tap '🎙️ Speak Now' to retry or 'Next ›' below.")
      : ("評分完成：" + res.score + " 分！可點「🎙️ 直接開念」立刻重試，或按下方「下一題 ›」。"));
    if (res.score >= 80) playChime("good");
    recordScore(root, res.score);
  }

  function ensureCardFresh(root) {
    if (!root) return;
    var cid = root.getAttribute("data-card-id") || "";
    var box = root.querySelector(".spk-result");
    if (box) {
      var scoredCid = box.getAttribute("data-scored-cid");
      if (scoredCid !== null && scoredCid !== cid) {
        clearResult(root);
      } else if (box.classList.contains("show") && scoredCid !== cid) {
        clearResult(root);
      }
    }
  }

  // ---------- 示範發音（先念一次給學生聽） ----------
  function speakTarget(root, opts) {
    opts = opts || {};
    if (!root) return;
    var text = root.getAttribute("data-speak-text") || "";
    if (!text) return;
    var cardIdAtStart = root.getAttribute("data-card-id") || "";
    var lang = root.getAttribute("data-accent") || "en-US";
    var rate = opts.rate || 0.9;
    var thenListen = !!opts.thenListen;
    var isAuto = !!opts.isAuto;

    abortAll(false);
    ensureCardFresh(root);
    var mySpeakSeq = state.speakSeq;
    state.speaking = true;
    setStatus(root, "is-speaking",
      rate < 0.8
        ? L(root, "🐢 正在慢速示範發音，請仔細聽…", "🐢 Playing slow pronunciation, listen carefully…")
        : L(root, "🔊 正在先念一次給你聽，請仔細聽…", "🔊 Playing model pronunciation, listen carefully…"));

    var finished = false;
    var started = false;
    var isStillValid = function () {
      var cur = document.getElementById("spk-root");
      return mySpeakSeq === state.speakSeq && cur && cur.getAttribute("data-card-id") === cardIdAtStart;
    };

    var onDone = function () {
      if (finished || !isStillValid()) return;
      finished = true;
      clearTimers();
      state.speaking = false;
      var curRoot = document.getElementById("spk-root");
      if (!curRoot) return;
      if (thenListen && SR) {
        setStatus(curRoot, "is-speaking", L(curRoot, "✨ 聽完囉！準備開麥，輪到你念了…", "✨ Your turn! Opening microphone…"));
        state.comboTimer = setTimeout(function () {
          if (!isStillValid()) return;
          playChime("mic");
          state.comboTimer = setTimeout(function () {
            if (!isStillValid()) return;
            startListening(document.getElementById("spk-root"), { fromAutoCombo: true });
          }, 220);
        }, 400);
      } else {
        setStatus(curRoot, "", L(curRoot,
          "🎧 示範完成！請點「🎙️ 直接開念」開始念英文，說完馬上評分。",
          "🎧 Demo finished! Tap '🎙️ Speak Now' for instant pronunciation scoring."));
      }
    };

    var wordCount = text.split(/\s+/).filter(Boolean).length;
    var maxMs = Math.max(4500, Math.round((wordCount * 950 / rate) + 2600));

    state.speakTimer = setTimeout(function () {
      if (!finished && isStillValid()) {
        if (isAuto && !started) {
          finished = true;
          clearTimers();
          state.speaking = false;
          var cr = document.getElementById("spk-root");
          setStatus(cr, "is-warn", L(cr,
            "🔇 瀏覽器暫時封鎖了自動播放，請點下方「🎧 先聽一次 → 自動跟讀」或「🔊 聽示範」開始！",
            "🔇 Auto-play blocked by browser. Tap '🎧 Listen & Repeat' or '🔊 Listen' to start!"));
        } else {
          onDone();
        }
      }
    }, maxMs);

    if (isAuto) {
      state.autoWatchdog = setTimeout(function () {
        if (!started && !finished && isStillValid() && !speechSynthesis.speaking) {
          finished = true;
          clearTimers();
          state.speaking = false;
          try { speechSynthesis.cancel(); } catch (e) {}
          var cr2 = document.getElementById("spk-root");
          setStatus(cr2, "is-warn", L(cr2,
            "🔇 瀏覽器需要點一下才能播聲音，請按「🎧 先聽一次 → 自動跟讀」或「🔊 聽示範」！",
            "🔇 Tap '🎧 Listen & Repeat' or '🔊 Listen' to play audio!"));
        }
      }, 1050);
    }

    setTimeout(function () {
      if (finished || !isStillValid()) return;
      try {
        var u = new SpeechSynthesisUtterance(text);
        u.lang = lang;
        u.rate = rate;
        var v = pickVoice(lang);
        if (v) u.voice = v;
        u.onstart = function () {
          if (!isStillValid()) return;
          started = true;
        };
        u.onend = onDone;
        u.onerror = function (ev) {
          if (finished || !isStillValid()) return;
          finished = true;
          clearTimers();
          state.speaking = false;
          var errCode = ev && ev.error ? ev.error : "";
          var cur = document.getElementById("spk-root");
          if (errCode === "not-allowed" || isAuto) {
            setStatus(cur, "is-warn", L(cur,
              "🔇 瀏覽器暫時封鎖了自動播放，請點「🎧 先聽一次 → 自動跟讀」或「🔊 聽示範」開始！",
              "🔇 Auto-play blocked. Tap '🎧 Listen & Repeat' or '🔊 Listen' to start!"));
          } else if (errCode !== "canceled" && errCode !== "interrupted") {
            setStatus(cur, "is-warn", L(cur,
              "示範發音暫時無法播放，請直接點「🎙️ 直接開念」或再按一次示範。",
              "Audio playback unavailable right now. Tap '🎙️ Speak Now' or try again."));
          }
        };
        speechSynthesis.speak(u);
      } catch (e) {
        if (!isStillValid()) return;
        finished = true;
        clearTimers();
        state.speaking = false;
        var cr3 = document.getElementById("spk-root");
        setStatus(cr3, "is-warn", L(cr3,
          "請點「🎧 先聽一次 → 自動跟讀」或「🔊 聽示範」聽示範發音。",
          "Tap '🎧 Listen & Repeat' or '🔊 Listen' to hear pronunciation."));
      }
    }, 55);
  }

  // ---------- 開始錄音：最長 60 秒持續收音（1 分鐘自動評分，亦可隨時按「說完了」提前評分） ----------
  function startListening(root, opts) {
    opts = opts || {};
    if (!root) return;
    if (!SR) {
      setStatus(root, "is-warn", L(root,
        "此瀏覽器不支援即時語音辨識，建議改用 Chrome、Edge 或 Safari。",
        "Speech recognition is not supported in this browser. Please use Chrome, Edge, or Safari."));
      return;
    }

    if (state.listening && typeof state.finishListening === "function") {
      state.finishListening();
      return;
    }

    var cardIdAtStart = root.getAttribute("data-card-id") || "";
    var hadPrevRec = abortAll(false);
    clearResult(root);
    var myRecSeq = state.recSeq;
    var lang = root.getAttribute("data-accent") || "en-US";
    var variants = [];
    try { variants = JSON.parse(root.getAttribute("data-variants") || "[]"); } catch (e) {}
    if (!variants.length) {
      var fallbackT = root.getAttribute("data-speak-text") || "";
      if (fallbackT) variants = [fallbackT];
    }

    var isStillValid = function () {
      var cur = document.getElementById("spk-root");
      return myRecSeq === state.recSeq && cur && cur.getAttribute("data-card-id") === cardIdAtStart;
    };

    var endAt = Date.now() + MAX_LISTEN_SEC * 1000;
    var finishedSession = false;
    var fatalError = false;
    var accumFinalSegs = [];
    var burstTexts = [];
    var curBurstSegs = [];
    var curInterim = "";

    function getRemainSec() {
      return Math.max(0, Math.ceil((endAt - Date.now()) / 1000));
    }

    function segsToText(segs) {
      return segs.map(function (alts) { return alts[0].transcript; }).join(" ").trim();
    }

    function buildLiveText() {
      var parts = [];
      var a = segsToText(accumFinalSegs);
      var b = segsToText(curBurstSegs);
      if (a) parts.push(a);
      if (b) parts.push(b);
      if (curInterim) parts.push(curInterim);
      return parts.join(" ").trim();
    }

    function updateCountdownUI() {
      if (finishedSession || !isStillValid()) return;
      var cur = document.getElementById("spk-root");
      var sec = getRemainSec();
      setMicBtnUI(cur, true, sec);
      setStatus(cur, "is-listening", L(cur,
        "🎙️ 正在聆聽中… 剩餘 " + sec + " 秒（念完可按「⏹️ 說完了」立即評分，滿 1 分鐘自動顯示成績）",
        "🎙️ Listening… " + sec + "s left (tap '⏹️ Done' to score early, or auto-scores at 60s)"));
    }

    function commitCurrentBurst() {
      var hasFinal = curBurstSegs.length > 0;
      if (hasFinal) {
        for (var k = 0; k < curBurstSegs.length; k++) {
          accumFinalSegs.push(curBurstSegs[k]);
        }
      }
      if (curInterim) {
        accumFinalSegs.push([{ transcript: curInterim, confidence: 0.85 }]);
      }
      if (hasFinal || curInterim) {
        var bParts = [];
        if (hasFinal) bParts.push(segsToText(curBurstSegs));
        if (curInterim) bParts.push(curInterim);
        var bText = bParts.join(" ").trim();
        var bConf = hasFinal
          ? curBurstSegs.reduce(function (acc, a) { return acc + (a[0].confidence || 0); }, 0) / curBurstSegs.length
          : 0.85;
        if (bText) burstTexts.push({ transcript: bText, confidence: bConf });
      }
      curBurstSegs = [];
      curInterim = "";
    }

    function finalizeAndScore() {
      if (finishedSession || !isStillValid()) return;
      finishedSession = true;
      state.listening = false;
      state.finishListening = null;
      clearTimers();

      if (state.rec) {
        var activeRec = state.rec;
        state.rec = null;
        try { activeRec.onstart = activeRec.onresult = activeRec.onerror = activeRec.onend = null; } catch (e) {}
        try { activeRec.stop(); } catch (e) {}
      }

      commitCurrentBurst();

      var cur = document.getElementById("spk-root");
      setMicBtnUI(cur, false);
      setInterim(cur, false, "");

      var candidates = [];
      var seen = {};
      function addCand(tx, cf) {
        var clean = String(tx || "").trim();
        if (!clean || seen[clean.toLowerCase()]) return;
        seen[clean.toLowerCase()] = true;
        candidates.push({ transcript: clean, confidence: cf || 0 });
      }

      if (accumFinalSegs.length === 1) {
        accumFinalSegs[0].forEach(function (c) { addCand(c.transcript, c.confidence); });
      } else if (accumFinalSegs.length > 1) {
        var top1 = segsToText(accumFinalSegs);
        var avgConf = accumFinalSegs.reduce(function (acc, a) { return acc + (a[0].confidence || 0); }, 0) / accumFinalSegs.length;
        addCand(top1, avgConf);
        for (var altIdx = 1; altIdx < 4; altIdx++) {
          var altStr = accumFinalSegs.map(function (a) { return (a[altIdx] || a[0]).transcript; }).join(" ").trim();
          addCand(altStr, avgConf * 0.95);
        }
        // 若學生在 1 分鐘內重念了幾次，也納入最後幾段與各次獨立嘗試，給學生最公平的成績
        for (var si = accumFinalSegs.length - 1; si >= Math.max(0, accumFinalSegs.length - 4); si--) {
          if (accumFinalSegs[si] && accumFinalSegs[si][0]) {
            addCand(accumFinalSegs[si][0].transcript, accumFinalSegs[si][0].confidence);
          }
        }
        if (burstTexts.length > 1) {
          for (var bi = burstTexts.length - 1; bi >= Math.max(0, burstTexts.length - 4); bi--) {
            addCand(burstTexts[bi].transcript, burstTexts[bi].confidence);
          }
        }
      }

      if (candidates.length) {
        var res = evaluateBest(variants, candidates);
        if (res) renderResult(cur, res);
      } else if (!fatalError) {
        setStatus(cur, "is-warn", L(cur,
          "這段時間內沒有偵測到語音，請再點一次「🎙️ 直接開念」並大聲念出英文。",
          "No voice detected. Tap '🎙️ Speak Now' and speak aloud."));
      }
    }

    function spawnBurst() {
      if (finishedSession || fatalError || !isStillValid()) return;
      if (getRemainSec() <= 0) {
        finalizeAndScore();
        return;
      }

      curBurstSegs = [];
      curInterim = "";
      var curRoot0 = document.getElementById("spk-root");
      var rec = new SR();
      rec.lang = lang;
      rec.interimResults = true;
      rec.continuous = true;
      rec.maxAlternatives = 5;

      rec.onstart = function () {
        if (finishedSession || !isStillValid()) {
          try { rec.abort(); } catch (e) {}
          return;
        }
        updateCountdownUI();
        var cur = document.getElementById("spk-root");
        var liveNow = buildLiveText();
        setInterim(cur, true, liveNow || L(cur, "正在等你開口念…（有 1 分鐘可以慢慢念）", "Waiting for your voice… (up to 60s)"));
      };

      rec.onresult = function (ev) {
        if (finishedSession || !isStillValid()) return;
        var cur = document.getElementById("spk-root");
        var interimParts = [];
        curBurstSegs = [];
        for (var i = 0; i < ev.results.length; i++) {
          var r = ev.results[i];
          if (r.isFinal) {
            var alts = [];
            for (var a = 0; a < r.length; a++) {
              alts.push({ transcript: (r[a].transcript || "").trim(), confidence: r[a].confidence || 0 });
            }
            if (alts.length) curBurstSegs.push(alts);
          } else {
            interimParts.push((r[0].transcript || "").trim());
          }
        }
        curInterim = interimParts.join(" ").trim();
        var live = buildLiveText();
        if (live) setInterim(cur, true, live);
      };

      rec.onerror = function (ev) {
        if (finishedSession || !isStillValid()) return;
        var code = ev && ev.error ? ev.error : "";
        // 靜音或自動分段不算失敗，讓 1 分鐘收音繼續等待學生開口
        if (code === "no-speech" || code === "aborted") return;

        fatalError = true;
        finishedSession = true;
        state.listening = false;
        state.finishListening = null;
        if (state.rec === rec) state.rec = null;
        clearTimers();
        var curE = document.getElementById("spk-root");
        setMicBtnUI(curE, false);
        setInterim(curE, false, "");

        var msg = L(curE, "語音辨識發生錯誤，請再試一次。", "Speech recognition error. Please try again.");
        if (code === "not-allowed" || code === "service-not-allowed") {
          msg = L(curE, "無法使用麥克風！請在瀏覽器網址列允許麥克風權限後再試一次。", "Microphone blocked! Please allow microphone permission in your browser and retry.");
        } else if (code === "audio-capture") {
          msg = L(curE, "找不到麥克風裝置，請確認耳機或麥克風是否已接好。", "No microphone found. Please check your mic or headset.");
        } else if (code === "network") {
          msg = L(curE, "語音辨識需要網路連線，請檢查網路狀態後再試。", "Network error. Please check your internet connection and retry.");
        }
        setStatus(curE, "is-warn", msg);
      };

      rec.onend = function () {
        if (state.rec === rec) state.rec = null;
        if (finishedSession || fatalError || !isStillValid()) return;
        commitCurrentBurst();
        if (getRemainSec() > 0) {
          state.restartTimer = setTimeout(spawnBurst, 150);
        } else {
          finalizeAndScore();
        }
      };

      try {
        state.rec = rec;
        rec.start();
      } catch (e) {
        if (state.rec === rec) state.rec = null;
        // 若是自動續接失敗（例如 iOS 限制），但已有辨識結果就直接評分，否則提示手動點麥克風
        if (accumFinalSegs.length) {
          finalizeAndScore();
          return;
        }
        finishedSession = true;
        state.listening = false;
        state.finishListening = null;
        clearTimers();
        setMicBtnUI(curRoot0, false);
        setInterim(curRoot0, false, "");
        if (opts.fromAutoCombo) {
          setStatus(curRoot0, "is-warn", L(curRoot0,
            "🎙️ 聽完示範了！請點下方「🎙️ 直接開念」開始念英文（此瀏覽器需要手動點麥克風）。",
            "🎙️ Demo done! Tap '🎙️ Speak Now' to start (this browser requires a tap to open the mic)."));
        } else {
          setStatus(curRoot0, "is-warn", L(curRoot0,
            "無法啟動麥克風，請重新點擊「🎙️ 直接開念」試試看。",
            "Could not start microphone. Please tap '🎙️ Speak Now' again."));
        }
      }
    }

    function beginSession() {
      if (!isStillValid()) return;
      endAt = Date.now() + MAX_LISTEN_SEC * 1000;
      state.listening = true;
      state.finishListening = finalizeAndScore;
      updateCountdownUI();
      setInterim(document.getElementById("spk-root"), true, L(root, "正在等你開口念…（有 1 分鐘可以慢慢念）", "Waiting for your voice… (up to 60s)"));
      state.listenTick = setInterval(updateCountdownUI, 500);
      state.listenTimer = setTimeout(finalizeAndScore, MAX_LISTEN_SEC * 1000);
      spawnBurst();
    }

    if (hadPrevRec) {
      state.startDelayTimer = setTimeout(beginSession, 140);
    } else {
      beginSession();
    }
  }

  // ---------- 監看 React 重複利用 #spk-root 時的換卡同步清理 ----------
  function watchRoot(root) {
    try {
      if (state.obs) { state.obs.disconnect(); state.obs = null; }
      if (!root || typeof MutationObserver === "undefined") return;
      state.obs = new MutationObserver(function () {
        var cur = document.getElementById("spk-root");
        if (!cur) return;
        var cid = cur.getAttribute("data-card-id") || "";
        if (cid && cid !== state.lastCardId) {
          abortAll(true);
          state.lastCardId = cid;
        } else {
          ensureCardFresh(cur);
        }
      });
      state.obs.observe(root, { attributes: true, attributeFilter: ["data-card-id", "data-speak-text"] });
    } catch (e) {}
  }

  // ---------- 全域事件委派 ----------
  function onDocClick(e) {
    if (window.__vspkVer !== VER) return;
    var t = e.target;
    if (!t || !t.closest) return;

    // 切換選單或換卡時立刻停止播音／錄音並清除舊評分
    if (t.closest(".st-key-menu_sel button, .st-key-level_sel button")) {
      state.lastAutoId = "";
      state.lastCardId = "";
      abortAll(true);
      return;
    }
    if (t.closest(".st-key-btn_prev button, .st-key-btn_next button, .st-key-btn_know button, .st-key-btn_forget button")) {
      abortAll(true);
      return;
    }

    var wordBtn = t.closest(".spk-chip[data-spk-word]");
    if (wordBtn) {
      var w = wordBtn.getAttribute("data-spk-word");
      var rootW = document.getElementById("spk-root");
      if (w) {
        try {
          speechSynthesis.cancel();
          var u = new SpeechSynthesisUtterance(w);
          var lg = rootW ? (rootW.getAttribute("data-accent") || "en-US") : "en-US";
          u.lang = lg;
          u.rate = 0.85;
          var v = pickVoice(lg);
          if (v) u.voice = v;
          speechSynthesis.speak(u);
        } catch (err) {}
      }
      return;
    }

    var actBtn = t.closest("[data-spk-act]");
    if (!actBtn) return;
    var root = document.getElementById("spk-root");
    if (!root) return;
    ensureCardFresh(root);
    var act = actBtn.getAttribute("data-spk-act");
    if (act === "combo") {
      speakTarget(root, { rate: 0.9, thenListen: true, isAuto: false });
    } else if (act === "listen") {
      speakTarget(root, { rate: 0.9, thenListen: false, isAuto: false });
    } else if (act === "slow") {
      speakTarget(root, { rate: 0.7, thenListen: false, isAuto: false });
    } else if (act === "mic") {
      startListening(root, { fromAutoCombo: false });
    } else if (act === "reset-stats") {
      var k = root.getAttribute("data-stats-key") || "vspk_stats";
      try { window.sessionStorage.removeItem(k); } catch (err) {}
      renderStats(root);
    }
  }

  function onDocKeydown(e) {
    if (window.__vspkVer !== VER) return;
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    var el = document.activeElement;
    if (el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.tagName === "SELECT" || el.isContentEditable)) return;
    var root = document.getElementById("spk-root");
    if (!root) return;
    if (e.key === "r" || e.key === "R") {
      e.preventDefault();
      speakTarget(root, { rate: 0.9, thenListen: false, isAuto: false });
    } else if (e.code === "Space") {
      e.preventDefault();
      startListening(root, { fromAutoCombo: false });
    }
  }

  document.addEventListener("click", onDocClick, true);
  document.addEventListener("keydown", onDocKeydown);
  window.addEventListener("beforeunload", abortAll);

  window.__vspkTeardown = function () {
    abortAll(false);
    if (state.obs) { try { state.obs.disconnect(); } catch (e) {} state.obs = null; }
    document.removeEventListener("click", onDocClick, true);
    document.removeEventListener("keydown", onDocKeydown);
    window.removeEventListener("beforeunload", abortAll);
  };

  // ---------- 卡片掛載（換題時清除舊結果並自動先念一次給學生聽） ----------
  window.__vspkMount = function (cardId) {
    var tries = 0;
    function tryMount() {
      var root = document.getElementById("spk-root");
      if (!root || root.getAttribute("data-card-id") !== cardId) {
        if (++tries < 15) setTimeout(tryMount, 60);
        return;
      }
      watchRoot(root);
      renderStats(root);
      var unsup = root.querySelector(".spk-unsupported");
      if (unsup) {
        unsup.style.display = SR ? "none" : "block";
      }
      if (state.lastCardId !== cardId) {
        abortAll(true);
        state.lastCardId = cardId;
      } else {
        ensureCardFresh(root);
      }
      if (state.lastAutoId !== cardId) {
        state.lastAutoId = cardId;
        var autoSpeak = root.getAttribute("data-auto-speak") === "1";
        var autoListen = root.getAttribute("data-auto-listen") === "1";
        if (autoSpeak) {
          setTimeout(function () {
            var cur = document.getElementById("spk-root");
            if (cur && cur.getAttribute("data-card-id") === cardId) {
              speakTarget(cur, { rate: 0.9, thenListen: autoListen, isAuto: true });
            }
          }, 220);
        } else {
          setStatus(root, "", L(root,
            "🎧 點「🎧 先聽一次 → 自動跟讀」先聽示範再跟讀，或點「🔊 聽示範」／「🎙️ 直接開念」！",
            "🎧 Tap '🎧 Listen & Repeat' to hear & follow, or tap '🔊 Listen' / '🎙️ Speak Now'!"));
        }
      }
    }
    tryMount();
  };
})();
"""

SPEAKING_INIT_HTML = f"""
<script>
(function () {{
  var p = window.parent;
  if (!p || p.__vspkVer === 4) return;
  try {{
    var s = p.document.createElement('script');
    s.textContent = {json.dumps(SPEAKING_CLIENT_JS)};
    p.document.head.appendChild(s);
  }} catch (err) {{
    p.__vspkVer = 0;
  }}
}})();
</script>
"""


def speaking_init():
    components.html(SPEAKING_INIT_HTML, height=0)


def speaking_mount_card(card_id):
    cid_js = json.dumps(card_id)
    components.html(
        f"<script>(function(){{var n=0;function go(){{try{{if(window.parent&&window.parent.__vspkVer===4&&window.parent.__vspkMount){{window.parent.__vspkMount({cid_js});return;}}}}catch(e){{}}if(++n<25)setTimeout(go,50);}}go();}})();</script>",
        height=0,
    )


def clean_speak_target(raw_text, is_sentence=False):
    """整理待朗讀與評分的英文目標文字，並回傳 (示範朗讀文字, 可接受變體清單)。"""
    s = str(raw_text or "").strip()
    if not s:
        return "", []
    # 移除括號內的中文補充說明（如 "(名詞)"、"（河岸）"）
    s = re.sub(r"[（(][^）)]*[\u4e00-\u9fff][^）)]*[）)]", "", s).strip()
    # 若例句後方附有中文翻譯，僅保留前面的英文部分
    if is_sentence and re.search(r"[A-Za-z]", s):
        m = re.search(r"[\u4e00-\u9fff]", s)
        if m:
            eng = s[:m.start()].strip(" \t\r\n—–-：:|")
            if re.search(r"[A-Za-z]", eng):
                s = eng
    if not is_sentence and "/" in s:
        variants = [p.strip() for p in s.split("/") if p.strip()]
        if variants:
            return variants[0], variants
    return s, [s] if s else []


def highlight_word_in_sentence(sentence, word):
    """在例句中把目標單字加上螢光底線標示（純 HTML 跳脫安全版）。"""
    sent = str(sentence or "").strip()
    w = str(word or "").strip()
    if not sent or not w:
        return html.escape(sent)
    parts = [p for p in re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", w) if len(p) >= 2]
    if not parts:
        return html.escape(sent)
    pat = re.compile(r"\b" + r"\s+".join(_word_variant_pattern(p) for p in parts) + r"\b", re.IGNORECASE)
    out, last = [], 0
    for m in pat.finditer(sent):
        out.append(html.escape(sent[last:m.start()]))
        out.append(f"<span class='spk-kw'>{html.escape(m.group(0))}</span>")
        last = m.end()
    out.append(html.escape(sent[last:]))
    return "".join(out)


def render_speaking_stage(card_id, speak_text, variants, accent_lang, auto_speak, auto_listen, stats_key, body_html):
    """在索引筆記卡內渲染『先念一次示範 ＋ 說完馬上評分』互動區。"""
    t_attr = html.escape(speak_text, quote=True)
    v_attr = html.escape(json.dumps(variants, ensure_ascii=False), quote=True)
    cid_attr = html.escape(f"{card_id}|{UI_LANG}", quote=True)
    sk_attr = html.escape(stats_key, quote=True)
    init_status = (
        tr("🎧 準備先念一次給你聽…", "🎧 Getting ready to play pronunciation…")
        if auto_speak else
        tr("🎧 點「🎧 先聽一次 → 自動跟讀」先聽示範再跟讀，或點「🔊 聽示範」／「🎙️ 直接開念」！",
           "🎧 Tap '🎧 Listen & Repeat' to hear & follow, or tap '🔊 Listen' / '🎙️ Speak Now'!")
    )
    unsup_html = tr(
        "⚠️ 目前使用的瀏覽器不支援即時語音辨識。建議改用 <b>Chrome、Edge 或 Safari</b> 開啟本頁，即可體驗「說完馬上評分」（示範發音仍可正常收聽）。",
        "⚠️ Instant speech recognition is not supported in this browser. Please open this page in <b>Chrome, Edge, or Safari</b> for live scoring (audio playback still works)."
    )
    st.markdown(
        f'<div id="spk-root" class="spk-root"'
        f' data-card-id="{cid_attr}"'
        f' data-ui-lang="{UI_LANG}"'
        f' data-speak-text="{t_attr}"'
        f' data-variants="{v_attr}"'
        f' data-accent="{html.escape(accent_lang, quote=True)}"'
        f' data-auto-speak="{"1" if auto_speak else "0"}"'
        f' data-auto-listen="{"1" if auto_listen else "0"}"'
        f' data-stats-key="{sk_attr}">'
        f'  <div class="spk-stats"></div>'
        f'  {body_html}'
        f'  <div class="spk-status"><span class="spk-dot"></span><span>{html.escape(init_status)}</span></div>'
        f'  <div class="spk-controls">'
        f'    <button type="button" class="spk-btn spk-btn-primary" data-spk-act="combo">{tr("🎧 先聽一次 → 自動跟讀", "🎧 Listen & Repeat")}</button>'
        f'    <button type="button" class="spk-btn spk-btn-mic" data-spk-act="mic">{tr("🎙️ 直接開念", "🎙️ Speak Now")}</button>'
        f'    <button type="button" class="spk-btn" data-spk-act="listen">{tr("🔊 聽示範", "🔊 Listen")}</button>'
        f'    <button type="button" class="spk-btn" data-spk-act="slow">{tr("🐢 慢速聽", "🐢 Slow")}</button>'
        f'  </div>'
        f'  <div class="spk-unsupported" style="display:none;">{unsup_html}</div>'
        f'  <div class="spk-interim">'
        f'    <div class="spk-interim-lbl">{tr("🔴 正在收音（滿 1 分鐘自動評分，念完可先按「說完了」）", "🔴 Listening (auto-scores at 60s, or tap Done anytime)")}</div>'
        f'    <div class="spk-interim-text"></div>'
        f'  </div>'
        f'  <div class="spk-result" data-cid="{cid_attr}"></div>'
        f'</div>',
        unsafe_allow_html=True,
    )
    speaking_mount_card(f"{card_id}|{UI_LANG}")


# ---------------------------------------------------------------------
# 連線 Google 試算表
# ---------------------------------------------------------------------
@st.cache_resource(show_spinner=False)
def init_gsheets_client():
    scopes = ['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive']
    creds = Credentials.from_service_account_info(st.secrets["gcp_service_account"], scopes=scopes)
    return gspread.authorize(creds)


@st.cache_resource(show_spinner=False)
def get_active_worksheet(_client, sheet_url, sheet_name):
    spreadsheet = _client.open_by_url(sheet_url)
    try:
        return spreadsheet.worksheet(sheet_name)
    except Exception:
        return spreadsheet.add_worksheet(title=sheet_name, rows=1000, cols=10)


# ---------------------------------------------------------------------
# 個人進度與熟練度（以「暱稱」存在 Google 試算表「使用者進度」分頁）
#   - 英文暱稱比對不分大小寫（例如 Amy 與 amy 會自動視為同一人，避免重複建帳）
#   - 每個級別的熟練度以「單字|詞性」為鍵存成精簡 JSON（超過 45,000 字自動 zlib 壓縮）
# ---------------------------------------------------------------------
def _get_qp(name):
    try:
        v = st.query_params.get(name, "")
        return v[0] if isinstance(v, list) else str(v or "")
    except Exception:
        return ""


def _set_qp(name, val):
    try:
        if val:
            if _get_qp(name) != val:
                st.query_params[name] = val
        elif name in st.query_params:
            del st.query_params[name]
    except Exception:
        pass


def _clamp_state(key, options, default=None):
    if key in st.session_state and st.session_state[key] not in options:
        st.session_state[key] = default if (default is not None and default in options) else options[0]


def _pack_json(obj):
    raw = json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    if len(raw) <= 45000:
        return raw
    z = base64.urlsafe_b64encode(zlib.compress(raw.encode("utf-8"), level=9)).decode("ascii")
    return "z:" + z


def _unpack_json(text):
    s = str(text or "").strip()
    if not s:
        return {}
    try:
        if s.startswith("z:"):
            s = zlib.decompress(base64.urlsafe_b64decode(s[2:])).decode("utf-8")
        obj = json.loads(s)
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}


def srs_key(word, pos=""):
    """用「單字|詞性」作為個人熟練度鍵值，試算表刪字重排編號時完全不會錯位。"""
    return f"{str(word).strip().lower()}|{str(pos).strip().lower()}"


def parse_stage(v):
    try:
        return max(0, min(5, int(float(str(v).strip()))))
    except Exception:
        return 0


PIN_RE = re.compile(r"^\d{4}$")


def hash_pin(pin):
    """將 4 碼數字 PIN 轉為加鹽 PBKDF2-SHA256 雜湊（雲端試算表絕不存明碼）。"""
    salt = secrets.token_hex(8)
    dig = hashlib.pbkdf2_hmac("sha256", str(pin).encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return f"{salt}${dig}"


def verify_pin(pin, stored_hash):
    if not stored_hash or "$" not in str(stored_hash):
        return False
    salt, expected = str(stored_hash).split("$", 1)
    dig = hashlib.pbkdf2_hmac("sha256", str(pin).encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return hmac.compare_digest(dig, expected)


def _device_secret():
    base = str(st.secrets.get("sheet_url", "")) + "|" + str(st.secrets.get("admin_password", ""))
    return hashlib.sha256(base.encode("utf-8")).digest()


def make_device_token(nickname, pin_hash):
    """簽章本機記住我憑證：換 PIN、重設 PIN 或刪帳號後自動失效，且絕不洩漏在網址列。"""
    nb = base64.urlsafe_b64encode(nickname.encode("utf-8")).decode("ascii").rstrip("=")
    sig = hmac.new(_device_secret(), f"{nickname.lower()}|{pin_hash}".encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    return f"{nb}.{sig}"


def parse_device_token(tok):
    try:
        nb, sig = str(tok or "").strip().split(".", 1)
        pad = "=" * (-len(nb) % 4)
        nick = base64.urlsafe_b64decode((nb + pad).encode("ascii")).decode("utf-8")
        return nick, sig
    except Exception:
        return None, None


def verify_device_token(tok, canon_nick, pin_hash):
    if not tok or not canon_nick or not pin_hash:
        return False
    nick, sig = parse_device_token(tok)
    if not nick or nick.lower() != canon_nick.lower():
        return False
    expected = hmac.new(_device_secret(), f"{canon_nick.lower()}|{pin_hash}".encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    return hmac.compare_digest(sig, expected)


def _ensure_user_sheet(ws):
    vals = ws.get_all_values()
    if not vals:
        ws.update(values=[USER_HEADERS], range_name="A1", value_input_option="RAW")
        return [USER_HEADERS]
    # 舊版 5 欄（A:E）自動無痛升級補上 F 欄 pin_hash
    if len(vals[0]) < len(USER_HEADERS):
        ws.update(values=[["pin_hash"]], range_name="F1", value_input_option="RAW")
        vals[0] = list(vals[0]) + [""] * (len(USER_HEADERS) - len(vals[0]) - 1) + ["pin_hash"]
    return vals


def _parse_user_row(r):
    canon = r[0].strip()
    prog = _unpack_json(r[1] if len(r) > 1 else "")
    srs = {}
    for i, lv in enumerate(LEVELS):
        raw_map = _unpack_json(r[2 + i] if len(r) > 2 + i else "")
        srs[lv] = {str(k): parse_stage(v) for k, v in raw_map.items() if parse_stage(v) > 0}
    pin_hash = r[2 + len(LEVELS)].strip() if len(r) > 2 + len(LEVELS) else ""
    return canon, prog, srs, pin_hash


def _find_user_row(vals, nickname):
    nick_low = str(nickname or "").strip().lower()
    for idx, r in enumerate(vals[1:], start=2):
        if r and r[0].strip().lower() == nick_low:
            return idx, r
    return None, None


def login_user_with_pin(ws, nickname, pin):
    """以「暱稱＋4 碼 PIN」驗證登入。
    回傳 (ok, code, payload)：code 為 ok / bound / not_found / wrong_pin / bad_input。"""
    clean_nick = re.sub(r"\s+", " ", str(nickname or "").strip())
    pin_s = str(pin or "").strip()
    if not clean_nick or clean_nick == ADMIN_SENTINEL or len(clean_nick) > 20 or not PIN_RE.fullmatch(pin_s):
        return False, "bad_input", None
    vals = _ensure_user_sheet(ws)
    rn, r = _find_user_row(vals, clean_nick)
    if not rn:
        return False, "not_found", None
    canon, prog, srs, pin_hash = _parse_user_row(r)
    if not pin_hash:
        # 舊帳號或剛被老師重設 PIN：直接綁定本次輸入的 4 碼 PIN
        new_hash = hash_pin(pin_s)
        ws.update(values=[[new_hash]], range_name=f"F{rn}", value_input_option="RAW")
        return True, "bound", (canon, prog, srs, new_hash)
    if not verify_pin(pin_s, pin_hash):
        return False, "wrong_pin", None
    return True, "ok", (canon, prog, srs, pin_hash)


def register_user_with_pin(ws, nickname, pin):
    """首次建立「暱稱＋4 碼 PIN」帳號；若撞名回傳 exists，絕不覆蓋他人進度。"""
    clean_nick = re.sub(r"\s+", " ", str(nickname or "").strip())
    pin_s = str(pin or "").strip()
    if not clean_nick or clean_nick == ADMIN_SENTINEL or len(clean_nick) > 20 or not PIN_RE.fullmatch(pin_s):
        return False, "bad_input", None
    vals = _ensure_user_sheet(ws)
    rn, _ = _find_user_row(vals, clean_nick)
    if rn:
        return False, "exists", None
    ph = hash_pin(pin_s)
    empty_row = [clean_nick, "{}"] + ["{}"] * len(LEVELS) + [ph]
    ws.append_rows([empty_row], value_input_option="RAW")
    return True, "created", (clean_nick, {}, {lv: {} for lv in LEVELS}, ph)


def login_user_with_token(ws, tok):
    """以本機記住我憑證自動登入；若帳號被刪、改名或 PIN 被重設／修改會自動失效。"""
    nick, _ = parse_device_token(tok)
    if not nick or nick == ADMIN_SENTINEL:
        return None
    vals = _ensure_user_sheet(ws)
    rn, r = _find_user_row(vals, nick)
    if not rn:
        return None
    canon, prog, srs, pin_hash = _parse_user_row(r)
    if not verify_device_token(tok, canon, pin_hash):
        return None
    return canon, prog, srs, pin_hash


def update_user_pin_hash(ws, nickname, new_pin_hash):
    """更新或清除（傳空字串）某位使用者的 F 欄 PIN 雜湊。"""
    vals = _ensure_user_sheet(ws)
    rn, _ = _find_user_row(vals, nickname)
    if not rn:
        return False, f"找不到暱稱「{nickname}」。"
    ws.update(values=[[str(new_pin_hash or "")]], range_name=f"F{rn}", value_input_option="RAW")
    return True, ""


def save_user_profile(ws, nickname, prog_dict, srs_by_level):
    """把該暱稱的進度與 3 個級別熟練度一次寫回他自己的那一列（只動 A:E，不覆蓋 F 欄 PIN）。"""
    nick = str(nickname or "").strip()
    if not nick:
        return True, ""
    try:
        col_a = ws.col_values(1)
        if not col_a:
            ws.update(values=[USER_HEADERS], range_name="A1", value_input_option="RAW")
            col_a = [USER_HEADERS[0]]
        rn = next((i + 1 for i, v in enumerate(col_a) if i > 0 and str(v).strip().lower() == nick.lower()), None)
        cleaned_srs = {
            lv: {k: int(v) for k, v in (srs_by_level.get(lv) or {}).items() if int(v) > 0}
            for lv in LEVELS
        }
        row_vals = [nick, _pack_json(prog_dict)] + [_pack_json(cleaned_srs[lv]) for lv in LEVELS]
        if rn:
            ws.update(values=[row_vals], range_name=f"A{rn}:E{rn}", value_input_option="RAW")
        else:
            ws.append_rows([row_vals + [st.session_state.get("_user_pin_hash", "")]], value_input_option="RAW")
        st.session_state["_user_dirty"] = False
        st.session_state["_user_dirty_n"] = 0
        return True, ""
    except Exception as e:
        return False, str(e)


def delete_user_nicknames(ws, nicknames):
    """維護者用：依暱稱刪除使用者進度列（由下往上刪除連續列）。"""
    targets = {str(n).strip().lower() for n in nicknames}
    col_a = ws.col_values(1)
    rows = sorted({i + 1 for i, v in enumerate(col_a) if i > 0 and str(v).strip().lower() in targets}, reverse=True)
    groups = []
    for rn in rows:
        if groups and groups[-1][0] - rn == 1:
            groups[-1][0] = rn
        else:
            groups.append([rn, rn])
    for a, b in groups:
        ws.delete_rows(a, b)
    return len(rows)


def rename_user_nickname(ws, old_nick, new_nick):
    """維護者用：幫學生改名（完整保留原進度與熟練度）。回傳 (成功與否, 訊息)。"""
    new_clean = re.sub(r"\s+", " ", str(new_nick or "").strip())
    if not new_clean or new_clean == ADMIN_SENTINEL or len(new_clean) > 20:
        return False, "新暱稱不可空白，且不可超過 20 字。"
    col_a = ws.col_values(1)
    old_rn = next((i + 1 for i, v in enumerate(col_a) if i > 0 and str(v).strip().lower() == old_nick.strip().lower()), None)
    if not old_rn:
        return False, f"找不到暱稱「{old_nick}」。"
    clash = any(i + 1 != old_rn and i > 0 and str(v).strip().lower() == new_clean.lower() for i, v in enumerate(col_a))
    if clash:
        return False, f"暱稱「{new_clean}」已經存在，請換一個名稱。"
    ws.update(values=[[new_clean]], range_name=f"A{old_rn}", value_input_option="RAW")
    return True, new_clean


def _format_last_pos(prog):
    """把 progress_json 轉成老師一眼看懂的中文摘要。"""
    if not isinstance(prog, dict) or not prog:
        return "尚未開始"
    m = prog.get("m", "")
    lv = prog.get("l", "")
    if m == "背誦單字" and isinstance(prog.get("f"), dict):
        f = prog["f"]
        scope = f.get("s", ALL_SEM) + (f" > {f['u']}" if f.get("s") != ALL_SEM and f.get("u") not in ("", ALL_UNIT) else "")
        return f"{f.get('lv', lv)} · {scope}（背誦第 {int(f.get('i', 0)) + 1} 張）"
    if m == "我是拼字王" and isinstance(prog.get("g"), dict):
        g = prog["g"]
        if g.get("m") == 2 and isinstance(prog.get("e"), dict):
            e = prog["e"]
            return f"{e.get('lv', lv)} · 專家模式（{e.get('t', '全部')}）"
        scope = g.get("s", ALL_SEM) + (f" > {g['u']}" if g.get("s") != ALL_SEM and g.get("u") not in ("", ALL_UNIT) else "")
        state_lbl = "已完賽" if g.get("fin") else f"第 {int(g.get('i', 0)) + 1} 題"
        return f"{g.get('lv', lv)} · {scope}（拼字王 {state_lbl}）"
    if m in ("口說王", "我愛念英文") and isinstance(prog.get("s"), dict):
        s = prog["s"]
        sm = SPEAK_MODES[s["md"]] if isinstance(s.get("md"), int) and 0 <= s["md"] < len(SPEAK_MODES) else "單字跟讀"
        if sm == "自由練習":
            return f"{s.get('lv', lv)} · 口說王（自由練習）"
        scope = s.get("s", ALL_SEM) + (f" > {s['u']}" if s.get("s") != ALL_SEM and s.get("u") not in ("", ALL_UNIT) else "")
        return f"{s.get('lv', lv)} · {scope}（{sm} 第 {int(s.get('i', 0)) + 1} 題）"
    return f"{lv} · {m}".strip(" ·") or "尚未開始"


def _clear_session_learning_state():
    for _k in (
        "_prog_store", "_user_srs", "_user_dirty", "_user_dirty_n", "_last_prog_snap",
        "flash_sig", "flash_queue", "flash_seed", "flash_base_count", "flashcard_index", "flash_revealed",
        "game_key", "game_seed", "game_queue", "game_is_retry", "game_index",
        "wrong_answers", "is_finished", "last_feedback", "ex_submitted",
        "speak_sig", "speak_queue", "speak_seed", "speak_base_count", "speak_index",
        "speak_mode_sel", "speak_order", "speak_accent", "speak_auto_play", "speak_auto_mic",
        "speak_hide_def", "speak_custom_text", "speak_custom_active", "speak_custom_ver",
        "_pending_flash_restore", "_pending_game_restore", "_pending_speak_restore",
        "menu_sel", "level_sel", "_last_menu_sel", "_last_level_sel",
        "flash_order", "flash_hide", "game_mode_sel", "ex_nonce",
        "_user_pin_hash", "_user_remember",
    ):
        st.session_state.pop(_k, None)
    for _lv in LEVELS:
        for _pf in ("_f_applied_", "_g_applied_", "_e_applied_", "_s_applied_",
                    "flash_sem_", "flash_unit_", "game_sem_", "game_unit_", "speak_sem_", "speak_unit_", "ex_type_"):
            st.session_state.pop(f"{_pf}{_lv}", None)


def activate_user_session(canon, prog, srs, pin_hash, remember=False, welcome_msg=None):
    _clear_session_learning_state()
    st.session_state["current_user"] = canon
    st.session_state["_prog_store"] = prog
    st.session_state["_user_srs"] = srs
    st.session_state["_user_pin_hash"] = pin_hash
    st.session_state["_user_remember"] = bool(remember)
    st.session_state["_user_dirty"] = False
    st.session_state["_user_dirty_n"] = 0
    st.session_state["_last_prog_snap"] = _pack_json(prog)
    if remember and pin_hash:
        st.session_state["_save_tok_ls"] = make_device_token(canon, pin_hash)
    else:
        st.session_state["_clear_tok_ls"] = True
    _saved_m = "口說王" if prog.get("m") == "我愛念英文" else prog.get("m")
    if _saved_m in ADMIN_MENUS:
        st.session_state["menu_sel"] = _saved_m
        st.session_state["_last_menu_sel"] = _saved_m
    if prog.get("l") in LEVELS:
        st.session_state["level_sel"] = prog["l"]
        st.session_state["_last_level_sel"] = prog["l"]
    _set_qp("u", "")
    _set_qp("_rt", "")
    if welcome_msg:
        st.session_state["_flash"] = welcome_msg


def get_user_stage(level, word, pos=""):
    srs_map = st.session_state.get("_user_srs", {}).get(level, {})
    return parse_stage(srs_map.get(srs_key(word, pos), 0))


def set_user_stage(level, row, new_stage):
    stg = max(0, min(5, int(new_stage)))
    srs_map = st.session_state.setdefault("_user_srs", {}).setdefault(level, {})
    k = srs_key(row.get("word", ""), row.get("part_of_speech", ""))
    if stg > 0:
        srs_map[k] = stg
    else:
        srs_map.pop(k, None)
    row["_stage"] = stg
    st.session_state["_user_dirty"] = True
    st.session_state["_user_dirty_n"] = st.session_state.get("_user_dirty_n", 0) + 1


ADMIN_SENTINEL = "__ADMIN__"


def enter_admin_direct():
    """維護者直接從登入頁進入：解鎖全部管理功能，且不會在「使用者進度」建立假學生紀錄。"""
    _clear_session_learning_state()
    st.session_state["current_user"] = ADMIN_SENTINEL
    st.session_state["_is_admin"] = True
    st.session_state["_prog_store"] = {}
    st.session_state["_user_srs"] = {lv: {} for lv in LEVELS}
    st.session_state["menu_sel"] = "字彙管理"
    st.session_state["_last_menu_sel"] = "字彙管理"
    _set_qp("u", "")
    _set_qp("_rt", "")
    st.session_state["_flash"] = "已進入維護者模式（不會計入學生名單）。"


def flush_user_profile(force=False):
    nick = st.session_state.get("current_user")
    if not nick or nick == ADMIN_SENTINEL:
        return True
    if not force and not st.session_state.get("_user_dirty"):
        return True
    ok, _err = save_user_profile(
        user_ws, nick,
        st.session_state.get("_prog_store", {}),
        st.session_state.get("_user_srs", {}),
    )
    return ok


# ---------------------------------------------------------------------
# 密碼保護（選用）
#   app_password   = "全站進入密碼"（選用；所有學生都要輸）
#   admin_password = "維護者密碼"  （建議設定；設定後學生只看得到「背誦單字」與「拼字王」）
# ---------------------------------------------------------------------
APP_PASSWORD = str(st.secrets.get("app_password", ""))
ADMIN_PASSWORD = str(st.secrets.get("admin_password", ""))

if APP_PASSWORD and not st.session_state.get("_authed"):
    render_app_header("🔒 我愛背單字", "🔒 Vocab Master")
    pw = st.text_input(tr("請輸入密碼：", "Enter password:"), type="password")
    if pw:
        if hmac.compare_digest(pw.encode(), APP_PASSWORD.encode()):
            st.session_state["_authed"] = True
            st.rerun()
        else:
            st.error(tr("密碼錯誤", "Incorrect password"))
    st.stop()

try:
    gs_client = init_gsheets_client()
    user_ws = get_active_worksheet(gs_client, st.secrets["sheet_url"], USER_SHEET_NAME)
except Exception as e:
    st.error(tr(f"連線 Google 試算表發生錯誤：{e}", f"Failed to connect to Google Sheets: {e}"))
    st.stop()

# ---------------------------------------------------------------------
# 暱稱 ＋ 4 碼 PIN 登入閘道（絕不顯示公開暱稱清單，也不在網址列保留帳號）
# ---------------------------------------------------------------------
if not st.session_state.get("current_user"):
    if _get_qp("u"):
        _set_qp("u", "")

    qp_rt = _get_qp("_rt").strip()
    if qp_rt:
        _set_qp("_rt", "")
        with st.spinner(tr("驗證本機登入狀態…", "Verifying saved session…")):
            try:
                tok_res = login_user_with_token(user_ws, qp_rt)
            except Exception:
                tok_res = None
        if tok_res:
            canon, prog, srs, pin_hash = tok_res
            msg = (
                tr(f"歡迎回來，{canon}！已自動接續你上次的學習進度。", f"Welcome back, {canon}! Your previous progress has been restored.")
                if prog else
                tr(f"歡迎回來，{canon}！", f"Welcome back, {canon}!")
            )
            activate_user_session(canon, prog, srs, pin_hash, remember=True, welcome_msg=msg)
            st.rerun()
        else:
            st.session_state["_clear_tok_ls"] = True

    if st.session_state.pop("_clear_tok_ls", False):
        components.html(f"""<script>
        try {{
          window.parent.localStorage.removeItem({json.dumps(TOKEN_LS_KEY)});
          window.parent.localStorage.removeItem({json.dumps(NICK_LS_KEY)});
          window.parent.sessionStorage.removeItem({json.dumps(TOKEN_BOOT_KEY)});
        }} catch (e) {{}}
        </script>""", height=0)
    elif not st.session_state.get("_tok_boot_checked"):
        st.session_state["_tok_boot_checked"] = True
        components.html(f"""<script>
        (function () {{
          try {{
            var p = window.parent;
            p.localStorage.removeItem({json.dumps(NICK_LS_KEY)});
            var saved = p.localStorage.getItem({json.dumps(TOKEN_LS_KEY)});
            if (saved && saved.trim() && p.sessionStorage.getItem({json.dumps(TOKEN_BOOT_KEY)}) !== "1") {{
              var u = new URL(p.location.href);
              if (!u.searchParams.get("_rt")) {{
                p.sessionStorage.setItem({json.dumps(TOKEN_BOOT_KEY)}, "1");
                u.searchParams.set("_rt", saved.trim());
                p.location.replace(u.toString());
              }}
            }}
          }} catch (e) {{}}
        }})();
        </script>""", height=0)

    render_app_header("📚 我愛背單字", "📚 Vocab Master")
    with st.container(border=True):
        st.markdown(
            "<div class='fc-head'>"
            f"  <div class='fc-meta'><span>USER LOGIN</span><span>{tr('專屬雲端進度', 'Cloud Sync')}</span></div>"
            f"  <div class='fc-word' style='font-size:clamp(24px,6vw,30px)'>{tr('輸入暱稱與 4 碼 PIN', 'Enter Nickname & 4-Digit PIN')}</div>"
            "</div>",
            unsafe_allow_html=True
        )
        st.caption(tr(
            "每位使用者的背誦位置、拼字測驗與 0～5 顆星熟練度都會獨立存在雲端，並由 4 碼數字 PIN 保護，避免誤登他人帳號。",
            "Your flashcards, spelling quizzes, speaking practice, and 0–5★ mastery are saved per account and protected by a 4-digit PIN."
        ))

        tab_login, tab_reg = st.tabs([
            tr("🔑 登入（已有暱稱）", "🔑 Sign In"),
            tr("✨ 首次建立暱稱", "✨ Create Account"),
        ])

        with tab_login:
            with st.form("nick_login_form"):
                nick_in = st.text_input(
                    tr("你的暱稱", "Nickname"),
                    placeholder=tr("例如：小明、Amy", "e.g., Alex, Amy"),
                    max_chars=20,
                )
                pin_in = st.text_input(
                    tr("4 碼數字 PIN", "4-Digit PIN"),
                    type="password",
                    max_chars=4,
                    placeholder=tr("請輸入 4 位數字", "Enter 4 digits"),
                )
                rem_in = st.checkbox(
                    tr("在此裝置記住我（共用電腦／平板請勿勾選）", "Remember me on this device (uncheck on shared devices)"),
                    value=False,
                )
                go_login = st.form_submit_button(tr("登入學習", "Sign In"), type="primary", **W_FORM)
            if go_login:
                clean_nick = re.sub(r"\s+", " ", (nick_in or "").strip())
                pin_s = (pin_in or "").strip()
                if not clean_nick or clean_nick == ADMIN_SENTINEL:
                    st.warning(tr("請先輸入暱稱。", "Please enter a nickname."))
                elif not PIN_RE.fullmatch(pin_s):
                    st.warning(tr("PIN 請輸入剛好 4 位數字（0～9）。", "PIN must be exactly 4 digits (0–9)."))
                else:
                    with st.spinner(tr(f"驗證「{clean_nick}」的登入資訊…", f"Signing in as {clean_nick}…")):
                        try:
                            ok, code, payload = login_user_with_pin(user_ws, clean_nick, pin_s)
                        except Exception as e:
                            st.error(tr(f"登入失敗：{e}", f"Sign-in failed: {e}"))
                            st.stop()
                    if ok:
                        canon, prog, srs, pin_hash = payload
                        if code == "bound":
                            msg = tr(f"已為「{canon}」綁定新的 4 碼 PIN，歡迎回來！", f"New 4-digit PIN linked for {canon}. Welcome back!")
                        elif prog:
                            msg = tr(f"歡迎回來，{canon}！已自動接續你上次的學習進度。", f"Welcome back, {canon}! Your progress has been restored.")
                        else:
                            msg = tr(f"歡迎回來，{canon}！", f"Welcome back, {canon}!")
                        activate_user_session(canon, prog, srs, pin_hash, remember=rem_in, welcome_msg=msg)
                        st.rerun()
                    elif code == "not_found":
                        st.warning(tr(
                            f"找不到暱稱「{clean_nick}」。如果是第一次使用，請切到右邊「✨ 首次建立暱稱」分頁建立帳號！",
                            f"Nickname '{clean_nick}' not found. First time here? Switch to the '✨ Create Account' tab!"
                        ))
                    elif code == "wrong_pin":
                        st.error(tr(
                            "4 碼 PIN 不正確。若與他人撞名請換暱稱建立；若忘記 PIN 可請老師到「學生管理」幫忙重設。",
                            "Incorrect 4-digit PIN. If you forgot your PIN, ask your teacher to reset it."
                        ))
                    else:
                        st.warning(tr("請確認暱稱與 4 碼數字 PIN 格式正確。", "Please check your nickname and 4-digit PIN."))

        with tab_reg:
            with st.form("nick_register_form"):
                reg_nick = st.text_input(
                    tr("設定你的暱稱", "Choose a Nickname"),
                    placeholder=tr("例如：小明05、Amy（建議加座號避免撞名）", "e.g., Alex05, Amy"),
                    max_chars=20,
                )
                reg_pin1 = st.text_input(
                    tr("設定 4 碼數字 PIN", "Create 4-Digit PIN"),
                    type="password",
                    max_chars=4,
                    placeholder=tr("4 位數字，例如生日 0512", "4 digits, e.g., 0512"),
                )
                reg_pin2 = st.text_input(
                    tr("再次確認 4 碼 PIN", "Confirm 4-Digit PIN"),
                    type="password",
                    max_chars=4,
                    placeholder=tr("再輸入一次相同的 4 位數字", "Re-enter the same 4 digits"),
                )
                rem_reg = st.checkbox(
                    tr("在此裝置記住我（共用電腦／平板請勿勾選）", "Remember me on this device (uncheck on shared devices)"),
                    value=False,
                    key="rem_reg_chk",
                )
                go_reg = st.form_submit_button(tr("建立並開始學習", "Create & Start Learning"), type="primary", **W_FORM)
            if go_reg:
                clean_nick = re.sub(r"\s+", " ", (reg_nick or "").strip())
                p1, p2 = (reg_pin1 or "").strip(), (reg_pin2 or "").strip()
                if not clean_nick or clean_nick == ADMIN_SENTINEL:
                    st.warning(tr("請先輸入暱稱。", "Please enter a nickname."))
                elif not PIN_RE.fullmatch(p1):
                    st.warning(tr("PIN 請設定剛好 4 位數字（0～9）。", "PIN must be exactly 4 digits (0–9)."))
                elif p1 != p2:
                    st.warning(tr("兩次輸入的 4 碼 PIN 不一致，請重新確認。", "The two PINs do not match."))
                else:
                    with st.spinner(tr(f"建立「{clean_nick}」的專屬雲端進度…", f"Creating account for {clean_nick}…")):
                        try:
                            ok, code, payload = register_user_with_pin(user_ws, clean_nick, p1)
                        except Exception as e:
                            st.error(tr(f"建立失敗：{e}", f"Account creation failed: {e}"))
                            st.stop()
                    if ok:
                        canon, prog, srs, pin_hash = payload
                        activate_user_session(
                            canon, prog, srs, pin_hash, remember=rem_reg,
                            welcome_msg=tr(
                                f"已建立新帳號「{canon}」，進度與熟練度都會獨立儲存！（跨裝置請輸入相同暱稱與 4 碼 PIN）",
                                f"Account '{canon}' created! Use the same nickname and 4-digit PIN on any device."
                            ),
                        )
                        st.rerun()
                    elif code == "exists":
                        st.error(tr(
                            f"暱稱「{clean_nick}」已經有人使用囉！如果是你本人，請切回左邊「🔑 登入」；如果是撞名，請換一個暱稱（例如加上班級或座號）。",
                            f"Nickname '{clean_nick}' is already taken. Switch to '🔑 Sign In' if it's yours, or pick another name."
                        ))
                    else:
                        st.warning(tr("請確認暱稱與 4 碼數字 PIN 格式正確。", "Please check your nickname and 4-digit PIN."))

    # 維護者入口直接放在登入頁下方，不用先建假學生暱稱就能進後台
    with st.expander(tr("🔧 維護者登入（管理單字庫／文章／學生）", "🔧 Teacher / Admin Login")):
        if ADMIN_PASSWORD:
            with st.form("admin_direct_login"):
                apw0 = st.text_input(
                    tr("維護者密碼", "Admin Password"),
                    type="password",
                    placeholder=tr("請輸入 Secrets 裡的 admin_password", "Enter admin password"),
                )
                go_admin = st.form_submit_button(tr("以維護者身分進入", "Enter Admin Mode"), type="primary", **W_FORM)
            if go_admin:
                if hmac.compare_digest(apw0.encode(), ADMIN_PASSWORD.encode()):
                    enter_admin_direct()
                    st.rerun()
                else:
                    st.error(tr("維護者密碼錯誤", "Incorrect admin password"))
        else:
            st.caption(tr(
                "目前 Secrets 尚未設定 `admin_password`，點下方可直接進入管理（建議之後到 Streamlit Secrets 新增一行 `admin_password = \"你的密碼\"` 上鎖）。",
                "`admin_password` is not set in Secrets yet. Click below to enter Admin Mode directly."
            ))
            if st.button(tr("以維護者身分直接進入", "Enter Admin Mode"), type="primary", **W_BTN, key="admin_direct_nopw"):
                enter_admin_direct()
                st.rerun()

    st.stop()

# 登入成功後依「記住我」狀態更新本機憑證（維護者直登不寫入本機）
if st.session_state.get("_save_tok_ls"):
    _tok_to_save = st.session_state.pop("_save_tok_ls")
    components.html(f"""<script>
    try {{
      window.parent.localStorage.setItem({json.dumps(TOKEN_LS_KEY)}, {json.dumps(_tok_to_save)});
      window.parent.localStorage.removeItem({json.dumps(NICK_LS_KEY)});
      window.parent.sessionStorage.removeItem({json.dumps(TOKEN_BOOT_KEY)});
    }} catch (e) {{}}
    </script>""", height=0)
elif st.session_state.pop("_clear_tok_ls", False):
    components.html(f"""<script>
    try {{
      window.parent.localStorage.removeItem({json.dumps(TOKEN_LS_KEY)});
      window.parent.localStorage.removeItem({json.dumps(NICK_LS_KEY)});
      window.parent.sessionStorage.removeItem({json.dumps(TOKEN_BOOT_KEY)});
    }} catch (e) {{}}
    </script>""", height=0)

current_user = st.session_state["current_user"]
is_admin_only = (current_user == ADMIN_SENTINEL)
display_user = tr("維護者", "Admin") if is_admin_only else current_user
is_admin = is_admin_only or (not ADMIN_PASSWORD) or bool(st.session_state.get("_is_admin"))
MENUS = ADMIN_MENUS if is_admin else STUDENT_MENUS

# ---------------------------------------------------------------------
# 頂部標題 ＋ 護眼模式切換 ＋ 語言切換 ＋ 使用者狀態列
# ---------------------------------------------------------------------
render_app_header("📚 我愛背單字", "📚 Vocab Master")

with st.container(key="user_bar"):
    if is_admin_only:
        ub1, ub2 = st.columns([3.8, 1.4])
        ub1.markdown(
            f"<span class='admin-pill' style='margin-left:0; padding:4px 11px; font-size:13px;'>"
            f"{tr('🔧 維護者模式（不計入學生名單）', '🔧 Admin Mode (not listed as student)')}</span>",
            unsafe_allow_html=True,
        )
        if ub2.button(tr("退出維護者", "Exit Admin"), key="btn_switch_user", **W_BTN):
            _clear_session_learning_state()
            st.session_state["_is_admin"] = False
            st.session_state.pop("current_user", None)
            st.rerun()
    else:
        ub1, ub2, ub3 = st.columns([3, 1.2, 1.2])
        _dirty = bool(st.session_state.get("_user_dirty"))
        _dot_cls = "user-dot dirty" if _dirty else "user-dot"
        _sync_tip = tr("尚有未同步進度", "Unsynced changes") if _dirty else tr("雲端已同步", "Synced to cloud")
        _admin_tag = f"<span class='admin-pill'>{tr('🔧 維護者', '🔧 Admin')}</span>" if (ADMIN_PASSWORD and is_admin) else ""
        ub1.markdown(
            f"<span class='user-pill' title='{_sync_tip}'><span class='{_dot_cls}'></span>👤 {html.escape(str(current_user))}</span>{_admin_tag}",
            unsafe_allow_html=True,
        )
        if ub2.button(
            tr("💾 同步進度", "💾 Sync"),
            key="btn_sync_now",
            **W_BTN,
            help=tr("立刻將目前的背誦位置與熟練度寫入雲端", "Save your current progress and mastery to the cloud now"),
        ):
            with st.spinner(tr("同步中…", "Syncing…")):
                ok = flush_user_profile(force=True)
            if ok:
                st.session_state["_flash"] = tr(
                    f"「{current_user}」的學習進度已同步到雲端！",
                    f"Progress for '{current_user}' synced to cloud!",
                )
            else:
                st.session_state["_warn"] = tr(
                    "同步失敗（網路或 Google 限速），請稍後再試。",
                    "Sync failed (network or Google rate limit). Please try again shortly.",
                )
            st.rerun()
        if ub3.button(tr("登出 / 切換", "Sign Out"), key="btn_switch_user", **W_BTN):
            flush_user_profile(force=False)
            _clear_session_learning_state()
            st.session_state.pop("current_user", None)
            st.session_state["_clear_tok_ls"] = True
            _set_qp("u", "")
            _set_qp("_rt", "")
            st.rerun()


def top_choice(label, options, key):
    """頁面頂端的橫向選單；舊版 Streamlit 沒有 segmented_control 就退回橫向單選。"""
    fmt = lbl_opt
    if hasattr(st, "segmented_control"):
        if key in st.session_state and st.session_state[key] not in options:
            fallback = st.session_state.get(f"_last_{key}", options[0])
            st.session_state[key] = fallback if fallback in options else options[0]
        v = st.segmented_control(label, options, default=options[0], key=key, label_visibility="collapsed",
                                 format_func=fmt, **_wide(st.segmented_control))
        if v in options:
            return v
        fallback = st.session_state.get(f"_last_{key}", options[0])
        return fallback if fallback in options else options[0]
    _clamp_state(key, options)
    return st.radio(label, options, horizontal=True, key=key, label_visibility="collapsed", format_func=fmt)


prev_menu = st.session_state.get("_last_menu_sel")
prev_level = st.session_state.get("_last_level_sel")
main_menu = top_choice(tr("功能", "Section"), MENUS, "menu_sel")
selected_level = top_choice(tr("級別", "Level"), LEVELS, "level_sel")
st.session_state["_last_menu_sel"], st.session_state["_last_level_sel"] = main_menu, selected_level

if ((prev_menu and prev_menu != main_menu) or (prev_level and prev_level != selected_level)) and st.session_state.get("_user_dirty"):
    if not flush_user_profile(force=True):
        st.session_state["_warn"] = tr(
            "進度同步失敗（網路或 Google 限速），資料仍暫存在本機，稍後會自動重試。",
            "Cloud sync failed. Your progress is still kept locally and will retry soon.",
        )

if main_menu in ("背誦單字", "我是拼字王", "口說王"):
    speech_init()
if main_menu == "口說王":
    speaking_init()

current_sheet_name = selected_level

if st.session_state.get("_flash"):
    st.success(st.session_state.pop("_flash"))
if st.session_state.get("_warn"):
    st.warning(st.session_state.pop("_warn"))

# ---------------------------------------------------------------------
# 讀取單字資料（只留常用欄位，長文字延後到需要時才讀）
# ---------------------------------------------------------------------
LIGHT_COLS = ['id', 'word', 'phonetic', 'part_of_speech', 'definition', 'unit_tag', 'srs_stage']
LONG_COLS = ['advanced_sentence', 'basic_sentence', 'collocations']
LONG_IDX = [HEADERS.index(c) for c in LONG_COLS]
ROW_FETCH_MAX_RANGES = 25


def _rows_to_df(all_values, columns):
    if len(all_values) > 1:
        pos = {}
        for i, h in enumerate(all_values[0]):
            pos.setdefault(str(h).strip().lower(), i)
        body = all_values[1:]
        data = {c: ([(r[pos[c]] if pos[c] < len(r) else "") for r in body] if c in pos else [""] * len(body))
                for c in columns}
        return pd.DataFrame(data, columns=list(columns))
    return pd.DataFrame(columns=list(columns))


def _finish_df(df_temp):
    df_temp = df_temp[df_temp['word'].str.strip() != ''].reset_index(drop=True)

    def normalize_tag(tag):
        t = str(tag).strip()
        if '>' in t:
            parts = t.split('>', 1)
            return f"{parts[0].strip()} > {parts[1].strip()}"
        return t

    norm_map = {u: normalize_tag(u) for u in df_temp['unit_tag'].unique()}
    df_temp['unit_tag'] = df_temp['unit_tag'].map(norm_map)
    sem_map, unit_map = {}, {}
    for u in set(norm_map.values()):
        if '>' in u:
            a, b = u.split('>', 1)
            sem_map[u], unit_map[u] = a.strip(), b.strip()
        else:
            sem_map[u], unit_map[u] = "", ""
    df_temp['_sem'] = df_temp['unit_tag'].map(sem_map).astype('category')
    df_temp['_unit'] = df_temp['unit_tag'].map(unit_map).astype('category')
    df_temp.attrs["unit_tags"] = tuple(sem_map.keys())
    df_temp.attrs["unique_words"] = int(df_temp['word'].str.strip().str.lower().nunique()) if not df_temp.empty else 0
    return df_temp


@st.cache_resource(ttl=300, show_spinner=False)
def load_vocab_dataframe(_worksheet, cache_key):
    res = _worksheet.batch_get(["A1:J1", "A2:E", "F2:F", "I2:J"])
    hdr = [str(h).strip().lower() for h in (res[0][0] if res[0] else [])]
    if hdr and hdr[:len(HEADERS)] != HEADERS:
        raise ValueError("試算表第 1 列（標題列）必須依序是：" + ", ".join(HEADERS))
    n = max(len(res[1]), len(res[2]), len(res[3]))
    if n == 0:
        return _finish_df(pd.DataFrame(columns=LIGHT_COLS + ['_has_adv', '_row'], dtype=object))

    def col(rows, i):
        return [(r[i] if i < len(r) else "") for r in rows] + [""] * (n - len(rows))
    data = {c: col(res[1], i) for i, c in enumerate(HEADERS[:5])}
    data['unit_tag'], data['srs_stage'] = col(res[3], 0), col(res[3], 1)
    df_temp = pd.DataFrame(data, columns=LIGHT_COLS)
    df_temp['_has_adv'] = pd.Series(col(res[2], 0), dtype=object).str.strip().ne('').to_numpy()
    df_temp['_row'] = range(2, n + 2)
    return _finish_df(df_temp)


def load_vocab_full(_worksheet):
    return _finish_df(_rows_to_df(_worksheet.get_all_values(), HEADERS))


def drop_caches():
    load_vocab_dataframe.clear()
    st.session_state.pop("_long_cache", None)
    st.session_state["data_ver"] = st.session_state.get("data_ver", 0) + 1


def _row_groups(rows, gap=3):
    groups = []
    for r in sorted(set(int(x) for x in rows)):
        if groups and r - groups[-1][1] <= gap + 1:
            groups[-1][1] = r
        else:
            groups.append([r, r])
    return groups


def fetch_long_text(ws, wanted):
    out = {}
    try:
        groups = _row_groups([r for _, r in wanted.values()])
        for k in range(0, len(groups), ROW_FETCH_MAX_RANGES):
            for block in ws.batch_get([f"A{a}:H{b}" for a, b in groups[k:k + ROW_FETCH_MAX_RANGES]]):
                for cells in block:
                    if len(cells) < 2:
                        continue
                    rid = str(cells[0]).strip()
                    if (rid in wanted and rid not in out
                            and str(cells[1]).strip().lower() == wanted[rid][0].strip().lower()):
                        out[rid] = {c: (cells[i] if i < len(cells) else "")
                                    for c, i in zip(LONG_COLS, LONG_IDX)}
        return out, ""
    except Exception as e:
        return {}, str(e)


def get_page_long_text(orig):
    wanted = {str(i): (w, int(r)) for i, w, r in zip(orig['id'], orig['word'], orig['_row'])}
    key = (current_sheet_name, tuple(sorted(wanted)))
    cache = st.session_state.get("_long_cache")
    if cache and cache["key"] == key:
        return cache["data"], ""
    data, err = fetch_long_text(active_worksheet, wanted)
    if not err and len(data) < len(wanted):
        err = "有幾筆資料在雲端已被改動或刪除，請重新整理網頁後再試。"
    if not err:
        st.session_state["_long_cache"] = {"key": key, "data": data}
    return data, err


def ensure_flash_long(queue, idx, ahead=8):
    todo = [d for d in queue[idx: idx + ahead] if not d.get("_long")]
    if not todo:
        return
    data, err = fetch_long_text(active_worksheet, {str(d["id"]): (d["word"], int(d["_row"])) for d in todo})
    if err:
        st.warning(f"例句／搭配詞暫時讀不到（{err}），先只顯示中文釋義。")
    for d in todo:
        d.update(data.get(str(d["id"]), {}))
        d["_long"] = True


try:
    with st.spinner(tr("⏳ 正在從雲端載入單字資料庫...", "⏳ Loading vocabulary from cloud...")):
        active_worksheet = get_active_worksheet(gs_client, st.secrets["sheet_url"], current_sheet_name)
        df_vocab = load_vocab_dataframe(active_worksheet, current_sheet_name)
except Exception as e:
    st.error(tr(f"連線或讀取 Google 試算表發生錯誤：{e}", f"Error loading Google Sheet: {e}"))
    st.stop()

unique_words = df_vocab.attrs.get("unique_words", 0)
_lv_disp = lbl_opt(selected_level)
if main_menu in ("新增單字", "字彙管理"):
    st.metric(
        label=tr(f"{selected_level}　雲端單字量", f"{_lv_disp} · Cloud Vocabulary"),
        value=tr(f"{unique_words} 個單字／{len(df_vocab)} 筆", f"{unique_words} words / {len(df_vocab)} entries"),
        help=tr(
            "「筆」= 資料列數；同一個單字有多個詞性、或出現在不同單元時，會算多筆。",
            "Entries = rows in sheet (a word with multiple parts of speech or units counts as multiple entries)."
        ),
    )
elif main_menu != "學生管理":
    st.caption(tr(
        f"{selected_level}　共 {unique_words} 個單字／{len(df_vocab)} 筆",
        f"{_lv_disp} · {unique_words} words / {len(df_vocab)} entries",
    ))


# ---------------------------------------------------------------------
# 解析貼上的單字清單
# ---------------------------------------------------------------------
def parse_line(line):
    parts = [p.strip() for p in re.sub(r'^\d+[\.\)、\s]+', '', line).strip().split('|')] + [""] * 5
    word, pos, definition, eng, sent, colloc = parts[:6]
    return {"word": word, "phonetic": "", "part_of_speech": pos or ("phr." if " " in word else "n."),
            "definition": definition, "advanced_sentence": eng, "basic_sentence": sent,
            "collocations": colloc} if word else None


def parse_csv_records(raw_csv, fallback_unit_tag=""):
    """解析整批匯入 CSV（支援多學期／多課次 unit_tag；自動相容 BOM 與含逗號引號欄位）。"""
    text = (raw_csv or "").lstrip("\ufeff").strip()
    if not text:
        return []
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return []
    recs = []
    for row in reader:
        norm = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        word = norm.get("word") or norm.get("單字") or ""
        if not word:
            continue
        pos = norm.get("part_of_speech") or norm.get("pos") or norm.get("詞性") or ("phr." if " " in word else "n.")
        ut = norm.get("unit_tag") or norm.get("單元") or norm.get("課次") or fallback_unit_tag
        recs.append({
            "word": word,
            "phonetic": norm.get("phonetic", ""),
            "part_of_speech": pos,
            "definition": norm.get("definition") or norm.get("中文釋義") or "",
            "advanced_sentence": norm.get("advanced_sentence") or norm.get("英文釋義") or "",
            "basic_sentence": norm.get("basic_sentence") or norm.get("例句") or "",
            "collocations": norm.get("collocations") or norm.get("搭配詞") or "",
            "unit_tag": ut,
        })
    return recs


def ai_prompt_text(level):
    return f"""請幫我整理英文單字，對象是台灣的「{level}」學生。我會在最後貼上單字清單，請每個單字輸出一行，格式固定為（用 | 分隔；不要加編號、不要加表格、不要加程式碼區塊、不要加任何說明文字）：
單字 | 詞性 | 中文釋義 | 英文釋義 | 例句 | 搭配詞

格式範例：
torture | n. | 酷刑；折磨 | The act of causing great pain to someone as punishment, or something very unpleasant. | Waiting for the exam results was torture. | under torture / torture chamber
torture | v. | 折磨；使痛苦 | To cause someone great pain or suffering. | The noise tortured me all night. | be tortured by / torture oneself

規則：
1. 中文用繁體中文（台灣用語），釋義簡短。
2. 詞性用縮寫：n. v. adj. adv. prep. conj. pron. phr.；一個單字有多個常見詞性時，每個詞性各寫一行，而且每一行的中文釋義、英文釋義、例句、搭配詞都要對應「該詞性」的意思，不可以複製貼上同一份。名詞寫名詞的意思（例如「酷刑」），動詞寫動詞的意思（例如「折磨」）。
3. 英文釋義用簡單英文寫一句話，不要在釋義裡直接使用該單字。
4. 例句要自然、日常、母語者真的會說；字義必須符合該行的中文與詞性；難度適合「{level}」學生；不要荒謬、誇張或硬湊的句子。
5. 搭配詞給 2～3 個母語者真實常用的，用 / 分隔；沒把握就少給，不要編造。
6. 不確定的欄位請留空，但必須保留 | 分隔符，確保每行都剛好有 6 個欄位。
7. 各欄位內容中不要出現 | 符號。

單字清單：
（把單字貼在這裡）"""


# ---------------------------------------------------------------------
# 單字庫存檔
# ---------------------------------------------------------------------
def save_all_vocab_to_sheet(_worksheet, df):
    try:
        out = df.reindex(columns=HEADERS).fillna("").astype(str)
        rows = [HEADERS] + out.values.tolist()
        if len(rows) + 1 > _worksheet.row_count:
            _worksheet.resize(rows=len(rows) + 200)
        _worksheet.update(values=rows, range_name="A1", value_input_option="RAW")
        try:
            _worksheet.batch_clear([f"A{len(rows) + 1}:J"])
        except Exception as ce:
            if "exceeds grid limits" not in str(ce).lower():
                raise
        drop_caches()
        return True, "成功"
    except Exception as e:
        return False, str(e)


def delete_rows(match):
    drop_caches()
    df = load_vocab_full(active_worksheet)
    df = df[~match(df)].copy()
    if not df.empty:
        df['id'] = range(1, len(df) + 1)
    return save_all_vocab_to_sheet(active_worksheet, df)


def get_next_id(df):
    ids = pd.to_numeric(df['id'], errors='coerce').dropna()
    return int(ids.max()) + 1 if not ids.empty else 1


def persist_changes(_worksheet, df_after, new_rows, updated, was_empty):
    if updated or was_empty:
        return save_all_vocab_to_sheet(_worksheet, df_after)
    if not new_rows:
        return True, "沒有變更"
    try:
        values = [[str(r.get(h, '')) for h in HEADERS] for r in new_rows]
        try:
            _worksheet.append_rows(values, value_input_option="RAW", insert_data_option="INSERT_ROWS", table_range="A1")
        except TypeError:
            _worksheet.append_rows(values, value_input_option="RAW", table_range="A1")
        drop_caches()
        return True, "成功"
    except Exception as e:
        return False, str(e)


def merge_records(df_current, records, unit_tag):
    new_rows = []
    updated = False
    stats = {"new": 0, "updated": 0, "same": 0}
    next_id = get_next_id(df_current)

    existing_idx = {}
    if not df_current.empty:
        for idx, w, p, u in zip(
            df_current.index,
            df_current['word'].astype(str).str.strip().str.lower(),
            df_current['part_of_speech'].astype(str).str.strip().str.lower(),
            df_current['unit_tag'].astype(str).str.strip(),
        ):
            existing_idx.setdefault((w, p, u), idx)

    new_by_key = {}
    for data in records:
        word = str(data.get('word', '')).strip()
        pos = str(data.get('part_of_speech', '')).strip()
        rec_unit = str(data.get('unit_tag', '') or '').strip() or unit_tag
        if not word:
            continue
        k = (word.lower(), pos.lower(), rec_unit)

        if k in existing_idx:
            idx = existing_idx[k]
            changed = False
            for col in ['definition', 'advanced_sentence', 'basic_sentence', 'collocations']:
                v = str(data.get(col, '') or '').strip()
                if v and str(df_current.at[idx, col]) != v:
                    df_current.at[idx, col] = v
                    changed = True
            if changed:
                updated = True
                stats["updated"] += 1
            else:
                stats["same"] += 1
        elif k in new_by_key:
            row_ref = new_by_key[k]
            changed = False
            for col in ['definition', 'advanced_sentence', 'basic_sentence', 'collocations']:
                v = str(data.get(col, '') or '').strip()
                if v and str(row_ref[col]) != v:
                    row_ref[col] = v
                    changed = True
            stats["updated" if changed else "same"] += 1
        else:
            new_row = {
                'id': next_id,
                'word': word,
                'phonetic': '',
                'part_of_speech': pos,
                'definition': data.get('definition', ''),
                'advanced_sentence': data.get('advanced_sentence', ''),
                'basic_sentence': data.get('basic_sentence', ''),
                'collocations': data.get('collocations', ''),
                'unit_tag': rec_unit,
                'srs_stage': 0
            }
            next_id += 1
            new_rows.append(new_row)
            new_by_key[k] = new_row
            stats["new"] += 1

    if new_rows:
        df_current = pd.concat([df_current, pd.DataFrame(new_rows)], ignore_index=True)
    return df_current, new_rows, updated, stats


def result_text(stats):
    parts = [f"新增 {stats['new']} 筆"]
    if stats["updated"]:
        parts.append(f"更新 {stats['updated']} 筆")
    if stats["same"]:
        parts.append(f"重複略過 {stats['same']} 筆")
    return "、".join(parts)


def clean_rows(df):
    rows = []
    has_ut = "unit_tag" in df.columns
    for _, row in df.iterrows():
        rec = {}
        for c in EDIT_COLS:
            v = row.get(c)
            rec[c] = "" if pd.isna(v) else str(v).strip()
        if has_ut:
            uv = row.get("unit_tag")
            rec["unit_tag"] = "" if pd.isna(uv) else str(uv).strip()
        if rec["word"]:
            rows.append(rec)
    return rows


# ---------------------------------------------------------------------
# 學期 / 單元
# ---------------------------------------------------------------------
def parse_lesson_number(unit_str):
    s = str(unit_str).strip()
    for name in sorted(LESSON_NO, key=len, reverse=True):
        if name in s:
            return LESSON_NO[name]
    m = re.search(r"第\s*(\d+)\s*課", s)
    if m:
        return int(m.group(1))
    for k, v in (('上', 1), ('中', 2), ('下', 3)):
        if k in s:
            return v
    return 999


def sem_sort_key(sem):
    return (SEM_ORDER.index(sem) if sem in SEM_ORDER else 999, sem)


def get_hierarchical_units(df):
    semesters = []
    semester_to_units = {}
    if 'unit_tag' in df.columns:
        for ut in (df.attrs.get("unit_tags") or df['unit_tag'].dropna().unique()):
            ut_str = str(ut).strip()
            if not ut_str or '>' not in ut_str:
                continue
            sem, un = ut_str.split('>', 1)
            sem = sem.strip()
            un = un.strip()
            if sem not in semesters:
                semesters.append(sem)
            semester_to_units.setdefault(sem, [])
            if un not in semester_to_units[sem]:
                semester_to_units[sem].append(un)

    for sem in semester_to_units:
        semester_to_units[sem].sort(key=parse_lesson_number)

    return sorted(semesters, key=sem_sort_key), semester_to_units


def scope_mask(df, sem, unit):
    if sem == ALL_SEM:
        return pd.Series(True, index=df.index)
    m = df['_sem'] == sem
    return m if unit == ALL_UNIT else (m & (df['_unit'] == unit))


def scoped(df, sem, unit):
    return df if sem == ALL_SEM else df[scope_mask(df, sem, unit)]


def _count_maps(df):
    sem_c = {str(k): int(v) for k, v in df['_sem'].value_counts().items()}
    unit_c = {(str(a), str(b)): int(n)
              for (a, b), n in df.groupby(['_sem', '_unit'], observed=True).size().items()}
    return sem_c, unit_c


def _disp_sem(v):
    if not IS_EN:
        return v
    if v == ALL_SEM:
        return LABEL_EN[ALL_SEM]
    return f"{SEM_EN[v]} ({v})" if v in SEM_EN else v


def _disp_unit(v):
    if not IS_EN:
        return v
    if v == ALL_UNIT:
        return LABEL_EN[ALL_UNIT]
    if v in LESSON_NO:
        return f"Lesson {LESSON_NO[v]}"
    n = parse_lesson_number(v)
    return f"Lesson {n}" if n < 10**8 else v


def sem_label_fn(df):
    sem_c, _ = _count_maps(df)
    return lambda v: f"{_disp_sem(v)} ({len(df)})" if v == ALL_SEM else f"{_disp_sem(v)} ({sem_c.get(v, 0)})"


def unit_label_fn(df, sem):
    _, unit_c = _count_maps(df)
    total = len(df) if sem == ALL_SEM else sum(n for (a, _b), n in unit_c.items() if a == sem)
    return lambda v: f"{_disp_unit(v)} ({total})" if v == ALL_UNIT else f"{_disp_unit(v)} ({unit_c.get((sem, v), 0)})"


# ---------------------------------------------------------------------
# UI 小工具
# ---------------------------------------------------------------------
def scope_picker(df, prefix, sem_label, unit_label):
    semesters, sem_to_units = get_hierarchical_units(df)
    sem_opts = [ALL_SEM] + semesters
    sem_key = f"{prefix}_sem_{selected_level}"
    _clamp_state(sem_key, sem_opts, ALL_SEM)
    c1, c2 = st.columns(2, gap="medium")
    sem = c1.selectbox(sem_label, sem_opts, key=sem_key, format_func=sem_label_fn(df))
    unit_opts = [ALL_UNIT] + sem_to_units.get(sem, [])
    unit_key = f"{prefix}_unit_{selected_level}"
    _clamp_state(unit_key, unit_opts, ALL_UNIT)
    unit = c2.selectbox(unit_label, unit_opts, key=unit_key,
                        format_func=unit_label_fn(df, sem), disabled=(sem == ALL_SEM))
    return sem, (ALL_UNIT if sem == ALL_SEM else unit)


def esc(x):
    return html.escape(str(x))


def hint_html(word):
    return "".join("<span class='slot'></span>" if c.isalpha() else "<span class='slot-gap'></span>" for c in word)


def stage_stars(stage):
    return "".join(f"<span class='{'on' if i < stage else 'off'}'>{'★' if i < stage else '☆'}</span>" for i in range(5))


def _word_variant_pattern(token):
    w = token.strip()
    low = w.lower()
    pats = [re.escape(w) + r'\w*']
    if len(low) > 3 and low.endswith('e'):
        pats.append(re.escape(w[:-1]) + r'(?:ing|ed|es|er|ers|est|able|ible|ion|ions|ation|ations)\b')
    if len(low) > 3 and low.endswith('y') and low[-2] not in 'aeiou':
        pats.append(re.escape(w[:-1]) + r'i(?:ed|es|er|ers|est|ly|ness)\b')
    if len(low) > 2 and low[-1] not in 'aeiouwxy' and low[-2] in 'aeiou':
        pats.append(re.escape(w + w[-1]) + r'(?:ed|ing|er|ers|est)\b')
    return '(?:' + '|'.join(pats) + ')'


def mask_word(text, word, repl="____"):
    if not text or not word:
        return text
    parts = [p for p in word.strip().split() if p]
    if not parts:
        return text
    if len(parts) == 1:
        pat = r'\b' + _word_variant_pattern(parts[0])
    else:
        pat = r'\b' + _word_variant_pattern(parts[0]) + r'(?:\s+' + r'\s+'.join(re.escape(p) for p in parts[1:]) + r')\b'
    return re.sub(pat, repl, text, flags=re.IGNORECASE)


def spelling_diff_html(user_ans, target_word):
    a = " ".join(str(user_ans).strip().lower().split())
    b = " ".join(str(target_word).strip().lower().split())
    sm = difflib.SequenceMatcher(None, a, b)
    u_out, t_out = [], []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        ua, tb = esc(a[i1:i2]), esc(b[j1:j2])
        if tag == "equal":
            u_out.append(ua)
            t_out.append(tb)
        else:
            if ua:
                u_out.append(f"<span class='sp-err'>{ua}</span>")
            if tb:
                t_out.append(f"<span class='sp-fix'>{tb}</span>")
    u_disp = "".join(u_out) or f"<span style='opacity:.6'>{tr('（空白）', '(blank)')}</span>"
    t_disp = "".join(t_out)
    return (
        f"<div class='sp-diff'>"
        f"<div><span class='sp-diff-lbl'>{tr('你拼的：', 'Yours: ')}</span>{u_disp}</div>"
        f"<div><span class='sp-diff-lbl'>{tr('正確為：', 'Answer: ')}</span>{t_disp}</div>"
        f"</div>"
    )


def norm_answer(s):
    return " ".join(str(s).lower().split())


def save_row_edits(changes, orig):
    try:
        ids = active_worksheet.col_values(1)
        words = active_worksheet.col_values(2)
        row_of = {}
        for i, v in enumerate(ids):
            row_of.setdefault(str(v).strip(), i + 1)
        orig_word = dict(zip(orig['id'].astype(str), orig['word']))
        data, applied, skipped = [], 0, 0
        for rid, vals in changes.items():
            rn = row_of.get(rid)
            if (not vals['word'] or not rn or rn > len(words)
                    or str(words[rn - 1]).strip().lower() != str(orig_word.get(rid, '')).strip().lower()):
                skipped += 1
                continue
            data.append({"range": f"B{rn}", "values": [[vals['word']]]})
            data.append({"range": f"D{rn}:H{rn}", "values": [[vals[c] for c in EDIT_COLS[1:]]]})
            applied += 1
        if data:
            active_worksheet.batch_update(data, value_input_option="RAW")
        drop_caches()
        return True, applied, skipped, ""
    except Exception as e:
        return False, 0, 0, str(e)


def _num(v):
    x = pd.to_numeric(v, errors="coerce")
    return 0 if pd.isna(x) else x


FLASH_COLS = ["id", "word", "part_of_speech", "definition", "_row"]


def build_flash_queue(df, order_mode, seed=None):
    items = df[FLASH_COLS].to_dict("records")
    for d in items:
        d["_stage"] = get_user_stage(current_sheet_name, d["word"], d["part_of_speech"])
    if order_mode == "依編號順序":
        items.sort(key=lambda d: _num(d.get("id")))
    else:
        rng = random.Random(seed) if seed is not None else random
        rng.shuffle(items)
        if order_mode == "不熟的優先":
            items.sort(key=lambda d: d["_stage"])
    return items


# ---------------------------------------------------------------------
# 批次匯入：先預覽、確認後才寫入
# ---------------------------------------------------------------------
def start_batch_preview(records, unit_tag, raw_text, is_csv=False):
    existing = set(zip(
        df_vocab['word'].str.strip().str.lower(),
        df_vocab['part_of_speech'].str.strip().str.lower(),
        df_vocab['unit_tag'].astype(str).str.strip()
    ))
    rows = []
    units_seen = set()
    for r in records:
        ru = (r.get("unit_tag") or "").strip() or unit_tag
        units_seen.add(ru)
        key = (r["word"].strip().lower(), r["part_of_speech"].strip().lower(), ru)
        status = "已存在（會更新）" if key in existing else "新增"
        row_obj = {"status": status, **{c: r.get(c, "") for c in EDIT_COLS}}
        if is_csv or len(units_seen) > 1 or ru != unit_tag:
            row_obj["unit_tag"] = ru
        rows.append(row_obj)
    multi_unit = is_csv or len(units_seen) > 1 or any(u != unit_tag for u in units_seen)
    if multi_unit:
        for row_obj in rows:
            row_obj.setdefault("unit_tag", unit_tag)
    st.session_state["preview_token"] = st.session_state.get("preview_token", 0) + 1
    st.session_state["pending_batch"] = {
        "rows": rows, "unit_tag": unit_tag, "sheet": current_sheet_name,
        "raw_text": raw_text, "token": st.session_state["preview_token"],
        "multi_unit": multi_unit, "is_csv": is_csv, "unit_count": len(units_seen),
    }
    st.rerun()


def render_batch_preview():
    pb = st.session_state["pending_batch"]
    multi_unit = bool(pb.get("multi_unit"))
    target_desc = (
        f"`{pb['sheet']}`（跨 **{pb.get('unit_count', 1)}** 個單元／課次，依 CSV 的 `unit_tag` 自動分配）"
        if multi_unit else f"`{pb['sheet']} ({pb['unit_tag']})`"
    )
    st.subheader("🔍 請先檢查，確認後才會寫入雲端")
    st.markdown(f"**目標：** {target_desc}　共 **{len(pb['rows'])}** 筆")

    wrong_sheet = pb["sheet"] != current_sheet_name
    if wrong_sheet:
        st.warning(f"這批資料是要匯入「{pb['sheet']}」的，目前選的級別是「{current_sheet_name}」。請切回該級別再確認，或按取消。")

    large_batch = len(pb["rows"]) > 300
    preview_cols = EDIT_COLS + (["unit_tag"] if multi_unit else [])
    if large_batch:
        st.caption("資料量超過 300 筆，為保持流暢先顯示前 100 筆預覽；確認後將一次寫入全部資料。")
        st.dataframe(pd.DataFrame(pb["rows"][:100]), hide_index=True, **W_EDIT)
        edited = None
    else:
        st.caption("檢查重點：單字和中文有沒有切對位置？詞性對嗎？例句自然嗎？　"
                   "點兩下格子可以直接修改；不要的整列，選取最左邊的框後按 Delete 刪除。「狀態」只是初步判斷。")
        col_cfg = {
            "status": st.column_config.TextColumn("狀態", width="small"),
            "word": st.column_config.TextColumn("單字", width="small", required=True),
            "part_of_speech": st.column_config.TextColumn("詞性", width="small"),
            "definition": st.column_config.TextColumn("中文釋義", width="medium"),
            "advanced_sentence": st.column_config.TextColumn("英文釋義", width="large"),
            "basic_sentence": st.column_config.TextColumn("例句", width="large"),
            "collocations": st.column_config.TextColumn("搭配詞", width="medium"),
        }
        if multi_unit:
            col_cfg["unit_tag"] = st.column_config.TextColumn("單元／課次", width="medium")
        edited = st.data_editor(
            pd.DataFrame(pb["rows"]).astype({c: "string" for c in preview_cols}),
            key=f"batch_preview_{pb['token']}",
            num_rows="dynamic",
            hide_index=True,
            **W_EDIT,
            disabled=["status"],
            column_config=col_cfg,
        )

    c1, c2 = st.columns(2)
    if c1.button("確認寫入雲端", type="primary", **W_BTN, disabled=wrong_sheet):
        rows = clean_rows(pd.DataFrame(pb["rows"])) if large_batch else clean_rows(edited)
        if not rows:
            st.warning("表格裡沒有可寫入的單字。")
        else:
            with st.spinner(f"寫入 {len(rows)} 筆資料到雲端中…"):
                drop_caches()
                df_current = load_vocab_full(active_worksheet)
                was_empty = df_current.empty
                df_current, new_rows, updated, stats = merge_records(df_current, rows, pb["unit_tag"])
                ok, msg = persist_changes(active_worksheet, df_current, new_rows, updated, was_empty)
            if not ok:
                st.error(f"寫入失敗：{msg}")
                st.stop()
            st.session_state["_flash"] = f"匯入完成：{result_text(stats)}"
            st.session_state["clear_paste"] = True
            st.session_state["clear_csv_paste"] = True
            st.session_state.pop("pending_batch", None)
            st.rerun()
    if c2.button("取消，不寫入", **W_BTN):
        if pb.get("is_csv"):
            st.session_state["csv_paste_restore"] = pb["raw_text"]
        else:
            st.session_state["paste_restore"] = pb["raw_text"]
        st.session_state.pop("pending_batch", None)
        st.rerun()


# ---------------------------------------------------------------------
# 維護者專屬：學生管理（進度總覽、刪減測試暱稱、幫學生改名、匯出報表）
# ---------------------------------------------------------------------
def student_manager():
    if not ADMIN_PASSWORD:
        st.info("💡 提示：目前尚未設定 `admin_password`，所有使用者都能看到管理頁籤。建議到 Streamlit Secrets 新增一行 `admin_password = \"你的管理密碼\"`，之後一般學生就只會看到「背誦單字」、「拼字王」與「口說王」。")

    try:
        vals = _ensure_user_sheet(user_ws)
    except Exception as e:
        st.error(f"讀取學生進度失敗：{e}")
        return

    records = []
    for r in vals[1:]:
        if not r or not r[0].strip() or r[0].strip() == ADMIN_SENTINEL:
            continue
        nm = r[0].strip()
        prog = _unpack_json(r[1] if len(r) > 1 else "")
        has_pin = bool(r[2 + len(LEVELS)].strip()) if len(r) > 2 + len(LEVELS) else False
        row_rec = {"nickname": nm, "pin_state": "🔒 已設定" if has_pin else "🔓 待設定", "last_pos": _format_last_pos(prog)}
        total_m = 0
        for i, lv in enumerate(LEVELS):
            smap = _unpack_json(r[2 + i] if len(r) > 2 + i else "")
            stages = [parse_stage(v) for v in smap.values() if parse_stage(v) > 0]
            m_cnt = sum(1 for x in stages if x >= 4)
            total_m += m_cnt
            row_rec[lv] = f"{m_cnt} / {len(stages)}"
        row_rec["total_mastered"] = total_m
        records.append(row_rec)

    c_m1, c_m2 = st.columns(2)
    c_m1.metric("已建立暱稱人數", f"{len(records)} 人")
    c_m2.metric("累計熟練字次（4★ 以上）", f"{sum(x['total_mastered'] for x in records)} 筆")

    if not records:
        st.info("目前還沒有任何學習者紀錄。")
        return

    with st.expander("📋 學生進度總覽（各級別顯示「已熟練 4★+ / 已背過 1★+」；勾選可刪除暱稱）", expanded=True):
        tbl = pd.DataFrame({
            "delete": [False] * len(records),
            "nickname": [x["nickname"] for x in records],
            "pin_state": [x["pin_state"] for x in records],
            "國中部": [x["國中部"] for x in records],
            "高中部": [x["高中部"] for x in records],
            "TOEIC": [x["TOEIC"] for x in records],
            "last_pos": [x["last_pos"] for x in records],
        })
        ctr = st.session_state.get("udel_ctr", 0)
        ed = st.data_editor(
            tbl, key=f"udel_{ctr}_{len(records)}", num_rows="fixed", hide_index=True,
            disabled=["nickname", "pin_state", "國中部", "高中部", "TOEIC", "last_pos"], **W_EDIT,
            column_config={
                "delete": st.column_config.CheckboxColumn("刪除", width="small"),
                "nickname": st.column_config.TextColumn("暱稱", width="small"),
                "pin_state": st.column_config.TextColumn("PIN 狀態", width="small"),
                "國中部": st.column_config.TextColumn("國中部（熟/背）", width="small"),
                "高中部": st.column_config.TextColumn("高中部（熟/背）", width="small"),
                "TOEIC": st.column_config.TextColumn("TOEIC（熟/背）", width="small"),
                "last_pos": st.column_config.TextColumn("最後學習位置", width="large"),
            },
        )
        picked = [str(nm) for nm in ed.loc[ed["delete"].fillna(False).astype(bool), "nickname"]]
        if picked and st.button(f"刪除勾選的 {len(picked)} 位暱稱", type="primary", **W_BTN, key="udel_btn"):
            with st.spinner("刪除中…"):
                try:
                    delete_user_nicknames(user_ws, picked)
                except Exception as e:
                    st.error(f"刪除失敗：{e}")
                    st.stop()
            st.session_state["udel_ctr"] = ctr + 1
            if any(nm.lower() == current_user.lower() for nm in picked):
                _clear_session_learning_state()
                st.session_state.pop("current_user", None)
                st.session_state["_clear_tok_ls"] = True
                _set_qp("u", "")
                _set_qp("_rt", "")
            st.session_state["_flash"] = f"已刪除 {len(picked)} 位暱稱紀錄"
            st.rerun()
        elif not picked:
            st.caption("勾選最左邊「刪除」欄可清理測試帳號或打錯字的暱稱（不影響單字庫）。")

    all_nicks = [x["nickname"] for x in records]

    with st.expander("🔑 幫學生重設 PIN（忘記密碼時用，完整保留原進度）"):
        st.caption("清除後，學生下次到登入頁輸入「原暱稱 ＋ 任意新的 4 位數字」就會自動綁定新 PIN，既有進度與熟練度完全不受影響。")
        pin_target = st.selectbox("選擇要重設 PIN 的學生", all_nicks, key="reset_pin_target")
        if st.button("清除該學生的 4 碼 PIN", type="primary", **W_BTN, key="reset_pin_btn"):
            with st.spinner("重設 PIN 中…"):
                ok, err = update_user_pin_hash(user_ws, pin_target, "")
            if not ok:
                st.warning(err)
            else:
                if pin_target.lower() == current_user.lower():
                    st.session_state["_user_pin_hash"] = ""
                    st.session_state["_clear_tok_ls"] = True
                st.session_state["_flash"] = f"已清除「{pin_target}」的 PIN！請他下次直接輸入原暱稱與新的 4 位數字登入即可。"
                st.rerun()

    with st.expander("✏️ 幫學生改名（完整保留原進度與熟練度）"):
        rc1, rc2 = st.columns(2)
        old_nm = rc1.selectbox("要改名的暱稱", all_nicks, key="rename_old")
        new_nm = rc2.text_input("改成新暱稱", placeholder="輸入正確暱稱（最多 20 字）", max_chars=20, key="rename_new")
        if st.button("確認改名", type="primary", **W_BTN, key="rename_btn"):
            with st.spinner("更新中…"):
                ok, res = rename_user_nickname(user_ws, old_nm, new_nm)
            if not ok:
                st.warning(res)
            else:
                if old_nm.lower() == current_user.lower():
                    st.session_state["current_user"] = res
                    _ph = st.session_state.get("_user_pin_hash", "")
                    if st.session_state.get("_user_remember") and _ph:
                        st.session_state["_save_tok_ls"] = make_device_token(res, _ph)
                st.session_state["_flash"] = f"已將「{old_nm}」改名為「{res}」，原進度與熟練度皆已保留！"
                st.rerun()

    export_df = pd.DataFrame([
        {"暱稱": x["nickname"], "PIN狀態": x["pin_state"], "國中部(熟練/已背)": x["國中部"], "高中部(熟練/已背)": x["高中部"],
         "TOEIC(熟練/已背)": x["TOEIC"], "最後學習位置": x["last_pos"]}
        for x in records
    ])
    st.download_button(
        "📥 下載所有學生進度總表（CSV）",
        data=export_df.to_csv(index=False).encode("utf-8-sig"),
        file_name="student_progress_summary.csv",
        mime="text/csv",
    )


# ---------------------------------------------------------------------
# 專家模式：國中部／TOEIC = 克漏字；高中部 = 文意選填
# ---------------------------------------------------------------------
BLANK_RE = re.compile(r'\[\[(.+?)\]\]')
PASSAGE_HEAD_RE = re.compile(r"^[ \t]*[#*>\-\s]*【([^】]+)】.*$", flags=re.M)
LETTERS = [chr(65 + i) for i in range(26)]
LEVEL_TYPES = {
    "國中部": ["藝術", "歷史", "財經", "醫療", "科學", "生活"],
    "高中部": ["藝術", "歷史", "財經", "醫療", "科學", "生活"],
    "TOEIC": ["購物", "公司", "旅遊", "文化", "財經", "退貨", "訂票", "退票", "改期"],
}


def _types():
    return LEVEL_TYPES[selected_level]


def _preview(p, n=24):
    return re.sub(r"\s+", " ", BLANK_RE.sub("＿＿", p["text"]))[:n]


def _parse_passages_input(raw_text, fallback_type, allowed_types):
    text = (raw_text or "").strip()
    if not text:
        return []
    marks = PASSAGE_HEAD_RE.split(text)
    items = []
    for k in range(1, len(marks) - 1, 2):
        ty = marks[k].strip()
        body = marks[k + 1].strip()
        if ty in allowed_types and body:
            items.append((ty, body))
    if not items:
        items = [(fallback_type.strip(), text)]
    return items


def article_prompt_text(level, words, n_blank, n_chars):
    types = LEVEL_TYPES[level]
    n = len(types)
    tlist = "、".join(types)
    fmt = (f"輸出格式：每篇文章的第一行單獨寫該篇的類型，用【】包起來（例如：【{types[0]}】），第二行開始才是文章；篇與篇之間空一行。"
           "不要編號、不要粗體、不要其他說明、不要程式碼區塊，也不要在文章後面附答案。")
    if level == "高中部":
        return f"""請幫我寫 {n} 篇英文短文，給台灣「高中部」程度的學生做「文意選填」練習。{n} 篇的類型依序為：{tlist}，每種類型各一篇。

要求：
1. 每篇長度約 {n_chars} 字，內容自然、通順、像母語者寫的，主題要符合該類型（「生活」類是日常或貼近生活的情境）。
2. 每篇從下方單字清單中選 {n_blank} 個放進文章，用法必須符合清單上的詞性與中文意思。同一篇內每個單字只用一次；{n} 篇之間也盡量不要重複使用同一個單字（清單單字不夠時才可以跨篇重複）。
3. 請挑適合該類型主題的單字放進去，不要硬塞。
4. 被選中的單字用兩層中括號包起來，例如：I [[decided]] to visit her.
5. 括號裡必須是單字「在文章中實際出現的樣子」（含 -ed、-ing、複數等變化），括號外不要再重複這個字。
6. 每個空格都要有足夠的上下文線索，讓答案是唯一合理的；空格不要放得太近。
7. {fmt}
8. 除了 [[ ]] 與【類型】之外，不要使用其他括號標記。

單字清單（單字 | 詞性 | 中文意思）：
{words}"""
    n_vocab = max(1, round(n_blank * 0.6))
    n_gram = max(1, n_blank - n_vocab)
    topic = ("主題以職場、商務與客服情境為主（例如電子郵件、公告、客服對話、通知信），並符合該篇的類型。"
             if level == "TOEIC" else "主題要符合該篇的類型（「生活」類是日常或貼近生活的情境）。")
    return f"""請幫我寫 {n} 篇英文短文，給台灣「{level}」程度的學生做「克漏字」練習（每格四選一）。{n} 篇的類型依序為：{tlist}，每種類型各一篇。

要求：
1. 每篇長度約 {n_chars} 字，內容自然、通順、像母語者寫的，{topic}
2. 每篇共 {n_vocab + n_gram} 個空格，分成兩種：
   (A) 單字題 {n_vocab} 個：從下方單字清單選字，寫成 [[單字]]，括號裡是它在文章中實際出現的樣子（含 -ed、-ing、複數等變化）。同一篇內每個單字只用一次；{n} 篇之間也盡量不要重複（清單單字不夠時才可以跨篇重複）。請挑適合該類型主題的單字放進去，不要硬塞。
   (B) 文法／時態題 {n_gram} 個：考時態（過去式、現在完成式、未來式、進行式等）、主詞動詞一致、不定詞與動名詞、被動語態、比較級、連接詞、介系詞等，難度符合「{level}」。寫成 [[正確答案|錯誤選項1|錯誤選項2|錯誤選項3]]，共 4 個選項，第一個一定是正確答案。錯誤選項要是同一個字的其他變化或常見的混淆用法（例如 [[went|go|going|gone]]），而且依上下文只有正確答案成立。
3. 兩種空格要平均穿插在全文，不要集中在某一段。
4. 每個空格都要有足夠的上下文線索（時間副詞、主詞、前後文），讓答案是唯一合理的；空格不要放得太近。
5. {fmt}
6. 除了 [[ ]]、選項之間的 | 與【類型】之外，不要使用其他括號或 | 符號。

單字清單（單字 | 詞性 | 中文意思）：
{words}"""


def _load_passages(ws, cache_key):
    if cache_key not in st.session_state:
        vals = ws.get_all_values()
        if not vals:
            ws.update(values=[["id", "title", "text"]], range_name="A1")
        out = []
        for n, r in enumerate(vals):
            hit = [c for c in r if BLANK_RE.search(c)]
            if hit:
                out.append({"id": (r[0].strip() if r and r[0].strip() and r[0] is not hit[0] else f"r{n + 1}"),
                            "title": (r[1] if len(r) > 1 and r[1] is not hit[0] else ""),
                            "text": hit[0]})
        st.session_state[cache_key] = out
        st.session_state[cache_key + "_raw"] = vals
    return st.session_state[cache_key]


def delete_passages(ws, texts):
    vals = ws.get_all_values()
    rows = sorted({n + 1 for n, r in enumerate(vals) if any(c in texts for c in r if c)}, reverse=True)
    groups = []
    for rn in rows:
        if groups and groups[-1][0] - rn == 1:
            groups[-1][0] = rn
        else:
            groups.append([rn, rn])
    for a, b in groups:
        ws.delete_rows(a, b)
    return len(rows)


def _distractors(rng, answer, pool_by_pos, pool_all, pos_of, k, exclude=()):
    a = answer.strip().lower()
    ex = {e.strip().lower() for e in exclude} | {a}
    same = [w for w in pool_by_pos.get(pos_of.get(a, ""), []) if w.lower() not in ex]
    cand = same if len(same) >= k else [w for w in pool_all if w.lower() not in ex]
    return rng.sample(cand, min(k, len(cand)))


def article_manager():
    kind = "文意選填" if selected_level == "高中部" else "克漏字"
    ck = f"_passages_{selected_level}"
    try:
        ws = get_active_worksheet(gs_client, st.secrets["sheet_url"], f"{selected_level}_文章")
        passages = _load_passages(ws, ck)
    except Exception as e:
        st.error(f"讀取文章失敗：{e}")
        return

    st.caption(f"{selected_level}　題型：{kind}　已有 {len(passages)} 篇文章")

    with st.expander("➕ 新增文章", expanded=not passages):
        _sem, _unit = scope_picker(df_vocab, "exp", "選擇學期/篇章：", "選擇單元/課次：")
        _sub = scoped(df_vocab, _sem, _unit)
        _n1, _n2 = st.columns(2)
        _nb = _n1.number_input("每篇挖空數量", min_value=5, max_value=20, value=10, key="ex_nb")
        _nc = _n2.number_input("文章字數", min_value=80, max_value=400, value=150, step=10, key="ex_nc")
        if _sub.empty:
            st.caption("這個範圍沒有單字。")
        else:
            _lines = list(dict.fromkeys(
                f"{w} | {p} | {d}" for w, p, d in zip(_sub['word'], _sub['part_of_speech'], _sub['definition'])))
            if len(_lines) > 80:
                st.caption(f"目前範圍有 {len(_lines)} 筆，清單偏長，建議選到單一課次。")
            _nt = len(_types())
            if len(_lines) < _nt * _nb:
                st.caption(f"提醒：{_nt} 篇各 {_nb} 格共需 {_nt * _nb} 個單字，目前範圍只有 {len(_lines)} 個，AI 會跨篇重複使用，建議把範圍選大一點。")
            st.caption(f"點程式碼框右上角複製 → 貼給 AI（會一次產生 {_nt} 篇）→ 整段貼到下面的「文章」框，會自動拆成 {_nt} 篇。")
            st.code(article_prompt_text(selected_level, "\n".join(_lines), _nb, _nc), language=None)
        st.markdown("---")
        if st.session_state.pop("clear_ex_text", False):
            st.session_state["ex_text"] = ""
        t = st.selectbox("文章類型（只貼單篇時，會用這個當標題）", _types(), key=f"ex_save_type_{selected_level}")
        x = st.text_area("文章（單字題用 [[單字]]；文法題用 [[答案|選項2|選項3|選項4]]）　可整段貼上多篇（每篇開頭有【類型】）",
                         key="ex_text", height=200,
                         placeholder=f"【{_types()[0]}】\nLast week I [[decided]] to visit a museum. ...")
        preview_items = _parse_passages_input(x, t, _types())
        if preview_items:
            summary = "、".join(f"【{ty}】{len(BLANK_RE.findall(tx))}格" for ty, tx in preview_items)
            total_blanks = sum(len(BLANK_RE.findall(tx)) for _, tx in preview_items)
            st.info(f"偵測到 {len(preview_items)} 篇文章（共 {total_blanks} 格）：{summary}")
        if st.button("儲存文章", **W_BTN, key="ex_save"):
            items = preview_items
            if not items:
                st.warning("請先貼上文章內容。")
                st.stop()
            problems = []
            for ty, tx in items:
                inner = BLANK_RE.findall(tx)
                if len(inner) < 2:
                    problems.append(f"「{ty or '無標題'}」至少要用 [[ ]] 標出 2 個空格")
                elif kind == "克漏字" and any('|' in s_ and len({o.strip() for o in s_.split('|') if o.strip()}) != 4 for s_ in inner):
                    problems.append(f"「{ty or '無標題'}」有文法題的選項不是剛好 4 個不重複的選項")
            if problems:
                st.warning("；".join(problems))
            else:
                try:
                    ids = [int(p["id"]) for p in passages if str(p["id"]).isdigit()]
                    nid = max(ids, default=0) + 1
                    ws.append_rows([[nid + i, ty, tx] for i, (ty, tx) in enumerate(items)], value_input_option="RAW")
                    st.session_state.pop(ck, None)
                    st.session_state["clear_ex_text"] = True
                    st.session_state["_flash"] = f"已儲存 {len(items)} 篇文章"
                    st.rerun()
                except Exception as e:
                    st.error(f"儲存失敗：{e}")

    st.markdown("---")
    if not passages:
        st.info("還沒有文章，請先在上方「新增文章」貼一篇。")
        raw = st.session_state.get(ck + "_raw", [])
        if len(raw) > 1:
            st.warning(f"試算表「{selected_level}_文章」讀到 {len(raw)} 列，但沒有任何一列含有 [[ ]]。前 3 列內容：")
            for r in raw[:3]:
                st.code(" | ".join(c[:40] for c in r) or "（空白列）", language=None)
        return

    with st.expander("文章列表（勾選最左邊「刪除」欄，再按下方按鈕就會刪除）", expanded=True):
        tbl = pd.DataFrame({
            "delete": [False] * len(passages),
            "title": [p["title"] or "（無標題）" for p in passages],
            "n": [str(len(BLANK_RE.findall(p["text"]))) for p in passages],
            "preview": [re.sub(r"\s+", " ", BLANK_RE.sub("＿＿", p["text"]))[:60] for p in passages],
        })
        ctr = st.session_state.get("pdel_ctr", 0)
        ed = st.data_editor(
            tbl, key=f"pdel_{selected_level}_{ctr}_{len(passages)}", num_rows="fixed", hide_index=True,
            disabled=["title", "n", "preview"], **W_EDIT,
            column_config={
                "delete": st.column_config.CheckboxColumn("刪除", width="small"),
                "title": st.column_config.TextColumn("標題", width="medium"),
                "n": st.column_config.TextColumn("格數", width="small"),
                "preview": st.column_config.TextColumn("內容預覽", width="large"),
            },
        )
        picked = [i for i, v in enumerate(ed["delete"].fillna(False).astype(bool)) if v]
        if picked and st.button(f"刪除勾選的 {len(picked)} 篇", type="primary", **W_BTN, key="pdel_btn"):
            with st.spinner("刪除中…"):
                try:
                    delete_passages(ws, {passages[i]["text"] for i in picked})
                except Exception as e:
                    st.error(f"刪除失敗：{e}")
                    st.stop()
            st.session_state.pop(ck, None)
            st.session_state["pdel_ctr"] = ctr + 1
            st.session_state["_flash"] = f"已刪除 {len(picked)} 篇文章"
            st.rerun()
        elif not picked:
            st.caption("目前沒有勾選任何一篇。")


def expert_mode():
    kind = "文意選填" if selected_level == "高中部" else "克漏字"
    kind_disp = tr("文意選填", "Word Bank") if kind == "文意選填" else tr("克漏字", "Multiple-Choice Cloze")
    ck = f"_passages_{selected_level}"
    try:
        ws = get_active_worksheet(gs_client, st.secrets["sheet_url"], f"{selected_level}_文章")
        passages = _load_passages(ws, ck)
    except Exception as e:
        st.error(tr(f"讀取文章失敗：{e}", f"Failed to load passages: {e}"))
        return

    st.caption(
        tr(f"{selected_level}　題型：{kind}", f"{lbl_opt(selected_level)} · Type: {kind_disp}")
        + (
            tr("（字庫 A、B、C… 一次列出，選字母作答）", " (Choose the matching letter from the word bank)")
            if kind == "文意選填" else
            tr("（每格 4 選 1，含文法與時態）", " (4 choices per blank, including grammar & tense)")
        )
    )

    if not passages:
        st.info(tr("還沒有文章，請請維護者到「文章管理」新增一篇。", "No passages available yet. Ask your teacher to add one."))
        return

    types = sorted(dict.fromkeys(q["title"] or "（無標題）" for q in passages),
                   key=lambda v: _types().index(v) if v in _types() else 99)
    type_opts = ["全部"] + types
    tkey = f"ex_type_{selected_level}"

    saved_e = st.session_state.get("_prog_store", {}).get("e")
    restore_pid = None
    if saved_e and saved_e.get("lv") == selected_level and not st.session_state.get(f"_e_applied_{selected_level}"):
        st.session_state[f"_e_applied_{selected_level}"] = True
        if saved_e.get("t") in type_opts:
            st.session_state[tkey] = saved_e["t"]
        if isinstance(saved_e.get("n"), int):
            st.session_state["ex_nonce"] = saved_e["n"]
        restore_pid = str(saved_e.get("p", ""))

    _clamp_state(tkey, type_opts, "全部")
    tsel = st.selectbox(
        tr("文章類型", "Passage Category"),
        type_opts,
        key=tkey,
        format_func=lambda v: tr("全部", "All") if v == "全部" else (tr("（無標題）", "(Untitled)") if v == "（無標題）" else v),
    )
    view = passages if tsel == "全部" else [q for q in passages if (q["title"] or "（無標題）") == tsel]
    pkey = f"ex_pick_{selected_level}_{tsel}_{len(view)}"
    if restore_pid:
        hit_i = next((i for i, q in enumerate(view) if str(q["id"]) == restore_pid), None)
        if hit_i is not None:
            st.session_state[pkey] = hit_i
    _clamp_state(pkey, list(range(len(view))), 0)
    idx = st.selectbox(
        tr("選擇文章", "Select Passage"),
        range(len(view)),
        key=pkey,
        format_func=lambda i: (
            f"{view[i]['title'] or tr('（無標題）', '(Untitled)')}｜{_preview(view[i])}…"
            f"{tr(f'（{len(BLANK_RE.findall(view[i][chr(116)+chr(101)+chr(120)+chr(116)]))} 格）', f' ({len(BLANK_RE.findall(view[i][chr(116)+chr(101)+chr(120)+chr(116)]))} blanks)')}"
        ),
    )
    p = view[idx]
    pid = f"{selected_level}-{p['id']}"
    nonce = st.session_state.get("ex_nonce", 0)
    run_sig = f"{kind}|{pid}|{nonce}"

    parts = BLANK_RE.split(p["text"])
    inner = parts[1::2]
    answers = [s.split('|')[0].strip() for s in inner]
    customs = [[o.strip() for o in s.split('|')[1:] if o.strip()] for s in inner]

    pool_all, pool_by_pos, pos_of = [], {}, {}
    for w, ps_ in zip(df_vocab['word'], df_vocab['part_of_speech']):
        w = w.strip()
        if w and " " not in w and len(w) > 2 and w.lower() not in pos_of:
            pos_of[w.lower()] = ps_.strip().lower()
            pool_all.append(w)
            pool_by_pos.setdefault(ps_.strip().lower(), []).append(w)

    bank = []
    if kind == "文意選填":
        rng = random.Random(f"{pid}-bank-{nonce}")
        seen_low, unique_ans = set(), []
        for a in answers:
            if a.lower() not in seen_low:
                seen_low.add(a.lower())
                unique_ans.append(a)
        max_extra = max(0, min(2, len(LETTERS) - len(unique_ans)))
        extra = []
        for a in rng.sample(unique_ans, len(unique_ans)):
            if len(extra) >= max_extra:
                break
            extra += _distractors(rng, a, pool_by_pos, pool_all, pos_of, 1, exclude=unique_ans + extra)
        bank = sorted(unique_ans + extra, key=str.lower)[:len(LETTERS)]
        opts_of = [LETTERS[:len(bank)]] * len(answers)
        with st.container(border=True):
            gc = st.columns(3)
            for i, w in enumerate(bank):
                gc[i % 3].markdown(f"**{LETTERS[i]}.**　{esc(w)}", unsafe_allow_html=True)
    else:
        opts_of = []
        for i, a in enumerate(answers):
            rng = random.Random(f"{pid}-{i}-{nonce}")
            if customs[i]:
                o = list(dict.fromkeys([a] + customs[i]))[:4]
            else:
                o = [a] + _distractors(rng, a, pool_by_pos, pool_all, pos_of, 3)
            rng.shuffle(o)
            opts_of.append(o)

    res = st.session_state.get("ex_submitted")
    graded = bool(res and res.get("sig") == run_sig)
    saved_picks, given, right = [], [], []
    if graded:
        saved_picks = res["picks"]
        if kind == "文意選填":
            given = [bank[LETTERS.index(pk)] if pk in LETTERS and LETTERS.index(pk) < len(bank) else "" for pk in saved_picks]
        else:
            given = [pk if pk != "（選擇）" else "" for pk in saved_picks]
        right = [norm_answer(g) == norm_answer(a) for g, a in zip(given, answers)]

    body_chunks = []
    for i, seg in enumerate(parts):
        if i % 2 == 0:
            body_chunks.append(esc(seg))
        else:
            k = i // 2
            if not graded:
                body_chunks.append(f"<b>({k + 1}) ____</b>" if IS_EN else f"<b>（{k + 1}）＿＿＿＿</b>")
            elif right[k]:
                lbl = f"{saved_picks[k]} " if kind == "文意選填" else ""
                num_lbl = f"({k + 1}) " if IS_EN else f"（{k + 1}）"
                body_chunks.append(f"<span class='ex-ok'>{num_lbl}{esc(lbl + answers[k])} ✓</span>")
            else:
                ans_prefix = ""
                if kind == "文意選填":
                    ans_idx = next((j for j, w in enumerate(bank) if norm_answer(w) == norm_answer(answers[k])), None)
                    if ans_idx is not None:
                        ans_prefix = f"{LETTERS[ans_idx]} "
                you_disp = (saved_picks[k] if kind == "文意選填" and saved_picks[k] != "（選擇）" else given[k]) or tr("未作答", "Blank")
                num_lbl = f"({k + 1}) " if IS_EN else f"（{k + 1}）"
                body_chunks.append(
                    f"<span class='ex-bad'>{num_lbl}<s>{esc(you_disp)}</s> → <b>{esc(ans_prefix + answers[k])}</b></span>"
                )
    body = "".join(body_chunks)
    with st.container(border=True):
        st.markdown(f"<div class='fc-passage'>{body.replace(chr(10), '<br>')}</div>",
                    unsafe_allow_html=True)

    with st.form(key=f"ex_form_{kind}_{pid}_{nonce}"):
        cols = st.columns(2, gap="small")
        picks = [
            cols[i % 2].selectbox(
                f"({i + 1})" if IS_EN else f"（{i + 1}）",
                ["（選擇）"] + opts_of[i],
                key=f"ex_{kind}_{pid}_{nonce}_{i}",
                format_func=lambda v: tr("（選擇）", "(Select)") if v == "（選擇）" else v,
            )
            for i in range(len(answers))
        ]
        sub = st.form_submit_button(tr("送出批改", "Grade Answers"), type="primary", **W_FORM)

    if sub:
        st.session_state["ex_submitted"] = {"sig": run_sig, "picks": picks}
        st.session_state.setdefault("_prog_store", {})["e"] = {
            "lv": selected_level, "t": tsel, "p": str(p["id"]), "n": int(nonce),
        }
        flush_user_profile(force=True)
        st.rerun()

    if graded:
        chosen = [x_ for x_ in saved_picks if x_ != "（選擇）"]
        if kind == "文意選填" and len(chosen) != len(set(chosen)):
            st.warning(tr("有字母被重複使用了，再檢查一下。", "Some letters were used more than once — double check your answers."))
        st.success(tr(
            f"答對 {sum(right)} / {len(answers)} 格（對錯已直接標示在上方文章中）",
            f"Score: {sum(right)} / {len(answers)} correct (marked in the passage above)",
        ))
        for i, (ok, g, a) in enumerate(zip(right, given, answers)):
            if not ok:
                if kind == "文意選填":
                    ans_idx = next((j for j, w in enumerate(bank) if norm_answer(w) == norm_answer(a)), None)
                    right_lbl = f"`{LETTERS[ans_idx]}` ({a})" if ans_idx is not None else f"`{a}`"
                    st.markdown(tr(
                        f"- （{i + 1}）你選：`{saved_picks[i]}`　正確：{right_lbl}",
                        f"- ({i + 1}) Your pick: `{tr('（選擇）', '(Blank)') if saved_picks[i] == '（選擇）' else saved_picks[i]}` · Correct: {right_lbl}",
                    ))
                else:
                    st.markdown(tr(
                        f"- （{i + 1}）你選：`{g or '未作答'}`　正確：`{a}`",
                        f"- ({i + 1}) Your pick: `{g or 'Blank'}` · Correct: `{a}`",
                    ))
        if st.button(tr("再做一次（重新洗牌）", "Try Again (Shuffle)"), **W_BTN, key="ex_again"):
            st.session_state.pop("ex_submitted", None)
            st.session_state["ex_nonce"] = nonce + 1
            st.rerun()

    st.session_state.setdefault("_prog_store", {})["e"] = {
        "lv": selected_level, "t": tsel, "p": str(p["id"]), "n": int(nonce),
    }


# =====================================================================
# 新增單字（維護者權限）
# =====================================================================
if main_menu == "新增單字" and is_admin:
    if st.session_state.get("pending_batch"):
        render_batch_preview()
    else:
        _c1, _c2 = st.columns(2)
        with _c1:
            semester = st.selectbox("主題篇章：" if selected_level == "TOEIC" else "學期：",
                                    {"國中部": SEM_ORDER[:6], "高中部": SEM_ORDER[6:12]}.get(selected_level, SEM_ORDER[12:]),
                                    format_func=sem_label_fn(df_vocab))
        with _c2:
            unit = st.selectbox("課次：", LESSONS, format_func=unit_label_fn(df_vocab, semester))
        current_unit_tag = f"{semester} > {unit}"
        st.caption(f"預設匯入目標：{selected_level}　{current_unit_tag}（若 CSV 內含 `unit_tag` 欄，會自動依該欄分配學期與課次）")

        if st.session_state.pop("clear_paste", False):
            st.session_state["paste_box"] = ""
        if "paste_restore" in st.session_state:
            st.session_state["paste_box"] = st.session_state.pop("paste_restore")
        if st.session_state.pop("clear_csv_paste", False):
            st.session_state["csv_paste_box"] = ""
        if "csv_paste_restore" in st.session_state:
            st.session_state["csv_paste_box"] = st.session_state.pop("csv_paste_restore")

        tab_pipe, tab_csv = st.tabs(["✏️ 貼上單字清單（單課）", "📂 CSV 整批匯入（多學期／多課次）"])

        with tab_pipe:
            with st.expander("複製這段給 AI，再把結果貼到下面"):
                st.caption("點程式碼框右上角的複製鈕 → 貼給任何 AI → 把單字清單貼在最後 → 把 AI 的回答整段貼回下面的框。")
                st.code(ai_prompt_text(selected_level), language=None)

            pasted_text = st.text_area(
                "貼上完整單字清單", key="paste_box", height=160, label_visibility="collapsed",
                placeholder="source | n. | 來源 | A place... | Sentence | Collocation\n只貼單字也可以：resilient"
            )
            valid_lines = [l for l in (pasted_text or "").split("\n") if l.strip()]
            if valid_lines:
                st.info(f"偵測到 {len(valid_lines)} 個項目，按「解析並預覽」檢查後再寫入。")
            if st.button("解析並預覽", **W_BTN):
                records = [r for r in map(parse_line, valid_lines) if r]
                if records:
                    start_batch_preview(records, current_unit_tag, pasted_text)
                else:
                    st.warning("請先貼上單字清單")

        with tab_csv:
            st.caption("上傳 `.csv` 檔或直接把 CSV 內容貼在下方，一次就能把跨學期、跨課次的單字自動分配並合併寫入雲端。")
            up_csv = st.file_uploader("上傳 CSV 檔案（UTF-8）", type=["csv"], key="csv_file_up")
            csv_text_box = st.text_area(
                "或直接貼上 CSV 內容", key="csv_paste_box", height=160,
                placeholder="id,word,phonetic,part_of_speech,definition,advanced_sentence,basic_sentence,collocations,unit_tag,srs_stage\n1,abandon,,v.,放棄；遺棄,To leave...,They had to...,abandon a plan,高二下 > 第一課,0"
            )
            raw_csv_input = ""
            if up_csv is not None:
                try:
                    raw_csv_input = up_csv.getvalue().decode("utf-8-sig")
                except UnicodeDecodeError:
                    raw_csv_input = up_csv.getvalue().decode("cp950", errors="replace")
            elif (csv_text_box or "").strip():
                raw_csv_input = csv_text_box

            if raw_csv_input.strip():
                _preview_recs = parse_csv_records(raw_csv_input, current_unit_tag)
                if _preview_recs:
                    _u_cnt = len({r["unit_tag"] for r in _preview_recs})
                    st.info(f"偵測到 **{len(_preview_recs)}** 筆單字，橫跨 **{_u_cnt}** 個單元／課次，按下方按鈕檢查並寫入。")
                else:
                    st.warning("CSV 沒有讀到有效的 `word` 欄位，請確認第一列是否為標題列。")
            if st.button("解析 CSV 並預覽", type="primary", **W_BTN, key="btn_parse_csv"):
                csv_recs = parse_csv_records(raw_csv_input, current_unit_tag)
                if csv_recs:
                    start_batch_preview(csv_recs, current_unit_tag, raw_csv_input, is_csv=True)
                else:
                    st.warning("請先上傳 CSV 檔案或貼上 CSV 內容（需含標題列）。")

# =====================================================================
# 字彙管理（維護者權限）
# =====================================================================
elif main_menu == "字彙管理" and is_admin:
    if df_vocab.empty:
        st.info("目前雲端尚無單字，請到上方「新增單字」新增！")
    else:
        selected_sem, selected_unit = scope_picker(df_vocab, "mng", "1. 選擇學期/篇章：", "2. 選擇單元/課次：")

        filtered_df = scoped(df_vocab, selected_sem, selected_unit)

        col_f1, col_f2 = st.columns([3, 2], gap="medium")
        with col_f2:
            search_query = st.text_input("搜尋單字或釋義：")
            if search_query:
                filtered_df = filtered_df[
                    filtered_df['word'].str.contains(search_query, case=False, na=False, regex=False) |
                    filtered_df['definition'].str.contains(search_query, case=False, na=False, regex=False)
                ]
            n_pages = max(1, -(-len(filtered_df) // PAGE_SIZE))
        with col_f1:
            page_no = st.number_input(
                f"頁碼（每頁 {PAGE_SIZE} 筆，目前範圍共 {len(filtered_df)} 筆）",
                min_value=1, max_value=n_pages, value=1, step=1,
                key=f"page_{selected_level}_{selected_sem}_{selected_unit}_{search_query}"
            )
            page_df = filtered_df.iloc[(page_no - 1) * PAGE_SIZE: page_no * PAGE_SIZE]

            with st.expander("🔎 檢查重複單字（整個級別）"):
                _d = df_vocab[['id', 'word', 'part_of_speech', 'definition', 'unit_tag']].copy()
                _d['_w'] = _d['word'].str.strip().str.lower()
                _d['_p'] = _d['part_of_speech'].str.strip().str.lower()
                _dup_full = _d[_d.duplicated(['_w', '_p'], keep=False)].sort_values(['_w', '_p'])
                _multi = _d[_d.duplicated('_w', keep=False) & ~_d.index.isin(_dup_full.index)].sort_values('_w')
                _show = ['id', 'word', 'part_of_speech', 'definition', 'unit_tag']
                _cfg = {"id": "編號", "word": "單字", "part_of_speech": "詞性",
                        "definition": "中文釋義", "unit_tag": "所在單元"}
                if _dup_full.empty:
                    st.success("沒有發現「單字＋詞性」都相同的重複資料。")
                else:
                    _dup_full = _dup_full.assign(_has_def=_dup_full['definition'].str.strip().ne(''))
                    _dup_full = _dup_full.sort_values(['_w', '_p', '_has_def'], ascending=[True, True, False], kind='stable')
                    st.warning(f"發現 {_dup_full['_w'].nunique()} 個重複的單字，共 {len(_dup_full)} 筆（單字與詞性都相同）。"
                               "勾選最左邊的「刪除」欄，再按下方按鈕就會刪除。")
                    _auto = st.checkbox("自動勾選：每一組只保留第一筆（優先保留有中文釋義的），其餘預設勾選刪除",
                                        value=True, key=f"dup_auto_{selected_level}")
                    _tbl = _dup_full[_show].reset_index(drop=True).astype({c: "string" for c in _show})
                    _flags = _dup_full.duplicated(['_w', '_p'], keep='first').to_numpy() if _auto else [False] * len(_dup_full)
                    _tbl.insert(0, "delete", _flags)
                    _dctr = st.session_state.get("dupdel_ctr", 0)
                    _dedit = st.data_editor(
                        _tbl,
                        key=f"dupdel_{selected_level}_{_auto}_{_dctr}_{hash(tuple(_tbl['id']))}",
                        num_rows="fixed", hide_index=True, disabled=_show, **W_EDIT,
                        column_config={"delete": st.column_config.CheckboxColumn("刪除", width="small"),
                                       **{k: st.column_config.TextColumn(v) for k, v in _cfg.items()}},
                    )
                    _del_mask = _dedit['delete'].fillna(False).astype(bool)
                    _del_ids = {str(i) for i in _dedit.loc[_del_mask, 'id']}
                    _all_gone = (_dedit.assign(_w=_dedit['word'].str.strip().str.lower(),
                                               _p=_dedit['part_of_speech'].str.strip().str.lower(),
                                               _del=_del_mask)
                                 .groupby(['_w', '_p'])['_del'].all())
                    if _all_gone.any():
                        st.warning("注意：有些單字的重複資料「全部」被勾選了，刪除後這個單字會完全消失。"
                                   "如果要保留，請取消其中一筆的勾選。")
                    if _del_ids and st.button(f"刪除勾選的 {len(_del_ids)} 筆", type="primary", **W_BTN, key="dup_del_btn"):
                        with st.spinner("刪除中…"):
                            ok, msg = delete_rows(lambda d: d['id'].astype(str).isin(_del_ids))
                        if not ok:
                            st.error(f"刪除失敗：{msg}")
                            st.stop()
                        st.session_state["dupdel_ctr"] = _dctr + 1
                        st.session_state["_flash"] = f"已刪除 {len(_del_ids)} 筆重複單字"
                        st.rerun()
                    elif not _del_ids:
                        st.caption("目前沒有勾選任何一筆。")
                if not _multi.empty:
                    if st.checkbox(f"顯示「同一個字、不同詞性」（{_multi['_w'].nunique()} 個字，通常是正常的）",
                                   key=f"show_multi_{selected_level}"):
                        st.dataframe(_multi[_show], hide_index=True, column_config=_cfg, **_wide(st.dataframe))
        with col_f2:
            if selected_sem != ALL_SEM and selected_unit != ALL_UNIT:
                target_tag = f"{selected_sem} > {selected_unit}"
                _n_unit = int((df_vocab['unit_tag'] == target_tag).sum())
                with st.expander(f"🗑️ 刪除整課：{target_tag}（{_n_unit} 筆）"):
                    ctr = st.session_state.get("del_ctr", 0)
                    confirm_unit_del = st.checkbox(f"我確認要刪除「{target_tag}」的全部 {_n_unit} 筆單字",
                                                   key=f"confirm_del_unit_{ctr}")
                    if st.button("刪除整課", type="primary", **W_BTN, key="del_unit_btn",
                                 disabled=not confirm_unit_del):
                        ok, msg = delete_rows(lambda d: d['unit_tag'] == target_tag)
                        if not ok:
                            st.error(f"刪除失敗：{msg}")
                            st.stop()
                        st.session_state["del_ctr"] = ctr + 1
                        st.session_state["_flash"] = f"已成功刪除「{target_tag}」整課單字！"
                        st.rerun()

        st.markdown("---")
        with st.expander("單字總表（點兩下修改，改完按「儲存修改」；勾選最左邊「刪除」欄可直接刪除）", expanded=True):
            orig = page_df[['id', 'word', 'part_of_speech', 'definition', '_row']].reset_index(drop=True)
            _longs, _lerr = get_page_long_text(orig)
            if _lerr:
                st.error(f"讀取例句、搭配詞失敗，為了避免存檔時把它們清空，這一頁暫時不能編輯：{_lerr}")
                st.stop()
            for _c in LONG_COLS:
                orig[_c] = [_longs[str(i)][_c] for i in orig['id']]
            orig = orig[['id'] + EDIT_COLS]
            orig = orig.astype({c: "string" for c in EDIT_COLS})
            orig_view = orig.copy()
            orig_view.insert(0, "delete", False)
            edit_key = f"vocab_editor_{selected_level}_{st.session_state.get('edit_ver', 0)}_{hash(tuple(orig['id']))}"
            edited = st.data_editor(
                orig_view,
                key=edit_key,
                num_rows="fixed",
                hide_index=True,
                **W_EDIT,
                disabled=["id"],
                column_config={
                    "delete": st.column_config.CheckboxColumn("刪除", width="small"),
                    "id": st.column_config.TextColumn("編號", width="small"),
                    "word": st.column_config.TextColumn("單字", width="medium"),
                    "part_of_speech": st.column_config.TextColumn("詞性", width="small"),
                    "definition": st.column_config.TextColumn("中文釋義", width="medium"),
                    "advanced_sentence": st.column_config.TextColumn("英文釋義", width="large"),
                    "basic_sentence": st.column_config.TextColumn("真實例句", width="large"),
                    "collocations": st.column_config.TextColumn("搭配詞", width="medium"),
                }
            )
            _row_del_ids = {str(i) for i in edited.loc[edited['delete'].fillna(False).astype(bool), 'id']}
            b_save, b_del = st.columns(2)
            if b_save.button("儲存修改", type="primary", **W_BTN):
                changes = {}
                for i in range(len(orig)):
                    new_vals = {c: ("" if pd.isna(edited.at[i, c]) else str(edited.at[i, c]).strip()) for c in EDIT_COLS}
                    if any(str(orig.at[i, c]) != new_vals[c] for c in EDIT_COLS):
                        changes[str(orig.at[i, 'id'])] = new_vals
                if not changes:
                    st.info("沒有偵測到任何修改。")
                else:
                    with st.spinner("儲存中…"):
                        ok, applied, skipped, msg = save_row_edits(changes, orig)
                    if not ok:
                        st.error(f"儲存失敗：{msg}")
                        st.stop()
                    st.session_state["edit_ver"] = st.session_state.get("edit_ver", 0) + 1
                    note = f"已儲存 {applied} 筆修改"
                    if skipped:
                        note += f"（{skipped} 筆因單字空白或資料已變動而略過）"
                    st.session_state["_flash"] = note
                    st.rerun()
            if _row_del_ids:
                if b_del.button(f"刪除勾選的 {len(_row_del_ids)} 筆", **W_BTN, key="row_del_btn"):
                    with st.spinner("刪除中…"):
                        ok, msg = delete_rows(lambda d: d['id'].astype(str).isin(_row_del_ids))
                    if not ok:
                        st.error(f"刪除失敗：{msg}")
                        st.stop()
                    st.session_state["edit_ver"] = st.session_state.get("edit_ver", 0) + 1
                    st.session_state["_flash"] = f"已刪除 {len(_row_del_ids)} 筆單字"
                    st.rerun()
                st.caption("提醒：刪除會讓還沒按「儲存修改」的內容消失，請先儲存再刪除。刪除後編號會重新從 1 排起。")

        _bk_lbl = "產生備份檔（CSV）" if is_admin_only else "產生備份檔（CSV，含目前暱稱熟練度）"
        if st.button(_bk_lbl):
            try:
                backup = load_vocab_full(active_worksheet)[HEADERS].copy()
            except Exception as e:
                st.error(f"備份失敗：{e}")
                st.stop()
            if not is_admin_only:
                backup['srs_stage'] = [
                    str(get_user_stage(current_sheet_name, w, p))
                    for w, p in zip(backup['word'], backup['part_of_speech'])
                ]
            st.download_button(
                "點此下載",
                data=backup.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"vocab_{selected_level}.csv" if is_admin_only else f"vocab_{selected_level}_{current_user}.csv",
                mime="text/csv",
            )

# =====================================================================
# 背誦單字
# =====================================================================
elif main_menu == "背誦單字":
    if df_vocab.empty:
        st.warning(tr("目前雲端沒有單字！", "No vocabulary available yet!"))
    else:
        saved_f = st.session_state.get("_prog_store", {}).get("f")
        if saved_f and saved_f.get("lv") == selected_level and not st.session_state.get(f"_f_applied_{selected_level}"):
            st.session_state[f"_f_applied_{selected_level}"] = True
            if saved_f.get("s"):
                st.session_state[f"flash_sem_{selected_level}"] = saved_f["s"]
            if saved_f.get("u"):
                st.session_state[f"flash_unit_{selected_level}"] = saved_f["u"]
            oi = saved_f.get("o")
            if isinstance(oi, int) and 0 <= oi < len(FLASH_ORDERS):
                st.session_state["flash_order"] = FLASH_ORDERS[oi]
            if "h" in saved_f:
                st.session_state["flash_hide"] = bool(saved_f["h"])
            st.session_state["_pending_flash_restore"] = saved_f

        sel_sem_flash, sel_unit_flash = scope_picker(
            df_vocab, "flash",
            tr("選擇學期/篇章：", "Term / Topic:"),
            tr("選擇單元/課次：", "Unit / Lesson:"),
        )

        col_o1, col_o2 = st.columns(2)
        with col_o1:
            _clamp_state("flash_order", FLASH_ORDERS)
            order_mode = st.radio(
                tr("出題順序：", "Card Order:"),
                FLASH_ORDERS,
                horizontal=True,
                key="flash_order",
                format_func=lbl_opt,
            )
        with col_o2:
            hide_answer = st.checkbox(
                tr("先隱藏答案（自己想完再點「翻開筆記」）", "Hide answer first (tap 'Reveal Answer' to check)"),
                key="flash_hide",
            )

        df_filtered_flash = scoped(df_vocab, sel_sem_flash, sel_unit_flash)

        if df_filtered_flash.empty:
            st.info(tr("這個範圍沒有單字。", "No words in this selection."))
        else:
            sig = (f"{current_user}|{selected_level}|{sel_sem_flash}|{sel_unit_flash}|{order_mode}|"
                   f"{len(df_filtered_flash)}|{st.session_state.get('data_ver', 0)}|{st.session_state.get('srs_ver', 0)}")
            if st.session_state.get("flash_sig") != sig:
                rest = st.session_state.pop("_pending_flash_restore", None)
                match_rest = (
                    isinstance(rest, dict)
                    and rest.get("lv") == selected_level
                    and rest.get("s") == sel_sem_flash
                    and rest.get("u") == sel_unit_flash
                    and rest.get("o") == FLASH_ORDERS.index(order_mode)
                )
                seed = int(rest["sd"]) if (match_rest and isinstance(rest.get("sd"), int)) else random.randint(100000, 999999)
                q = build_flash_queue(df_filtered_flash, order_mode, seed=seed)
                start_idx = 0
                if match_rest and q:
                    saved_i = int(rest.get("i", 0)) if isinstance(rest.get("i"), int) else 0
                    saved_wk = str(rest.get("wk", ""))
                    if 0 <= saved_i < len(q) and (not saved_wk or srs_key(q[saved_i]["word"], q[saved_i]["part_of_speech"]) == saved_wk):
                        start_idx = saved_i
                    elif saved_wk:
                        found = next((k for k, d in enumerate(q) if srs_key(d["word"], d["part_of_speech"]) == saved_wk), None)
                        start_idx = found if found is not None else (saved_i % len(q))
                    else:
                        start_idx = saved_i % len(q)
                    by_wk = {srs_key(d["word"], d["part_of_speech"]): d for d in q}
                    for offset, wk_r in enumerate((rest.get("rt") or [])[:10]):
                        base_row = by_wk.get(str(wk_r))
                        if base_row:
                            q.insert(min(start_idx + 2 + offset, len(q)), {**base_row, "_retry": True})
                st.session_state.flash_sig = sig
                st.session_state.flash_seed = seed
                st.session_state.flash_queue = q
                st.session_state.flash_base_count = len(df_filtered_flash)
                st.session_state.flashcard_index = start_idx
                st.session_state.flash_revealed = False

            queue = st.session_state.flash_queue
            total_count = len(queue)
            base_count = st.session_state.get("flash_base_count", total_count)
            st.session_state.flashcard_index = st.session_state.flashcard_index % total_count
            cur_idx = st.session_state.flashcard_index
            row = queue[cur_idx]
            stage = row["_stage"]
            show_answer = (not hide_answer) or st.session_state.get("flash_revealed", False)
            if show_answer and not row.get("_long"):
                with st.spinner(tr("載入例句與搭配詞…", "Loading examples & collocations…")):
                    ensure_flash_long(queue, cur_idx)
            unique_stages = {srs_key(r["word"], r["part_of_speech"]): r["_stage"] for r in queue}
            mastered = sum(1 for stg in unique_stages.values() if stg >= 4)
            unique_total = max(1, len(unique_stages))

            def _record_flash_prog(next_idx):
                nr = queue[next_idx % len(queue)]
                upcoming_retries = [srs_key(r["word"], r["part_of_speech"]) for r in queue[next_idx + 1:] if r.get("_retry")][:10]
                st.session_state.setdefault("_prog_store", {})["f"] = {
                    "lv": selected_level, "s": sel_sem_flash, "u": sel_unit_flash,
                    "o": FLASH_ORDERS.index(order_mode), "h": 1 if hide_answer else 0,
                    "sd": int(st.session_state.get("flash_seed", 0)),
                    "i": int(next_idx % len(queue)),
                    "wk": srs_key(nr["word"], nr["part_of_speech"]),
                    "rt": upcoming_retries,
                }
                st.session_state["_prog_store"]["m"] = main_menu
                st.session_state["_prog_store"]["l"] = selected_level

            def flash_move(step):
                nxt = (st.session_state.flashcard_index + step) % len(queue)
                st.session_state.flashcard_index = nxt
                st.session_state.flash_revealed = False
                _record_flash_prog(nxt)
                st.session_state["_user_dirty"] = True

            def flash_mark(new_stage):
                set_user_stage(current_sheet_name, row, new_stage)
                wk_cur = srs_key(row["word"], row["part_of_speech"])
                for r in queue:
                    if srs_key(r["word"], r["part_of_speech"]) == wk_cur:
                        r["_stage"] = new_stage
                if new_stage == 0 and len(queue) > 1 and len(queue) < base_count * 2:
                    upcoming_wks = {srs_key(r["word"], r["part_of_speech"]) for r in queue[cur_idx + 1: cur_idx + 6]}
                    if wk_cur not in upcoming_wks:
                        insert_pos = min(cur_idx + 4, len(queue))
                        queue.insert(insert_pos, {**row, "_retry": True})
                flash_move(1)
                if (st.session_state.get("_user_dirty_n", 0) >= AUTO_SYNC_EVERY
                        or cur_idx == len(queue) - 1):
                    flush_user_profile(force=True)

            st.progress(
                mastered / unique_total,
                text=tr(
                    f"{display_user} 已熟練（4 顆星以上）{mastered} / {unique_total}",
                    f"{display_user} · Mastered (4★+): {mastered} / {unique_total}",
                ),
            )
            with st.container(border=True):
                pos_disp = str(row.get('part_of_speech', '')).strip().rstrip('.')
                pos_html = f"<span class='fc-pos'>{esc(pos_disp)}.</span>" if pos_disp else ""
                retry_html = f"<span class='fc-retry'>{tr('重背', 'Review')}</span>" if row.get("_retry") else ""
                st.markdown(
                    f"<div class='fc-head'>"
                    f"  <div class='fc-meta'>"
                    f"    <span>No.{cur_idx + 1:02d} / {total_count:02d}{retry_html}</span>"
                    f"    <span class='fc-stars' title='{tr(f'熟練度 {stage}/5', f'Mastery {stage}/5')}'>{stage_stars(stage)}</span>"
                    f"  </div>"
                    f"  <div class='fc-word-row'>"
                    f"    <div class='fc-word'>{esc(row['word'])}{pos_html}</div>"
                    f"  </div>"
                    f"</div>",
                    unsafe_allow_html=True
                )

                speech_buttons(row['word'], justify="flex-start")

                if show_answer:
                    lines_html = []
                    if IS_EN and row.get('advanced_sentence'):
                        lines_html.append(
                            f"<div class='fc-line'><span class='fc-tag'>Def.</span>{esc(row.get('advanced_sentence'))}</div>"
                        )
                        if str(row.get('definition', '')).strip():
                            lines_html.append(
                                f"<div class='fc-line' style='opacity:.78;'><span class='fc-tag'>ZH</span>{esc(row['definition'])}</div>"
                            )
                    else:
                        lines_html.append(f"<div class='fc-def'><span>{esc(row['definition'])}</span></div>")
                        if row.get('advanced_sentence'):
                            lines_html.append(
                                f"<div class='fc-line'><span class='fc-tag'>{tr('英釋', 'Def.')}</span>{esc(row.get('advanced_sentence'))}</div>"
                            )
                    if row.get('basic_sentence'):
                        lines_html.append(
                            f"<div class='fc-line'><span class='fc-tag'>{tr('例句', 'Ex.')}</span>{esc(row.get('basic_sentence'))}</div>"
                        )
                    if row.get('collocations'):
                        lines_html.append(
                            f"<div class='fc-line'><span class='fc-tag'>{tr('搭配', 'Colloc.')}</span>{esc(row.get('collocations'))}</div>"
                        )
                    st.markdown(f"<div class='fc-ruled'>{''.join(lines_html)}</div>", unsafe_allow_html=True)
                else:
                    if st.button(tr("翻開筆記（顯示答案）", "Reveal Answer"), type="primary", key="btn_reveal", **W_BTN):
                        st.session_state.flash_revealed = True
                        st.rerun()

            with st.container(key="fc_actions"):
                k1, k2 = st.columns(2)
                if k1.button(tr("↺ 放回重背", "↺ Review Again"), key="btn_forget", **W_BTN):
                    flash_mark(0)
                    st.rerun()
                if k2.button(tr("✓ 蓋章通過", "✓ Got It (+1 ★)"), key="btn_know", **W_BTN):
                    flash_mark(min(stage + 1, 5))
                    st.rerun()
                n1, n2 = st.columns(2)
                if n1.button(tr("‹ 上一張卡", "‹ Previous"), key="btn_prev", **W_BTN):
                    flash_move(-1)
                    st.rerun()
                if n2.button(tr("下一張卡 ›", "Next ›"), key="btn_next", **W_BTN):
                    flash_move(1)
                    st.rerun()
            st.caption(tr(
                "「放回重背」熟練度歸零並在 4 張後再出現；「蓋章通過」+1 顆星（最高 5）。每 3 張自動同步雲端；電腦快捷鍵：空白鍵翻開、1 重背、2 通過、←/→ 換卡、R 發音。",
                "'Review Again' resets stars & brings the card back in 4 cards; 'Got It' adds +1★ (max 5). Auto-syncs every 3 cards. Shortcuts: Space reveal, 1 review, 2 got it, ←/→ navigate, R play audio.",
            ))

            _record_flash_prog(cur_idx)

# =====================================================================
# 我是拼字王
# =====================================================================
elif main_menu == "我是拼字王":
    if df_vocab.empty:
        st.warning(tr("目前沒有足夠的單字來進行遊戲！", "Not enough words available for the spelling quiz!"))
    else:
        saved_g = st.session_state.get("_prog_store", {}).get("g")
        if saved_g and saved_g.get("lv") == selected_level and not st.session_state.get(f"_g_applied_{selected_level}"):
            st.session_state[f"_g_applied_{selected_level}"] = True
            mi = saved_g.get("m")
            if isinstance(mi, int) and 0 <= mi < len(GAME_MODES):
                st.session_state["game_mode_sel"] = GAME_MODES[mi]
            if saved_g.get("s"):
                st.session_state[f"game_sem_{selected_level}"] = saved_g["s"]
            if saved_g.get("u"):
                st.session_state[f"game_unit_{selected_level}"] = saved_g["u"]
            st.session_state["_pending_game_restore"] = saved_g

        _clamp_state("game_mode_sel", GAME_MODES)
        game_mode = st.radio(
            tr("選擇遊戲模式：", "Quiz Mode:"),
            GAME_MODES,
            horizontal=True,
            key="game_mode_sel",
            format_func=lbl_opt,
        )
        is_advanced = "進階" in game_mode
        if "專家" in game_mode:
            st.session_state.setdefault("_prog_store", {})["g"] = {
                "lv": selected_level, "m": GAME_MODES.index(game_mode),
            }
            expert_mode()
        else:
            st.markdown("---")
            sel_sem_game, sel_unit_game = scope_picker(
                df_vocab, "game",
                tr("選擇學期/篇章範圍：", "Term / Topic:"),
                tr("選擇單元/課次範圍：", "Unit / Lesson:"),
            )

            game_key = f"{current_user}|{selected_level}|{game_mode}|{sel_sem_game}|{sel_unit_game}|{len(df_vocab)}|{st.session_state.get('data_ver', 0)}"
            if st.session_state.get("game_key") != game_key:
                rest_g = st.session_state.pop("_pending_game_restore", None)
                match_g = (
                    isinstance(rest_g, dict)
                    and rest_g.get("lv") == selected_level
                    and rest_g.get("m") == GAME_MODES.index(game_mode)
                    and rest_g.get("s") == sel_sem_game
                    and rest_g.get("u") == sel_unit_game
                )
                g_seed = int(rest_g["sd"]) if (match_g and isinstance(rest_g.get("sd"), int)) else random.randint(100000, 999999)

                df_filtered_game = scoped(df_vocab, sel_sem_game, sel_unit_game)
                if is_advanced:
                    df_filtered_game = df_filtered_game[df_filtered_game['_has_adv']]
                _wkey = df_filtered_game['word'].str.strip().str.lower()
                df_game_queue_source = df_filtered_game[~_wkey.duplicated()].copy()
                st.session_state.game_key = game_key
                st.session_state.game_seed = g_seed
                st.session_state.game_is_retry = False
                st.session_state.game_round = st.session_state.get("game_round", 0) + 1
                st.session_state.game_empty = bool(df_game_queue_source.empty)
                st.session_state.game_queue = []
                st.session_state.game_index = 0
                st.session_state.wrong_answers = []
                st.session_state.is_finished = False
                st.session_state.last_feedback = None
                if not df_game_queue_source.empty:
                    defs_by_word, rows_by_word = {}, {}
                    for rid, w, p, d, rn in zip(
                        df_filtered_game['id'], df_filtered_game['word'], df_filtered_game['part_of_speech'],
                        df_filtered_game['definition'], df_filtered_game['_row']
                    ):
                        wl = w.strip().lower()
                        if d.strip():
                            defs_by_word.setdefault(wl, []).append(f"{p} {d}".strip())
                        cur_stg = get_user_stage(current_sheet_name, w, p)
                        rows_by_word.setdefault(wl, []).append({
                            "id": rid, "word": w, "part_of_speech": p, "_row": rn, "_stage": cur_stg
                        })
                    items = df_game_queue_source[['id', 'word', 'part_of_speech', 'definition', '_row']].to_dict('records')
                    random.Random(g_seed).shuffle(items)
                    for it in items:
                        wl = it['word'].strip().lower()
                        it['definition'] = "；".join(defs_by_word.get(wl, []))
                        it['_all_rows'] = rows_by_word.get(wl, [{
                            "id": it['id'], "word": it['word'], "part_of_speech": it['part_of_speech'],
                            "_row": it['_row'], "_stage": 0
                        }])
                    if is_advanced:
                        longs, lerr = fetch_long_text(active_worksheet, {str(it['id']): (it['word'], int(it['_row'])) for it in items})
                        if lerr:
                            st.session_state.game_key = None
                            st.error(tr(f"讀取英文釋義失敗：{lerr}", f"Failed to load English definitions: {lerr}"))
                            st.stop()
                        for it in items:
                            it['advanced_sentence'] = longs.get(str(it['id']), {}).get('advanced_sentence', '')
                        items = [it for it in items if it['advanced_sentence'].strip()]
                        st.session_state.game_empty = not items
                    if match_g and items:
                        by_w = {it["word"].strip().lower(): it for it in items}
                        saved_rq = rest_g.get("rq")
                        if isinstance(saved_rq, list) and saved_rq:
                            rq_items = [by_w[str(w).lower()] for w in saved_rq if str(w).lower() in by_w]
                            if rq_items:
                                items = rq_items
                                st.session_state.game_is_retry = True
                        saved_gi = int(rest_g.get("i", 0)) if isinstance(rest_g.get("i"), int) else 0
                        st.session_state.game_index = max(0, min(saved_gi, len(items)))
                        st.session_state.wrong_answers = [
                            by_w[str(w).lower()] for w in (rest_g.get("w") or []) if str(w).lower() in by_w
                        ]
                        st.session_state.is_finished = bool(rest_g.get("fin")) or st.session_state.game_index >= len(items)
                    st.session_state.game_queue = items

            if st.session_state.get("game_empty"):
                if is_advanced:
                    st.info(tr(
                        "這個範圍內的單字都還沒有「英文釋義」，進階模式沒有題目可出。請改用標準模式，或先補上英文釋義。",
                        "No English definitions found in this scope for Advanced mode. Try Standard mode instead.",
                    ))
                else:
                    st.info(tr("這個範圍沒有單字。", "No words in this selection."))
            else:
                def _record_game_prog():
                    g_entry = {
                        "lv": selected_level, "m": GAME_MODES.index(game_mode),
                        "s": sel_sem_game, "u": sel_unit_game,
                        "sd": int(st.session_state.get("game_seed", 0)),
                        "i": int(st.session_state.get("game_index", 0)),
                        "w": [x["word"].strip().lower() for x in st.session_state.get("wrong_answers", [])][:100],
                        "fin": 1 if st.session_state.get("is_finished") else 0,
                    }
                    if st.session_state.get("game_is_retry"):
                        g_entry["rq"] = [x["word"].strip().lower() for x in st.session_state.get("game_queue", [])][:100]
                    st.session_state.setdefault("_prog_store", {})["g"] = g_entry
                    st.session_state["_prog_store"]["m"] = main_menu
                    st.session_state["_prog_store"]["l"] = selected_level

                if st.session_state.game_index >= len(st.session_state.game_queue):
                    st.session_state.is_finished = True

                if st.session_state.get("is_finished", False):
                    _record_game_prog()
                    if st.session_state.get("_user_dirty"):
                        if not flush_user_profile(force=True):
                            st.warning(tr(
                                "進度同步失敗（網路或 Google 限速），請稍後按右上角「💾 同步進度」。",
                                "Sync failed. Please tap '💾 Sync' at the top later.",
                            ))
                    st.subheader(tr("🎉 測驗圓滿結束！", "🎉 Quiz Complete!"))
                    wrong = st.session_state.get("wrong_answers", [])
                    total_q = len(st.session_state.game_queue)
                    st.markdown(tr(
                        f"答對 **{total_q - len(wrong)}** / {total_q} 題",
                        f"Score: **{total_q - len(wrong)}** / {total_q} correct",
                    ))
                    if wrong:
                        st.markdown(tr("**答錯的單字：**", "**Missed words:**"))
                        for w in wrong:
                            st.markdown(f"- `{w['word']}`　{w.get('definition', '')}")
                        if st.button(tr("只重考答錯的題目", "Retry Missed Words"), type="primary", **W_BTN):
                            retry = list(wrong)
                            random.shuffle(retry)
                            st.session_state.game_round = st.session_state.get("game_round", 0) + 1
                            st.session_state.game_queue = retry
                            st.session_state.game_is_retry = True
                            st.session_state.game_index = 0
                            st.session_state.wrong_answers = []
                            st.session_state.is_finished = False
                            st.session_state.last_feedback = None
                            _record_game_prog()
                            flush_user_profile(force=True)
                            st.rerun()
                    if st.button(tr("重新挑戰本範圍", "Restart This Scope"), **W_BTN):
                        st.session_state.game_key = None
                        st.session_state.game_is_retry = False
                        st.session_state.setdefault("_prog_store", {}).pop("g", None)
                        flush_user_profile(force=True)
                        st.rerun()
                else:
                    current_item = st.session_state.game_queue[st.session_state.game_index]
                    target_word = str(current_item['word']).strip()
                    target_def = str(current_item['definition']).strip() or tr("(尚無中文釋義)", "(No translation)")
                    target_adv_def = str(current_item.get('advanced_sentence', '')).strip()

                    total_q_count = len(st.session_state.game_queue)
                    current_q_num = st.session_state.game_index + 1
                    game_round = st.session_state.get("game_round", 0)

                    with st.container(border=True):
                        st.progress(
                            (current_q_num - 1) / total_q_count,
                            text=tr(f"第 {current_q_num} / {total_q_count} 題", f"Question {current_q_num} / {total_q_count}"),
                        )

                        if not is_advanced:
                            if IS_EN:
                                st.caption("Listen to the pronunciation and spell the word")
                            st.markdown(
                                f"<div class='fc-ruled'><div class='fc-def fc-def-center'><span>{esc(target_def)}</span></div></div>",
                                unsafe_allow_html=True
                            )
                            speech_buttons(target_word, justify="center")
                        else:
                            st.caption(tr("聽英文解釋，拼出單字", "Read / listen to the English definition and spell the word"))
                            st.markdown(
                                f"<div class='fc-ruled'><div class='fc-line' style='text-align:center'>"
                                f"{esc(mask_word(target_adv_def, target_word))}</div></div>",
                                unsafe_allow_html=True
                            )
                            speech_buttons(mask_word(target_adv_def, target_word, repl="blank"), justify="center")

                        st.markdown(f"<div class='fc-hint'>{hint_html(target_word)}</div>", unsafe_allow_html=True)

                        if st.session_state.get("last_feedback"):
                            fb = st.session_state.last_feedback
                            if fb["type"] == "success":
                                st.success(fb["msg"])
                            else:
                                st.error(fb["msg"])
                                if fb.get("diff_html"):
                                    st.markdown(fb["diff_html"], unsafe_allow_html=True)
                            if st.button(tr("下一題 ›", "Next ›"), type="primary", **W_BTN):
                                st.session_state.last_feedback = None
                                st.session_state.game_index += 1
                                if st.session_state.game_index >= len(st.session_state.game_queue):
                                    st.session_state.is_finished = True
                                _record_game_prog()
                                if (st.session_state.is_finished
                                        or st.session_state.get("_user_dirty_n", 0) >= AUTO_SYNC_EVERY):
                                    if not flush_user_profile(force=True):
                                        st.session_state["_warn"] = tr(
                                            "進度同步失敗（網路或 Google 限速），請稍後按「💾 同步進度」。",
                                            "Sync failed. Please tap '💾 Sync' later.",
                                        )
                                st.rerun()
                        else:
                            with st.form(key=f"quiz_form_{game_round}_{st.session_state.game_index}"):
                                f_col1, f_col2 = st.columns([4, 1], gap="small")
                                with f_col1:
                                    user_ans = st.text_input(
                                        tr("輸入答案", "Your answer"),
                                        placeholder=tr("在此輸入拼寫答案...", "Type your spelling here..."),
                                        key=f"ans_input_{game_round}_{st.session_state.game_index}",
                                        label_visibility="collapsed"
                                    )
                                with f_col2:
                                    submitted = st.form_submit_button(tr("送出", "Submit"), type="primary", **W_FORM)

                                if submitted:
                                    matched_rows = current_item.get("_all_rows", [current_item])
                                    if norm_answer(user_ans) == norm_answer(target_word):
                                        for r in matched_rows:
                                            set_user_stage(current_sheet_name, r, min(r.get("_stage", 0) + 1, 5))
                                        st.session_state["srs_ver"] = st.session_state.get("srs_ver", 0) + 1
                                        st.session_state.last_feedback = {
                                            "type": "success",
                                            "msg": tr(
                                                f"答對了！就是 `{target_word}`（熟練度 +1 ★）",
                                                f"Correct! It's `{target_word}` (Mastery +1 ★)",
                                            ),
                                        }
                                    else:
                                        st.session_state.wrong_answers.append(current_item)
                                        for r in matched_rows:
                                            set_user_stage(current_sheet_name, r, 0)
                                        st.session_state["srs_ver"] = st.session_state.get("srs_ver", 0) + 1
                                        st.session_state.last_feedback = {
                                            "type": "error",
                                            "msg": tr(
                                                f"答錯囉！正確答案是：`{target_word}`",
                                                f"Not quite! Correct answer: `{target_word}`",
                                            ),
                                            "diff_html": spelling_diff_html(user_ans, target_word),
                                        }
                                    _record_game_prog()
                                    st.rerun()

                    _record_game_prog()

# =====================================================================
# 口說王（先念一次給學生聽 ＋ 說完馬上評分）
# =====================================================================
elif main_menu == "口說王":
    saved_s = st.session_state.get("_prog_store", {}).get("s")
    if saved_s and saved_s.get("lv") == selected_level and not st.session_state.get(f"_s_applied_{selected_level}"):
        st.session_state[f"_s_applied_{selected_level}"] = True
        mdi = saved_s.get("md")
        if isinstance(mdi, int) and 0 <= mdi < len(SPEAK_MODES):
            st.session_state["speak_mode_sel"] = SPEAK_MODES[mdi]
        if saved_s.get("s"):
            st.session_state[f"speak_sem_{selected_level}"] = saved_s["s"]
        if saved_s.get("u"):
            st.session_state[f"speak_unit_{selected_level}"] = saved_s["u"]
        oi = saved_s.get("o")
        if isinstance(oi, int) and 0 <= oi < len(FLASH_ORDERS):
            st.session_state["speak_order"] = FLASH_ORDERS[oi]
        st.session_state["_pending_speak_restore"] = saved_s

    _clamp_state("speak_mode_sel", SPEAK_MODES)
    speak_mode = st.radio(
        tr("練習模式：", "Practice Mode:"),
        SPEAK_MODES,
        horizontal=True,
        key="speak_mode_sel",
        format_func=lbl_opt,
    )

    sc1, sc2, sc3 = st.columns([1.4, 1.1, 1.1])
    with sc1:
        _clamp_state("speak_accent", SPEAK_ACCENTS)
        speak_accent = st.radio(
            tr("發音口音：", "Accent:"),
            SPEAK_ACCENTS,
            horizontal=True,
            key="speak_accent",
            format_func=lbl_opt,
        )
    with sc2:
        auto_play = st.checkbox(tr("進題自動先念一次", "Auto-play on new card"), value=False, key="speak_auto_play")
    with sc3:
        auto_mic = st.checkbox(
            tr("自動念完直接開麥", "Auto-open mic after demo"),
            value=False,
            key="speak_auto_mic",
            disabled=not auto_play,
        )

    accent_lang = SPEAK_ACCENT_LANG.get(speak_accent, "en-US")
    stats_key = f"vspk_stats_{current_user}_{selected_level}"

    if speak_mode == "自由練習":
        st.caption(tr(
            "輸入或貼上任何想練習的英文單字或句子，點「載入題目」後即可聽示範發音、說完馬上評分！",
            "Type or paste any English word or sentence, load it, listen to the model audio, and get instant pronunciation scoring!",
        ))
        _samples = {
            "國中部": [
                "Practice makes perfect.",
                "I enjoy reading English stories every morning.",
                "Could you please speak a little more slowly?",
            ],
            "高中部": [
                "Consistency is the key to mastering a new language.",
                "Although the challenge seemed difficult, she never gave up.",
                "Good communication helps people understand each other better.",
            ],
            "TOEIC": [
                "Please let me know if you need any further assistance.",
                "The meeting has been rescheduled to next Thursday afternoon.",
                "Thank you for taking the time to review our proposal.",
            ],
        }.get(selected_level, [
            "Practice makes perfect.",
            "I enjoy reading English every day.",
            "Could you please repeat that sentence?",
        ])

        if "speak_custom_text" not in st.session_state:
            st.session_state["speak_custom_text"] = _samples[0]
        if "speak_custom_active" not in st.session_state:
            st.session_state["speak_custom_active"] = _samples[0]

        _scols = st.columns(len(_samples))
        for _si, _stxt in enumerate(_samples):
            if _scols[_si].button(tr(f"範例 {_si + 1}", f"Sample {_si + 1}"), key=f"spk_sample_{_si}", **W_BTN, help=_stxt):
                st.session_state["speak_custom_text"] = _stxt
                st.session_state["speak_custom_active"] = _stxt
                st.session_state["speak_custom_ver"] = st.session_state.get("speak_custom_ver", 0) + 1
                st.rerun()

        with st.form("speak_custom_form"):
            _custom_in = st.text_area(
                tr("輸入要練習的英文：", "Enter English text to practice:"),
                value=st.session_state.get("speak_custom_text", ""),
                height=86,
                placeholder=tr("例如：Practice makes perfect.", "e.g., Practice makes perfect."),
            )
            _custom_go = st.form_submit_button(tr("🎧 載入題目", "🎧 Load Text"), type="primary", **W_FORM)
        if _custom_go:
            _cleaned = (_custom_in or "").strip()
            if _cleaned:
                st.session_state["speak_custom_text"] = _cleaned
                st.session_state["speak_custom_active"] = _cleaned
                st.session_state["speak_custom_ver"] = st.session_state.get("speak_custom_ver", 0) + 1
                st.rerun()
            else:
                st.warning(tr("請先輸入英文單字或句子。", "Please enter an English word or sentence first."))

        _active_raw = st.session_state.get("speak_custom_active", "").strip()
        if _active_raw:
            _is_sent = len(_active_raw.split()) > 2
            _target_tts, _variants = clean_speak_target(_active_raw, is_sentence=_is_sent)
            if not _target_tts:
                st.warning(tr("沒有偵測到英文內容，請輸入英文單字或句子。", "No English text detected. Please enter an English word or sentence."))
            else:
                _cver = st.session_state.get("speak_custom_ver", 0)
                _cid = f"spk_custom|{current_user}|{_cver}|{accent_lang}|{hashlib.md5(_target_tts.encode()).hexdigest()[:10]}"
                with st.container(border=True):
                    st.markdown(
                        "<div class='fc-head'>"
                        "  <div class='fc-meta'>"
                        f"    <span>{tr('自由練習模式', 'FREE PRACTICE')}</span>"
                        f"    <span>{esc(lbl_opt(speak_accent))}</span>"
                        "  </div>"
                        "</div>",
                        unsafe_allow_html=True,
                    )
                    _body = (
                        f"<div class='spk-target-sent'>{esc(_target_tts)}</div>"
                        if _is_sent else
                        f"<div class='fc-word' style='margin:6px 0;'>{esc(_target_tts)}</div>"
                    )
                    render_speaking_stage(
                        card_id=_cid,
                        speak_text=_target_tts,
                        variants=_variants,
                        accent_lang=accent_lang,
                        auto_speak=auto_play,
                        auto_listen=(auto_play and auto_mic),
                        stats_key=stats_key,
                        body_html=_body,
                    )
        st.session_state.setdefault("_prog_store", {})["s"] = {
            "lv": selected_level, "md": SPEAK_MODES.index(speak_mode),
        }
    elif df_vocab.empty:
        st.warning(tr(
            "目前雲端沒有單字！你也可以先切換到上方的「自由練習」自行輸入英文練習。",
            "No vocabulary available yet! You can switch to 'Free Practice' above to practice any text.",
        ))
    else:
        sel_sem_spk, sel_unit_spk = scope_picker(
            df_vocab, "speak",
            tr("選擇學期/篇章：", "Term / Topic:"),
            tr("選擇單元/課次：", "Unit / Lesson:"),
        )

        so1, so2 = st.columns(2)
        with so1:
            _clamp_state("speak_order", FLASH_ORDERS)
            speak_order = st.radio(
                tr("出題順序：", "Card Order:"),
                FLASH_ORDERS,
                horizontal=True,
                key="speak_order",
                format_func=lbl_opt,
            )
        with so2:
            hide_def = st.checkbox(tr("先隱藏中文釋義", "Hide translation"), value=False, key="speak_hide_def")

        df_filtered_spk = scoped(df_vocab, sel_sem_spk, sel_unit_spk)

        if df_filtered_spk.empty:
            st.info(tr("這個範圍沒有單字。", "No words in this selection."))
        else:
            is_sent_mode = (speak_mode == "例句跟讀")
            spk_sig = (
                f"{current_user}|{selected_level}|{speak_mode}|{sel_sem_spk}|{sel_unit_spk}|"
                f"{speak_order}|{len(df_filtered_spk)}|{st.session_state.get('data_ver', 0)}|{st.session_state.get('srs_ver', 0)}"
            )
            if st.session_state.get("speak_sig") != spk_sig:
                rest_s = st.session_state.pop("_pending_speak_restore", None)
                match_s = (
                    isinstance(rest_s, dict)
                    and rest_s.get("lv") == selected_level
                    and rest_s.get("md") == SPEAK_MODES.index(speak_mode)
                    and rest_s.get("s") == sel_sem_spk
                    and rest_s.get("u") == sel_unit_spk
                    and rest_s.get("o") == FLASH_ORDERS.index(speak_order)
                )
                seed_s = int(rest_s["sd"]) if (match_s and isinstance(rest_s.get("sd"), int)) else random.randint(100000, 999999)
                q_s = build_flash_queue(df_filtered_spk, speak_order, seed=seed_s)
                if is_sent_mode and q_s:
                    with st.spinner(tr("載入本範圍例句…", "Loading example sentences…")):
                        longs_s, lerr_s = fetch_long_text(
                            active_worksheet,
                            {str(d["id"]): (d["word"], int(d["_row"])) for d in q_s},
                        )
                    if lerr_s:
                        st.error(tr(f"讀取例句失敗：{lerr_s}", f"Failed to load sentences: {lerr_s}"))
                        st.stop()
                    for d in q_s:
                        d.update(longs_s.get(str(d["id"]), {}))
                        d["_long"] = True
                    q_s = [d for d in q_s if str(d.get("basic_sentence", "")).strip()]

                start_s = 0
                if match_s and q_s:
                    saved_i = int(rest_s.get("i", 0)) if isinstance(rest_s.get("i"), int) else 0
                    saved_wk = str(rest_s.get("wk", ""))
                    if 0 <= saved_i < len(q_s) and (not saved_wk or srs_key(q_s[saved_i]["word"], q_s[saved_i]["part_of_speech"]) == saved_wk):
                        start_s = saved_i
                    elif saved_wk:
                        found_s = next((k for k, d in enumerate(q_s) if srs_key(d["word"], d["part_of_speech"]) == saved_wk), None)
                        start_s = found_s if found_s is not None else (saved_i % len(q_s))
                    else:
                        start_s = saved_i % len(q_s)
                    by_wk_s = {srs_key(d["word"], d["part_of_speech"]): d for d in q_s}
                    for offset, wk_r in enumerate((rest_s.get("rt") or [])[:10]):
                        base_r = by_wk_s.get(str(wk_r))
                        if base_r:
                            q_s.insert(min(start_s + 2 + offset, len(q_s)), {**base_r, "_retry": True})

                st.session_state.speak_sig = spk_sig
                st.session_state.speak_seed = seed_s
                st.session_state.speak_queue = q_s
                st.session_state.speak_base_count = len(q_s)
                st.session_state.speak_index = start_s

            s_queue = st.session_state.get("speak_queue", [])
            if not s_queue:
                if is_sent_mode:
                    st.info(tr(
                        "這個範圍的單字還沒有填入「真實例句」，請先切換成「單字跟讀」或「自由練習」。",
                        "No example sentences in this scope yet. Switch to 'Words' or 'Free Practice' above.",
                    ))
                else:
                    st.info(tr("這個範圍沒有單字。", "No words in this selection."))
            else:
                s_total = len(s_queue)
                s_base = max(1, st.session_state.get("speak_base_count", s_total))
                st.session_state.speak_index = st.session_state.get("speak_index", 0) % s_total
                cur_si = st.session_state.speak_index
                s_row = s_queue[cur_si]
                s_stage = s_row["_stage"]

                if not is_sent_mode and not s_row.get("_long"):
                    ensure_flash_long(s_queue, cur_si, ahead=6)

                s_unique_stages = {srs_key(r["word"], r["part_of_speech"]): r["_stage"] for r in s_queue}
                s_mastered = sum(1 for stg in s_unique_stages.values() if stg >= 4)
                s_unique_total = max(1, len(s_unique_stages))

                def _record_speak_prog(next_idx):
                    nr = s_queue[next_idx % len(s_queue)]
                    upcoming_rt = [srs_key(r["word"], r["part_of_speech"]) for r in s_queue[next_idx + 1:] if r.get("_retry")][:10]
                    st.session_state.setdefault("_prog_store", {})["s"] = {
                        "lv": selected_level,
                        "md": SPEAK_MODES.index(speak_mode),
                        "s": sel_sem_spk,
                        "u": sel_unit_spk,
                        "o": FLASH_ORDERS.index(speak_order),
                        "sd": int(st.session_state.get("speak_seed", 0)),
                        "i": int(next_idx % len(s_queue)),
                        "wk": srs_key(nr["word"], nr["part_of_speech"]),
                        "rt": upcoming_rt,
                    }
                    st.session_state["_prog_store"]["m"] = main_menu
                    st.session_state["_prog_store"]["l"] = selected_level

                def speak_move(step):
                    nxt = (st.session_state.speak_index + step) % len(s_queue)
                    st.session_state.speak_index = nxt
                    _record_speak_prog(nxt)
                    st.session_state["_user_dirty"] = True

                def speak_mark(new_stage):
                    set_user_stage(current_sheet_name, s_row, new_stage)
                    wk_cur = srs_key(s_row["word"], s_row["part_of_speech"])
                    for r in s_queue:
                        if srs_key(r["word"], r["part_of_speech"]) == wk_cur:
                            r["_stage"] = new_stage
                    if new_stage == 0 and len(s_queue) > 1 and len(s_queue) < s_base * 2:
                        upcoming_wks = {srs_key(r["word"], r["part_of_speech"]) for r in s_queue[cur_si + 1: cur_si + 6]}
                        if wk_cur not in upcoming_wks:
                            insert_pos = min(cur_si + 4, len(s_queue))
                            s_queue.insert(insert_pos, {**s_row, "_retry": True})
                    speak_move(1)
                    if (st.session_state.get("_user_dirty_n", 0) >= AUTO_SYNC_EVERY
                            or cur_si == len(s_queue) - 1):
                        flush_user_profile(force=True)

                st.progress(
                    s_mastered / s_unique_total,
                    text=tr(
                        f"{display_user} 已熟練（4 顆星以上）{s_mastered} / {s_unique_total}",
                        f"{display_user} · Mastered (4★+): {s_mastered} / {s_unique_total}",
                    ),
                )

                raw_target = s_row.get("basic_sentence", "") if is_sent_mode else s_row.get("word", "")
                target_tts, target_variants = clean_speak_target(raw_target, is_sentence=is_sent_mode)
                if not target_tts:
                    target_tts = str(s_row.get("word", "")).strip()
                    target_variants = [target_tts]

                card_id = f"spk|{current_user}|{selected_level}|{speak_mode}|{cur_si}|{s_row.get('id', '')}|{accent_lang}"

                with st.container(border=True):
                    pos_disp = str(s_row.get("part_of_speech", "")).strip().rstrip(".")
                    pos_html = f"<span class='fc-pos'>{esc(pos_disp)}.</span>" if pos_disp else ""
                    retry_html = f"<span class='fc-retry'>{tr('重念', 'Retry')}</span>" if s_row.get("_retry") else ""
                    phon = str(s_row.get("phonetic", "")).strip()
                    phon_html = f"<div class='spk-phonetic'>{esc(phon)}</div>" if phon else ""
                    unit_disp = str(s_row.get("unit_tag", "")).strip()
                    unit_html = f" · {esc(unit_disp)}" if unit_disp else ""

                    st.markdown(
                        f"<div class='fc-head'>"
                        f"  <div class='fc-meta'>"
                        f"    <span>No.{cur_si + 1:02d} / {s_total:02d}{retry_html}{unit_html}</span>"
                        f"    <span class='fc-stars' title='{tr(f'熟練度 {s_stage}/5', f'Mastery {s_stage}/5')}'>{stage_stars(s_stage)}</span>"
                        f"  </div>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )

                    if is_sent_mode:
                        sent_hl = highlight_word_in_sentence(target_tts, s_row.get("word", ""))
                        sub_lines = []
                        if not hide_def:
                            sub_lines.append(
                                f"<div class='fc-line'><span class='fc-tag'>{tr('單字', 'Word')}</span>"
                                f"<b>{esc(s_row['word'])}</b>{pos_html}　{esc(s_row.get('definition', ''))}</div>"
                            )
                        body_html = (
                            f"<div class='spk-target-sent'>{sent_hl}</div>"
                            + (f"<div class='fc-ruled'>{''.join(sub_lines)}</div>" if sub_lines else "")
                        )
                    else:
                        sub_lines = []
                        if IS_EN and str(s_row.get("advanced_sentence", "")).strip():
                            sub_lines.append(
                                f"<div class='fc-line'><span class='fc-tag'>Def.</span>{esc(s_row.get('advanced_sentence'))}</div>"
                            )
                        if not hide_def and str(s_row.get("definition", "")).strip():
                            if IS_EN:
                                sub_lines.append(
                                    f"<div class='fc-line' style='opacity:.78;'><span class='fc-tag'>ZH</span>{esc(s_row['definition'])}</div>"
                                )
                            else:
                                sub_lines.append(f"<div class='fc-def'><span>{esc(s_row['definition'])}</span></div>")
                        if str(s_row.get("basic_sentence", "")).strip():
                            sub_lines.append(
                                f"<div class='fc-line'><span class='fc-tag'>{tr('例句', 'Ex.')}</span>{esc(s_row.get('basic_sentence'))}</div>"
                            )
                        body_html = (
                            f"<div class='fc-word-row'><div class='fc-word'>{esc(s_row['word'])}{pos_html}</div></div>"
                            f"{phon_html}"
                            + (f"<div class='fc-ruled'>{''.join(sub_lines)}</div>" if sub_lines else "")
                        )

                    render_speaking_stage(
                        card_id=card_id,
                        speak_text=target_tts,
                        variants=target_variants,
                        accent_lang=accent_lang,
                        auto_speak=auto_play,
                        auto_listen=(auto_play and auto_mic),
                        stats_key=stats_key,
                        body_html=body_html,
                    )

                with st.container(key="fc_actions"):
                    k1, k2 = st.columns(2)
                    if k1.button(tr("↺ 放回再練", "↺ Practice Again"), key="btn_forget", **W_BTN):
                        speak_mark(0)
                        st.rerun()
                    if k2.button(tr("✓ 念好了，過關", "✓ Passed (+1 ★)"), key="btn_know", **W_BTN):
                        speak_mark(min(s_stage + 1, 5))
                        st.rerun()
                    n1, n2 = st.columns(2)
                    if n1.button(tr("‹ 上一題", "‹ Previous"), key="btn_prev", **W_BTN):
                        speak_move(-1)
                        st.rerun()
                    if n2.button(tr("下一題 ›", "Next ›"), key="btn_next", **W_BTN):
                        speak_move(1)
                        st.rerun()
                st.caption(tr(
                    "點「🎧 先聽一次 → 自動跟讀」會先示範發音再自動開麥（最長可念 1 分鐘後自動評分，提早念完可按「⏹️ 說完了」或空白鍵立即評分），也可點「🔊 聽示範」或「🎙️ 直接開念」。建議使用 Chrome / Edge / Safari 並允許麥克風權限；電腦快捷鍵：R 聽示範、空白鍵開麥／停止評分、1 再練、2 過關、←/→ 換題。",
                    "Tap '🎧 Listen & Repeat' to hear the model voice and auto-open the mic (up to 60s before auto-scoring; tap '⏹️ Done' or press Space anytime to score early), or tap '🔊 Listen' / '🎙️ Speak Now'. Best on Chrome, Edge, or Safari with mic allowed. Shortcuts: R listen, Space mic/stop, 1 retry, 2 pass, ←/→ navigate.",
                ))

                _record_speak_prog(cur_si)

elif main_menu == "文章管理" and is_admin:
    article_manager()

elif main_menu == "學生管理" and is_admin:
    student_manager()

# 記錄目前頁籤與級別，並偵測位置是否變動
_ps = st.session_state.setdefault("_prog_store", {})
if main_menu in STUDENT_MENUS:
    _ps["m"] = main_menu
_ps["l"] = selected_level
_cur_snap = _pack_json(_ps)
if _cur_snap != st.session_state.get("_last_prog_snap"):
    st.session_state["_last_prog_snap"] = _cur_snap
    st.session_state["_user_dirty"] = True

# ---------------------------------------------------------------------
# 頁尾：個人進度管理 ＋ 維護者解鎖／退出
# ---------------------------------------------------------------------
if not is_admin_only:
    with st.expander(tr("⚙️ 進階設定（改 PIN／重設進度／維護者登入）", "⚙️ Settings (Change PIN / Reset Progress / Admin)")):
        st.markdown(tr(f"**🔒 修改「{current_user}」的 4 碼 PIN**", f"**🔒 Change 4-Digit PIN for '{current_user}'**"))
        with st.form("change_pin_form"):
            _cp_old = st.text_input(
                tr("目前的 4 碼 PIN", "Current 4-Digit PIN"),
                type="password", max_chars=4,
                placeholder=tr("輸入原本的 4 位數字", "Enter current 4 digits"),
            )
            _cp_n1 = st.text_input(
                tr("新的 4 碼 PIN", "New 4-Digit PIN"),
                type="password", max_chars=4,
                placeholder=tr("輸入新的 4 位數字", "Enter new 4 digits"),
            )
            _cp_n2 = st.text_input(
                tr("再次確認新 PIN", "Confirm New PIN"),
                type="password", max_chars=4,
                placeholder=tr("再輸入一次新的 4 位數字", "Re-enter new 4 digits"),
            )
            _cp_go = st.form_submit_button(tr("更新 PIN", "Update PIN"), **W_FORM)
        if _cp_go:
            _cur_ph = st.session_state.get("_user_pin_hash", "")
            _o, _n1, _n2 = (_cp_old or "").strip(), (_cp_n1 or "").strip(), (_cp_n2 or "").strip()
            if _cur_ph and not verify_pin(_o, _cur_ph):
                st.error(tr("目前的 4 碼 PIN 不正確。", "Current PIN is incorrect."))
            elif not PIN_RE.fullmatch(_n1):
                st.warning(tr("新 PIN 請輸入剛好 4 位數字（0～9）。", "New PIN must be exactly 4 digits (0–9)."))
            elif _n1 != _n2:
                st.warning(tr("兩次輸入的新 PIN 不一致。", "The new PINs do not match."))
            else:
                new_ph = hash_pin(_n1)
                with st.spinner(tr("更新 PIN 中…", "Updating PIN…")):
                    ok_p, err_p = update_user_pin_hash(user_ws, current_user, new_ph)
                if not ok_p:
                    st.error(tr(f"更新 PIN 失敗：{err_p}", f"Failed to update PIN: {err_p}"))
                else:
                    st.session_state["_user_pin_hash"] = new_ph
                    if st.session_state.get("_user_remember"):
                        st.session_state["_save_tok_ls"] = make_device_token(current_user, new_ph)
                    st.session_state["_flash"] = tr(
                        "已更新你的 4 碼 PIN！（其他裝置的自動登入已同步失效）",
                        "4-digit PIN updated! Auto-login on other devices has been revoked.",
                    )
                    st.rerun()

        st.markdown("---")
        st.markdown(tr(f"**重設「{current_user}」的個人進度**", f"**Reset Progress for '{current_user}'**"))
        reset_stars = st.checkbox(
            tr("連同 0～5 顆星熟練度也一起歸零（預設只重設背誦／測驗位置）", "Also reset all 0–5★ mastery stars (default only resets card position)"),
            value=False,
        )
        if st.button(tr("重設我的進度", "Reset My Progress"), key="btn_reset_prog", **W_BTN):
            st.session_state["_prog_store"] = {}
            if reset_stars:
                st.session_state["_user_srs"] = {lv: {} for lv in LEVELS}
            with st.spinner(tr("重設並同步中…", "Resetting and syncing…")):
                ok = flush_user_profile(force=True)
            for _k in ("flash_sig", "flash_queue", "game_key", "game_queue",
                       "speak_sig", "speak_queue", "speak_index",
                       "wrong_answers", "is_finished", "last_feedback", "ex_submitted",
                       "_pending_flash_restore", "_pending_game_restore", "_pending_speak_restore"):
                st.session_state.pop(_k, None)
            for _lv in LEVELS:
                for _pf in ("_f_applied_", "_g_applied_", "_e_applied_", "_s_applied_"):
                    st.session_state.pop(f"{_pf}{_lv}", None)
            st.session_state["_flash"] = tr(
                f"已重設「{current_user}」的進度" + ("與熟練度" if reset_stars else ""),
                f"Progress reset for '{current_user}'" + (" (including stars)" if reset_stars else ""),
            )
            if not ok:
                st.session_state["_warn"] = tr(
                    "雲端同步失敗，請稍後再按一次「💾 同步進度」。",
                    "Cloud sync failed. Please tap '💾 Sync' again later.",
                )
            st.rerun()

        if ADMIN_PASSWORD:
            st.markdown("---")
            if is_admin:
                st.success(tr(
                    "目前為 🔧 維護者模式（已解鎖新增單字、字彙管理、文章管理、學生管理）。",
                    "🔧 Admin Mode active (Add Words, Vocab, Passages, and Students unlocked).",
                ))
                if st.button(tr("退出維護者模式", "Exit Admin Mode"), key="btn_admin_logout", **W_BTN):
                    st.session_state["_is_admin"] = False
                    st.session_state["menu_sel"] = STUDENT_MENUS[0]
                    st.session_state["_last_menu_sel"] = STUDENT_MENUS[0]
                    st.rerun()
            else:
                with st.form("admin_unlock_form"):
                    apw = st.text_input(
                        tr("維護者密碼", "Admin Password"),
                        type="password",
                        placeholder=tr("輸入 admin_password 解鎖管理功能", "Enter admin password"),
                    )
                    unlock = st.form_submit_button(tr("解鎖維護者功能", "Unlock Admin"), type="primary", **W_FORM)
                if unlock:
                    if hmac.compare_digest(apw.encode(), ADMIN_PASSWORD.encode()):
                        st.session_state["_is_admin"] = True
                        st.session_state["_flash"] = tr("已進入維護者模式！", "Admin Mode unlocked!")
                        st.rerun()
                    else:
                        st.error(tr("維護者密碼錯誤", "Incorrect admin password"))

st.markdown(
    f"<p style='text-align:center; opacity:.5; font-size:12px; margin-top:.8rem;'>{tr('版權所有，切勿模仿', 'All Rights Reserved')}</p>",
    unsafe_allow_html=True,
)

# ===== 檔案結束（看到這一行代表程式碼完整）=====
