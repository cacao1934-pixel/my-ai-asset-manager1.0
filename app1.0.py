import streamlit as st
import yfinance as yf
from google import genai
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime
import re

# --- 1. 웹 페이지 기본 설정 ---
st.set_page_config(page_title="AI 프로 자산 관리자 v1.0", page_icon="📈", layout="wide")

try:
    API_KEY = st.secrets["GEMINI_API_KEY"]
    client = genai.Client(api_key=API_KEY)
    TARGET_MODEL = 'gemini-flash-latest' 
except Exception:
    st.error("❌ API Key를 찾을 수 없습니다. .streamlit/secrets.toml을 확인해주세요.")
    st.stop()

# --- 2. 기술적 지표 계산 함수 (v1.0 강화) ---
def get_indicators(df):
    if len(df) < 120: return df
    # 이동평균선 (정상 출력 보장)
    df['MA5'] = df['Close'].rolling(window=5).mean()
    df['MA20'] = df['Close'].rolling(window=20).mean()
    df['MA120'] = df['Close'].rolling(window=120).mean()
    # 볼린저 밴드
    std = df['Close'].rolling(window=20).std()
    df['BB_High'] = df['MA20'] + (std * 2)
    df['BB_Low'] = df['MA20'] - (std * 2)
    # RSI
    delta = df['Close'].diff()
    up = delta.clip(lower=0).rolling(window=14).mean()
    down = -delta.clip(upper=0).rolling(window=14).mean()
    df['RSI'] = 100 - (100 / (1 + up/down))
    return df

# --- 3. 메인 레이아웃 ---
st.title("🏦 AI 통합 자산 관리 솔루션 v1.0")
tab1, tab2 = st.tabs(["🚀 AI 투자 비서", "👴 스마트 노후 매니저"])

