"""
prompts.py v7

v5 대비 변경:
[팩트 태그 2단계 분리]
- [BNF자료]       : 마케터가 실제 문서 대조 후 직접 교체하는 확인 완료 태그 (AI 사용 금지)
- [BNF확인필요]   : AI가 BNF 제품·기능 관련 내용에 붙이는 검토 요청 태그
- [사례확인필요]  : AI가 고객 사례에 붙이는 검토 요청 태그
- [비교검토필요]  : 경쟁사 비교 표현에 붙이는 검토 요청 태그 (단정 표현 금지)
- [사실/출처:○○] : 외부 출처 — 마커 유지, 실존 여부 마케터 직접 확인 필수
- [AI추정]        : AI 생성 수치·비율

[정치·정권명 금지]
- 특정 정치인 이름·정당명 직접 사용 금지
- "현 정부", "현 정부의 ○○ 정책" 형식으로 대체

[경쟁사 단정 표현 금지]
- PI System 등 경쟁사 기능 단정 서술 금지
- 반드시 [비교검토필요] 태그 + 출처 표시

[브로슈어 스펙 풀 주입]
- bnf_facts.py의 공식 확인 사실을 시스템 프롬프트에 포함
- AI가 스펙을 임의 생성하지 않고 이 풀에서 참조
"""

from bnf_facts import get_facts_for_prompt

# ─────────────────────────────────────────────────────────
# 파싱 상수 (app.py와 반드시 동기화)
# ─────────────────────────────────────────────────────────

CHECKLIST_DELIMITER = "---CHECKLIST---"
TITLE_START = "[제목후보시작]"
TITLE_END   = "[제목후보끝]"

# 팩트 태그 정의 — app.py 파싱·색상 코딩과 동기화
FACT_TAG_TYPES = {
    # AI가 붙이는 태그 (검토 요청)
    "BNF확인필요":  {
        "color": "#FAEEDA", "border": "#EF9F27", "text": "#633806",
        "label": "BNF 확인필요", "publishable": False, "who": "AI",
    },
    "사례확인필요": {
        "color": "#FAEEDA", "border": "#EF9F27", "text": "#633806",
        "label": "사례 확인필요", "publishable": False, "who": "AI",
    },
    "비교검토필요": {
        "color": "#FCEBEB", "border": "#E24B4A", "text": "#791F1F",
        "label": "비교 검토필요", "publishable": False, "who": "AI",
    },
    "AI추정": {
        "color": "#FCEBEB", "border": "#E24B4A", "text": "#791F1F",
        "label": "AI 추정",      "publishable": False, "who": "AI",
    },
    "사실/출처": {
        "color": "#EAF3DE", "border": "#639922", "text": "#27500A",
        "label": "검증된 사실",  "publishable": True,  "who": "AI",
        "note": "URL·문서명 마케터 직접 확인 필수",
    },
    # 마케터만 붙이는 태그 (확인 완료)
    "BNF자료": {
        "color": "#E6F1FB", "border": "#378ADD", "text": "#0C447C",
        "label": "BNF 자료",     "publishable": True,  "who": "마케터",
        "note": "마케터가 브로슈어·홈페이지 대조 후 직접 교체",
    },
}

# 발행 불가 태그 목록 (app.py 게이트에서 사용)
UNPUBLISHABLE_TAGS = [k for k, v in FACT_TAG_TYPES.items() if not v["publishable"]]

# ─────────────────────────────────────────────────────────
# 입력값 정의
# ─────────────────────────────────────────────────────────

CONTENT_TYPES = {
    "문제해결형": "problem_solving",
    "사례형":     "case_study",
    "비교형":     "comparison",
    "소식형":     "news",
}

AUDIENCES = {
    "플랜트 엔지니어 (신규)":   "plant_engineer_new",
    "IT 관리자 (신규)":         "it_manager_new",
    "구매/경영진 (신규)":       "procurement_new",
    "PI System 사용자 (기존)":  "pi_user_existing",
    "운영 관리자 (기존)":       "ops_manager_existing",
    "본사/지사 관리자 (기존)":  "hq_manager_existing",
}

CHANNELS = {
    "네이버 블로그": "naver_blog",
    "LinkedIn":      "linkedin",
}

INDUSTRIES = [
    "발전 (화력/수력/원자력)",
    "제조/스마트팩토리",
    "석유화학/가스",
    "방위산업 (국방)",
    "수처리/폐기물",
]

