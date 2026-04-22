# BNF Technology 콘텐츠 생성기 — CLAUDE.md v7

## 파일 구조
```
bnf-content-generator/
├── CLAUDE.md          ← 이 파일
├── app.py             ← Streamlit UI / 상태관리
├── prompts.py         ← 프롬프트 상수·빌더
├── bnf_facts.py       ← 브로슈어 기반 공식 스펙 풀 (신규)
├── storage.py         ← JSON 파일 기반 영구 히스토리
├── requirements.txt
├── data/
│   ├── history.json         ← 개인 히스토리
│   └── shared_history.json  ← 팀 공유 히스토리 (장기)
└── .streamlit/secrets.toml  ← ANTHROPIC_API_KEY
```

---

## 핵심 아키텍처

### 팩트 태그 2단계 분리 원칙
```
AI가 붙이는 태그 (검토 요청):
  [BNF확인필요]  — 제품 기능·스펙 → 브로슈어·홈페이지 대조 필요
  [사례확인필요] — 고객 사례 → 영업팀·고객사 승인 확인 필요
  [비교검토필요] — 경쟁사 비교 → 기술팀 확인 + 단정 표현 수정 필요
  [AI추정]       — AI 생성 수치 → 수정 또는 삭제 필요
  [사실/출처:○○] — 외부 통계 → URL 직접 확인 필수

마케터만 붙이는 태그 (확인 완료):
  [BNF자료]      — 브로슈어·홈페이지·영업팀 대조 완료 후 직접 교체
```

### 발행 게이트 조건 (모두 충족해야 다운로드 활성화)
1. UNPUBLISHABLE_TAGS 5종이 모두 0건
2. 글자 수 범위 내 (네이버: 1,500~2,500 / LinkedIn: 800~1,200)

### 검토 상태 흐름
```
draft → in_review → approved → published
```
- `update_record()` 호출로 상태 변경
- 히스토리 목록에서 상태 필터링 가능

### bnf_facts.py 관리 원칙
- 브로슈어(KOR2026) 또는 bnftech.com 공개 정보만 등록
- 내부 문서·미공개 자료 등록 금지
- 고객사명은 브로슈어에 공개된 것만 등록
- 수정 시 출처·확인일 병기

---

## 절대 금지 규칙

1. INDUSTRIES에 배터리·반도체 추가 금지
2. CHECKLIST_DELIMITER / TITLE_START / TITLE_END 변경 금지
3. UNPUBLISHABLE_TAGS 목록에서 항목 임의 제거 금지
4. prompts.py에서 `[BNF자료]` 태그를 AI 사용 가능 태그로 복구 금지
5. bnf_facts.py에 미확인 내부 자료 등록 금지

---

## 코드 수정 체크리스트
- [ ] UNPUBLISHABLE_TAGS가 prompts.py와 app.py 간 동기화되어 있는가?
- [ ] is_publishable()이 글자 수 조건을 포함하는가?
- [ ] render_fact_tagged_body()가 6종 태그를 모두 처리하는가?
- [ ] update_record()가 review_status·tag_counts·body를 올바르게 갱신하는가?
- [ ] bnf_facts.py의 get_facts_for_prompt()가 시스템 프롬프트에 주입되는가?

## 실행
```bash
streamlit run app.py
```

## .gitignore 추가 권장
```
.streamlit/secrets.toml
data/
__pycache__/
```
