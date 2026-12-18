"""유행 차트 — 가게 300만 곳의 개업·폐업 기록과 검색 관심으로 보는 외식 유행

데이터: 행정안전부 지방행정 인허가(일반·휴게음식점), 네이버 데이터랩 검색어 트렌드
"""
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

st.set_page_config(page_title="유행 차트", page_icon="📈", layout="wide")

DATA = Path(__file__).parent
GREEN = "#0F8F63"
GREEN_LIGHT = "#E6F4EE"
GREEN_MID = "#7CC6A4"
RED = "#F04452"
AMBER = "#F59F00"
GRAY = "#8B95A1"
TEXT = "#191F28"
BG_CARD = "#F7F8FA"

STAGE_COLOR = {"관심 상승 중": GREEN, "정점 근처": AMBER, "막차 주의": RED, "정리 중": GRAY}
TYPE_DESC = {
    "반짝형": "관심과 개업이 거의 동시에 폭발하고, 1~2년 안에 빠르게 꺼지는 유형",
    "지연 과잉형": "관심이 꺾인 뒤에도 한동안 가게가 계속 늘어나는 유형",
    "정착형": "정점 이후에도 관심이 크게 줄지 않고 메뉴로 자리 잡은 유형",
    "판단 보류": "아직 관심이 오르는 중이라 유형을 판단하기 이른 단계",
}

# ── 스타일 ───────────────────────────────────────────────
st.markdown(
    f"""
<style>
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css');
html, body, [class*="css"], .stApp, button, input, textarea, select {{
    font-family: 'Pretendard', -apple-system, BlinkMacSystemFont, sans-serif !important;
    color: {TEXT};
}}
#MainMenu, footer, header [data-testid="stToolbar"] {{ visibility: hidden; }}
.block-container {{ padding-top: 1.6rem; padding-bottom: 3rem; }}
h1, h2, h3 {{ letter-spacing: -0.02em; }}
div.stButton > button {{
    border-radius: 14px; padding: 0.65rem 1rem; font-weight: 600; font-size: 0.98rem;
    border: none; background: #F2F4F6; color: {TEXT}; width: 100%;
    display: flex; justify-content: center; align-items: center; text-align: center;
    transition: background 0.15s ease, transform 0.05s ease;
}}
div.stButton > button:hover {{ background: #E5E8EB; color: {TEXT}; }}
div.stButton > button:active {{ transform: scale(0.98); }}
div.stButton > button[kind="primary"], div.stButton > button[data-testid="stBaseButton-primary"] {{ background: {GREEN}; color: white; }}
div.stButton > button[kind="primary"]:hover, div.stButton > button[data-testid="stBaseButton-primary"]:hover {{ background: #0B7A54; color: white; }}
.card {{ background: {BG_CARD}; border-radius: 20px; padding: 20px 22px; margin-bottom: 12px; }}
.card-white {{ background: white; border: 1px solid #EEF0F2; border-radius: 20px; padding: 20px 22px; margin-bottom: 12px; }}
.label {{ color: {GRAY}; font-size: 0.88rem; margin-bottom: 4px; }}
.big {{ font-size: 1.9rem; font-weight: 700; letter-spacing: -0.02em; line-height: 1.25; }}
.mid {{ font-size: 1.2rem; font-weight: 700; }}
.sub {{ color: {GRAY}; font-size: 0.9rem; }}
.chip {{ display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 0.8rem; font-weight: 600; margin-right: 6px; }}
.row {{ display: flex; justify-content: space-between; align-items: center; }}
.up {{ color: {RED}; font-weight: 600; }}
.down {{ color: #3182F6; font-weight: 600; }}
.note {{ color: {GRAY}; font-size: 0.82rem; line-height: 1.5; }}
.hero {{ background: {GREEN}; color: white; border-radius: 24px; padding: 26px 26px; margin-bottom: 14px; }}
.hero .big, .hero .label, .hero .sub {{ color: white; }}
.hero .label, .hero .sub {{ opacity: 0.85; }}
</style>
""",
    unsafe_allow_html=True,
)