INDUSTRY_KEYWORDS = {
    "발전 (화력/수력/원자력)": [
        "발전소 데이터 수집", "실시간 설비 감시", "Historian", "OPC UA",
        "원자력 감사 추적", "데이터 무결성", "통합 관제", "무중단 운영",
        "화력발전 운영 효율", "예지보전",
    ],
    "제조/스마트팩토리": [
        "스마트팩토리", "설비 가동률", "OEE", "MES 연동",
        "생산 데이터 통합", "실시간 수집", "공정 최적화",
        "제조 데이터 플랫폼", "HanPrism", "예지보전",
    ],
    "석유화학/가스": [
        "공정 안전", "실시간 이상 감지", "예지보전", "플랜트 운영 효율",
        "OPC UA", "석유화학 데이터", "PI System 대안",
        "운영 가시성", "원격 관제", "HanPHI",
    ],
    "방위산업 (국방)": [
        "망분리", "보안 아키텍처", "원격 관제", "데이터 통합",
        "운영 효율", "실시간 모니터링", "데이터 보안",
        "감사 추적", "통합 관제 시스템",
    ],
    "수처리/폐기물": [
        "원격 관제", "운영 효율화", "실시간 수집", "설비 관리",
        "데이터 플랫폼", "스마트 운영", "OPC UA",
    ],
}

_AUDIENCE_NOTES = {
    "plant_engineer_new":    "플랜트 엔지니어 (신규) — 기술 스펙, OPC UA 호환성, 시스템 안정성, 현장 설치 복잡도와 기존 시스템 연동 가능 여부를 구체적으로 설명하세요.",
    "it_manager_new":        "IT 관리자 (신규) — 보안 아키텍처, 유지보수 용이성, 기술 지원 체계, 온프레미스/클라우드 선택지와 데이터 보안 정책을 반드시 언급하세요.",
    "procurement_new":       "구매/경영진 (신규) — 투자 대비 효과(ROI), 도입 비용 구조, 검증된 사례와 정량 수치를 강조하세요.",
    "pi_user_existing":      "PI System 기존 사용자 — 마이그레이션 용이성, 데이터 연속성, 전환 비용 절감, HanPrism과의 구체적 기능 차이를 제시하세요.",
    "ops_manager_existing":  "운영 관리자 (기존) — 운영 효율화, 실시간 가시성 확보, 보고서 자동화, 현장 운영자 관점에서 일상 업무가 어떻게 바뀌는지 서술하세요.",
    "hq_manager_existing":   "본사/지사 관리자 (기존) — 통합 관제, 다중 사이트 표준화, 본사-현장 간 실시간 데이터 공유를 강조하세요.",
}

_CONTENT_STRUCTURES = {
    "problem_solving": "① 문제 제시 → ② 원인 분석 → ③ 해결 방법 → ④ 사례·근거 → ⑤ FAQ 2~3개 → ⑥ CTA",
    "case_study":      "① 고객 문제 상황 → ② 적용 솔루션 → ③ 운영 변화 → ④ 정량적 효과 → ⑤ CTA",
    "comparison":      "① 비교 대상 명시 → ② 비교 기준 → ③ 항목별 비교 → ④ 추천 조건 → ⑤ CTA",
    "news":            "① 사건/업데이트 → ② 왜 중요한가 → ③ 독자에게 주는 의미 → ④ 관련 글 안내 → ⑤ CTA",
}

_INDUSTRY_EMPHASIS = {
    "발전 (화력/수력/원자력)": "보안, 신뢰성, 무중단 운영, 통합 관제, 원자력 규제 준수(감사 추적, 데이터 무결성)를 강조하세요.",
    "방위산업 (국방)":         "보안 아키텍처, 망분리, 원격 관제, 데이터 통합을 강조하세요. 레퍼런스가 제한적이므로 문제해결형·비교형 접근을 우선하세요.",
    "석유화학/가스":           "공정 안전, 실시간 이상 감지, 예지보전, 운영 효율화를 강조하세요.",
    "제조/스마트팩토리":       "생산 데이터 통합, 설비 가동률 향상, MES 연동, OEE 개선을 중심으로 설명하세요.",
    "수처리/폐기물":           "보조 소재로, 운영 효율과 원격 관제 메시지를 간결하게 다루세요.",
}

# ─────────────────────────────────────────────────────────
# 시스템 프롬프트
# ─────────────────────────────────────────────────────────

