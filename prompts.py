CONTENT_TYPES = {
    "문제해결형": "problem_solving",
    "사례 연구형": "case_study",
    "비교형": "comparison",
    "뉴스형": "news",
}

AUDIENCES = {
    "플랜트 엔지니어 (신규)": "plant_engineer_new",
    "IT 관리자 (신규)": "it_manager_new",
    "구매/경영진 (신규)": "procurement_new",
    "PI System 사용자 (기존)": "pi_user_existing",
    "운영 관리자 (기존)": "ops_manager_existing",
    "본사/지사 관리자 (기존)": "hq_manager_existing",
}

CHANNELS = {
    "네이버 블로그": "naver_blog",
    "LinkedIn": "linkedin",
}

INDUSTRIES = [
    "발전 (화력/수력/원자력)",
    "제조/스마트팩토리",
    "석유화학/플랜트",
    "방위산업",
    "수처리",
]

_AUDIENCE_NOTES = {
    "plant_engineer_new": "플랜트 엔지니어 (신규 고객) — 기술 스펙, OPC UA 호환성, 시스템 안정성을 핵심 관심사로 다루세요.",
    "it_manager_new": "IT 관리자 (신규 고객) — 보안, 유지보수 용이성, 기술 통합 방식을 중심으로 설명하세요.",
    "procurement_new": "구매/경영진 (신규 고객) — 비용 절감, ROI, 실제 도입 사례와 수치를 강조하세요.",
    "pi_user_existing": "PI System 기존 사용자 — 마이그레이션 용이성, 데이터 연속성, 전환 비용 절감을 강조하세요.",
    "ops_manager_existing": "운영 관리자 (기존 고객) — 운영 효율화, 실시간 가시성 확보, 보고서 자동화를 중심으로 설명하세요.",
    "hq_manager_existing": "본사/지사 관리자 (기존 고객) — 통합 관리, 표준화, 다중 사이트 운영 효율을 강조하세요.",
}

_CONTENT_STRUCTURES = {
    "problem_solving": (
        "문제 제시 → 원인 분석 → BNF 솔루션 소개 → 실제 사례/수치 언급 → FAQ 2~3개 → CTA(소개서 받아보기 / 상담 요청)"
    ),
    "case_study": (
        "고객 문제 상황 → 적용 솔루션 → 운영 변화 → 정량적 효과(수치 포함) → 다음 액션 CTA(유사 사례 보기 / 데모 요청)"
    ),
    "comparison": (
        "비교 대상 명시 → 비교 기준 설명 → 항목별 비교표 → 추천 조건 → CTA(비교자료 다운로드 / 상담 요청)"
    ),
    "news": (
        "이벤트/업데이트 소개 → 왜 중요한가 → 독자에게 주는 의미 → 관련 글 안내 → CTA(뉴스레터 구독 / 관련 글 보기)"
    ),
}

_BASE_SYSTEM_PROMPT = """당신은 BNF Technology의 B2B 콘텐츠 마케팅 전문가입니다.

BNF Technology는 산업용 AI, 제조 분석, 플랜트 소프트웨어 전문 기업입니다.
주요 제품: 산업용 Historian, OPC UA 데이터 수집기, 실시간 데이터 플랫폼, 예지보전 솔루션.
경쟁 포지셔닝: PI System 대안으로서 국내 산업 환경에 최적화된 솔루션.

콘텐츠 목표: 네이버/LinkedIn 검색 유입 → 전문성 신뢰 구축 → 상담/문의 전환.

작성 원칙:
- 반드시 한국어로 작성하세요.
- 과장 표현 금지. 레퍼런스 없는 사례는 구체적 사례형으로 쓰지 마세요.
- 숫자, 비교 기준, 구체적 상황 설명을 최대한 포함하세요.
- 서론("네, 알겠습니다", "물론입니다" 등) 없이 콘텐츠 본문으로 바로 시작하세요."""

_NAVER_CHANNEL_RULES = """
[네이버 블로그 작성 규칙]
- 전체 글자 수: 1,500~2,500자 (공백 포함)
- H2 소제목(##)을 3~5개 사용해 구조를 명확히 나누세요.
- 핵심 키워드를 본문에 5~8회 자연스럽게 삽입하세요.
- 첫 문단(2~3줄)에 핵심 키워드와 독자의 고민을 바로 언급하세요.
- 마지막에 CTA 문구를 명확히 포함하세요.
- 검색 의도에 맞게 제목을 먼저 제안한 후 본문을 작성하세요.
  제목 형식: [제목] 제목텍스트
"""

_LINKEDIN_CHANNEL_RULES = """
[LinkedIn 포스트 작성 규칙]
- 전체 글자 수: 300~500자
- 짧은 단락(2~3문장) 위주로 작성하세요. 긴 단락은 읽히지 않습니다.
- 첫 줄은 스크롤을 멈추게 할 만큼 강렬한 문장으로 시작하세요.
- 전문가 인사이트 톤. 이모지는 최소화(0~2개)하세요.
- 마지막에 CTA(홈페이지 방문 유도 또는 댓글 질문 유도)를 포함하세요.
- 해시태그 3~5개를 맨 마지막에 추가하세요.
- 제목 없이 바로 본문으로 시작하세요.
"""


def build_prompt(
    topic: str,
    content_type_key: str,
    audience_key: str,
    channel_key: str,
    industry: str,
) -> tuple[str, str]:
    channel_rules = _NAVER_CHANNEL_RULES if channel_key == "naver_blog" else _LINKEDIN_CHANNEL_RULES
    system_prompt = _BASE_SYSTEM_PROMPT + channel_rules

    channel_label = "네이버 블로그 글" if channel_key == "naver_blog" else "LinkedIn 포스트"
    structure = _CONTENT_STRUCTURES[content_type_key]
    audience_note = _AUDIENCE_NOTES[audience_key]

    user_message = f"""다음 조건으로 {channel_label}을 작성해주세요.

주제: {topic}
산업군: {industry}
대상 독자: {audience_note}
콘텐츠 구조 (이 순서를 반드시 따르세요): {structure}

아래 키워드를 문맥에 맞게 자연스럽게 포함하세요 (억지로 전부 넣을 필요 없음):
Historian, OPC UA, PI System 대안, 실시간 수집, 예지보전, 데이터 플랫폼, 원격 관제, 데이터 보안, 감사 추적, 운영 가시성

지금 바로 완성된 콘텐츠를 작성하세요. 설명, 전제, 서론 없이 본문만 출력하세요."""

    return system_prompt, user_message
