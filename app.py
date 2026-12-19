"""유행 차트 — 가게 130만 곳의 개업·폐업 기록으로 보는 외식 창업 진단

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
#MainMenu, footer, header [data-testid="stToolbar"] {{ visibility: hidden; }}
.block-container {{ max-width: 760px; padding-top: 1.4rem; padding-bottom: 5rem; }}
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
    .block-container {{ padding: 0.8rem 1rem 6.5rem; }}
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
    st.markdown("<div style='height:10vh'></div>", unsafe_allow_html=True)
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


# ── 홈 ───────────────────────────────────────────────────
def page_home(T):
    st.markdown("<div class='title'>어떤 가게를<br>생각하고 있나요?</div>", unsafe_allow_html=True)
    st.markdown("<div class='lead'>아이템 이름을 넣으면 전국에서 그 가게들이 얼마나 열리고 닫혔는지 알려드려요.</div>", unsafe_allow_html=True)
    kw = st.text_input("아이템", value="", placeholder="예: 베이글, 혼술바, 마라탕", label_visibility="collapsed", key="home_kw")
    if st.button("진단하기", type="primary", key="home_go") and kw.strip():
        go_to("아이템 진단", kw=kw.strip())
    with st.container(key="ex"):
        cols = st.columns(4)
        for c, ex in zip(cols, ["혼술바", "소금빵", "베이글", "요거트"]):
            if c.button(ex, key=f"ex_{ex}"):
                go_to("아이템 진단", kw=ex)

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
                a.markdown(
                    f"""<div class='listrow'><div><div class='name'>{r.keyword}</div>
                    <div class='small'>최근 1년 {int(r.open_12m)}곳 개업 · 작년보다 {gtxt}</div></div>
                    <div>{sparkline(r.spark, color)}</div></div>""",
                    unsafe_allow_html=True,
                )
                if b.button("보기", key=f"v_{key}{i}"):
                    go_to("아이템 진단", kw=r.keyword)

    rows(tr[(tr.growth > 20) & (tr.open_12m >= 30)].head(5), "요즘 빠르게 늘어나는 가게",
         "최근 1년 새로 연 가게 수가 작년보다 크게 늘어난 아이템이에요. 그래프는 최근 2년간 매달 새로 연 가게 수예요.", GREEN, "up")
    rows(tr[tr.growth < -15].sort_values("growth").head(5), "요즘 줄어드는 가게",
         "작년보다 새로 여는 가게가 눈에 띄게 줄어든 아이템이에요.", BLUE, "dn")
    hot = tr[(tr.closed_pct_24m >= 15) & (tr.open_12m >= 30)].sort_values("closed_pct_24m", ascending=False).head(5)
    sec("벌써 많이 닫히고 있는 가게")
    say("최근 2년 안에 문을 연 가게 중 이미 문 닫은 비율이 높은 아이템이에요. 화제가 돼도 오래 버티기 어려울 수 있어요.")
    st.markdown("".join(chip(f"{r.keyword} {r.closed_pct_24m:.0f}%", RED) for _, r in hot.iterrows()), unsafe_allow_html=True)
    st.markdown("<div class='note'>기준: 2026년 11월까지 인허가 기록. 행사·팝업처럼 60일 안에 닫은 임시 매장은 뺐어요.</div>", unsafe_allow_html=True)


# ── 아이템 진단 ───────────────────────────────────────────
def page_item(T):
    s = load_stores()
    if "item_kw" not in st.session_state:
        st.session_state["item_kw"] = st.session_state.get("kw", "")
    kw = st.text_input("아이템", placeholder="아이템 이름 (예: 베이글)", label_visibility="collapsed", key="item_kw")
    kw = kw.strip()
    if not kw:
        st.markdown("<div class='title'>진단할 아이템을<br>입력해 주세요</div>", unsafe_allow_html=True)
        return
    st.session_state.kw = kw
    idx = find(kw)
    df = s.iloc[idx]
    if len(df) == 0:
        st.markdown(f"<div class='title'>'{kw}'이(가) 들어간<br>가게를 찾지 못했어요</div>", unsafe_allow_html=True)
        say("가게 이름에 쓰이는 짧은 단어로 다시 찾아보세요. 예: '요거트아이스크림' 대신 '요거트'")
        return

    open12, prev12, close12, active = counts(df)
    stage = stage_of(open12, prev12, close12, active)
    col = STAGE_COLOR[stage]

    head = {"등장": "지금 막 생기기 시작한 아이템이에요", "성장": "아직 늘어나는 중이에요", "포화": "이미 많이 들어와 있어요",
            "정리": "문 닫는 가게가 더 많아요", "안정": "자리 잡은 아이템이에요", "데이터 부족": "아직 판단하기 어려워요"}[stage]
    st.markdown(f"<div class='title'>{kw}, <span style='color:{col}'>{head}</span></div>", unsafe_allow_html=True)
    say(STAGE_TEXT[stage])

    if stage in STAGES:
        k = STAGES.index(stage)
        steps = "".join(
            f"<div class='step {'on' if i == k else ('done' if i < k else '')}' style='--c:{col}'><div class='bar'></div>{n}</div>"
            for i, n in enumerate(STAGES)
        )
        st.markdown(f"<div class='steps'>{steps}</div>", unsafe_allow_html=True)

    g = f"{(open12 / prev12 - 1) * 100:+.0f}%" if prev12 else "새로 등장"
    cards([("영업 중", f"{active:,}곳", "지금 문 열려 있는 가게"),
           ("최근 1년 개업", f"{open12:,}곳", f"작년 대비 {g}"),
           ("최근 1년 폐업", f"{close12:,}곳", f"개업 대비 {close12 / open12 * 100:.0f}%" if open12 else "-")])

    # 1. 열고 닫힌 흐름
    sec("언제 열리고, 언제 닫혔을까")
    t = monthly(df)
    pk = t.loc[t["open"].rolling(3, center=True, min_periods=1).mean().idxmax()]
    cross = t[(t["date"] > pk["date"]) & (t["close"].rolling(3, min_periods=1).mean() > t["open"].rolling(3, min_periods=1).mean())]
    msg = f"새로 연 가게가 가장 많았던 때는 <b>{ym_label(int(pk.ym))}</b>이에요."
    if len(cross):
        msg += f" <b>{ym_label(int(cross.iloc[0].ym))}</b>부터는 문 닫는 가게가 여는 가게보다 많아졌어요."
    say(msg)
    fig = go.Figure()
    fig.add_trace(go.Bar(x=t["date"], y=t["open"], name="문 연 가게", marker_color=GREEN_MID))
    fig.add_trace(go.Bar(x=t["date"], y=-t["close"], name="문 닫은 가게", marker_color="#F7A7AE", customdata=t["close"],
                         hovertemplate="%{x|%Y년 %m월}<br>문 닫은 가게 %{customdata}곳<extra></extra>"))
    fig.update_layout(barmode="relative", bargap=0.1)
    fig.update_yaxes(title_text="가게 수 (위: 개업, 아래: 폐업)")
    show(style(fig, 330))

    # 2. 검색 관심 (데이터가 있는 아이템만)
    alias = SEARCH_ALIAS.get(kw)
    if alias:
        M = T["monthly"]
        m = M[(M["item"] == alias) & (M["month"] >= "2018-01-01")]
        ps = m.loc[m["search"].rolling(3, center=True, min_periods=1).mean().idxmax(), "month"]
        po = pk["date"]
        lag = (po.year - ps.year) * 12 + po.month - ps.month
        sec("사람들의 관심 vs 실제 가게")
        say(f"네이버 검색 관심이 가장 높았던 때는 <b>{ps.year}년 {ps.month}월</b>, 가게가 가장 많이 생긴 때는 <b>{po.year}년 {po.month}월</b>이에요. "
            + (f"가게는 관심보다 <b>{lag}개월 늦게</b> 정점을 찍었어요." if lag > 2 else "관심과 가게가 거의 동시에 정점을 찍었어요."))
        f2 = make_subplots(specs=[[{"secondary_y": True}]])
        f2.add_trace(go.Bar(x=t["date"], y=t["open"], name="문 연 가게", marker_color=GREEN_LIGHT), secondary_y=False)
        f2.add_trace(go.Scatter(x=m["month"], y=m["search"], name="검색 관심", mode="lines", line=dict(color=GREEN, width=3)), secondary_y=True)
        f2.update_yaxes(title_text="문 연 가게", secondary_y=False)
        f2.update_yaxes(title_text="검색 관심 (상대값)", secondary_y=True, showgrid=False)
        show(style(f2, 300))

    # 3. 얼마나 버티나
    sec("문 연 가게는 얼마나 버텼을까")
    sv, base = survival(df[df["om"] >= 201501]), base_survival()
    if len(sv) >= 3:
        def at(d, m):
            r = d[d["m"] == m]
            return r["alive"].iloc[0] if len(r) else None
        a12, b12, a36, b36 = at(sv, 12), at(base, 12), at(sv, 36), at(base, 36)
        txt = f"문 연 뒤 1년이 지났을 때 <b>{a12:.0f}%</b>가 영업 중이었어요 (음식점 전체 {b12:.0f}%)."
        if a36 is not None:
            txt += f" 3년 뒤에는 <b>{a36:.0f}%</b>였어요 (전체 {b36:.0f}%)."
        say(txt)
        f3 = go.Figure()
        f3.add_trace(go.Scatter(x=base["m"], y=base["alive"], name="음식점 전체", mode="lines", line=dict(color="#C9CED4", width=3)))
        f3.add_trace(go.Scatter(x=sv["m"], y=sv["alive"], name=kw, mode="lines+markers", line=dict(color=col if stage != "안정" else GREEN, width=3)))
        f3.update_xaxes(title_text="문 연 뒤 지난 개월 수", dtick=12)
        f3.update_yaxes(title_text="영업 중인 비율 (%)", range=[0, 102])
        show(style(f3, 280))
    else:
        say("2015년 이후 문 연 가게가 적어서 생존율을 계산하지 않았어요.")

    # 4. 어디에 많이 생겼나
    sec("최근 1년, 어디에 많이 생겼을까")
    R = T["regions"]
    rec = df[df["om"] > ym_shift(END, -12)]
    if len(rec):
        top = rec.groupby("sgg").size().sort_values(ascending=False).head(5)
        names = R.set_index("sgg").loc[top.index]
        st.markdown("".join(chip(f"{r.시도[:2]} {r.시군구} {n}곳", GREEN) for (_, r), n in zip(names.iterrows(), top.values)), unsafe_allow_html=True)
    if st.button(f"우리 동네에서 '{kw}' 진단하기", type="primary", key="to_region"):
        go_to("동네 진단")

    if stage in ("포화", "정리"):
        st.markdown(f"<div class='card' style='margin-top:18px'><b>지난 유행에서 배운 점</b><br><span class='small'>과거 유행 7개에서, 사람들의 관심이 정점을 지난 뒤에 연 가게일수록 1년 안에 더 많이 문을 닫았어요. '지난 유행' 탭에서 자세히 볼 수 있어요.</span></div>", unsafe_allow_html=True)
    st.markdown(f"<div class='note'>가게 이름에 '{kw}'가 들어간 음식점 {len(df):,}곳 기준이에요. 기존 가게가 메뉴만 추가한 경우는 포함되지 않아요.</div>", unsafe_allow_html=True)


# ── 동네 진단 ─────────────────────────────────────────────
STOP = set("식당 카페 커피 치킨 분식 한식 주점 포차 마트 본점 직영 맛집 하우스 키친 다이닝 레스토랑 푸드 주식회사 회사 휴게 음식 음식점 전문 전문점 상회 "
           "씨유 지에스 세븐일레븐 이마트 미니스톱 편의점 코리아 에프앤비 유통 그룹 컴퍼니 스토어 센터 매장 본사".split())


def name_words(names):
    """가게 이름을 띄어쓰기·기호 기준으로 나눈 단어 (지점명 '○○점'은 제외)"""
    c = Counter()
    for n in names:
        ws = {w for w in re.findall(r"[가-힣]{2,}", str(n)) if not w.endswith("점") or len(w) <= 2}
        c.update(ws)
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
    """이 시군구에서 최근 1년 새로 연 가게 이름에 그 전 3년보다 훨씬 자주 쓰인 단어"""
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


def page_region(T):
    s = load_stores()
    R, Dg, U = T["regions"], T["dongs"], T["upjong"]
    st.markdown("<div class='title'>우리 동네는 어때요?</div>", unsafe_allow_html=True)
    a, b = st.columns(2)
    sidos = sorted(R["시도"].unique())
    want = st.session_state.get("sido") or "서울특별시"
    sido = a.selectbox("시도", sidos, index=sidos.index(want) if want in sidos else 0)
    sggs = R[R["시도"] == sido].sort_values("시군구")
    sgg_names = sggs["시군구"].tolist()
    cur = st.session_state.get("sgg_name")
    sgg_name = b.selectbox("시군구", sgg_names, index=sgg_names.index(cur) if cur in sgg_names else 0)
    sgg = int(sggs.loc[sggs["시군구"] == sgg_name, "sgg"].iloc[0])
    dongs = ["전체"] + Dg[(Dg["sgg"] == sgg) & (Dg["동"] != "기타")].sort_values("동")["동"].tolist()
    c1, c2 = st.columns(2)
    dong_name = c1.selectbox("동·읍·면", dongs)
    if "region_kw" not in st.session_state:
        st.session_state["region_kw"] = st.session_state.get("kw", "")
    kw = c2.text_input("아이템 (선택)", placeholder="예: 베이글", key="region_kw").strip()
    st.session_state.update(sido=sido, sgg_name=sgg_name, kw=kw)

    area = s[s["sgg"] == sgg]
    place, did = sgg_name, None
    if dong_name != "전체":
        did = int(Dg[(Dg["sgg"] == sgg) & (Dg["동"] == dong_name)]["dong"].iloc[0])
        area = area[area["dong"] == did]
        place = f"{sgg_name} {dong_name}"
    open12, prev12, close12, active = counts(area)
    st.markdown(f"<div class='lead' style='margin-top:10px'><b>{place}</b>에서 최근 1년 동안 음식점 <b>{open12:,}곳</b>이 문을 열고 <b>{close12:,}곳</b>이 문을 닫았어요.</div>", unsafe_allow_html=True)

    # 1. 아이템 경쟁
    if kw:
        sec(f"'{kw}' 가게는 이미 몇 곳 있을까")
        hit = s.iloc[find(kw)]
        here = hit[(hit["sgg"] == sgg) & (hit["cm"] == 0)]
        if did is not None:
            here = here[here["dong"] == did]
        same = hit[(hit["cm"] == 0) & hit["sgg"].isin(sggs["sgg"])].groupby("sgg").size().reindex(sggs["sgg"], fill_value=0)
        avg = same.mean()
        n_sgg = int(same.get(sgg, 0))
        ratio = n_sgg / avg if avg else 0
        level = "많은 편이에요" if ratio >= 1.3 else ("적은 편이에요" if ratio <= 0.7 else "평균 수준이에요")
        txt = f"지금 <b>{place}</b>에서 영업 중인 '{kw}' 가게는 <b>{len(here)}곳</b>이에요."
        if len(sggs) > 1:
            txt += f" {sgg_name} 전체로는 {n_sgg}곳인데, {sido}의 시군구 평균은 {avg:.1f}곳이라 <b>{level}</b>"
        say(txt)
        hr = hit[hit["sgg"] == sgg]
        h12 = int((hr["om"] > ym_shift(END, -12)).sum())
        c12 = int(((hr["cm"] > ym_shift(END, -12)) & (hr["cm"] <= END)).sum())
        cards([("영업 중", f"{len(here)}곳", place), ("최근 1년 개업", f"{h12}곳", sgg_name), ("최근 1년 폐업", f"{c12}곳", sgg_name)])
        if len(here):
            ex = here.sort_values("om", ascending=False).head(6)
            st.markdown("".join(chip(f"{n} · {om // 100}년~", GRAY) for n, om in zip(ex["name"], ex["om"])), unsafe_allow_html=True)

    # 2. 들어오는 업종 vs 빠지는 업종
    sec("들어오는 업종, 빠지는 업종")
    rec_o = area[area["om"] > ym_shift(END, -12)]
    rec_c = area[(area["cm"] > ym_shift(END, -12)) & (area["cm"] <= END)]
    ug = pd.DataFrame({"open": rec_o.groupby("u").size(), "close": rec_c.groupby("u").size()}).fillna(0).astype(int)
    ug = ug.join(U.set_index("u")).assign(net=lambda x: x["open"] - x["close"], tot=lambda x: x["open"] + x["close"])
    ug = ug[(ug["tot"] > 0) & (ug["업종"] != "기타 음식점")].sort_values("tot", ascending=False).head(10).sort_values("net")
    if len(ug):
        best, worst = ug.iloc[-1], ug.iloc[0]
        txt = f"최근 1년 동안 가장 많이 늘어난 업종은 <b>{best.업종}</b>(+{best.net}곳)"
        if worst.net < 0:
            txt += f", 가장 많이 줄어든 업종은 <b>{worst.업종}</b>({worst.net}곳)이에요."
        else:
            txt += "이고, 줄어든 업종은 없어요."
        say(txt)
        f = go.Figure()
        f.add_trace(go.Bar(y=ug["업종"], x=-ug["close"], orientation="h", name="문 닫은 곳", marker_color="#F7A7AE", customdata=ug["close"],
                           hovertemplate="%{y}<br>문 닫은 곳 %{customdata}곳<extra></extra>"))
        f.add_trace(go.Bar(y=ug["업종"], x=ug["open"], orientation="h", name="문 연 곳", marker_color=GREEN_MID,
                           hovertemplate="%{y}<br>문 연 곳 %{x}곳<extra></extra>"))
        f.update_layout(barmode="relative")
        f.update_xaxes(title_text="← 문 닫은 곳 · 문 연 곳 →")
        show(style(f, max(260, 30 * len(ug) + 90)))
    else:
        say("최근 1년 동안 열고 닫은 기록이 없어요.")

    # 3. 새로 생긴 가게 이름
    sec("요즘 새로 생긴 가게 이름")
    picked = local_words(sgg)
    if picked:
        say(f"{sgg_name}에서 최근 1년 새로 연 가게 이름 중, 그 전 3년보다 <b>훨씬 자주 쓰인 단어</b>예요. 이 동네에 요즘 무엇이 들어오는지 보여줘요.")
        st.markdown("".join(f"<span class='word'>{w}<span>{n}곳</span></span>" for w, n, _ in picked), unsafe_allow_html=True)
    else:
        say("최근 1년 새로 생긴 가게 이름에서 눈에 띄게 늘어난 단어가 없어요.")

    # 4. 오래 버티는 업종
    sec("이 동네에서 오래 버티는 업종")
    loc = s[(s["sgg"] == sgg) & (s["om"] >= 201501) & (s["om"] <= 202112)]
    L, N = dead3(loc), national_dead3()
    L = L[L["size"] >= 20].join(N["mean"].rename("nat")).join(U.set_index("u"))
    L = L[L["업종"] != "기타 음식점"]
    if len(L):
        L["diff"] = (L["mean"] - L["nat"]) * 100
        good = L.sort_values("diff").head(2)
        bad = L.sort_values("diff").tail(2)
        say(f"2015~2021년에 문 연 가게 기준으로, 전국보다 덜 닫은 업종은 <b>{', '.join(good['업종'])}</b>, 더 많이 닫은 업종은 <b>{josa(', '.join(bad['업종'][::-1]))}</b>")
        L = L.sort_values("mean")
        f4 = go.Figure()
        for _, r in L.iterrows():
            f4.add_trace(go.Scatter(x=[r.nat * 100, r["mean"] * 100], y=[r.업종, r.업종], mode="lines", line=dict(color=LINE, width=3), showlegend=False, hoverinfo="skip"))
        f4.add_trace(go.Scatter(x=L["nat"] * 100, y=L["업종"], mode="markers", name="전국", marker=dict(color="#C9CED4", size=12)))
        f4.add_trace(go.Scatter(x=L["mean"] * 100, y=L["업종"], mode="markers", name=sgg_name, marker=dict(color=GREEN, size=13)))
        f4.update_xaxes(title_text="3년 안에 문 닫은 비율 (%) · 왼쪽일수록 오래 버팀", ticksuffix="%")
        show(style(f4, max(260, 30 * len(L) + 90)))
    else:
        say("업종별로 비교할 만큼 기록이 많지 않아요.")


# ── 지난 유행 ─────────────────────────────────────────────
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
    pages = ["홈", "아이템 진단", "동네 진단", "지난 유행"]
    cur = st.session_state.get("page", "홈")
    with st.container(key="nav"):
        cols = st.columns(4)
        for c, p in zip(cols, pages):
            if c.button(p, key=f"nav_{p}", type="primary" if p == cur else "secondary"):
                go_to(p)
    {"홈": page_home, "아이템 진단": page_item, "동네 진단": page_region, "지난 유행": page_lesson}[cur](T)
    st.markdown("<div class='note' style='margin-top:36px'>출처: 행정안전부 지방행정 인허가 데이터(일반·휴게음식점), 네이버 데이터랩 검색어 트렌드</div>", unsafe_allow_html=True)


main()