# ── 데이터 ───────────────────────────────────────────────
@st.cache_data
def load():
    rd = lambda n: pd.read_csv(DATA / n, encoding="utf-8-sig")
    m = rd("items_monthly.csv")
    m["month"] = pd.to_datetime(m["month"])
    mk = rd("market_monthly.csv")
    mk["month"] = pd.to_datetime(mk["month"])
    return dict(
        monthly=m,
        meta=rd("items_meta.csv"),
        late=rd("late_curve.csv"),
        late_item=rd("late_by_item.csv"),
        market=mk,
        sector=rd("sector.csv"),
        surv=rd("survival_curve.csv"),
        region=rd("region_sector.csv"),
        new=rd("new_listings.csv"),
    )


def chip(text, color):
    return f'<span class="chip" style="background:{color}1A;color:{color}">{text}</span>'


def base_layout(fig, height=360):
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=30, b=10),
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Pretendard, sans-serif", color=TEXT, size=13),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        hoverlabel=dict(bgcolor="white", font_size=13),
    )
    fig.update_xaxes(showgrid=False, linecolor="#E5E8EB")
    fig.update_yaxes(gridcolor="#F2F4F6", zeroline=False)
    return fig


def show(fig):
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


# ── 비밀번호 ─────────────────────────────────────────────
def gate():
    if st.session_state.get("auth"):
        return True
    st.markdown("<div style='height:8vh'></div>", unsafe_allow_html=True)
    _, mid, _ = st.columns([1, 2, 1])
    with mid:
        st.markdown(f"<div class='big' style='color:{GREEN}'>유행 차트</div>", unsafe_allow_html=True)
        st.markdown("<div class='sub' style='margin-bottom:18px'>가게가 열리고 닫힌 기록으로 보는 외식 유행</div>", unsafe_allow_html=True)
        pw = st.text_input("비밀번호", type="password", label_visibility="collapsed", placeholder="비밀번호")
        if st.button("들어가기", type="primary"):
            try:
                secret = st.secrets.get("password", "")
            except Exception:
                secret = ""
            if secret and pw == secret:
                st.session_state.auth = True
                st.rerun()
            else:
                st.error("비밀번호가 맞지 않아요.")
    return False


