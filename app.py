import anthropic
import streamlit as st

from prompts import (
    AUDIENCES,
    CHANNELS,
    CONTENT_TYPES,
    INDUSTRIES,
    build_prompt,
)

st.set_page_config(
    page_title="BNF 콘텐츠 생성기",
    page_icon="🏭",
    layout="wide",
)

try:
    client = anthropic.Anthropic(api_key=st.secrets["ANTHROPIC_API_KEY"])
except Exception:
    st.error(
        "API 키가 설정되지 않았습니다.\n\n"
        "`.streamlit/secrets.toml` 파일에 `ANTHROPIC_API_KEY = \"sk-ant-...\"` 형식으로 입력해주세요."
    )
    st.stop()

st.title("🏭 BNF Technology 콘텐츠 생성기")
st.caption("주제를 입력하면 네이버 블로그·LinkedIn 게시글을 즉시 생성합니다.")

with st.sidebar:
    st.header("콘텐츠 설정")

    topic = st.text_area(
        "주제 입력",
        placeholder="예: 화력발전소 데이터 수집 시스템 노후화로 인한 운영 비효율 문제",
        height=120,
    )

    channel = st.selectbox("채널", list(CHANNELS.keys()))
    content_type = st.selectbox("콘텐츠 유형", list(CONTENT_TYPES.keys()))
    audience = st.selectbox("대상 독자", list(AUDIENCES.keys()))
    industry = st.selectbox("산업군", INDUSTRIES)

    st.divider()
    generate_btn = st.button("생성하기", type="primary", use_container_width=True)

    st.divider()
    with st.expander("유형별 구조 안내"):
        st.markdown("""
**문제해결형**
문제 → 원인 → 솔루션 → 사례 → FAQ → CTA

**사례 연구형**
고객 문제 → 솔루션 → 운영 변화 → 정량 효과 → CTA

**비교형**
비교 대상 → 기준 → 항목별 비교 → 추천 조건 → CTA

**뉴스형**
이벤트 → 중요성 → 독자 의미 → 관련 글 → CTA
        """)

if generate_btn:
    if not topic.strip():
        st.warning("주제를 입력해주세요.")
        st.stop()

    system_prompt, user_message = build_prompt(
        topic=topic,
        content_type_key=CONTENT_TYPES[content_type],
        audience_key=AUDIENCES[audience],
        channel_key=CHANNELS[channel],
        industry=industry,
    )

    st.subheader(f"{channel} — {content_type}")
    st.caption(f"산업군: {industry} | 독자: {audience}")

    output_placeholder = st.empty()
    full_text = ""

    try:
        with client.messages.stream(
            model="claude-sonnet-4-6",
            max_tokens=2048,
            system=system_prompt,
            messages=[{"role": "user", "content": user_message}],
        ) as stream:
            for chunk in stream.text_stream:
                full_text += chunk
                output_placeholder.markdown(full_text)

    except anthropic.RateLimitError:
        st.error("API 사용량 한도에 도달했습니다. 잠시 후 다시 시도해주세요.")
        st.stop()
    except anthropic.APIError as e:
        st.error(f"API 오류가 발생했습니다: {e}")
        st.stop()

    st.divider()

    char_count = len(full_text)
    if CHANNELS[channel] == "naver_blog":
        target = "목표: 1,500~2,500자"
        delta_color = "normal" if 1500 <= char_count <= 2500 else "inverse"
    else:
        target = "목표: 300~500자"
        delta_color = "normal" if 300 <= char_count <= 500 else "inverse"

    st.metric("글자 수", f"{char_count:,}자", target, delta_color=delta_color)

    st.text_area(
        "복사용 텍스트 (전체 선택 후 Ctrl+C / Cmd+C)",
        value=full_text,
        height=350,
        key="copy_output",
    )