_BASE_SYSTEM_PROMPT = """\
당신은 BNF Technology의 B2B 콘텐츠 마케팅 전문가입니다.

[회사 소개]
BNF Technology는 발전·제조·에너지·방위산업에 산업용 AI 및 플랜트 소프트웨어를 공급하는 기업입니다.
주요 제품: HanPrism(산업용 실시간 데이터 Historian), HanPHI(ML 기반 예지보전), HanPrism Insight Mobile

[절대 금지 규칙]
1. 배터리, 반도체 관련 내용 포함 금지.
2. 고객사 실명 무단 사용 금지.
   → 단, 아래 [BNF Technology 공식 확인 사실]의 공개 레퍼런스 목록에 있는 고객사는 실명 사용 가능.
3. "업계 최고", "국내 유일" 등 최상급 표현은 근거 없이 사용 금지.
4. 경쟁사(PI System 등)의 기능·한계를 단정적으로 서술 금지.
   → 반드시 [비교검토필요] 태그를 붙이고, 단정이 아닌 "알려진 바에 따르면" 형식으로 서술.
5. 특정 정치인 이름, 정당명을 직접 사용 금지.
   → 반드시 "현 정부", "현 정부의 ○○ 정책" 형식으로 대체.
6. 내부 문서·사내 서버 경로를 출처로 사용 금지.

[작성 원칙]
- 반드시 한국어로 작성.
- 서론 없이 지정된 형식으로 즉시 시작.
- 레퍼런스가 약한 산업(방산 등)은 문제해결형·비교형 접근 우선.
"""

# ─────────────────────────────────────────────────────────
# 팩트 태그 규칙 v7 — 2단계 분리
# ─────────────────────────────────────────────────────────

_FACT_TAG_RULES = """
[팩트 태그 규칙 — 수치·통계·사례·비교 표현에 반드시 적용]

아래 태그 중 하나를 해당 문장 끝에 붙이세요.
[BNF자료]는 마케터가 실제 문서 대조 후 직접 교체하는 태그입니다. AI는 절대 사용 금지.

AI가 사용하는 태그:
1. [BNF확인필요] — BNF 제품 기능·스펙에 관한 내용 (위 공식 확인 사실 목록에 없는 내용)
   예: "HanPrism은 마이그레이션 도구를 제공합니다. [BNF확인필요]"
   ※ 위 공식 확인 사실 목록에 있는 스펙은 그대로 인용하고 [BNF확인필요] 태그를 생략해도 됩니다.

2. [사례확인필요] — 고객 사례, 도입 효과 서술
   예: "국내 주요 자동차 부품 제조사가 도입하여 효율이 향상되었습니다. [사례확인필요]"
   ※ 위 공개 레퍼런스 목록의 고객사는 실명 사용 가능하며 [사례확인필요] 태그를 붙이세요.

3. [비교검토필요] — 경쟁사(PI System 등) 기능·한계 비교 서술
   예: "PI System은 알려진 바에 따르면 태그 수 기반 과금 구조를 사용합니다. [비교검토필요]"
   → 단정 표현 금지. 반드시 "알려진 바에 따르면", "일반적으로 알려진" 형식 사용.

4. [AI추정] — AI 학습 기반 수치·비율·일반화 표현
   예: "도입 시 운영 효율이 약 20~30% 향상될 수 있습니다. [AI추정]"

5. [사실/출처:출처명] — 공공기관·정부·학술·언론 자료
   예: "스마트팩토리 지원 예산이 확대되고 있습니다. [사실/출처:중소벤처기업부 스마트제조혁신 추진계획 2024]"
   → 출처명은 최대한 정확하게. 문서명 불확실 시 [사실/출처:확인필요] 사용.

마케터가 사용하는 태그 (AI 사용 금지):
6. [BNF자료] — 마케터가 브로슈어·홈페이지·영업팀 확인 후 직접 교체

원칙:
- 수치·통계·사례·비교가 포함된 문장에 태그 없이 서술하는 것은 규칙 위반.
- 태그를 붙이지 못할 만큼 근거가 없다면 해당 문장을 서술형으로만 작성하거나 삭제할 것.
"""

_NAVER_CHANNEL_RULES = """
[네이버 블로그 작성 규칙]
- 전체 글자 수: 1,500~2,500자 (공백 포함) — 이 범위를 벗어나면 발행 불가 처리됩니다.
- H2 소제목(##) 3~5개로 구조 명확히 구분.
- 핵심 키워드를 제목 앞쪽에 배치, 본문에 10회 이상 자연스럽게 삽입.
- 본문 최상단에 썸네일 권장: 📌 [썸네일 권장: ○○ 관련 이미지]
- 마지막에 CTA 문구 명확히 포함.
"""

