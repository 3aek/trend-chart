"""유행 차트 — 가게 130만 곳의 개업·폐업 기록으로 보는 외식 창업 진단 (3차)

데이터: 행정안전부 지방행정 인허가(일반·휴게음식점, 2026년 12월 기준), 네이버 데이터랩 검색어 트렌드
"""
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

st.set_page_config(page_title="유행 차트", page_icon="📈", layout="wide")

DATA = Path(__file__).parent
END = 202611  # 마지막으로 다 집계된 달
GREEN, GREEN_MID, GREEN_LIGHT = "#0F8F63", "#7CC6A4", "#E6F4EE"
RED, AMBER, BLUE, GRAY, LINE, TEXT = "#F04452", "#F59F00", "#3182F6", "#8B95A1", "#E5E8EB", "#191F28"

STAGES = ["등장", "성장", "포화", "정리"]
STAGE_COLOR = {"등장": BLUE, "성장": GREEN, "포화": AMBER, "정리": RED, "안정": GRAY, "데이터 부족": GRAY}
STAGE_TEXT = {
    "등장": "최근 1년 사이에 갑자기 생기기 시작했어요. 아직 초기라 앞으로 어떻게 될지 지켜봐야 해요.",
    "성장": "새로 여는 가게가 빠르게 늘고 있고, 닫는 곳은 아직 적어요.",
    "포화": "새로 여는 속도가 줄었거나 닫는 곳이 늘고 있어요. 이미 많이 들어와 있을 수 있어요.",
    "정리": "최근 1년 동안 문 닫은 가게가 새로 연 가게보다 많아요.",
    "안정": "여는 곳과 닫는 곳이 꾸준한, 이미 자리 잡은 메뉴예요.",
    "데이터 부족": "이 단어가 들어간 가게가 아직 너무 적어서 판단하기 어려워요.",
}
# 검색 관심 데이터가 있는 아이템 (네이버 데이터랩에서 미리 받음)
SEARCH_ALIAS = {"마라탕": "마라탕", "탕후루": "탕후루", "크로플": "크로플", "카스테라": "대만카스테라", "대만카스테라": "대만카스테라",
                "흑당": "흑당", "요거트": "요거트아이스크림", "요아정": "요거트아이스크림", "요거트아이스크림": "요거트아이스크림",
                "베이글": "베이글", "모찌": "과일모찌", "찹쌀떡": "과일모찌", "과일모찌": "과일모찌",
                "과일찹쌀떡": "과일모찌", "과일 찹쌀떡": "과일모찌"}
SHOW_NAME = {"모찌": "과일 찹쌀떡"}
# 같은 아이템을 가게들이 다른 이름으로 부르는 경우: 입력한 말 → 가게 이름에서 찾을 단어들
SYNONYMS = {"과일찹쌀떡": ["모찌", "찹쌀떡"], "과일 찹쌀떡": ["모찌", "찹쌀떡"]}

# ── 스타일 ───────────────────────────────────────────────
st.markdown(
    f"""
<style>
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css');
html, body, [class*="css"], .stApp, button, input, textarea, select {{
    font-family: 'Pretendard', -apple-system, BlinkMacSystemFont, sans-serif !important; color: {TEXT};
}}
#MainMenu, footer {{ visibility: hidden; }}
header[data-testid="stHeader"] {{ display: none; }}
.block-container {{ max-width: 760px; padding-top: 2.2rem; padding-bottom: 5rem; }}
h1, h2, h3, h4 {{ letter-spacing: -0.02em; }}
div.stButton > button {{
    border-radius: 14px; padding: 0.7rem 1rem; font-weight: 600; font-size: 1rem; border: none;
    background: #F2F4F6; color: {TEXT}; width: 100%; display: flex; justify-content: center; align-items: center;
}}
div.stButton > button:hover {{ background: #E5E8EB; color: {TEXT}; }}
div.stButton > button[kind="primary"], div.stButton > button[data-testid="stBaseButton-primary"] {{ background: {GREEN}; color: white; }}
div.stButton > button[kind="primary"]:hover, div.stButton > button[data-testid="stBaseButton-primary"]:hover {{ background: #0B7A54; color: white; }}
div[data-testid="stTextInput"] input {{ border-radius: 14px; padding: 0.85rem 1rem; font-size: 1.05rem; background: #F2F4F6; border: none; }}
div[data-baseweb="select"] > div {{ border-radius: 14px; background: #F2F4F6; border: none; }}
.title {{ font-size: 1.65rem; font-weight: 700; line-height: 1.35; letter-spacing: -0.03em; margin: 6px 0 6px; }}
.lead {{ font-size: 1.05rem; color: #4E5968; line-height: 1.6; margin-bottom: 14px; }}
.sec {{ font-size: 1.2rem; font-weight: 700; margin: 30px 0 4px; letter-spacing: -0.02em; }}
.say {{ font-size: 0.98rem; color: #4E5968; margin-bottom: 8px; line-height: 1.55; }}
.say b {{ color: {TEXT}; }}
.card {{ background: #F9FAFB; border-radius: 18px; padding: 18px 20px; margin-bottom: 10px; }}
.label {{ color: {GRAY}; font-size: 0.86rem; margin-bottom: 2px; }}
.num {{ font-size: 1.5rem; font-weight: 700; letter-spacing: -0.02em; }}
.small {{ color: {GRAY}; font-size: 0.85rem; }}
.note {{ color: {GRAY}; font-size: 0.8rem; line-height: 1.55; margin-top: 4px; }}
.chip {{ display: inline-block; padding: 4px 11px; border-radius: 999px; font-size: 0.82rem; font-weight: 600; margin: 0 6px 6px 0; }}
.grid {{ display: grid; grid-template-columns: repeat(var(--n), 1fr); gap: 10px; }}
.grid .card {{ margin-bottom: 0; }}
.listrow {{ display: flex; justify-content: space-between; align-items: center; padding: 14px 4px; border-bottom: 1px solid #F2F4F6; }}
.listrow .name {{ font-size: 1.05rem; font-weight: 700; }}
.up {{ color: {RED}; font-weight: 700; }} .down {{ color: {BLUE}; font-weight: 700; }}
.steps {{ display: flex; gap: 6px; margin: 14px 0 6px; }}
.step {{ flex: 1; text-align: center; font-size: 0.85rem; font-weight: 600; color: #B0B8C1; }}
.step .bar {{ height: 8px; border-radius: 999px; background: #E5E8EB; margin-bottom: 6px; }}
.step.on {{ color: var(--c); }} .step.on .bar {{ background: var(--c); }}
.step.done .bar {{ background: #C9CED4; }}
.verdict {{ border-radius: 20px; padding: 20px 22px; margin: 6px 0 12px; }}
.word {{ display: inline-block; padding: 8px 14px; border-radius: 14px; background: {GREEN_LIGHT}; color: {GREEN}; font-weight: 700; margin: 0 8px 8px 0; }}

.sig {{ display: flex; align-items: flex-start; gap: 12px; padding: 14px 0; border-bottom: 1px solid #F2F4F6; }}
.sig:last-child {{ border-bottom: none; }}
.dot {{ width: 14px; height: 14px; border-radius: 50%; margin-top: 5px; flex: none; }}
.sig .k {{ font-size: 0.85rem; color: {GRAY}; }}
.sig .v {{ font-size: 1.05rem; font-weight: 700; }}
.sig .d {{ font-size: 0.88rem; color: #4E5968; margin-top: 2px; }}
.summary {{ background: white; border: 1px solid #EEF0F2; border-radius: 22px; padding: 6px 20px; margin: 10px 0 8px; }}
.word span {{ color: {GRAY}; font-weight: 500; font-size: 0.85rem; margin-left: 4px; }}

/* 화면 안내 */
.guide {{ font-size: 0.98rem; color: #6B7684; line-height: 1.6; margin: 2px 0 18px; }}
.aicard {{ border-radius: 22px; padding: 18px 22px; margin: 10px 0 8px; border: 1px solid #EEF0F2; }}

/* 탭 */
.st-key-nav [data-testid="stHorizontalBlock"], [class*="st-key-row_"] [data-testid="stHorizontalBlock"], .st-key-ex [data-testid="stHorizontalBlock"] {{
    flex-wrap: nowrap !important; gap: 8px !important;
}}
.st-key-nav [data-testid="stColumn"], [class*="st-key-row_"] [data-testid="stColumn"], .st-key-ex [data-testid="stColumn"] {{ min-width: 0 !important; }}
.st-key-nav [data-testid="stColumn"], .st-key-ex [data-testid="stColumn"] {{ flex: 1 1 0 !important; width: auto !important; }}
.st-key-nav div.stButton > button {{ font-size: 0.92rem; padding: 0.6rem 0.3rem; }}
.st-key-ex div.stButton > button {{ font-size: 0.9rem; padding: 0.45rem 0.3rem; border-radius: 999px; }}
[class*="st-key-row_"] div.stButton > button {{ background: {GREEN_LIGHT}; color: {GREEN}; font-size: 0.88rem; padding: 0.4rem 0.2rem; border-radius: 999px; }}
[class*="st-key-row_"] div.stButton > button:hover {{ background: #D5F0E4; color: {GREEN}; }}
div[data-testid="stButtonGroup"] {{ margin: 4px 0 10px; }}
div[data-testid="stButtonGroup"] > div {{ gap: 10px !important; flex-wrap: wrap; }}
div[data-testid="stButtonGroup"] button {{ border-radius: 999px !important; font-weight: 600; padding: 0.4rem 1rem !important;
    border: 1px solid #E5E8EB !important; background: white !important; color: #4E5968 !important; margin: 0 !important; }}
div[data-testid="stButtonGroup"] button[kind*="Active"], div[data-testid="stButtonGroup"] button[data-testid*="Active"] {{
    background: {GREEN_LIGHT} !important; border-color: {GREEN} !important; color: {GREEN} !important; }}

@media (max-width: 640px) {{
    .block-container {{ padding: 1.6rem 1rem 6.5rem; }}
    .title {{ font-size: 1.4rem; }}
    .num {{ font-size: 1.25rem; }}
    .grid {{ grid-template-columns: 1fr 1fr !important; }}
    .st-key-nav {{ position: fixed; left: 0; right: 0; bottom: 0; z-index: 1000; background: white;
                  border-top: 1px solid #EEF0F2; padding: 8px 10px calc(8px + env(safe-area-inset-bottom)); }}
    .st-key-nav div.stButton > button {{ font-size: 0.74rem; padding: 0.55rem 0.05rem; border-radius: 12px; white-space: nowrap; }}
    [class*="st-key-row_"] div.stButton > button {{ font-size: 0.82rem; padding: 0.35rem 0.1rem; }}
}}
</style>
""",
    unsafe_allow_html=True,
)