# ── 화면: 시장 현황 ───────────────────────────────────────
def page_market(D):
    mk, meta, late = D["market"], D["meta"], D["late"]
    y26 = mk[mk["month"].dt.year == 2026]
    o, c = int(y26["open"].sum()), int(y26["close"].sum())

    first, last = late.iloc[0], late.iloc[-1]
    st.markdown(
        f"""<div class="hero">
        <div class="label">유행 아이템 7개를 분석한 결과</div>
        <div class="big">관심이 정점을 지난 뒤 연 가게일수록<br>1년 안에 문 닫을 확률이 높았어요</div>
        <div class="sub" style="margin-top:10px">정점 1년 전쯤 연 가게 {first.dead_pct:.0f}% → 정점 2년 뒤에 연 가게 {last.dead_pct:.0f}%</div>
        </div>""",
        unsafe_allow_html=True,
    )

    c1, c2, c3 = st.columns(3)
    for col, lab, val, sub in [
        (c1, "2026년 문 연 음식점", f"{o:,}곳", "1~11월 기준"),
        (c2, "2026년 문 닫은 음식점", f"{c:,}곳", "1~11월 기준"),
        (c3, "열린 만큼 닫힌 비율", f"{c / o * 100:.0f}%", "문 닫은 곳 ÷ 문 연 곳"),
    ]:
        col.markdown(f"<div class='card'><div class='label'>{lab}</div><div class='big'>{val}</div><div class='sub'>{sub}</div></div>", unsafe_allow_html=True)

    st.markdown("### 유행 아이템 시세")
    st.markdown("<div class='sub' style='margin-bottom:10px'>관심은 네이버 검색량, 가게 수는 인허가 기록 기준이에요. 아이템을 누르면 자세히 볼 수 있어요.</div>", unsafe_allow_html=True)
    order = {"관심 상승 중": 0, "막차 주의": 1, "정점 근처": 2, "정리 중": 3}
    rows = meta.assign(o=meta["stage"].map(order)).sort_values(["o", "search_now_pct"], ascending=[True, False])
    for _, r in rows.iterrows():
        chg = r.search_chg_6m
        arrow = f"<span class='up'>▲ {chg}%</span>" if chg > 0 else f"<span class='down'>▼ {abs(chg)}%</span>"
        left, right = st.columns([5, 1.4])
        left.markdown(
            f"""<div class='card-white'><div class='row'>
            <div><div class='mid'>{r['item']}</div>
            <div style='margin-top:6px'>{chip(r.stage, STAGE_COLOR.get(r.stage, GRAY))}{chip(r.type, GREEN)}</div></div>
            <div style='text-align:right'><div class='label'>관심 (정점 대비)</div><div class='mid'>{r.search_now_pct}%</div>
            <div class='sub'>6개월 전 대비 {arrow}</div></div>
            </div></div>""",
            unsafe_allow_html=True,
        )
        right.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        if right.button("보기", key=f"go_{r['item']}"):
            st.session_state.page = "종목 분석"
            st.session_state.item = r["item"]
            st.rerun()

    st.markdown("### 음식점 개업·폐업 추이")
    m = mk[mk["month"] >= "2019-01-01"]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=m["month"], y=m["open"], name="문 연 곳", marker_color=GREEN_MID))
    fig.add_trace(go.Bar(x=m["month"], y=m["close"], name="문 닫은 곳", marker_color="#C9CED4"))
    fig.update_layout(barmode="group", bargap=0.15)
    show(base_layout(fig, 320))
    st.markdown("<div class='note'>2026년 12월은 아직 집계 중이라 제외했어요. 행사·팝업 등 임시 영업 기록은 뺐어요.</div>", unsafe_allow_html=True)


