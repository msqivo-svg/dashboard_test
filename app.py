import os

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="삼성닷컴 냉장고 대시보드", page_icon="🧊", layout="wide")

CSV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "삼성닷컴_테스트.csv")


@st.cache_data
def load_data(path: str, mtime: float) -> pd.DataFrame:
    # mtime은 캐시 키 용도: 파일이 바뀌면 캐시가 갱신됨
    for enc in ("utf-8-sig", "cp949"):
        try:
            df = pd.read_csv(path, encoding=enc)
            break
        except UnicodeDecodeError:
            continue
    df["용량"] = pd.to_numeric(df["용량"], errors="coerce")
    df["가격표기방식"] = df["가격표기방식"].fillna("가격 정보 없음")
    return df


if not os.path.exists(CSV_PATH):
    st.error(f"파일을 찾을 수 없습니다: {CSV_PATH}")
    st.stop()

df = load_data(CSV_PATH, os.path.getmtime(CSV_PATH))

# ---------------- 사이드바 필터 ----------------
st.sidebar.header("필터")
types = sorted(df["가격표기방식"].unique())
sel_types = st.sidebar.multiselect("가격 표기 방식", types, default=types)
r_min, r_max = float(df["별점"].min()), float(df["별점"].max())
sel_rating = st.sidebar.slider("별점", r_min, r_max, (r_min, r_max), step=0.1)
cap = df["용량"].dropna()
sel_cap = st.sidebar.slider("용량(L)", int(cap.min()), int(cap.max()), (int(cap.min()), int(cap.max())))
keyword = st.sidebar.text_input("상품명/모델명 검색")

f = df[
    df["가격표기방식"].isin(sel_types)
    & df["별점"].between(*sel_rating)
    & (df["용량"].between(*sel_cap) | df["용량"].isna())
]
if keyword:
    f = f[
        f["상품명"].str.contains(keyword, case=False, na=False)
        | f["모델명"].str.contains(keyword, case=False, na=False)
    ]

st.title("🧊 삼성닷컴 냉장고 대시보드")
st.caption(f"원본: {os.path.basename(CSV_PATH)} · 전체 {len(df):,}행 중 {len(f):,}행 표시")

if f.empty:
    st.warning("조건에 맞는 데이터가 없습니다.")
    st.stop()

# ---------------- KPI ----------------
rated = f[f["별점"] > 0]
c1, c2, c3, c4 = st.columns(4)
c1.metric("옵션(행) 수", f"{len(f):,}")
c2.metric("상품 수", f"{f['상품명'].nunique():,}")
c3.metric("평균 별점(0점 제외)", f"{rated['별점'].mean():.2f}" if len(rated) else "-")
c4.metric("총 리뷰 수", f"{int(f['리뷰'].sum()):,}")
st.caption("※ 가격은 '최대 혜택가'(구매가)와 '구독(월 납부 예상금액)'이 섞여 있어 방식별로 나눠 비교합니다.")

tab1, tab2, tab3 = st.tabs(["가격", "별점·리뷰", "데이터"])

with tab1:
    pf = f.dropna(subset=["가격"])
    if pf.empty:
        st.info("가격 정보가 있는 데이터가 없습니다.")
    else:
        left, right = st.columns(2)
        with left:
            fig = px.box(pf, x="가격표기방식", y="가격", color="가격표기방식", points="all",
                         title="가격 표기 방식별 가격 분포")
            fig.update_layout(showlegend=False)
            st.plotly_chart(fig, use_container_width=True)
        with right:
            fig = px.scatter(pf, x="용량", y="가격", color="가격표기방식",
                             hover_data=["상품명", "모델명", "옵션"], title="용량 대비 가격")
            st.plotly_chart(fig, use_container_width=True)
        avg = pf.groupby("가격표기방식")["가격"].agg(["count", "mean", "median", "min", "max"]).round(0)
        avg.columns = ["건수", "평균", "중앙값", "최소", "최대"]
        st.dataframe(avg, use_container_width=True)

with tab2:
    left, right = st.columns(2)
    with left:
        cnt = f["별점"].value_counts().sort_index().reset_index()
        cnt.columns = ["별점", "건수"]
        fig = px.bar(cnt, x="별점", y="건수", text="건수", title="별점 분포")
        fig.update_xaxes(type="category")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        top = (f.groupby("상품명", as_index=False)["리뷰"].max()
               .nlargest(10, "리뷰").sort_values("리뷰"))
        fig = px.bar(top, x="리뷰", y="상품명", orientation="h", title="리뷰 수 상위 10 상품")
        st.plotly_chart(fig, use_container_width=True)
    fig = px.histogram(f.dropna(subset=["용량"]), x="용량", nbins=20, title="용량(L) 분포")
    st.plotly_chart(fig, use_container_width=True)

with tab3:
    st.dataframe(f, use_container_width=True, hide_index=True)
    st.download_button("필터 결과 CSV 다운로드", f.to_csv(index=False).encode("utf-8-sig"),
                       "filtered.csv", "text/csv")