with tab1:
    c1, c2 = st.columns([1, 4])
    with c1:
        ticker = st.text_input("종목 코드", value="TSLA").upper()
        analyze_btn = st.button("전문 리포트 생성")

    if analyze_btn:
        with st.spinner('실시간 분석 리포트 작성 중...'):
            try:
                stock = yf.Ticker(ticker)
                raw_df = stock.history(period="1y")
                if len(raw_df) < 2: st.error("데이터 부족"); st.stop()
                
                df = get_indicators(raw_df)
                last, prev = df.iloc[-1], df.iloc[-2]
                report_date = datetime.now().strftime('%Y년 %m월 %d일')
                
                # 뉴스 정제 (날짜 제거 및 타이틀만 전달)
                news_data = []
                for n in stock.news[:5]:
                    news_data.append({
                        "original_title": n.get('title') or "제목 없음",
                        "summary": n.get('content', {}).get('summary', '요약 없음')[:150]
                    })

                # --- AI 분석 프롬프트 (v1.0 피드백 반영) ---
                prompt = f"""
                당신은 월스트리트 수석 분석가입니다. 현재 {ticker} 주가는 {last['Close']:.2f}달러입니다.

                [출력 형식 가이드]
                1. [SENTIMENT]: 분석이 긍정적이면 POSITIVE, 부정적/중립이면 NEGATIVE 작성.
                2. [SUMMARY]: 100자 이내의 종합 요약 의견.
                3. [DETAIL]: 다음 순서로 기술적 분석을 수행하세요.
                   1) 이동평균선: MA5({last['MA5']:.2f}), MA20({last['MA20']:.2f}), MA120({last['MA120']:.2f}) 관계 분석.
                   2) 볼린저밴드: 상단({last['BB_High']:.2f}) 및 하단({last['BB_Low']:.2f}) 대비 현재가 진단.
                   3) RSI: 수치({last['RSI']:.2f}) 기반 과매수/과매도 판별.
                   4) 종합의견: 기술적 종합 의견 요약.
                   5) 뉴스 분석표: '타이틀(한국어 번역) / 내용요약 / 구분 / 분석' 순서의 표 작성. 
                      **중요**: 뉴스 타이틀은 반드시 한국어로 번역하세요.
                   6) 향후 전망: 단기/중기/장기 목표가를 반드시 **범위($XXX ~ $YYY)**로 제시.
                   7) 최종 의견: BUY / HOLD / SELL 표시 및 아래 3가지 헤드라인 활용 근거:
                      - 강력한 기술적 지지: (내용)
                      - 핵심 성장 동력 가시화: (내용)
                      - 시장 환경 우호적: (내용)

                [데이터]
                지표: MA5({last['MA5']:.2f}), MA20({last['MA20']:.2f}), MA120({last['MA120']:.2f}), RSI({last['RSI']:.2f})
                뉴스: {news_data}
                """

                res_obj = client.models.generate_content(model=TARGET_MODEL, contents=prompt)
                full_res = res_obj.text if res_obj.text else ""

                def extract_section(tag, text):
                    pattern = f"\\{tag}\\s*:(.*?)(?=\\[|$)"
                    match = re.search(pattern, text, re.DOTALL)
                    return match.group(1).strip() if match else ""

                sentiment = extract_section("[SENTIMENT]", full_res)
                summary_text = extract_section("[SUMMARY]", full_res)
                detail_text = extract_section("[DETAIL]", full_res)

                # --- 결과 출력 시작 ---
                st.divider()
                if "POSITIVE" in sentiment.upper():
                    st.success(f"⚖️ **종합 의견:** {summary_text}")
                else:
                    st.error(f"⚖️ **종합 의견:** {summary_text}")

                # 캔들 & 거래량 차트 (MA5 및 볼린저 밴드 포함)
                fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.05, row_width=[0.3, 0.7])
                fig.add_trace(go.Candlestick(x=df.index, open=df['Open'], high=df['High'], low=df['Low'], close=df['Close'], name='주가'), row=1, col=1)
                
                # 지표 추가 (MA5 포함)
                for ma, color in zip(['MA5', 'MA20', 'MA120'], ['orange', 'blue', 'purple']):
                    fig.add_trace(go.Scatter(x=df.index, y=df[ma], name=ma, line=dict(width=1.5, color=color)), row=1, col=1)
                
                # 볼린저 밴드 시각화 (회색 점선)
                fig.add_trace(go.Scatter(x=df.index, y=df['BB_High'], name='BB상단', line=dict(color='gray', dash='dot', width=1)), row=1, col=1)
                fig.add_trace(go.Scatter(x=df.index, y=df['BB_Low'], name='BB하단', line=dict(color='gray', dash='dot', width=1)), row=1, col=1)
                
                # 거래량 차트 색상 (상승: 초록, 하락: 빨강)
                vol_colors = ['green' if r['Close'] >= r['Open'] else 'red' for _, r in df.iterrows()]
                fig.add_trace(go.Bar(x=df.index, y=df['Volume'], name='거래량', marker_color=vol_colors), row=2, col=1)
                
                fig.update_layout(height=650, xaxis_rangeslider_visible=False, template="plotly_white")
                st.plotly_chart(fig, use_container_width=True)

                st.markdown(f"**작성일:** {report_date} / **현재가:** ${last['Close']:.2f}")
                st.markdown(detail_text)

            except Exception as e:
                st.error(f"🧐 분석 중 오류 발생: {e}")

# --- [탭 2] 스마트 노후 매니저 (기본 로직 유지) ---
with tab2:
    st.title("👴 프리미엄 은퇴 자산 시뮬레이션")
    with st.form("retirement_pro"):
        c1, c2, c3 = st.columns(3)
        with c1:
            age = st.number_input("현재 나이", 20, 75, 45)
            retire_age = st.number_input("은퇴 나이", 50, 95, 65)
            inflation = st.slider("물가상승률 (%)", 0.0, 5.0, 2.5)
        with c2:
            asset = st.number_input("총 자산 (만원)", 0, 10000000, 10000)
            monthly_save = st.number_input("월 저축액 (만원)", 0, 1000, 100)
            nps = st.number_input("예상 국민연금 (월/만원)", 0, 500, 150)
        with c3:
            spend = st.number_input("희망 생활비 (월/만원)", 0, 2000, 300)
            rate = st.slider("투자 수익률 (%)", 0.0, 15.0, 5.0)
        
        submit = st.form_submit_button("시뮬레이션 시작")

    if submit:
        # 복리 및 인플레이션 계산
        years = retire_age - age
        total_asset = asset * ((1 + rate/100) ** years)
        for i in range(years):
            total_asset += (monthly_save * 12) * ((1 + rate/100) ** (years - i))
        f_spend = spend * ((1 + inflation/100) ** years)
        
        st.divider()
        st.metric("은퇴 시 예상 자산", f"{int(total_asset):,} 만원")
        st.metric("물가 반영 생활비", f"월 {int(f_spend):,} 만원")
        st.info(client.models.generate_content(model=TARGET_MODEL, contents=f"자산 {int(total_asset)}만원, 생활비 {int(f_spend)}만원 상황 진단해줘.").text)