# ── 화면: 종목 분석 ───────────────────────────────────────
def page_item(D):
    meta, M, late, late_item = D["meta"], D["monthly"], D["late"], D["late_item"]
    items = meta["item"].tolist()
    cur = st.session_state.get("item", items[0])
    item = st.selectbox("아이템", items, index=items.index(cur) if cur in items else 0)
    st.session_state.item = item
    r = meta.set_index("item").loc[item]
    g = M[M["item"] == item].sort_values("month")
    peak = pd.Timestamp(r.search_peak + "-01")

    st.markdown(
        f"""<div class='card'>
        <div>{chip(r.stage, STAGE_COLOR.get(r.stage, GRAY))}{chip(r.type, GREEN)}</div>
        <div class='big' style='margin-top:8px'>{item}</div>
        <div class='sub'>{TYPE_DESC.get(r.type, '')}</div></div>""",
        unsafe_allow_html=True,
    )
    c1, c2, c3, c4 = st.columns(4)
    for col, lab, val, sub in [
        (c1, "관심 정점", r.search_peak.replace("-", "년 ") + "월", "검색량이 가장 많았던 때"),
        (c2, "개업 정점", r.open_peak.replace("-", "년 ") + "월", f"관심 정점보다 {r.lag_months}개월 {'뒤' if r.lag_months >= 0 else '앞'}"),
        (c3, "지금 관심", f"{r.search_now_pct}%", "정점 대비"),
        (c4, "최근 6개월", f"+{r.open_6m} / −{r.close_6m}", "문 연 곳 / 문 닫은 곳"),
    ]:
        col.markdown(f"<div class='card-white'><div class='label'>{lab}</div><div class='mid'>{val}</div><div class='sub'>{sub}</div></div>", unsafe_allow_html=True)

    st.markdown("#### 관심과 개업의 엇박자")
    st.markdown("<div class='sub'>초록 선은 검색 관심, 막대는 새로 문 연 가게예요. 관심 정점 뒤에 연 가게는 빨간색으로 표시했어요.</div>", unsafe_allow_html=True)
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    colors = [GREEN_MID if m <= peak else RED for m in g["month"]]
    fig.add_trace(go.Bar(x=g["month"], y=g["open"], name="문 연 가게", marker_color=colors, opacity=0.85), secondary_y=False)
    fig.add_trace(go.Scatter(x=g["month"], y=g["search"], name="검색 관심", mode="lines", line=dict(color=GREEN, width=3)), secondary_y=True)
    fig.add_vline(x=peak, line_dash="dot", line_color=GRAY)
    fig.add_annotation(x=peak, y=1, yref="paper", text="관심 정점", showarrow=False, yanchor="bottom", font=dict(color=GRAY, size=12))
    fig.update_yaxes(title_text="문 연 가게 (곳)", secondary_y=False)
    fig.update_yaxes(title_text="검색 관심", secondary_y=True, showgrid=False)
    show(base_layout(fig, 380))

    if r.type != "판단 보류":
        st.markdown("#### 막차 위험도")
        since = int(r.months_since_peak)
        bins = [(-12, -7), (-6, 0), (1, 6), (7, 12), (13, 18), (19, 24), (25, 30)]
        pos = next((i for i, (a, b) in enumerate(bins) if a <= since <= b), len(bins) - 1)
        now_rate = late.iloc[pos].dead_pct
        over = since > 30
        msg = (
            f"지금은 관심 정점에서 <b>{since}개월</b> 지났어요. "
            + ("과거 유행에서 이보다 더 늦게 연 가게의 기록은 충분하지 않지만, " if over else "")
            + f"과거 유행에서 비슷한 시점에 문을 연 가게는 <b>1년 안에 {now_rate:.0f}%</b>가 문을 닫았어요."
        )
        st.markdown(f"<div class='card-white'>{msg}</div>", unsafe_allow_html=True)
        fig2 = go.Figure()
        bar_colors = [RED if i == pos else ("#C9CED4" if i < pos else "#E5E8EB") for i in range(len(late))]
        fig2.add_trace(
            go.Bar(
                x=late["bin"], y=late["dead_pct"], marker_color=bar_colors,
                text=[f"{v:.0f}%" for v in late["dead_pct"]], textposition="outside",
                hovertemplate="%{x}<br>1년 내 폐업 %{y:.1f}%<extra></extra>",
            )
        )
        fig2.update_yaxes(title_text="1년 안에 문 닫은 비율 (%)", range=[0, max(late["dead_pct"]) * 1.25])
        show(base_layout(fig2, 340))
        st.markdown("<div class='note'>탕후루·크로플·대만카스테라·흑당·요거트아이스크림·베이글·마라탕 7개 유행을 각각 같은 비중으로 평균 냈어요. 빨간 막대가 지금 이 아이템의 위치예요.</div>", unsafe_allow_html=True)

        li = late_item.set_index("item")
        if item in li.index:
            x = li.loc[item]
            a, b = st.columns(2)
            a.markdown(f"<div class='card'><div class='label'>관심 정점 전에 연 가게</div><div class='big'>{x.pre_dead:.0f}%</div><div class='sub'>{int(x.pre_n):,}곳 중 1년 안에 문 닫은 비율</div></div>", unsafe_allow_html=True)
            b.markdown(f"<div class='card'><div class='label'>관심 정점 뒤에 연 가게</div><div class='big' style='color:{RED}'>{x.post_dead:.0f}%</div><div class='sub'>{int(x.post_n):,}곳 중 1년 안에 문 닫은 비율 · 전체 가게의 {int(x.post_share)}%</div></div>", unsafe_allow_html=True)
    else:
        st.info("아직 관심이 오르는 중이라 막차 위험도를 계산하지 않았어요. 관심이 꺾이는 시점을 계속 지켜봐야 해요.")

    st.markdown("#### 유행별로 비교하기")
    li = late_item.sort_values("post_dead")
    fig3 = go.Figure()
    for _, x in li.iterrows():
        fig3.add_trace(go.Scatter(x=[x.pre_dead, x.post_dead], y=[x["item"], x["item"]], mode="lines", line=dict(color="#D1D6DB", width=4), showlegend=False, hoverinfo="skip"))
    fig3.add_trace(go.Scatter(x=li["pre_dead"], y=li["item"], mode="markers", name="정점 전에 연 가게", marker=dict(color=GREEN, size=14)))
    fig3.add_trace(go.Scatter(x=li["post_dead"], y=li["item"], mode="markers", name="정점 뒤에 연 가게", marker=dict(color=RED, size=14)))
    fig3.update_xaxes(title_text="1년 안에 문 닫은 비율 (%)", ticksuffix="%")
    show(base_layout(fig3, 360))


