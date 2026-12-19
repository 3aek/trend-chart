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
                "베이글": "베이글", "모찌": "과일모찌", "찹쌀떡": "과일모찌", "과일모찌": "과일모찌"}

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

/* 탭 */
.st-key-nav [data-testid="stHorizontalBlock"], [class*="st-key-row_"] [data-testid="stHorizontalBlock"], .st-key-ex [data-testid="stHorizontalBlock"] {{
    flex-wrap: nowrap !important; gap: 8px !important;
}}
.st-key-nav [data-testid="stColumn"], [class*="st-key-row_"] [data-testid="stColumn"], .st-key-ex [data-testid="stColumn"] {{ min-width: 0 !important; }}
.st-key-nav [data-testid="stColumn"], .st-key-ex [data-testid="stColumn"] {{ flex: 1 1 0 !important; width: auto !important; }}
.st-key-nav div.stButton > button {{ font-size: 0.92rem; padding: 0.6rem 0.3rem; }}
.st-key-ex div.stButton > button {{ font-size: 0.9rem; padding: 0.45rem 0.3rem; border-radius: 999px; }}

@media (max-width: 640px) {{
    .block-container {{ padding: 1.6rem 1rem 6.5rem; }}
    .title {{ font-size: 1.4rem; }}
    .num {{ font-size: 1.25rem; }}
    .grid {{ grid-template-columns: 1fr 1fr !important; }}
    .st-key-nav {{ position: fixed; left: 0; right: 0; bottom: 0; z-index: 1000; background: white;
                  border-top: 1px solid #EEF0F2; padding: 8px 10px calc(8px + env(safe-area-inset-bottom)); }}
    .st-key-nav div.stButton > button {{ font-size: 0.8rem; padding: 0.55rem 0.1rem; border-radius: 12px; }}
    [class*="st-key-row_"] div.stButton > button {{ font-size: 0.85rem; padding: 0.5rem 0.2rem; }}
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
    return dict(regions=rd("regions.csv"), dongs=rd("dongs.csv"), upjong=rd("upjong.csv"), trending=rd("trending.csv"),
                monthly=m, meta=rd("items_meta.csv"), late=rd("late_curve.csv"), late_item=rd("late_by_item.csv"))


@st.cache_data(show_spinner=False)
def find(kw):
    s = load_stores()
    return np.flatnonzero(s["name"].str.contains(kw, case=False, regex=False).to_numpy())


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


def area_of(s, T, sido, sgg_name, dong_name):
    """선택한 지역의 가게만 돌려줌. 전국이면 전체."""
    R, Dg = T["regions"], T["dongs"]
    if sido == NATION:
        return s, NATION, None, None
    sgg = int(R[(R["시도"] == sido) & (R["시군구"] == sgg_name)]["sgg"].iloc[0])
    area, place, did = s[s["sgg"] == sgg], sgg_name, None
    if dong_name and dong_name != "전체":
        did = int(Dg[(Dg["sgg"] == sgg) & (Dg["동"] == dong_name)]["dong"].iloc[0])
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
    else:
        df, R = F["df"], T["regions"]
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


def signal_html(sig):
    rows = "".join(
        f"<div class='sig'><div class='dot' style='background:{c}'></div><div><div class='k'>{k}</div>"
        f"<div class='v' style='color:{c if c != GRAY else TEXT}'>{v}</div><div class='d'>{d}</div></div></div>"
        for k, (c, v, d) in sig.items()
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
        f3 = fig_survival([(kw, sv)])
        show(f3)
        figs.append(("문 연 가게는 얼마나 버텼을까", msg3, f3))
    else:
        say("2015년 이후 문 연 가게가 적어서 생존율을 계산하지 않았어요.")

    rec = df[df["om"] > ym_shift(END, -12)]
    if len(rec):
        sec("최근 1년, 어디에 많이 생겼을까")
        R = T["regions"].set_index("sgg")
        top = rec.groupby("sgg").size().sort_values(ascending=False).head(5)
        st.markdown("".join(chip(f"{R.loc[i, '시도'][:2]} {R.loc[i, '시군구']} {n}곳", GREEN) for i, n in top.items()), unsafe_allow_html=True)
    if stage in ("포화", "정리"):
        st.markdown("<div class='card' style='margin-top:18px'><b>지난 유행에서 배운 점</b><br><span class='small'>과거 유행 7개에서, 사람들의 관심이 정점을 지난 뒤에 연 가게일수록 1년 안에 더 많이 문을 닫았어요. '지난 유행' 탭에서 자세히 볼 수 있어요.</span></div>", unsafe_allow_html=True)


# ── 상세: 동네 ───────────────────────────────────────────
STOP = set("식당 카페 커피 치킨 분식 한식 주점 포차 마트 본점 직영 맛집 하우스 키친 다이닝 레스토랑 푸드 주식회사 회사 휴게 음식 음식점 전문 전문점 상회 "
           "씨유 지에스 세븐일레븐 이마트 미니스톱 편의점 코리아 에프앤비 유통 그룹 컴퍼니 스토어 센터 매장 본사".split())


def name_words(names):
    c = Counter()
    for n in names:
        c.update({w for w in re.findall(r"[가-힣]{2,}", str(n)) if not w.endswith("점") or len(w) <= 2})
    return c


def dead3(df):
    life = np.where(df["cm"] > 0, (df["cm"] // 100 - df["om"] // 100) * 12 + (df["cm"] % 100 - df["om"] % 100), 999)
    return pd.Series(life < 36, index=df.index).groupby(df["u"]).agg(["mean", "size"])


@st.cache_data(show_spinner=False)
def national_dead3():
    s = load_stores()
    return dead3(s[(s["om"] >= 201501) & (s["om"] <= 202112)])


@st.cache_data(show_spinner=False)
def local_words(sgg):
    s = load_stores()
    pool = s[s["sgg"] == sgg]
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
        say(f"{sgg_name}에서 최근 1년 새로 연 가게 이름 중, 그 전 3년보다 <b>훨씬 자주 쓰인 단어</b>예요. 이 동네에 요즘 무엇이 들어오는지 보여줘요.")
        st.markdown("".join(f"<span class='word'>{w}<span>{n}곳</span></span>" for w, n, _ in picked), unsafe_allow_html=True)
    else:
        say("최근 1년 새로 생긴 가게 이름에서 눈에 띄게 늘어난 단어가 없어요.")

    sec("이 동네에서 오래 버티는 업종")
    loc = s[(s["sgg"] == sgg) & (s["om"] >= 201501) & (s["om"] <= 202112)]
    L = dead3(loc)
    L = L[L["size"] >= 20].join(national_dead3()["mean"].rename("nat")).join(U.set_index("u"))
    L = L[L["업종"] != "기타 음식점"]
    if len(L):
        L["diff"] = (L["mean"] - L["nat"]) * 100
        good, bad = L.sort_values("diff").head(2), L.sort_values("diff").tail(2)
        msg = f"2015~2021년에 문 연 가게 기준으로, 전국보다 덜 닫은 업종은 <b>{', '.join(good['업종'])}</b>, 더 많이 닫은 업종은 <b>{josa(', '.join(bad['업종'][::-1]))}</b>"
        say(msg)
        L = L.sort_values("mean")
        f4 = go.Figure()
        for _, r in L.iterrows():
            f4.add_trace(go.Scatter(x=[r.nat * 100, r["mean"] * 100], y=[r.업종, r.업종], mode="lines", line=dict(color=LINE, width=3), showlegend=False, hoverinfo="skip"))
        f4.add_trace(go.Scatter(x=L["nat"] * 100, y=L["업종"], mode="markers", name="전국", marker=dict(color="#C9CED4", size=12)))
        f4.add_trace(go.Scatter(x=L["mean"] * 100, y=L["업종"], mode="markers", name=sgg_name, marker=dict(color=GREEN, size=13)))
        f4.update_xaxes(title_text="3년 안에 문 닫은 비율 (%) · 왼쪽일수록 오래 버팀", ticksuffix="%")
        f4 = style(f4, max(260, 30 * len(L) + 90))
        show(f4)
        figs.append(("이 동네에서 오래 버티는 업종", msg, f4))
    else:
        say("업종별로 비교할 만큼 기록이 많지 않아요.")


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
    st.markdown("<div class='title'>어떤 가게를<br>생각하고 있나요?</div>", unsafe_allow_html=True)
    st.markdown("<div class='lead'>아이템 이름을 넣으면 전국과 우리 동네에서 그 가게들이 얼마나 열리고 닫혔는지 알려드려요.</div>", unsafe_allow_html=True)
    kw = st.text_input("아이템", value="", placeholder="예: 베이글, 혼술바, 마라탕", label_visibility="collapsed", key="home_kw")
    if st.button("진단하기", type="primary", key="home_go") and kw.strip():
        go_to("진단", kw=kw.strip())
    with st.container(key="ex"):
        cols = st.columns(4)
        for c, ex in zip(cols, ["혼술바", "소금빵", "베이글", "요거트"]):
            if c.button(ex, key=f"ex_{ex}"):
                go_to("진단", kw=ex)

    tr = T["trending"].copy()
    tr["spark"] = tr["spark"].map(json.loads)

    def rows(df, title, desc, color, key):
        sec(title)
        say(desc)
        for i, (_, r) in enumerate(df.iterrows()):
            g = int(r.growth)
            gtxt = f"<span class='up'>+{g}%</span>" if g > 0 else f"<span class='down'>{g}%</span>"
            with st.container(key=f"row_{key}{i}"):
                a, b = st.columns([5, 1.2], vertical_alignment="center")
                a.markdown(f"""<div class='listrow'><div><div class='name'>{r.keyword}</div>
                    <div class='small'>최근 1년 {int(r.open_12m)}곳 개업 · 작년보다 {gtxt}</div></div>
                    <div>{sparkline(r.spark, color)}</div></div>""", unsafe_allow_html=True)
                if b.button("보기", key=f"v_{key}{i}"):
                    go_to("진단", kw=r.keyword)

    rows(tr[(tr.growth > 20) & (tr.open_12m >= 30)].head(5), "요즘 빠르게 늘어나는 가게",
         "최근 1년 새로 연 가게 수가 작년보다 크게 늘어난 아이템이에요. 그래프는 최근 2년간 매달 새로 연 가게 수예요.", GREEN, "up")
    rows(tr[tr.growth < -15].sort_values("growth").head(5), "요즘 줄어드는 가게",
         "작년보다 새로 여는 가게가 눈에 띄게 줄어든 아이템이에요.", BLUE, "dn")
    hot = tr[(tr.closed_pct_24m >= 15) & (tr.open_12m >= 30)].sort_values("closed_pct_24m", ascending=False).head(5)
    sec("벌써 많이 닫히고 있는 가게")
    say("최근 2년 안에 문을 연 가게 중 이미 문 닫은 비율이 높은 아이템이에요. 화제가 돼도 오래 버티기 어려울 수 있어요.")
    st.markdown("".join(chip(f"{r.keyword} {r.closed_pct_24m:.0f}%", RED) for _, r in hot.iterrows()), unsafe_allow_html=True)
    st.markdown("<div class='note'>기준: 2026년 11월까지 인허가 기록. 행사·팝업처럼 60일 안에 닫은 임시 매장은 뺐어요.</div>", unsafe_allow_html=True)


# ── 화면: 진단 ───────────────────────────────────────────
def region_inputs(T, prefix, default_sido=None):
    """시도·시군구·동 선택. 전국도 고를 수 있음."""
    R, Dg = T["regions"], T["dongs"]
    sidos = [NATION] + sorted(R["시도"].unique())
    want = st.session_state.get(f"{prefix}sido") or default_sido or NATION
    a, b, c = st.columns(3)
    sido = a.selectbox("시도", sidos, index=sidos.index(want) if want in sidos else 0, key=f"{prefix}w_sido")
    sgg_name, dong_name = None, None
    if sido != NATION:
        sggs = R[R["시도"] == sido].sort_values("시군구")["시군구"].tolist()
        cur = st.session_state.get(f"{prefix}sgg")
        sgg_name = b.selectbox("시군구", sggs, index=sggs.index(cur) if cur in sggs else 0, key=f"{prefix}w_sgg")
        sgg = int(R[(R["시도"] == sido) & (R["시군구"] == sgg_name)]["sgg"].iloc[0])
        dongs = ["전체"] + Dg[(Dg["sgg"] == sgg) & (Dg["동"] != "기타")].sort_values("동")["동"].tolist()
        curd = st.session_state.get(f"{prefix}dong")
        dong_name = c.selectbox("동·읍·면", dongs, index=dongs.index(curd) if curd in dongs else 0, key=f"{prefix}w_dong")
    st.session_state[f"{prefix}sido"], st.session_state[f"{prefix}sgg"], st.session_state[f"{prefix}dong"] = sido, sgg_name, dong_name
    return sido, sgg_name, dong_name


def page_diag(T):
    s = load_stores()
    st.markdown("<div class='title'>창업 진단</div>", unsafe_allow_html=True)
    if "item_kw" not in st.session_state:
        st.session_state["item_kw"] = st.session_state.get("kw", "")
    kw = st.text_input("아이템", placeholder="아이템 이름 (예: 베이글) · 비워두면 동네만 진단해요", label_visibility="collapsed", key="item_kw").strip()
    st.session_state.kw = kw
    sido, sgg_name, dong_name = region_inputs(T, "d_")

    if not kw and sido == NATION:
        say("아이템을 넣거나 동네를 골라주세요. 둘 다 넣으면 <b>시점·경쟁·생존</b>을 한 번에 진단해요.")
        return

    area, place, sgg, did = area_of(s, T, sido, sgg_name, dong_name)
    figs, sig = [], None

    if kw:
        F = item_facts(kw)
        if len(F["df"]) == 0:
            st.markdown(f"<div class='title'>'{kw}'이(가) 들어간 가게를<br>찾지 못했어요</div>", unsafe_allow_html=True)
            say("가게 이름에 쓰이는 짧은 단어로 다시 찾아보세요. 예: '요거트아이스크림' 대신 '요거트'")
            return
        sig = signals(kw, F, T, sido, sgg_name, sgg, did, place)
        vcol, vtext = verdict(sig)
        title = f"{place}에서 {kw}" if sido != NATION else f"전국 {kw}"
        st.markdown(f"<div class='title' style='margin-top:18px'>{title},<br><span style='color:{vcol}'>{vtext}</span></div>", unsafe_allow_html=True)
        st.markdown(signal_html(sig), unsafe_allow_html=True)
        st.markdown("<div class='note'>시점: 최근 1년 전국 개업·폐업 흐름 · 경쟁: 같은 시도의 다른 시군구와 비교 · 생존: 이 아이템 가게의 3년 생존율을 음식점 전체와 비교</div>", unsafe_allow_html=True)

        a, b = st.columns(2)
        if a.button("다른 후보와 비교하기", key="to_cmp"):
            st.session_state.update({"c_a": kw, "c_ka": kw, "c_kw": kw, "c_kb": ""})
            go_to("비교")

        with st.expander(f"'{kw}' 자세히 보기", expanded=True):
            detail_item(kw, F, T, figs)
    else:
        title, vcol, vtext = place, GREEN, "동네 진단"
        st.markdown(f"<div class='title' style='margin-top:18px'>{josa(place, '은', '는')} 어때요?</div>", unsafe_allow_html=True)
        b = st.columns(2)[1]

    if sido != NATION:
        with st.expander(f"{place} 자세히 보기", expanded=not kw):
            detail_region(area, place, sgg, sgg_name, T, figs)

    if figs:
        html = report_html(title if kw else f"{place} 동네 진단", vcol, vtext, sig, figs)
        b.download_button("진단 리포트 저장", data=html.encode("utf-8"), file_name=f"창업진단_{kw or place}.html".replace(" ", "_"),
                          mime="text/html", key="dl", use_container_width=True)
    st.markdown(f"<div class='note'>가게 이름에 '{kw}'가 들어간 음식점 기준이에요. 기존 가게가 메뉴만 추가한 경우는 포함되지 않아요.</div>" if kw else "", unsafe_allow_html=True)


# ── 화면: 비교 ───────────────────────────────────────────
def page_compare(T):
    s = load_stores()
    st.markdown("<div class='title'>후보 비교</div>", unsafe_allow_html=True)
    mode = st.radio("무엇을 비교할까요?", ["아이템 두 개", "동네 두 곳"], horizontal=True, key="c_mode")
    for k, src in (("c_ka", "c_a"), ("c_kb", "c_b"), ("c_kw", "c_a")):
        if k not in st.session_state:
            st.session_state[k] = st.session_state.get(src, "")
    if mode == "아이템 두 개":
        a, b = st.columns(2)
        ka = a.text_input("후보 A", placeholder="예: 베이글", key="c_ka").strip()
        kb = b.text_input("후보 B", placeholder="예: 소금빵", key="c_kb").strip()
        st.session_state["c_a"], st.session_state["c_b"] = ka, kb
        say("같은 동네 기준으로 비교해요. 전국으로 두면 지역 경쟁은 빼고 비교해요.")
        sido, sgg_name, dong_name = region_inputs(T, "c_")
        cands = [(ka, (sido, sgg_name, dong_name)), (kb, (sido, sgg_name, dong_name))]
    else:
        kw = st.text_input("아이템", placeholder="예: 베이글", key="c_kw").strip()
        st.session_state["c_a"] = kw
        say("동네 A")
        ra = region_inputs(T, "ca_", default_sido="서울특별시")
        say("동네 B")
        rb = region_inputs(T, "cb_", default_sido="서울특별시")
        cands = [(kw, ra), (kw, rb)]

    if not all(k for k, _ in cands):
        say("비교할 후보를 모두 입력해 주세요.")
        return

    results = []
    for kw, (sido, sgg_name, dong_name) in cands:
        F = item_facts(kw)
        if len(F["df"]) == 0:
            say(f"'{kw}'이(가) 들어간 가게를 찾지 못했어요.")
            return
        area, place, sgg, did = area_of(s, T, sido, sgg_name, dong_name)
        sig = signals(kw, F, T, sido, sgg_name, sgg, did, place)
        label = f"{kw} · {place}" if mode == "동네 두 곳" else kw
        results.append((label, F, sig))

    cols = st.columns(2)
    for col, (label, F, sig) in zip(cols, results):
        vcol, vtext = verdict(sig)
        col.markdown(f"<div class='mid' style='font-size:1.15rem;font-weight:700;margin-top:10px'>{label}</div><div style='color:{vcol};font-weight:700'>{vtext}</div>", unsafe_allow_html=True)
        col.markdown(signal_html(sig), unsafe_allow_html=True)

    if mode == "아이템 두 개":
        sec("매달 새로 연 가게")
        fig = go.Figure()
        for (label, F, _), c in zip(results, [GREEN, BLUE]):
            t = monthly(F["df"])
            fig.add_trace(go.Scatter(x=t["date"], y=t["open"].rolling(3, min_periods=1).mean(), name=label, mode="lines", line=dict(color=c, width=3)))
        fig.update_yaxes(title_text="문 연 가게 (3개월 평균)")
        show(style(fig, 300))
        sec("얼마나 버텼을까")
        curves = [(label, F["sv"]) for label, F, _ in results if len(F["sv"]) >= 3]
        if curves:
            show(fig_survival(curves))
    st.markdown("<div class='note'>각 후보의 자세한 내용은 '진단' 탭에서 볼 수 있어요.</div>", unsafe_allow_html=True)


# ── 화면: 지난 유행 ───────────────────────────────────────
def page_lesson(T):
    M, late, li, meta = T["monthly"], T["late"], T["late_item"], T["meta"].set_index("item")
    st.markdown("<div class='title'>유행은 비슷한 모양으로<br>반복됐어요</div>", unsafe_allow_html=True)
    say("이미 끝난 유행 4개를, 네이버 검색 관심이 가장 높았던 달(0)을 기준으로 나란히 놓았어요. 초록은 새로 연 가게, 빨강은 문 닫은 가게예요.")
    fads = ["대만카스테라", "흑당", "크로플", "탕후루"]
    fig = make_subplots(rows=2, cols=2, subplot_titles=fads, shared_xaxes=True, vertical_spacing=0.16, horizontal_spacing=0.08)
    for i, f in enumerate(fads):
        g = M[M["item"] == f].copy()
        pk = pd.Timestamp(meta.loc[f, "search_peak"] + "-01")
        g["rel"] = (g["month"].dt.year - pk.year) * 12 + g["month"].dt.month - pk.month
        g = g[(g["rel"] >= -12) & (g["rel"] <= 36)]
        r, c = i // 2 + 1, i % 2 + 1
        fig.add_trace(go.Bar(x=g["rel"], y=g["open"], marker_color=GREEN_MID, name="문 연 가게", showlegend=i == 0), row=r, col=c)
        fig.add_trace(go.Scatter(x=g["rel"], y=g["close"], mode="lines", line=dict(color=RED, width=2), name="문 닫은 가게", showlegend=i == 0), row=r, col=c)
        fig.add_vline(x=0, line_dash="dot", line_color=GRAY, row=r, col=c)
    fig.update_xaxes(title_text="관심 정점 기준 개월", row=2)
    show(style(fig, 480))
    say("네 유행 모두 <b>가게가 관심 정점과 같은 때나 그보다 늦게 몰렸고</b>, 그 뒤 1~2년 안에 문 닫는 가게가 빠르게 늘었어요.")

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
    pages = ["홈", "진단", "비교", "지난 유행"]
    cur = st.session_state.get("page", "홈")
    if cur not in pages:
        cur = "홈"
    with st.container(key="nav"):
        cols = st.columns(4)
        for c, p in zip(cols, pages):
            if c.button(p, key=f"nav_{p}", type="primary" if p == cur else "secondary"):
                go_to(p)
    {"홈": page_home, "진단": page_diag, "비교": page_compare, "지난 유행": page_lesson}[cur](T)
    st.markdown("<div class='note' style='margin-top:36px'>출처: 행정안전부 지방행정 인허가 데이터(일반·휴게음식점), 네이버 데이터랩 검색어 트렌드</div>", unsafe_allow_html=True)


main()