# ── 공통 ─────────────────────────────────────────────────
def months_between(a, b):
    """YYYYMM 두 값 사이의 개월 수"""
    return (b // 100 - a // 100) * 12 + (b % 100 - a % 100)


def ym_shift(ym, k):
    y, m = divmod(ym // 100 * 12 + ym % 100 - 1 + k, 12)
    return y * 100 + m + 1


def ym_label(ym):
    return f"{ym // 100}년 {ym % 100}월"


def chip(text, color):
    return f'<span class="chip" style="background:{color}1A;color:{color}">{text}</span>'


def cards(items):
    html = "".join(f"<div class='card'><div class='label'>{a}</div><div class='num'>{b}</div><div class='small'>{c}</div></div>" for a, b, c in items)
    st.markdown(f"<div class='grid' style='--n:{len(items)}'>{html}</div>", unsafe_allow_html=True)


def say(text):
    st.markdown(f"<div class='say'>{text}</div>", unsafe_allow_html=True)


def guide(text):
    st.markdown(f"<div class='guide'>{text}</div>", unsafe_allow_html=True)


def sec(text):
    st.markdown(f"<div class='sec'>{text}</div>", unsafe_allow_html=True)


def style(fig, height=320, legend=True):
    fig.update_layout(
        height=height, margin=dict(l=4, r=4, t=28 if legend else 8, b=4), plot_bgcolor="white", paper_bgcolor="white",
        font=dict(family="Pretendard, sans-serif", color=TEXT, size=12), showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0), hoverlabel=dict(bgcolor="white"),
    )
    fig.update_xaxes(showgrid=False, linecolor=LINE)
    fig.update_yaxes(gridcolor="#F2F4F6", zeroline=False)
    return fig


def show(fig):
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False, "responsive": True})


def sparkline(values, color):
    v = list(values)
    if not v or max(v) == 0:
        return ""
    w, h, n = 110, 34, len(v)
    pts = " ".join(f"{i * w / (n - 1):.1f},{h - 3 - (x / max(v)) * (h - 6):.1f}" for i, x in enumerate(v))
    return f"<svg width='{w}' height='{h}' viewBox='0 0 {w} {h}'><polyline fill='none' stroke='{color}' stroke-width='2.2' stroke-linejoin='round' points='{pts}'/></svg>"


def go_to(page, **kw):
    st.session_state.page = page
    for k, v in kw.items():
        st.session_state[k] = v
    if "kw" in kw:  # 입력칸에도 같은 값이 보이도록
        st.session_state["item_kw"] = kw["kw"]
        st.session_state["region_kw"] = kw["kw"]
    st.rerun()


# ── 데이터 ───────────────────────────────────────────────
@st.cache_resource(show_spinner="가게 130만 곳의 기록을 불러오는 중이에요…")
def load_stores():
    s = pd.read_csv(DATA / "stores.csv.gz", dtype={"om": "int32", "cm": "int32", "sgg": "int16", "dong": "int16", "u": "int8"})
    s["name"] = s["name"].astype(str)
    return s


@st.cache_data
def load_tables():
    rd = lambda n: pd.read_csv(DATA / n, encoding="utf-8-sig")
    m = rd("items_monthly.csv")
    m["month"] = pd.to_datetime(m["month"])
    T = dict(regions=rd("regions.csv"), dongs=rd("dongs.csv"), upjong=rd("upjong.csv"), trending=rd("trending.csv"),
             monthly=m, meta=rd("items_meta.csv"), late=rd("late_curve.csv"), late_item=rd("late_by_item.csv"),
             kw=rd("kw_stats.csv"), kw_sgg=rd("kw_sgg.csv"))
    for k in ("trending", "kw", "kw_sgg"):  # 화면에는 우리말 이름으로
        T[k]["keyword"] = T[k]["keyword"].replace(SHOW_NAME)
    return T


@st.cache_data(show_spinner=False)
def find(kw):
    s = load_stores()
    hit = np.zeros(len(s), bool)
    for w in SYNONYMS.get(kw, [kw]):
        hit |= s["name"].str.contains(w, case=False, regex=False).to_numpy()
    return np.flatnonzero(hit)