# ── 화면: 신규 상장 ───────────────────────────────────────
def page_new(D):
    new, meta = D["new"], D["meta"]
    st.markdown("### 신규 상장")
    st.markdown("<div class='sub' style='margin-bottom:12px'>최근 12개월 새로 문 연 가게 이름에서, 평소보다 갑자기 많이 쓰인 단어예요. 8개 이상 시·군·구에서 나타난 것만 골랐어요.</div>", unsafe_allow_html=True)
    for _, r in new.iterrows():
        st.markdown(
            f"""<div class='card-white'><div class='row'>
            <div><div class='mid'>{r.word}</div><div class='sub' style='margin-top:4px'>예: {r.examples}</div></div>
            <div style='text-align:right;min-width:120px'><div class='label'>최근 12개월</div><div class='mid'>{int(r.count_12m)}곳</div>
            <div class='sub'>평소의 <span class='up'>{r.burst:.0f}배</span> · {int(r.regions)}개 시도</div></div>
            </div></div>""",
            unsafe_allow_html=True,
        )
    st.markdown("<div class='note'>가게 이름을 2~4글자 단위로 나눠 연도별 빈도를 비교하는 방식(급증 탐지)이에요. 축제·팝업처럼 금방 닫힌 임시 매장과 회사명은 걸러냈어요. 브랜드 이름과 아이템 이름이 함께 나올 수 있어요.</div>", unsafe_allow_html=True)

    st.markdown("### 지난 유행의 기록")
    st.markdown("<div class='sub' style='margin-bottom:12px'>같은 방법으로 과거에 찾아낸 유행들이 어떻게 끝났는지예요.</div>", unsafe_allow_html=True)
    done = meta[meta["stage"] == "정리 중"].sort_values("search_peak")
    for _, r in done.iterrows():
        st.markdown(
            f"""<div class='card'><div class='row'>
            <div><div class='mid'>{r['item']}</div><div style='margin-top:6px'>{chip(r.type, GREEN)}</div></div>
            <div style='text-align:right'><div class='sub'>관심 정점 {r.search_peak} · 개업 정점 {r.open_peak}</div>
            <div class='sub'>지금 관심은 정점의 {r.search_now_pct}%</div></div>
            </div></div>""",
            unsafe_allow_html=True,
        )