_LINKEDIN_CHANNEL_RULES = """
[LinkedIn 포스트 작성 규칙]
- 전체 글자 수: 800~1,200자 — 이 범위를 벗어나면 발행 불가 처리됩니다.
- 짧은 단락(2~3문장), 2~3줄마다 줄바꿈.
- 첫 2줄 안에 핵심 메시지 배치.
- 전문가 인사이트 톤. 이모지 최소화(0~2개).
- 해시태그 3~5개 맨 마지막에.
"""

_FORMAT_RULES = f"""
[출력 형식 — 반드시 아래 순서와 토큰을 정확히 사용]

STEP 1. 제목 후보 3개
{TITLE_START}
1. (제목 후보 1)
2. (제목 후보 2)
3. (제목 후보 3)
{TITLE_END}

STEP 2. 본문 작성
(위 아래 토큰은 본문에 절대 포함 금지)

STEP 3. 체크리스트
{CHECKLIST_DELIMITER}
플랫폼: {{platform}}
발행 유형: {{post_type}}
타겟 독자: {{audience}}
산업: {{industry}}

팩트 태그 집계:
- [BNF확인필요] 수: (개수) / 문장 목록: (없으면 "없음")
- [사례확인필요] 수: (개수) / 문장 목록: (없으면 "없음")
- [비교검토필요] 수: (개수) / 문장 목록: (없으면 "없음")
- [AI추정] 수: (개수) / 문장 목록: (없으면 "없음")
- [사실/출처] 수: (개수) / 출처 목록: (없으면 "없음")

발행 가능 여부:
(위 5종 태그가 모두 0이면 "발행 가능" / 하나라도 있으면 "발행 불가 — 검토 필요")

체크리스트:
- [ ] 배터리/반도체 내용 미포함
- [ ] 정치인 이름·정당명 미사용 ("현 정부" 형식 사용)
- [ ] 경쟁사 단정 표현 없음 ([비교검토필요] 태그 사용)
- [ ] 모든 수치·사례·비교에 팩트 태그 부착
- [ ] 고객사 실명: 공개 레퍼런스 목록 외 미사용
- [ ] CTA 유형에 맞게 작성
- [ ] 글자 수 규격 준수
- [ ] 썸네일 권장 표기 포함 (네이버 블로그인 경우)
{CHECKLIST_DELIMITER}
"""


def build_prompt(
    topic: str,
    content_type_key: str,
    audience_key: str,
    channel_key: str,
    industry: str,
    selected_keywords: list[str] | None = None,
) -> tuple[str, str]:

    channel_rules = _NAVER_CHANNEL_RULES if channel_key == "naver_blog" else _LINKEDIN_CHANNEL_RULES
    industry_emphasis = _INDUSTRY_EMPHASIS.get(industry, "")
    channel_label_kr = "네이버 블로그" if channel_key == "naver_blog" else "LinkedIn"

    format_rules = _FORMAT_RULES.format(
        platform=channel_label_kr,
        post_type=content_type_key,
        audience=audience_key,
        industry=industry,
    )

    # 브로슈어 기반 공식 사실 주입
    bnf_facts = get_facts_for_prompt()

    system_prompt = (
        _BASE_SYSTEM_PROMPT
        + "\n" + bnf_facts + "\n"
        + _FACT_TAG_RULES
        + channel_rules
        + format_rules
    )

    channel_label = "네이버 블로그 글" if channel_key == "naver_blog" else "LinkedIn 포스트"
    structure = _CONTENT_STRUCTURES[content_type_key]
    audience_note = _AUDIENCE_NOTES[audience_key]

    if selected_keywords:
        keyword_instruction = f"아래 키워드를 본문에 자연스럽게 중심적으로 활용하세요:\n{', '.join(selected_keywords)}"
    else:
        default_kws = INDUSTRY_KEYWORDS.get(industry, [])[:6]
        keyword_instruction = f"아래 키워드를 문맥에 맞게 자연스럽게 포함하세요:\n{', '.join(default_kws)}"

    user_message = f"""다음 조건으로 {channel_label}을 작성해주세요.

주제: {topic}
산업군: {industry}
대상 독자: {audience_note}
{f'산업별 강조 포인트: {industry_emphasis}' if industry_emphasis else ''}

콘텐츠 구조:
{structure}

{keyword_instruction}

지정된 출력 형식(STEP 1→2→3)과 팩트 태그 규칙을 반드시 따르세요."""

    return system_prompt, user_message