def survival(df):
    """문 연 뒤 m개월 시점까지 영업 중인 비율 (그 시점까지 지켜볼 수 있는 가게 기준)"""
    om, cm = df["om"].to_numpy(), df["cm"].to_numpy()
    obs = (END // 100 - om // 100) * 12 + (END % 100 - om % 100)
    life = np.where(cm > 0, (cm // 100 - om // 100) * 12 + (cm % 100 - om % 100), 10_000)
    out = []
    for m in range(0, 61, 6):
        elig = obs >= m
        if elig.sum() < 30:
            break
        out.append((m, (life[elig] >= m).mean() * 100))
    return pd.DataFrame(out, columns=["m", "alive"])


@st.cache_data(show_spinner=False)
def base_survival():
    s = load_stores()
    return survival(s[s["om"] >= 201501])


def monthly(df, start=201801):
    months = []
    ym = start
    while ym <= END:
        months.append(ym)
        ym = ym_shift(ym, 1)
    o = df.groupby("om").size().reindex(months, fill_value=0)
    c = df[df["cm"] > 0].groupby("cm").size().reindex(months, fill_value=0)
    t = pd.DataFrame({"ym": months, "open": o.values, "close": c.values})
    t["date"] = pd.to_datetime(t["ym"].astype(str), format="%Y%m")
    return t


def stage_of(open12, prev12, close12, active):
    if open12 + prev12 < 15 and active < 15:
        return "데이터 부족"
    if open12 >= 10 and prev12 < max(5, open12 * 0.25):
        return "등장"
    if close12 >= open12:
        return "정리"
    g = open12 / prev12 if prev12 else 9
    r = close12 / open12 if open12 else 9
    if r >= 0.6 or g < 0.8:
        return "포화"
    if g >= 1.2:
        return "성장"
    return "안정"


def josa(word, a="이에요", b="예요"):
    """받침에 따라 '이에요/예요' 붙이기"""
    ch = word[-1]
    if "가" <= ch <= "힣":
        return word + (a if (ord(ch) - 0xAC00) % 28 else b)
    return word + b


def counts(df):
    last = (df["om"] > ym_shift(END, -12)) & (df["om"] <= END)
    prev = (df["om"] > ym_shift(END, -24)) & (df["om"] <= ym_shift(END, -12))
    closed = (df["cm"] > ym_shift(END, -12)) & (df["cm"] <= END)
    return int(last.sum()), int(prev.sum()), int(closed.sum()), int((df["cm"] == 0).sum())


# ── 비밀번호 ─────────────────────────────────────────────
def gate():
    if st.session_state.get("auth"):
        return True
    st.markdown("<div style='height:8vh'></div>", unsafe_allow_html=True)
    st.markdown(f"<div class='title' style='color:{GREEN}'>유행 차트</div>", unsafe_allow_html=True)
    st.markdown("<div class='lead'>가게 130만 곳이 열고 닫은 기록으로<br>내 창업 아이템과 동네를 진단해요.</div>", unsafe_allow_html=True)
    pw = st.text_input("비밀번호", type="password", label_visibility="collapsed", placeholder="비밀번호")
    if st.button("들어가기", type="primary"):
        try:
            secret = st.secrets.get("password", "")
        except Exception:
            secret = ""
        if secret and pw == secret:
            st.session_state.auth = True
            st.rerun()
        st.error("비밀번호가 맞지 않아요.")
    return False


# ── 분석 계산 (화면과 분리) ───────────────────────────────
NATION = "전국"


ALL = "전체"


def sgg_codes(T, sido, sgg_name):
    """선택한 시군구 코드들(튜플). 시군구 '전체'면 그 시도의 모든 시군구."""
    R = T["regions"]
    R = R[R["시도"] == sido]
    if sgg_name != ALL:
        R = R[R["시군구"] == sgg_name]
    return tuple(int(x) for x in R["sgg"])


def area_of(s, T, sido, sgg_name, dong_name):
    """선택한 지역의 가게만 돌려줌. 전국이면 전체."""
    R, Dg = T["regions"], T["dongs"]
    if sido == NATION:
        return s, NATION, None, None
    sgg = sgg_codes(T, sido, sgg_name)
    place = sido if sgg_name == ALL else sgg_name
    area, did = s[s["sgg"].isin(sgg)], None
    if dong_name and dong_name != "전체":
        did = int(Dg[(Dg["sgg"] == sgg[0]) & (Dg["동"] == dong_name)]["dong"].iloc[0])
        area = area[area["dong"] == did]
        place = f"{sgg_name} {dong_name}"
    return area, place, sgg, did


def item_facts(kw):
    s = load_stores()
    df = s.iloc[find(kw)]
    open12, prev12, close12, active = counts(df)
    stage = stage_of(open12, prev12, close12, active)
    sv = survival(df[df["om"] >= 201501]) if len(df) else pd.DataFrame(columns=["m", "alive"])
    return dict(df=df, open12=open12, prev12=prev12, close12=close12, active=active, stage=stage, sv=sv)


def at(d, m):
    r = d[d["m"] == m]
    return float(r["alive"].iloc[0]) if len(r) else None


def signals(kw, F, T, sido, sgg_name, sgg, did, place):
    """시점·경쟁·생존 신호 3개. 각 (색, 한 줄 값, 설명)"""
    out = {}
    stg = F["stage"]
    tcol = {"성장": GREEN, "안정": GREEN, "등장": AMBER, "포화": AMBER, "정리": RED}.get(stg, GRAY)
    tval = {"등장": "막 생기는 중 (초기)", "성장": "늘어나는 중", "안정": "자리 잡음", "포화": "이미 많이 들어옴", "정리": "닫는 가게가 더 많음", "데이터 부족": "판단하기 어려움"}[stg]
    out["시점"] = (tcol, tval, f"최근 1년 전국 {F['open12']:,}곳 개업, {F['close12']:,}곳 폐업")

    if sido == NATION:
        out["경쟁"] = (GRAY, "지역을 고르면 보여드려요", "시도와 시군구를 선택해 주세요")
    elif sgg_name == ALL:
        df, R = F["df"], T["regions"]
        alive = df[df["cm"] == 0]
        A = area_base()[0]
        rest_sido = A["rest"].groupby(R.set_index("sgg")["시도"]).sum()
        item_sido = alive.groupby(alive["sgg"].map(R.set_index("sgg")["시도"])).size().reindex(rest_sido.index, fill_value=0)
        rate = item_sido / rest_sido * 1000
        n_here, r_here, r_avg = int(item_sido.get(sido, 0)), rate.get(sido, 0), item_sido.sum() / rest_sido.sum() * 1000
        ratio = r_here / r_avg if r_avg else 0
        c, v = (RED, "많은 편") if ratio >= 1.3 else ((GREEN, "적은 편") if ratio <= 0.7 else (AMBER, "평균 수준"))
        out["경쟁"] = (c, f"{v} · {sido}에 {n_here}곳", f"음식점 1,000곳당 {r_here:.1f}곳 (전국 평균 {r_avg:.1f}곳)")
    else:
        df, R = F["df"], T["regions"]
        sgg = sgg[0]
        sggs = R[R["시도"] == sido]["sgg"]
        alive = df[df["cm"] == 0]
        per = alive[alive["sgg"].isin(sggs)].groupby("sgg").size().reindex(sggs, fill_value=0)
        n_sgg, avg = int(per.get(sgg, 0)), per.mean()
        here = alive[alive["sgg"] == sgg]
        if did is not None:
            here = here[here["dong"] == did]
        ratio = n_sgg / avg if avg else 0
        if len(sggs) <= 1:
            out["경쟁"] = (GRAY, f"영업 중 {len(here)}곳", "비교할 다른 시군구가 없어요")
        else:
            c, v = (RED, "많은 편") if ratio >= 1.3 else ((GREEN, "적은 편") if ratio <= 0.7 else (AMBER, "평균 수준"))
            out["경쟁"] = (c, f"{v} · {place}에 {len(here)}곳", f"{sgg_name} {n_sgg}곳, {sido} 시군구 평균 {avg:.1f}곳")

    a12, a36 = at(F["sv"], 12), at(F["sv"], 36)
    base = base_survival()
    b12, b36 = at(base, 12), at(base, 36)
    if a36 is not None:
        diff = a36 - b36
        c = GREEN if diff >= 3 else (RED if diff <= -3 else AMBER)
        v = "평균보다 오래 버팀" if diff >= 3 else ("평균보다 빨리 닫음" if diff <= -3 else "평균 수준")
        out["생존"] = (c, v, f"3년 뒤 영업 중 {a36:.0f}% (음식점 전체 {b36:.0f}%)")
    elif a12 is not None:
        diff = a12 - b12
        c = GREEN if diff >= 2 else (RED if diff <= -2 else AMBER)
        v = "평균보다 오래 버팀" if diff >= 2 else ("평균보다 빨리 닫음" if diff <= -2 else "평균 수준")
        out["생존"] = (c, v, f"1년 뒤 영업 중 {a12:.0f}% (음식점 전체 {b12:.0f}%) · 3년 기록은 아직 부족")
    else:
        out["생존"] = (GRAY, "기록 부족", "문 연 지 오래된 가게가 적어서 계산하지 않았어요")
    return out



# ── AI 폐업 예측 ─────────────────────────────────────────
# 2015~2023년에 문 연 가게 약 78만 곳으로 학습한 그래디언트 부스팅 모델(트리 300개).
# 문 열기 직전 달까지의 정보만으로 '3년 안에 문 닫을 확률'을 계산해요.
PYEONG = 3.3058
RISK_GROUPS = {
    "가게 크기": ["면적"],
    "프랜차이즈 여부": ["프랜차이즈"],
    "동네 분위기": ["동네_과거폐업률", "동네_개업폐업비", "음식점수_시군구", "음식점수_동"],
    "같은 업종 경쟁": ["같은업종수_시군구", "같은업종비율", "같은업종_최근개업비율"],
    "업종 흐름": ["업종_전국개업증가", "업종_전국폐업비", "업종_과거폐업률"],
    "아이템 유행 시점": ["아이템_개업증가", "아이템_누적가게", "아이템_정점대비", "아이템_정점후개월"],
}


@st.cache_resource(show_spinner=False)
def load_risk_model():
    z = np.load(DATA / "risk_model.npz")
    meta = json.loads((DATA / "risk_meta.json").read_text(encoding="utf-8"))
    return z["trees"], float(z["base"][0]), meta


def risk_predict(X):
    trees, base, _ = load_risk_model()
    X = np.atleast_2d(np.asarray(X, float))
    raw = np.full(len(X), base)
    rows = np.arange(len(X))
    for t in trees:
        node = np.zeros(len(X), int)
        for _ in range(64):
            leaf = t[node, 5] == 1
            if leaf.all():
                break
            x = X[rows, t[node, 0].astype(int)]
            left = np.where(np.isnan(x), t[node, 2] == 1, x <= t[node, 1])
            node = np.where(leaf, node, np.where(left, t[node, 3], t[node, 4]).astype(int))
        raw += t[node, 6]
    return 1 / (1 + np.exp(-raw))


def mi_ym(ym):
    ym = np.asarray(ym)
    return (ym // 100 - 1990) * 12 + ym % 100 - 1


@st.cache_resource(show_spinner=False)
def risk_tables():
    """2026년 12월에 문 연다고 가정할 때 필요한 동네·업종 지표"""
    s, T = load_stores(), load_tables()
    om = mi_ym(s["om"].values)
    cm = np.where(s["cm"].values > 0, mi_ym(s["cm"].values), 10 ** 6)
    E = int(mi_ym(END))
    nS, U, nD = int(T["regions"]["sgg"].max()) + 1, 20, int(T["dongs"]["dong"].max()) + 1
    sgg, u, dong = s["sgg"].values, s["u"].values, s["dong"].values
    alive = (om <= E) & (cm > E)
    o12 = (om > E - 12) & (om <= E)
    o24 = (om > E - 24) & (om <= E - 12)
    c12 = (cm > E - 12) & (cm <= E)
    coh = (om > E - 96) & (om <= E - 36)
    dead = coh & ((cm - om) < 36)
    bc = lambda k, m, n: np.bincount(k[m], minlength=n).astype(float)
    su = sgg * U + u
    # 폐업 수는 2015년 이전에 문 연 가게까지 포함해야 해서 따로 계산해 둔 표 사용
    c_sgg = pd.read_csv(DATA / "risk_sgg.csv").set_index("sgg")["c12"].reindex(range(nS), fill_value=0).values.astype(float)
    c_u = pd.read_csv(DATA / "risk_u.csv").set_index("u")["c12"].reindex(range(U), fill_value=0).values.astype(float)
    dongs_per_sgg = T["dongs"].groupby("sgg").size().reindex(range(nS), fill_value=1).values
    return dict(
        E=E,
        A_sgg=bc(sgg, alive, nS), O_sgg=bc(sgg, o12, nS), C_sgg=c_sgg,
        P_sgg=(bc(sgg, dead, nS) + 30) / (bc(sgg, coh, nS) + 100),
        A_su=bc(su, alive, nS * U), O_su=bc(su, o12, nS * U),
        A_dong=bc(dong, alive, nD), D_per=dongs_per_sgg,
        O_u=bc(u, o12, U), O24_u=bc(u, o24, U), C_u=c_u,
        P_u=(bc(u, dead, U) + 30) / (bc(u, coh, U) + 100),
    )


def modal_u(df):
    m = df[df["u"] != 1]["u"].mode()
    return int(m.iloc[0]) if len(m) else 1


@st.cache_data(show_spinner=False)
def item_risk(kw):
    """아이템 쪽 특성 (동네와 상관없이 한 번만 계산)"""
    E = int(mi_ym(END))
    s = load_stores()
    df = s.iloc[find(kw)]
    u = modal_u(df)
    om = mi_ym(df["om"].values)
    om = om[om <= E]
    cnt = np.bincount(om - om.min(), minlength=E - om.min() + 1).astype(float) if len(om) else np.zeros(1)
    k12, k24 = ((om > E - 12)).sum(), ((om > E - 24) & (om <= E - 12)).sum()
    r3 = np.convolve(cnt, np.ones(3))[: len(cnt)]
    peak = r3.max() if len(r3) else 0
    last_peak = len(r3) - 1 - int(np.argmax(r3[::-1] >= peak)) if peak > 0 else 0
    f = {
        "아이템_개업증가": (k12 + 1) / (k24 + 1),
        "아이템_누적가게": float(np.log1p(len(om))),
        "아이템_정점대비": float((r3[-1] if len(r3) else 0) / max(peak, 1)),
        "아이템_정점후개월": float(len(r3) - 1 - last_peak) if peak > 0 else np.nan,
    }
    return f, u


def risk_features(kw, sgg, did, area_m2, franchise):
    R = risk_tables()
    _, _, meta = load_risk_model()
    E, U = R["E"], 20
    fi, u = item_risk(kw)
    f = {**fi,
        "음식점수_시군구": R["A_sgg"][sgg],
        "같은업종수_시군구": R["A_su"][sgg * U + u],
        "음식점수_동": R["A_dong"][did] if did is not None else R["A_sgg"][sgg] / R["D_per"][sgg],
        "동네_개업폐업비": R["O_sgg"][sgg] / max(R["C_sgg"][sgg], 1),
        "업종_전국개업증가": R["O_u"][u] / max(R["O24_u"][u], 1),
        "업종_전국폐업비": R["C_u"][u] / max(R["O_u"][u], 1),
        "개업월": ((E + 1) % 12) + 1,
        "면적": area_m2,
        "프랜차이즈": 1.0 if franchise else 0.0,
        "동네_과거폐업률": R["P_sgg"][sgg],
        "업종_과거폐업률": R["P_u"][u],
    }
    f["같은업종비율"] = f["같은업종수_시군구"] / max(f["음식점수_시군구"], 1)
    f["같은업종_최근개업비율"] = R["O_su"][sgg * U + u] / max(f["같은업종수_시군구"], 1)
    return np.array([f[c] for c in meta["features"]], float), u


def risk_result(kw, sgg, did, area_m2, franchise):
    """확률과, 각 요인을 '보통 가게' 값으로 바꿨을 때 확률이 얼마나 달라지는지"""
    x, u = risk_features(kw, sgg, did, area_m2, franchise)
    _, _, meta = load_risk_model()
    names = meta["features"]
    alts = []
    for g, cols in RISK_GROUPS.items():
        xa = x.copy()
        for c in cols:
            xa[names.index(c)] = meta["median"][c]
        alts.append(xa)
    p = risk_predict(np.vstack([x] + alts))
    effects = {g: float(p[0] - p[i + 1]) for i, g in enumerate(RISK_GROUPS)}
    return float(p[0]), effects


def risk_html(p, effects):
    pct = p * 100
    col = GREEN if pct < 25 else (AMBER if pct < 40 else RED)
    why = sorted(effects.items(), key=lambda kv: -abs(kv[1]))
    chips = "".join(
        chip(f"{g} {'▲' if e > 0 else '▼'} {abs(e) * 100:.0f}%p", RED if e > 0 else GREEN)
        for g, e in why[:3] if abs(e) >= 0.01
    )
    level = "낮은 편" if pct < 25 else ("평균 수준" if pct < 40 else "높은 편")
    return (f"<div class='aicard'><div style='color:#8B95A1;font-size:14px'>AI 예측 · 3년 안에 문 닫을 확률</div>"
            f"<div style='font-size:40px;font-weight:800;color:{col};letter-spacing:-0.02em;line-height:1.2'>{pct:.0f}% <span style='font-size:18px'>{level}</span></div>"
            f"<div class='say' style='margin:4px 0 6px'>음식점 전체 평균은 약 31%예요. 확률을 가장 많이 올리거나(▲) 내린(▼) 요인:</div>"
            f"<div style='margin-top:8px'>{chips or chip('평균과 크게 다르지 않아요', GRAY)}</div></div>"), col, pct


def verdict(sig):
    reds = sum(1 for c, _, _ in sig.values() if c == RED)
    ambers = sum(1 for c, _, _ in sig.values() if c == AMBER)
    if reds >= 2:
        return RED, "지금은 신중하게 보는 게 좋아요"
    if reds == 1:
        return AMBER, "조심해서 볼 부분이 있어요"
    if ambers >= 2:
        return AMBER, "나쁘지 않지만 확인할 점이 있어요"
    return GREEN, "비교적 괜찮은 신호예요"


SIG_HELP = {"시점": "지금 들어가기에 이른지, 늦었는지", "경쟁": "이 동네에 같은 가게가 많은지", "생존": "이 아이템 가게가 오래 버티는지"}


def signal_html(sig):
    rows = "".join(
        f"<div class='sig'><div class='dot' style='background:{c}'></div><div><div class='k'>{k} · {SIG_HELP.get(k, '')}</div>"
        f"<div class='v' style='color:{c if c != GRAY else TEXT}'>{v}</div><div class='d'>{d}</div></div></div>"
        for k, (c, v, d) in sig.items() if k != "AI 예측"
    )
    return f"<div class='summary'>{rows}</div>"


# ── 그래프 만들기 ─────────────────────────────────────────
def fig_flow(df):
    t = monthly(df)
    fig = go.Figure()
    fig.add_trace(go.Bar(x=t["date"], y=t["open"], name="문 연 가게", marker_color=GREEN_MID))
    fig.add_trace(go.Bar(x=t["date"], y=-t["close"], name="문 닫은 가게", marker_color="#F7A7AE", customdata=t["close"],
                         hovertemplate="%{x|%Y년 %m월}<br>문 닫은 가게 %{customdata}곳<extra></extra>"))
    fig.update_layout(barmode="relative", bargap=0.1)
    fig.update_yaxes(title_text="가게 수 (위: 개업, 아래: 폐업)")
    return style(fig, 320), t


def fig_survival(curves):
    fig = go.Figure()
    base = base_survival()
    fig.add_trace(go.Scatter(x=base["m"], y=base["alive"], name="음식점 전체", mode="lines", line=dict(color="#C9CED4", width=3)))
    colors = [GREEN, BLUE, AMBER]
    for i, (name, sv) in enumerate(curves):
        fig.add_trace(go.Scatter(x=sv["m"], y=sv["alive"], name=name, mode="lines+markers", line=dict(color=colors[i % 3], width=3)))
    fig.update_xaxes(title_text="문 연 뒤 지난 개월 수", dtick=12)
    fig.update_yaxes(title_text="영업 중인 비율 (%)", range=[0, 102])
    return style(fig, 280)


# ── 상세: 아이템 ─────────────────────────────────────────
def detail_item(kw, F, T, figs):
    df = F["df"]
    if kw in SYNONYMS:
        st.markdown(f"<div class='note'>가게 이름에 {' 또는 '.join(f"'{w}'" for w in SYNONYMS[kw])}이 들어간 가게를 함께 봤어요.</div>", unsafe_allow_html=True)
    stage, col = F["stage"], STAGE_COLOR[F["stage"]]
    say(STAGE_TEXT[stage])
    if stage in STAGES:
        k = STAGES.index(stage)
        steps = "".join(f"<div class='step {'on' if i == k else ('done' if i < k else '')}' style='--c:{col}'><div class='bar'></div>{n}</div>" for i, n in enumerate(STAGES))
        st.markdown(f"<div class='steps'>{steps}</div>", unsafe_allow_html=True)

    sec("언제 열리고, 언제 닫혔을까")
    fig, t = fig_flow(df)
    pk = t.loc[t["open"].rolling(3, center=True, min_periods=1).mean().idxmax()]
    cross = t[(t["date"] > pk["date"]) & (t["close"].rolling(3, min_periods=1).mean() > t["open"].rolling(3, min_periods=1).mean())]
    msg = f"새로 연 가게가 가장 많았던 때는 <b>{ym_label(int(pk.ym))}</b>이에요."
    if len(cross):
        msg += f" <b>{ym_label(int(cross.iloc[0].ym))}</b>부터는 문 닫는 가게가 여는 가게보다 많아졌어요."
    say(msg)
    st.markdown("<div class='note'>위쪽 초록 막대는 매달 새로 연 가게, 아래쪽 분홍 막대는 문 닫은 가게 수예요.</div>", unsafe_allow_html=True)
    show(fig)
    figs.append(("언제 열리고, 언제 닫혔을까", msg, fig))

    alias = SEARCH_ALIAS.get(kw)
    if alias:
        M = T["monthly"]
        m = M[(M["item"] == alias) & (M["month"] >= "2018-01-01")]
        ps = m.loc[m["search"].rolling(3, center=True, min_periods=1).mean().idxmax(), "month"]
        po = pk["date"]
        lag = (po.year - ps.year) * 12 + po.month - ps.month
        sec("사람들의 관심 vs 실제 가게")
        msg2 = (f"네이버 검색 관심이 가장 높았던 때는 <b>{ps.year}년 {ps.month}월</b>, 가게가 가장 많이 생긴 때는 <b>{po.year}년 {po.month}월</b>이에요. "
                + (f"가게는 관심보다 <b>{lag}개월 늦게</b> 정점을 찍었어요." if lag > 2 else "관심과 가게가 거의 동시에 정점을 찍었어요."))
        say(msg2)
        st.markdown("<div class='note'>연한 막대는 매달 새로 연 가게 수, 진한 선은 네이버에서 이 아이템을 검색한 정도예요.</div>", unsafe_allow_html=True)
        f2 = make_subplots(specs=[[{"secondary_y": True}]])
        f2.add_trace(go.Bar(x=t["date"], y=t["open"], name="문 연 가게", marker_color=GREEN_LIGHT), secondary_y=False)
        f2.add_trace(go.Scatter(x=m["month"], y=m["search"], name="검색 관심", mode="lines", line=dict(color=GREEN, width=3)), secondary_y=True)
        f2.update_yaxes(title_text="문 연 가게", secondary_y=False)
        f2.update_yaxes(title_text="검색 관심 (상대값)", secondary_y=True, showgrid=False)
        f2 = style(f2, 300)
        show(f2)
        figs.append(("사람들의 관심 vs 실제 가게", msg2, f2))

    sec("문 연 가게는 얼마나 버텼을까")
    sv, base = F["sv"], base_survival()
    if len(sv) >= 3:
        a12, b12, a36, b36 = at(sv, 12), at(base, 12), at(sv, 36), at(base, 36)
        msg3 = f"문 연 뒤 1년이 지났을 때 <b>{a12:.0f}%</b>가 영업 중이었어요 (음식점 전체 {b12:.0f}%)."
        if a36 is not None:
            msg3 += f" 3년 뒤에는 <b>{a36:.0f}%</b>였어요 (전체 {b36:.0f}%)."
        say(msg3)
        st.markdown(f"<div class='note'>선은 문 연 가게 중 아직 영업 중인 비율이에요. 초록 선({kw})이 회색 선(음식점 전체)보다 위에 있으면 더 오래 버틴 거예요.</div>", unsafe_allow_html=True)
        f3 = fig_survival([(kw, sv)])
        show(f3)
        figs.append(("문 연 가게는 얼마나 버텼을까", msg3, f3))
    else:
        say("2015년 이후 문 연 가게가 적어서 생존율을 계산하지 않았어요.")

    rec = df[df["om"] > ym_shift(END, -12)]
    if len(rec):
        sec("최근 1년, 어디에 많이 생겼을까")
        say("최근 1년 동안 새로 연 가게가 가장 많은 시군구예요.")
        R = T["regions"].set_index("sgg")
        top = rec.groupby("sgg").size().sort_values(ascending=False).head(5)
        st.markdown("".join(chip(f"{R.loc[i, '시도'][:2]} {R.loc[i, '시군구']} {n}곳", GREEN) for i, n in top.items()), unsafe_allow_html=True)


# ── 상세: 동네 ───────────────────────────────────────────
STOP = set("식당 카페 커피 치킨 분식 한식 주점 포차 마트 본점 직영 맛집 하우스 키친 다이닝 레스토랑 푸드 주식회사 회사 휴게 음식 음식점 전문 전문점 상회 "
           "씨유 지에스 세븐일레븐 이마트 미니스톱 편의점 코리아 에프앤비 유통 그룹 컴퍼니 스토어 센터 매장 본사".split())


def name_words(names):
    c = Counter()
    for n in names:
        c.update({w for w in re.findall(r"[가-힣]{2,}", str(n)) if not w.endswith("점") or len(w) <= 2})
    return c


@st.cache_data(show_spinner=False)
def local_words(sgg):
    s = load_stores()
    pool = s[s["sgg"].isin(sgg)]
    new_names = pool[pool["om"] > ym_shift(END, -12)]["name"]
    old_names = pool[(pool["om"] > ym_shift(END, -48)) & (pool["om"] <= ym_shift(END, -12))]["name"]
    cn, co = name_words(new_names), name_words(old_names)
    rows = []
    for w, n in cn.items():
        if n < 3 or w in STOP:
            continue
        lift = (n / max(len(new_names), 1)) / ((co.get(w, 0) + 1) / max(len(old_names), 1))
        rows.append((w, n, lift))
    rows.sort(key=lambda x: (-x[2], -x[1]))
    picked = []
    for w, n, l in rows:
        if l < 2 or any(w in p or p in w for p, _, _ in picked) or w.endswith(("동", "구", "시", "산업", "대")):
            continue
        picked.append((w, n, l))
        if len(picked) == 8:
            break
    return picked


def detail_region(area, place, sgg, sgg_name, T, figs):
    s, U = load_stores(), T["upjong"]
    open12, prev12, close12, active = counts(area)
    say(f"<b>{place}</b>에서 최근 1년 동안 음식점 <b>{open12:,}곳</b>이 문을 열고 <b>{close12:,}곳</b>이 문을 닫았어요. 지금 영업 중인 음식점은 {active:,}곳이에요.")

    sec("들어오는 업종, 빠지는 업종")
    rec_o = area[area["om"] > ym_shift(END, -12)]
    rec_c = area[(area["cm"] > ym_shift(END, -12)) & (area["cm"] <= END)]
    ug = pd.DataFrame({"open": rec_o.groupby("u").size(), "close": rec_c.groupby("u").size()}).fillna(0).astype(int)
    ug = ug.join(U.set_index("u")).assign(net=lambda x: x["open"] - x["close"], tot=lambda x: x["open"] + x["close"])
    ug = ug[(ug["tot"] > 0) & (ug["업종"] != "기타 음식점")].sort_values("tot", ascending=False).head(10).sort_values("net")
    if len(ug):
        best, worst = ug.iloc[-1], ug.iloc[0]
        msg = f"최근 1년 동안 가장 많이 늘어난 업종은 <b>{best.업종}</b>(+{best.net}곳)"
        msg += f", 가장 많이 줄어든 업종은 <b>{worst.업종}</b>({worst.net}곳)이에요." if worst.net < 0 else "이고, 줄어든 업종은 없어요."
        say(msg)
        st.markdown("<div class='note'>가운데 선을 기준으로 오른쪽 초록은 최근 1년 문 연 가게, 왼쪽 분홍은 문 닫은 가게 수예요.</div>", unsafe_allow_html=True)
        f = go.Figure()
        f.add_trace(go.Bar(y=ug["업종"], x=-ug["close"], orientation="h", name="문 닫은 곳", marker_color="#F7A7AE", customdata=ug["close"],
                           hovertemplate="%{y}<br>문 닫은 곳 %{customdata}곳<extra></extra>"))
        f.add_trace(go.Bar(y=ug["업종"], x=ug["open"], orientation="h", name="문 연 곳", marker_color=GREEN_MID,
                           hovertemplate="%{y}<br>문 연 곳 %{x}곳<extra></extra>"))
        f.update_layout(barmode="relative")
        f.update_xaxes(title_text="← 문 닫은 곳 · 문 연 곳 →")
        f = style(f, max(260, 30 * len(ug) + 90))
        show(f)
        figs.append(("들어오는 업종, 빠지는 업종", msg, f))
    else:
        say("최근 1년 동안 열고 닫은 기록이 없어요.")

    sec("요즘 새로 생긴 가게 이름")
    picked = local_words(sgg)
    if picked:
        say(f"{place.split()[0] if sgg_name == ALL else sgg_name}에서 최근 1년 새로 연 가게 이름 중, 그 전 3년보다 <b>훨씬 자주 쓰인 단어</b>예요. 이 동네에 요즘 무엇이 들어오는지 보여줘요.")
        st.markdown("".join(f"<span class='word'>{w}<span>{n}곳</span></span>" for w, n, _ in picked), unsafe_allow_html=True)
    else:
        say("최근 1년 새로 생긴 가게 이름에서 눈에 띄게 늘어난 단어가 없어요.")

# ── 리포트 ───────────────────────────────────────────────
def report_html(title, vcol, vtext, sig, figs):
    sig_rows = "".join(
        f"<tr><td style='color:#8B95A1;padding:10px 14px'>{k}</td><td style='padding:10px 14px'><b style='color:{c if c != GRAY else TEXT}'>{v}</b><br>"
        f"<span style='color:#4E5968;font-size:14px'>{d}</span></td></tr>" for k, (c, v, d) in sig.items()
    ) if sig else ""
    body = "".join(
        f"<h3>{t}</h3><p style='color:#4E5968'>{m}</p>" + f.to_html(full_html=False, include_plotlyjs=False, config={"displayModeBar": False})
        for t, m, f in figs
    )
    return f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>{title}</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css">
<style>body{{font-family:Pretendard,sans-serif;color:#191F28;max-width:760px;margin:40px auto;padding:0 20px;line-height:1.6}}
h1{{font-size:26px;letter-spacing:-0.02em}} h3{{margin-top:36px}} table{{border-collapse:collapse;width:100%;background:#F9FAFB;border-radius:16px}}
td{{border-bottom:1px solid #EEF0F2;vertical-align:top}} .note{{color:#8B95A1;font-size:13px;margin-top:40px}}</style></head><body>
<div style="color:{GREEN};font-weight:700">유행 차트 창업 진단 리포트</div>
<h1>{title}</h1><p style="font-size:18px"><b style="color:{vcol}">{vtext}</b></p>
<table>{sig_rows}</table>{body}
<p class="note">기준: 행정안전부 지방행정 인허가 데이터(일반·휴게음식점, 2026년 11월까지), 네이버 데이터랩 검색어 트렌드.
가게 이름에 아이템 단어가 들어간 음식점 기준이며, 매출은 반영하지 않았어요.</p></body></html>"""


# ── 화면: 홈 ─────────────────────────────────────────────
def page_home(T):
    st.markdown("<div class='title'>가게를 열기 전에,<br>데이터로 먼저 확인해 보세요</div>", unsafe_allow_html=True)
    st.markdown("<div class='lead'>전국 음식점 약 130만 곳이 문을 열고 닫은 기록으로 만든 창업 도우미예요. 생각 중인 아이템을 넣어 보세요.</div>", unsafe_allow_html=True)
    kw = st.text_input("아이템", value="", placeholder="예: 베이글, 혼술바, 마라탕", label_visibility="collapsed", key="home_kw")
    if st.button("창업 진단 시작하기", type="primary", key="home_go") and kw.strip():
        go_to("진단", kw=kw.strip())
    with st.container(key="ex"):
        cols = st.columns(4)
        for c, ex in zip(cols, ["혼술바", "소금빵", "베이글", "요거트"]):
            if c.button(ex, key=f"ex_{ex}"):
                go_to("진단", kw=ex)

    tr = T["trending"].copy()
    tr["spark"] = tr["spark"].map(json.loads)

    tr = tr[~tr["keyword"].isin(BRANDS)]  # 처음 보는 브랜드 이름은 빼기

    st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    sec("요즘 가게 흐름")
    views = {
        "늘어나는 가게": ("최근 1년 개업이 작년보다 크게 늘었어요.", GREEN, "up",
                    tr[(tr.growth > 20) & (tr.open_12m >= 30)].sort_values("growth", ascending=False)),
        "줄어드는 가게": ("작년보다 새로 여는 가게가 크게 줄었어요.", BLUE, "dn",
                    tr[tr.growth < -15].sort_values("growth")),
        "빨리 닫히는 가게": ("최근 2년 안에 연 가게 중 벌써 닫은 비율이 높아요.", RED, "hot",
                      tr[(tr.closed_pct_24m >= 15) & (tr.open_12m >= 30)].sort_values("closed_pct_24m", ascending=False)),
    }
    pick = st.segmented_control("보기", list(views), default="늘어나는 가게", key="home_seg", label_visibility="collapsed") or "늘어나는 가게"
    desc, color, key, df = views[pick]
    say(desc)
    for i, (_, r) in enumerate(df.head(4).iterrows()):
        if key == "hot":
            info = f"2년 안에 연 가게 중 <span class='up'>{r.closed_pct_24m:.0f}%</span>가 벌써 닫음"
        else:
            g = int(r.growth)
            info = f"최근 1년 {int(r.open_12m)}곳 개업 · 작년보다 " + (f"<span class='up'>+{g}%</span>" if g > 0 else f"<span class='down'>{g}%</span>")
        with st.container(key=f"row_{key}{i}"):
            c1, c2 = st.columns([5, 1.2], vertical_alignment="center")
            c1.markdown(f"""<div class='listrow'><div><div class='name'>{r.keyword}</div><div class='small'>{info}</div></div>
                <div>{sparkline(r.spark, color)}</div></div>""", unsafe_allow_html=True)
            if c2.button("보기", key=f"v_{key}{i}"):
                go_to("진단", kw=r.keyword)
    st.markdown("<div class='note' style='margin-top:10px'>그래프: 최근 2년간 매달 새로 연 가게 수 · 2026년 11월까지 인허가 기록 기준</div>", unsafe_allow_html=True)


# ── 화면: 진단 ───────────────────────────────────────────
def region_inputs(T, prefix, default_sido=None, with_dong=True):
    """시도·시군구·동 선택. 전국도 고를 수 있음."""
    R, Dg = T["regions"], T["dongs"]
    ss = st.session_state

    def pick(col, label, opts, key, want):
        if key in ss and ss[key] not in opts:
            del ss[key]
        if key in ss:
            return col.selectbox(label, opts, key=key)
        return col.selectbox(label, opts, index=opts.index(want) if want in opts else 0, key=key)

    sidos = [NATION] + sorted(R["시도"].unique())
    a, b, c = st.columns(3) if with_dong else (*st.columns(2), None)
    sido = pick(a, "시도", sidos, f"{prefix}w_sido", ss.get(f"{prefix}sido") or default_sido or NATION)
    sgg_name, dong_name = None, None
    if sido != NATION:
        sggs = R[R["시도"] == sido].sort_values("시군구")["시군구"].tolist()
        if len(sggs) > 1:
            sggs = [ALL] + sggs
        sgg_name = pick(b, "시군구", sggs, f"{prefix}w_sgg", ss.get(f"{prefix}sgg"))
        if with_dong and sgg_name != ALL:
            sgg = int(R[(R["시도"] == sido) & (R["시군구"] == sgg_name)]["sgg"].iloc[0])
            dongs = ["전체"] + Dg[(Dg["sgg"] == sgg) & (Dg["동"] != "기타")].sort_values("동")["동"].tolist()
            dong_name = pick(c, "동·읍·면", dongs, f"{prefix}w_dong", ss.get(f"{prefix}dong"))
    ss[f"{prefix}sido"], ss[f"{prefix}sgg"], ss[f"{prefix}dong"] = sido, sgg_name, dong_name
    return sido, sgg_name, dong_name


def set_region(prefix, sido, sgg_name, dong_name="전체"):
    """다른 화면에서 지역을 미리 골라 둘 때"""
    ss = st.session_state
    ss.update({f"{prefix}sido": sido, f"{prefix}sgg": sgg_name, f"{prefix}dong": dong_name,
               f"{prefix}w_sido": sido, f"{prefix}w_sgg": sgg_name, f"{prefix}w_dong": dong_name})


def ai_reason(eff):
    E = pd.Series(eff).sort_values() * 100
    say("각 요인을 '보통 가게' 수준으로 바꿨을 때 확률이 얼마나 달라지는지예요. <b>빨강은 확률을 올린 요인</b>, <b>초록은 내린 요인</b>이에요.")
    f = go.Figure(go.Bar(x=E.values, y=E.index, orientation="h", marker_color=[RED if v > 0 else GREEN for v in E.values],
                         text=[f"{v:+.0f}%p" for v in E.values], textposition="outside", cliponaxis=False, hovertemplate="%{y}: %{x:+.1f}%p<extra></extra>"))
    pad = max(abs(E.min()), abs(E.max())) * 0.3 + 1
    f.update_xaxes(title_text="확률 변화 (%p)", zeroline=True, zerolinecolor="#B0B8C1", range=[min(E.min(), 0) - pad, max(E.max(), 0) + pad])
    f = style(f, 300, legend=False)
    show(f)
    return f


def ai_size(kw, sgg, did, pyeong, fr, pct, col):
    sizes = np.array([5, 8, 10, 12, 15, 20, 25, 30, 40, 50, 60])
    X = risk_features(kw, sgg, did, pyeong * PYEONG, fr)[0]
    names = load_risk_model()[2]["features"]
    rows = []
    for franchise in (False, True):
        for sz in sizes:
            x = X.copy()
            x[names.index("면적")] = sz * PYEONG
            x[names.index("프랜차이즈")] = 1.0 if franchise else 0.0
            rows.append(x)
    P = risk_predict(np.vstack(rows)) * 100
    own, fra = P[: len(sizes)], P[len(sizes):]
    i10, i30 = list(sizes).index(10), list(sizes).index(30)
    say(f"개인 가게라면 10평은 <b>{own[i10]:.0f}%</b>, 30평은 <b>{own[i30]:.0f}%</b>예요. 점선은 같은 크기의 프랜차이즈 가맹점이에요.")
    f = go.Figure()
    f.add_trace(go.Scatter(x=sizes, y=own, mode="lines+markers", name="개인 가게", line=dict(color=GREEN, width=3)))
    f.add_trace(go.Scatter(x=sizes, y=fra, mode="lines+markers", name="프랜차이즈", line=dict(color="#B0B8C1", width=3, dash="dot")))
    f.add_trace(go.Scatter(x=[pyeong], y=[pct], mode="markers", name="지금 조건", marker=dict(color=col, size=15, line=dict(color="white", width=2))))
    f.update_xaxes(title_text="가게 크기 (평)")
    f.update_yaxes(title_text="3년 안에 닫을 확률 (%)", ticksuffix="%")
    show(style(f, 320))


def page_diag(T):
    ss = st.session_state
    s = load_stores()
    st.markdown("<div class='title'>창업 진단</div>", unsafe_allow_html=True)
    guide("어떤 가게를 어디에 열지 넣으면, AI가 3년 안에 문 닫을 확률과 그 이유를 알려줘요.")
    # 화면을 떠나면 입력칸 값이 지워지므로, 따로 보관한 값으로 되살리기
    if "item_kw" not in ss:
        ss["item_kw"] = ss.get("kw", "")
    if "d_pyeong" not in ss:
        ss["d_pyeong"] = ss.get("d_py", 15)
    if "d_fr" not in ss:
        ss["d_fr"] = ss.get("d_frv", False)

    kw = st.text_input("어떤 가게인가요?", placeholder="아이템 이름 (예: 베이글)", key="item_kw").strip()
    sido, sgg_name, dong_name = region_inputs(T, "d_")
    c1, c2 = st.columns([1, 1], vertical_alignment="bottom")
    pyeong = c1.number_input("가게 크기 (평)", min_value=3, max_value=300, step=1, key="d_pyeong")
    fr = c2.toggle("프랜차이즈 가맹점", key="d_fr")
    ss["kw"], ss["d_py"], ss["d_frv"] = kw, pyeong, fr

    if not kw:
        say("아이템을 넣어 주세요. 아이템 없이 동네만 보고 싶다면 <b>기회 찾기 → 동네는 정했어요</b>를 써 보세요.")
        return
    F = item_facts(kw)
    if len(F["df"]) == 0:
        st.markdown(f"<div class='title'>'{kw}'이(가) 들어간 가게를<br>찾지 못했어요</div>", unsafe_allow_html=True)
        say("가게 이름에 쓰이는 짧은 단어로 다시 찾아보세요. 예: '요거트아이스크림' 대신 '요거트'")
        return

    area, place, sgg, did = area_of(s, T, sido, sgg_name, dong_name)
    sig = signals(kw, F, T, sido, sgg_name, sgg, did, place)
    can_ai = sido != NATION and sgg_name != ALL
    figs = []

    # 1. 결과 한눈에
    if can_ai:
        p, eff = risk_result(kw, sgg[0], did, pyeong * PYEONG, fr)
        rh, vcol, pct = risk_html(p, eff)
        title = f"{place}에서 {pyeong}평 {kw}"
        vtext = f"3년 안에 닫을 확률 {pct:.0f}%"
        st.markdown(f"<div class='title' style='margin-top:22px'>{title}</div>", unsafe_allow_html=True)
        st.markdown(rh, unsafe_allow_html=True)
    else:
        vcol, vtext = verdict(sig)
        title = f"{place}에서 {kw}" if sido != NATION else f"전국 {kw}"
        st.markdown(f"<div class='title' style='margin-top:22px'>{title},<br><span style='color:{vcol}'>{vtext}</span></div>", unsafe_allow_html=True)
        say("<b>시군구</b>까지 고르면 AI가 3년 안에 문 닫을 확률도 계산해요.")

    # 2. 기본 신호 3가지
    sec("세 가지 신호")
    st.markdown(signal_html(sig), unsafe_allow_html=True)
    st.markdown(f"<div class='note'>{chip('좋음', GREEN)}{chip('주의', AMBER)}{chip('위험', RED)}</div>", unsafe_allow_html=True)
    if st.button("시점이 왜 중요한지, 지난 유행에서 확인하기", key="to_lesson"):
        go_to("지난 유행")
    report_sig = {**sig, "AI 예측": (vcol, vtext, f"{pyeong}평 · {'프랜차이즈' if fr else '개인 가게'} 기준")} if can_ai else sig

    # 3. 더 알아보기
    sec("더 알아보기")
    if can_ai:
        with st.expander("왜 이 확률이 나왔나요?", expanded=True):
            f = ai_reason(eff)
            figs.append(("AI가 본 이유", "각 요인이 3년 안에 닫을 확률을 얼마나 올리거나 내렸는지", f))
        with st.expander("가게 크기를 바꾸면?"):
            ai_size(kw, sgg[0], did, pyeong, fr, pct, vcol)
    with st.expander(f"'{kw}' 가게들은 요즘 어때요?"):
        detail_item(kw, F, T, figs)
    if sido != NATION:
        with st.expander(f"{josa(place, '은', '는')} 어떤 동네인가요?"):
            detail_region(area, place, sgg, sgg_name, T, figs)

    # 4. 다음 행동
    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
    a, b = st.columns(2)
    if a.button(f"'{kw}' 하기 좋은 동네 찾기", key="to_rec", use_container_width=True):
        ss.update({"r_kw": kw, "r_mode": REC_MODES[0]})
        go_to("기회 찾기")
    html = report_html(title, vcol, vtext, report_sig, figs)
    b.download_button("진단 리포트 저장", data=html.encode("utf-8"), file_name=f"창업진단_{kw}_{place}.html".replace(" ", "_"),
                      mime="text/html", key="dl", use_container_width=True, type="primary")
    st.markdown("<div class='note'>AI는 2015~2023년에 문 연 가게 약 78만 곳으로 학습했어요. 매출·임대료는 반영하지 못해 참고용이에요.</div>", unsafe_allow_html=True)


# ── 화면: 추천 ───────────────────────────────────────────
BRANDS = {"야야할매", "케이찹", "슈퍼크리스피"}  # 브랜드 이름은 아이템 추천에서 제외


@st.cache_data(show_spinner=False)
def area_base():
    """시군구별 영업 중 음식점 수, 업종별 3년 생존율, 최근 1년 개업·폐업"""
    s = load_stores()
    alive = s[s["cm"] == 0].groupby("sgg").size().rename("rest")
    b = s[(s["om"] >= 201501) & (s["om"] <= 202112)]
    life = np.where(b["cm"] > 0, (b["cm"] // 100 - b["om"] // 100) * 12 + (b["cm"] % 100 - b["om"] % 100), 999)
    b = b.assign(ok=life >= 36)
    su = b.groupby(["sgg", "u"])["ok"].agg(["mean", "size"]).reset_index()
    sa = b.groupby("sgg")["ok"].mean().rename("alive_all")
    o12 = s[s["om"] > ym_shift(END, -12)].groupby("sgg").size().rename("o12")
    c12 = s[(s["cm"] > ym_shift(END, -12)) & (s["cm"] <= END)].groupby("sgg").size().rename("c12")
    A = pd.concat([alive, sa, o12, c12], axis=1).fillna(0)
    nat_u = b.groupby("u")["ok"].mean()
    return A, su, nat_u, float(b["ok"].mean())


def rank_pct(x, ascending=True):
    return x.rank(pct=True, ascending=ascending)


def rec_regions(kw, sido, T):
    s = load_stores()
    df = s.iloc[find(kw)]
    A, su, nat_u, nat_all = area_base()
    R = T["regions"].set_index("sgg")
    u = modal_u(df)
    act = df[df["cm"] == 0].groupby("sgg").size()
    X = A.join(act.rename("item")).fillna({"item": 0})
    X = X[X["rest"] >= 300]
    if sido != NATION:
        X = X[X.index.map(lambda i: R.loc[i, "시도"] == sido)]
    p0 = act.sum() / A["rest"].sum()
    X["expected"] = X["rest"] * p0
    X = X[X["expected"] >= 1.5]  # 아이템이 자리 잡을 만한 규모의 동네만
    X["supply"] = (X["item"] + 0.5) / (X["expected"] + 0.5)
    loc_u = su[su["u"] == u].set_index("sgg")
    X["alive_u"] = loc_u["mean"].where(loc_u["size"] >= 30).reindex(X.index)
    X["alive"] = X["alive_u"].fillna(X["alive_all"]) * 100
    X["vital"] = X["o12"] / X["c12"].clip(lower=1)
    X["score"] = 0.5 * rank_pct(X["supply"], ascending=False) + 0.35 * rank_pct(X["alive"]) + 0.15 * rank_pct(X["vital"])
    X["시도"], X["시군구"] = R.loc[X.index, "시도"].values, R.loc[X.index, "시군구"].values
    nat = (nat_u.get(u, nat_all)) * 100
    upname = T["upjong"].set_index("u").loc[u, "업종"]
    return X.sort_values("score", ascending=False), nat, upname, p0


REC_MODES = ["아이템은 정했어요 → 동네 추천", "동네는 정했어요 → 아이템 추천"]


def page_rec(T):
    st.markdown("<div class='title'>기회 찾기</div>", unsafe_allow_html=True)
    guide("아이템이나 동네 중 정한 쪽을 고르면, 나머지를 추천해 드려요.")
    modes = REC_MODES
    if "r_mode" in st.session_state and st.session_state["r_mode"] not in modes:
        del st.session_state["r_mode"]
    mode = st.radio("무엇을 정했나요?", modes, key="r_mode", horizontal=True)

    if mode == modes[0]:
        a, b = st.columns([1.3, 1])
        if "r_kw" not in st.session_state:
            st.session_state["r_kw"] = st.session_state.get("kw", "")
        kw = a.text_input("아이템", placeholder="예: 베이글", key="r_kw").strip()
        sidos = [NATION] + sorted(T["regions"]["시도"].unique())
        sido = b.selectbox("찾을 범위", sidos, key="r_sido")
        if not kw:
            say("아이템을 입력해 주세요.")
            return
        if len(find(kw)) == 0:
            say(f"'{kw}'이(가) 들어간 가게를 찾지 못했어요.")
            return
        X, nat, upname, p0 = rec_regions(kw, sido, T)
        if len(X) < 3:
            say("비교할 지역이 너무 적어요. 범위를 넓혀 주세요.")
            return
        st.markdown(f"<div class='title' style='margin-top:16px'>'{kw}' 하기 좋은 동네</div>", unsafe_allow_html=True)
        say(f"음식점 규모에 비해 <b>{kw} 가게가 적고</b>, 같은 업종({upname}) 가게가 <b>오래 버티고</b>, 최근 음식점이 <b>늘어나는</b> 시군구 순서예요.")
        for i, (sgg, r) in enumerate(X.head(5).iterrows()):
            more = "적어요" if r["item"] < r["expected"] * 0.8 else ("비슷해요" if r["item"] <= r["expected"] * 1.2 else "많아요")
            alive_txt = f"같은 업종 3년 생존 {r['alive']:.0f}% (전국 {nat:.0f}%)"
            vital_txt = "최근 1년 음식점이 늘어남" if r["vital"] >= 1 else "최근 1년 음식점이 줄어듦"
            with st.container(key=f"row_rec{i}"):
                c1, c2 = st.columns([5, 1.3], vertical_alignment="center")
                c1.markdown(f"""<div class='listrow'><div><div class='name'>{i + 1}. {r['시도'][:2]} {r['시군구']}</div>
                    <div class='small'>{kw} {int(r['item'])}곳 · 평균이라면 {r['expected']:.1f}곳 있을 규모라 {more}</div>
                    <div class='small'>{alive_txt} · {vital_txt}</div></div></div>""", unsafe_allow_html=True)
                if c2.button("진단", key=f"rd{i}"):
                    set_region("d_", r["시도"], r["시군구"])
                    go_to("진단", kw=kw)

        worst = X.sort_values("score").head(3)
        sec("조심할 동네")
        say("반대로 이미 가게가 많고, 오래 버티기 어려웠던 곳이에요.")
        st.markdown("".join(chip(f"{r['시도'][:2]} {r['시군구']} · {int(r['item'])}곳", RED) for _, r in worst.iterrows()), unsafe_allow_html=True)
        st.markdown("<div class='note'>인구·매출 데이터가 없어 '가게가 적다'가 곧 수요가 있다는 뜻은 아니에요. 그래서 같은 업종이 그 동네에서 얼마나 오래 버텼는지를 함께 봤어요. 음식점이 300곳 이상인 시군구만 비교해요.</div>", unsafe_allow_html=True)

    else:
        sido, sgg_name, _ = region_inputs(T, "r_", default_sido="서울특별시", with_dong=False)
        if sido == NATION:
            say("시도와 시군구를 골라 주세요.")
            return
        R = T["regions"]
        sgg = sgg_codes(T, sido, sgg_name)
        btn_sgg = sgg_name
        if sgg_name == ALL:
            sgg_name = sido
        A, su, nat_u, nat_all = area_base()
        rest = float(A["rest"].reindex(list(sgg)).fillna(0).sum())
        K, KS = T["kw"], T["kw_sgg"]
        K = K[~K["keyword"].isin(BRANDS)].copy()
        K["stage"] = [stage_of(r.open12, r.prev12, r.close12, r.active) for r in K.itertuples()]
        K["growth"] = np.where(K["prev12"] > 0, (K["open12"] / K["prev12"].clip(lower=1) - 1) * 100, 999)
        local = KS[KS["sgg"].isin(sgg)].groupby("keyword")["active"].sum()
        K["here"] = K["keyword"].map(local).fillna(0)
        K["expected"] = rest * K["active"] / A["rest"].sum()
        K["gap"] = K["expected"] - K["here"]
        st.markdown(f"<div class='title' style='margin-top:16px'>요즘 뜨는 아이템, {sgg_name}에는?</div>", unsafe_allow_html=True)
        say(f"전국에서 <b>지금 늘어나는 아이템</b>이 {sgg_name}에는 얼마나 들어와 있는지 봤어요. <b>아직 적은 것</b>일수록 먼저 살펴볼 만해요. (영업 중인 음식점 {int(rest):,}곳 기준)")
        good = K[K["stage"].isin(["성장", "등장"])].copy()
        good["ratio"] = (good["here"] + 0.5) / (good["expected"] + 0.5)
        good = good.sort_values("ratio")
        for i, (_, r) in enumerate(good.iterrows()):
            g = f"작년보다 개업 {r.growth:+.0f}%"
            if r.here < r.expected * 0.8 and r.expected - r.here >= 1:
                tag, col = "아직 적음", GREEN
            elif r.here <= r.expected * 1.2 or r.here - r.expected < 2:
                tag, col = "평균 수준", GRAY
            else:
                tag, col = "이미 많음", RED
            with st.container(key=f"row_rk{i}"):
                c1, c2 = st.columns([5, 1.3], vertical_alignment="center")
                c1.markdown(f"""<div class='listrow'><div><div class='name'>{r.keyword} {chip(tag, col)}</div>
                    <div class='small'>전국: {r.stage} · {g}</div>
                    <div class='small'>{sgg_name}: 지금 {int(r.here)}곳 · 평균이라면 {r.expected:.1f}곳 있을 규모</div></div></div>""", unsafe_allow_html=True)
                if c2.button("진단", key=f"rk{i}"):
                    set_region("d_", sido, btn_sgg)
                    go_to("진단", kw=r.keyword)
        if ((good["here"] < good["expected"] * 0.8) & (good["expected"] - good["here"] >= 1)).sum() == 0:
            say("늘어나는 아이템이 이 동네엔 이미 충분히 들어와 있어요. 새 아이템보다는 아래처럼 이 동네에서 오래 버틴 업종을 보는 게 나아요.")

        sec("이 동네에서 오래 버티는 업종")
        loc = su[su["sgg"].isin(sgg)].assign(ok=lambda x: x["mean"] * x["size"]).groupby("u")[["ok", "size"]].sum().reset_index()
        loc = loc.assign(mean=loc["ok"] / loc["size"].clip(lower=1))
        loc = loc[(loc["size"] >= 30) & (loc["u"] != 1)]
        if len(loc):
            loc["nat"] = loc["u"].map(nat_u)
            loc["diff"] = (loc["mean"] - loc["nat"]) * 100
            loc = loc.join(T["upjong"].set_index("u"), on="u").sort_values("diff", ascending=False)
            say(f"2015~2021년에 문 연 가게 기준, {sgg_name}에서 <b>전국보다 오래 버틴 업종</b>이에요.")
            st.markdown("".join(chip(f"{r.업종} 3년 생존 {r['mean'] * 100:.0f}% (전국 {r.nat * 100:.0f}%)", GREEN) for _, r in loc.head(3).iterrows()), unsafe_allow_html=True)

        bad = K[K["stage"].isin(["정리", "포화"]) & (K["here"] > K["expected"] * 1.2) & (K["here"] >= 3)].sort_values("gap").head(4)
        if len(bad):
            sec("이 동네에선 조심할 아이템")
            say("전국적으로 이미 꺾였는데, 이 동네에는 평균보다 많이 들어와 있는 아이템이에요.")
            st.markdown("".join(chip(f"{r.keyword} · {int(r.here)}곳 (평균 {r.expected:.1f}곳)", RED) for _, r in bad.iterrows()), unsafe_allow_html=True)
        st.markdown("<div class='note'>후보는 홈 화면에서 쓰는 주요 아이템 60여 개 중 최근 1년 개업이 늘어난 것들이에요(브랜드 이름 제외). '평균이라면'은 이 동네 음식점 수에 전국 평균 비율을 곱한 값이에요.</div>", unsafe_allow_html=True)


# ── 화면: 지난 유행 ───────────────────────────────────────
FADS = {"탕후루": "탕후루", "크로플": "크로플", "대만카스테라": "카스테라", "마라탕": "마라", "요거트아이스크림": "요거트"}


def page_lesson(T):
    M, late, li, meta = T["monthly"], T["late"], T["late_item"], T["meta"].set_index("item")
    ss = st.session_state
    st.markdown("<div class='title'>그때 열었다면,<br>어땠을까요?</div>", unsafe_allow_html=True)
    guide("이미 끝난 유행을 하나 고르고, 내가 가게를 연 달을 움직여 보세요. 그 달에 실제로 문 연 가게들이 어떻게 됐는지 보여줘요.")
    item = st.segmented_control("유행", list(FADS), default="탕후루", key="l_item", label_visibility="collapsed") or "탕후루"
    pk = int(meta.loc[item, "search_peak"].replace("-", ""))
    g = M[M["item"] == item].copy()
    g["ym"] = g["month"].dt.year * 100 + g["month"].dt.month
    g = g[(g["ym"] >= ym_shift(pk, -18)) & (g["ym"] <= min(ym_shift(pk, 42), END))]
    opts = g["ym"].tolist()
    if ss.get("l_item_prev") != item or ss.get("l_month") not in opts:  # 유행을 바꾸면 관심 정점 달부터 시작
        ss["l_month"] = pk if pk in opts else opts[len(opts) // 2]
        ss["l_item_prev"] = item
    m = st.select_slider("가게를 연 달", options=opts, format_func=ym_label, key="l_month")

    # 그 달 앞뒤 1개월에 연 가게들의 결과
    s = load_stores()
    df = s.iloc[find(FADS[item])]
    life = np.where(df["cm"] > 0, [months_between(o, c) if c > 0 else 0 for o, c in zip(df["om"], df["cm"])], 999)
    df = df.assign(life=life)
    win = df[(df["om"] >= ym_shift(m, -1)) & (df["om"] <= ym_shift(m, 1))]
    early = df[(df["om"] >= ym_shift(pk, -12)) & (df["om"] <= ym_shift(pk, -1))]
    rel = months_between(pk, m)
    peak_search = float(g.loc[g["ym"] == pk, "search"].iloc[0]) if (g["ym"] == pk).any() else g["search"].max()
    now_search = float(g.loc[g["ym"] == m, "search"].iloc[0]) / peak_search * 100 if peak_search else 0
    can1 = months_between(ym_shift(m, 1), END) >= 12
    can3 = months_between(ym_shift(m, 1), END) >= 36
    d1 = (win["life"] < 12).mean() * 100 if len(win) and can1 else None
    d3 = (win["life"] < 36).mean() * 100 if len(win) and can3 else None
    e1 = (early["life"] < 12).mean() * 100 if len(early) >= 20 else None

    when = "관심이 가장 높던 달" if rel == 0 else (f"관심 정점 {-rel}개월 전" if rel < 0 else f"관심 정점 {rel}개월 뒤")
    def stat(label, v, warn):
        if v is None:
            return f"<div><div class='small'>{label}</div><div style='font-size:16px;font-weight:600;color:{GRAY};line-height:2.3'>아직 안 지났어요</div></div>"
        txt = f"{v:.0f}%"
        col = RED if v >= warn else TEXT
        return f"<div><div class='small'>{label}</div><div style='font-size:30px;font-weight:800;color:{col};line-height:1.25'>{txt}</div></div>"
    if d1 is None:
        body = "<div class='say' style='margin:6px 0 0'>이 달에 연 가게는 아직 1년이 지나지 않아 결과를 알 수 없어요.</div>"
    elif len(win) < 10:
        body = f"<div class='say' style='margin:6px 0 0'>이때 문을 연 가게가 {len(win)}곳뿐이라 결과를 믿기 어려워요. 달을 옮겨 보세요.</div>"
    else:
        body = (f"<div style='display:flex;gap:36px;margin:8px 0 4px'>{stat('1년 안에 닫음', d1, 20)}{stat('3년 안에 닫음', d3, 50)}</div>"
                f"<div class='small'>같은 때(앞뒤 1개월) 문 연 가게 {len(win):,}곳 기준"
                + (f" · 정점 1년 전에 연 가게는 1년 안에 {e1:.0f}%만 닫음" if (e1 is not None and rel > 0) else "") + "</div>")
    st.markdown(f"<div class='aicard'><div style='font-size:17px;font-weight:700'>{ym_label(m)}, {when}에 열었다면</div>"
                f"<div class='small'>그때 검색 관심은 정점의 {now_search:.0f}%</div>{body}</div>", unsafe_allow_html=True)

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(x=g["month"], y=g["open"], name="문 연 가게", marker_color=GREEN_MID), secondary_y=False)
    fig.add_trace(go.Scatter(x=g["month"], y=g["close"], name="문 닫은 가게", mode="lines", line=dict(color=RED, width=2)), secondary_y=False)
    fig.add_trace(go.Scatter(x=g["month"], y=g["search"] / peak_search * 100, name="검색 관심", mode="lines",
                             line=dict(color="#B0B8C1", width=2, dash="dot")), secondary_y=True)
    mx = pd.Timestamp(year=m // 100, month=m % 100, day=1)
    px_ = pd.Timestamp(year=pk // 100, month=pk % 100, day=1)
    fig.add_vline(x=px_, line_dash="dot", line_color=GRAY)
    fig.add_vline(x=mx, line_color=TEXT, line_width=2)
    fig.add_annotation(x=mx, y=1.04, yref="paper", text="내가 연 달", showarrow=False, font=dict(size=12, color=TEXT))
    fig.update_yaxes(title_text="가게 수", secondary_y=False)
    fig.update_yaxes(title_text="검색 관심 (정점=100)", secondary_y=True, showgrid=False, rangemode="tozero")
    fig = style(fig, 340)
    fig.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.12, xanchor="left", x=0), margin=dict(t=28, b=10))
    show(fig)
    st.markdown("<div class='note'>검은 세로줄은 내가 고른 달, 점선 세로줄은 검색 관심이 가장 높았던 달이에요.</div>", unsafe_allow_html=True)

    with st.expander("다른 유행까지 모아 보면?"):

        sec("늦게 연 가게일수록 더 빨리 닫았어요")
        first, last = late.iloc[0], late.iloc[-1]
        say(f"관심 정점보다 1년쯤 먼저 연 가게는 1년 안에 <b>{first.dead_pct:.0f}%</b>가 문을 닫았지만, 정점 2년 뒤에 연 가게는 <b>{last.dead_pct:.0f}%</b>가 문을 닫았어요.")
        short = ["1년 전", "정점 직전", "+1~6개월", "+7~12", "+13~18", "+19~24", "+25~30"]
        f2 = go.Figure(go.Bar(x=short[: len(late)], y=late["dead_pct"], marker_color=["#C9CED4"] * 2 + [RED] * (len(late) - 2),
                              text=[f"{v:.0f}%" for v in late["dead_pct"]], textposition="outside", customdata=late["bin"],
                              hovertemplate="%{customdata}<br>1년 안에 문 닫은 비율 %{y:.1f}%<extra></extra>"))
        f2.update_yaxes(title_text="1년 안에 문 닫은 비율 (%)", range=[0, late["dead_pct"].max() * 1.25])
        f2.update_xaxes(title_text="관심 정점 기준 문을 연 시점", tickangle=0)
        show(style(f2, 300, legend=False))
        say("마라탕·요거트아이스크림·베이글을 포함한 유행 7개를 각각 같은 비중으로 평균 냈어요.")

        sec("그런데 대부분은 늦게 열었어요")
        srt = li.sort_values("post_share", ascending=False)
        say(f"관심이 정점을 지난 <b>뒤에</b> 문을 연 가게의 비율이에요. 크로플은 <b>{int(li.set_index('item').loc['크로플', 'post_share'])}%</b>가 늦게 들어왔어요. 사람들은 '뜬다'는 걸 확인하고 나서 움직이는데, 그때는 이미 관심이 꺾인 뒤였어요.")
        f3 = go.Figure(go.Bar(y=srt["item"], x=srt["post_share"], orientation="h", marker_color=GREEN, text=[f"{v:.0f}%" for v in srt["post_share"]], textposition="outside"))
        f3.update_xaxes(range=[0, 115], ticksuffix="%", title_text="관심 정점 뒤에 문 연 가게 비율")
        f3.update_yaxes(autorange="reversed")
        show(style(f3, 300, legend=False))


# ── 메인 ─────────────────────────────────────────────────
def main():
    if not gate():
        return
    T = load_tables()
    pages = ["홈", "진단", "기회 찾기", "지난 유행"]
    label = {"진단": "창업 진단"}
    cur = st.session_state.get("page", "홈")
    if cur not in pages:
        cur = "홈"
    with st.container(key="nav"):
        cols = st.columns(len(pages))
        for c, p in zip(cols, pages):
            if c.button(label.get(p, p), key=f"nav_{p}", type="primary" if p == cur else "secondary"):
                go_to(p)
    {"홈": page_home, "진단": page_diag, "기회 찾기": page_rec, "지난 유행": page_lesson}[cur](T)
    st.markdown("<div class='note' style='margin-top:36px'>출처: 행정안전부 지방행정 인허가 데이터(일반·휴게음식점), 네이버 데이터랩 검색어 트렌드</div>", unsafe_allow_html=True)


main()