# ── 화면: 섹터 맵 ─────────────────────────────────────────
def page_sector(D):
    sec, surv, region = D["sector"], D["surv"], D["region"]
    st.markdown("### 섹터 맵")
    st.markdown("<div class='sub' style='margin-bottom:8px'>2015~2021년에 문 연 가게 기준이에요. 크기는 가게 수, 색이 진할수록 3년 안에 많이 문을 닫은 업종이에요.</div>", unsafe_allow_html=True)
    fig = go.Figure(
        go.Treemap(
            labels=sec["name"], parents=[""] * len(sec), values=sec["n"],
            customdata=sec["dead3"],
            marker=dict(colors=sec["dead3"], colorscale=[[0, GREEN_LIGHT], [0.5, "#F7C6CB"], [1, RED]], line=dict(color="white", width=2)),
            texttemplate="<b>%{label}</b><br>3년 내 폐업 %{customdata:.0f}%",
            hovertemplate="<b>%{label}</b><br>가게 %{value:,}곳<br>3년 내 폐업 %{customdata:.1f}%<extra></extra>",
        )
    )
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), height=460, font=dict(family="Pretendard, sans-serif"))
    show(fig)

    st.markdown("#### 업종별 생존 곡선")
    name_of = dict(zip(sec["업태구분명"], sec["name"]))
    opts = sec.sort_values("n", ascending=False)["name"].tolist()
    pick = st.multiselect("비교할 업종", opts, default=[o for o in ["카페", "분식", "고깃집(숯불구이)", "푸드트럭"] if o in opts])
    fig2 = go.Figure()
    palette = [GREEN, RED, "#3182F6", AMBER, "#845EF7", GRAY]
    for i, nm in enumerate(pick):
        code = next(k for k, v in name_of.items() if v == nm)
        s = surv[surv["업태구분명"] == code]
        fig2.add_trace(go.Scatter(x=s["month"], y=s["alive_pct"], name=nm, mode="lines", line=dict(width=3, color=palette[i % len(palette)])))
    fig2.update_xaxes(title_text="문 연 뒤 지난 개월 수", dtick=12)
    fig2.update_yaxes(title_text="아직 영업 중인 비율 (%)", range=[0, 102])
    show(base_layout(fig2, 360))

    st.markdown("#### 우리 동네는?")
    a, b = st.columns(2)
    sido = a.selectbox("시도", sorted(region["시도"].unique()))
    sgg = b.selectbox("시군구", sorted(region.loc[region["시도"] == sido, "시군구"].unique()))
    rg = region[region["시군구"] == sgg].merge(sec[["업태구분명", "name", "dead3"]], on="업태구분명", suffixes=("", "_전국"))
    if rg.empty:
        st.info("이 지역은 업종별로 비교할 만큼 기록이 많지 않아요.")
        return
    rg = rg.sort_values("dead3")
    fig3 = go.Figure()
    fig3.add_trace(go.Bar(y=rg["name"], x=rg["dead3"], orientation="h", name=sgg, marker_color=GREEN, text=[f"{v:.0f}%" for v in rg["dead3"]], textposition="outside"))
    fig3.add_trace(go.Scatter(y=rg["name"], x=rg["dead3_전국"], mode="markers", name="전국 평균", marker=dict(color=TEXT, symbol="line-ns-open", size=18, line=dict(width=3))))
    fig3.update_xaxes(title_text="3년 안에 문 닫은 비율 (%)", ticksuffix="%")
    show(base_layout(fig3, max(300, 34 * len(rg) + 80)))
    st.markdown("<div class='note'>가게 30곳 이상 기록이 있는 업종만 보여줘요. 검은 세로선은 전국 평균이에요.</div>", unsafe_allow_html=True)


# ── 메인 ─────────────────────────────────────────────────
def main():
    if not gate():
        return
    D = load()
    pages = ["시장 현황", "종목 분석", "신규 상장", "섹터 맵"]
    cur = st.session_state.get("page", pages[0])
    st.markdown(f"<div class='mid' style='color:{GREEN};margin-bottom:10px'>유행 차트</div>", unsafe_allow_html=True)
    cols = st.columns(len(pages))
    for col, p in zip(cols, pages):
        if col.button(p, key=f"nav_{p}", type="primary" if p == cur else "secondary"):
            st.session_state.page = p
            st.rerun()
    st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
    {"시장 현황": page_market, "종목 분석": page_item, "신규 상장": page_new, "섹터 맵": page_sector}[cur](D)
    st.markdown("<div class='note' style='margin-top:30px'>출처: 행정안전부 지방행정 인허가 데이터(일반음식점·휴게음식점), 네이버 데이터랩 검색어 트렌드. 검색 관심은 상대값이에요.</div>", unsafe_allow_html=True)


main()
