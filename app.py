"""
BNF Technology 콘텐츠 생성기 — app.py v7

[팩트체크]
- 태그 2단계 분리: AI → [BNF확인필요][사례확인필요][비교검토필요][AI추정]
  마케터만 → [BNF자료] (복사용 텍스트에서 직접 교체)
- 외부 출처 [사실/출처:확인필요] 패턴 감지 시 별도 경고
- 5종 발행 불가 태그 + 글자 수 초과 → 발행 게이트 차단

[콘텐츠 품질]
- 정치인 이름·정당명 감지 경고 (생성 전 주제 텍스트 스캔)
- [비교검토필요] 태그 별도 강조 (경쟁사 비교 검토 요청)

[발행 프로세스]
- 검토 상태 관리: draft → in_review → approved → published
- 검토자 메모 입력 기능
- 발행 후 URL 기록 기능

[브로슈어 스펙 풀]
- bnf_facts.py 기반 공식 스펙이 프롬프트에 주입됨
- 미리보기에서 태그 유형별 색상 배지 표시

[장기 준비]
- 팀 공유 히스토리 구조 (shared_history.json) 준비
"""

import datetime
import re

import anthropic
import streamlit as st

from prompts import (
    AUDIENCES,
    CHANNELS,
    CHECKLIST_DELIMITER,
    CONTENT_TYPES,
    FACT_TAG_TYPES,
    INDUSTRIES,
    INDUSTRY_KEYWORDS,
    TITLE_END,
    TITLE_START,
    UNPUBLISHABLE_TAGS,
    build_prompt,
)
from storage import (
    REVIEW_STATUS_LABELS,
    add_record,
    delete_record,
    find_similar_topics,
    get_monthly_stats,
    load_history,
    save_history,
    update_record,
)

# ─────────────────────────────────────────────────────────
# 페이지 설정
# ─────────────────────────────────────────────────────────

st.set_page_config(page_title="BNF 콘텐츠 생성기", page_icon="🏭", layout="wide")

# ─────────────────────────────────────────────────────────
# API 클라이언트
# ─────────────────────────────────────────────────────────

try:
    client = anthropic.Anthropic(api_key=st.secrets["ANTHROPIC_API_KEY"])
except Exception:
    st.error("API 키 미설정. `.streamlit/secrets.toml`에 `ANTHROPIC_API_KEY`를 입력하세요.")
    st.stop()

# ─────────────────────────────────────────────────────────
# Session State
# ─────────────────────────────────────────────────────────

for k, v in {"result": None, "generating": False, "prev_industry": None}.items():
    if k not in st.session_state:
        st.session_state[k] = v

# ─────────────────────────────────────────────────────────
# 유틸 함수
# ─────────────────────────────────────────────────────────

def parse_titles(text: str) -> list[str]:
    pat = re.escape(TITLE_START) + r"(.*?)" + re.escape(TITLE_END)
    m = re.search(pat, text, re.DOTALL)
    if not m:
        return []
    return [
        re.match(r"^\d+\.\s*(.+)", l.strip()).group(1).strip()
        for l in m.group(1).strip().splitlines()
        if re.match(r"^\d+\.\s*(.+)", l.strip())
    ]


def split_body_checklist(full_text: str) -> tuple[str, str]:
    parts = full_text.split(CHECKLIST_DELIMITER)
    if len(parts) >= 3:
        return parts[0].strip(), parts[1].strip()
    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip()
    return full_text.strip(), ""


def strip_title_block(text: str) -> str:
    pat = re.escape(TITLE_START) + r".*?" + re.escape(TITLE_END)
    return re.sub(pat, "", text, flags=re.DOTALL).strip()


def count_fact_tags(text: str) -> dict[str, int]:
    patterns = {
        # v8: [BNF확인필요:확인처] 형식도 포함
        "BNF확인필요":  r"\[BNF확인필요(?::[^\]]+)?\]",
        "사례확인필요": r"\[사례확인필요\]",
        "비교검토필요": r"\[비교검토필요\]",
        "AI추정":       r"\[AI추정\]",
        "사실/출처":    r"\[사실/출처:[^\]]+\]",
        "BNF자료":      r"\[BNF자료\]",
    }
    return {k: len(re.findall(p, text)) for k, p in patterns.items()}


def has_unverified_source(text: str) -> bool:
    """[사실/출처:확인필요] 패턴 감지 — 출처 불명 외부 자료"""
    return bool(re.search(r"\[사실/출처:확인필요\]", text))


def is_publishable(tag_counts: dict[str, int], char_count: int, ch_key: str, body_text: str = "") -> tuple[bool, list[str]]:
    """발행 가능 여부 + 사유 목록 반환"""
    reasons = []
    # 발행 불가 태그 체크
    for tag in UNPUBLISHABLE_TAGS:
        if tag_counts.get(tag, 0) > 0:
            reasons.append(f"`[{tag}]` {tag_counts[tag]}건")
    # v8 버그 수정: [사실/출처:확인필요] 패턴 별도 차단
    if body_text and has_unverified_source(body_text):
        cnt = len(re.findall(r"\[사실/출처:확인필요\]", body_text))
        reasons.append(f"`[사실/출처:확인필요]` {cnt}건 — 출처명을 정확히 입력하거나 해당 문장을 삭제하세요")
    # 글자 수 게이트
    mn, mx = (1500, 2500) if ch_key == "naver_blog" else (800, 1200)
    if not (mn <= char_count <= mx):
        reasons.append(f"글자 수 {char_count:,}자 (목표 {mn:,}~{mx:,}자)")
    return len(reasons) == 0, reasons


def render_fact_tagged_body(text: str) -> str:
    cfg = FACT_TAG_TYPES

    def replace(m: re.Match) -> str:
        raw = m.group(0)
        for key in cfg:
            if raw.startswith(f"[{key}"):
                c = cfg[key]
                detail_m = re.search(r":([^\]]+)", raw)
                detail = f": {detail_m.group(1)}" if detail_m else ""
                return (
                    f'<span style="background:{c["color"]};color:{c["text"]};'
                    f'border:1px solid {c["border"]};padding:1px 6px;'
                    f'border-radius:4px;font-size:0.85em;font-weight:500;'
                    f'white-space:nowrap;margin-left:3px;">'
                    f'{c["label"]}{detail}</span>'
                )
        return raw

    combined = (
        r"(\[BNF확인필요\]|\[사례확인필요\]|\[비교검토필요\]|\[AI추정\]"
        r"|\[사실/출처:[^\]]+\]|\[BNF자료\])"
    )
    return re.sub(combined, replace, text)


def make_download_text(r: dict) -> str:
    lines = [
        "# BNF 콘텐츠 생성 결과",
        f"생성일시: {r.get('timestamp','')} | 검토 상태: {REVIEW_STATUS_LABELS.get(r.get('review_status','draft'), '')}",
        f"채널: {r.get('channel','')} | 유형: {r.get('content_type','')} | 독자: {r.get('audience','')} | 산업: {r.get('industry','')}",
        "",
        "## 선택된 제목",
        r.get("selected_title") or "(선택 없음)",
        "",
        "## 본문",
        r.get("body", ""),
        "",
    ]
    if r.get("checklist"):
        lines += ["## 체크리스트", r["checklist"], ""]
    if r.get("review_memo"):
        lines += ["## 검토자 메모", r["review_memo"], ""]
    if r.get("published_url"):
        lines += ["## 발행 URL", r["published_url"]]
    return "\n".join(lines)


def assemble_copy_text(r: dict) -> str:
    title = r.get("selected_title", "").strip()
    body = r.get("body", "").strip()
    return f"{title}\n\n{body}" if title else body


# ─────────────────────────────────────────────────────────
# 탭 구성
# ─────────────────────────────────────────────────────────

tab_gen, tab_hist, tab_stats = st.tabs(["✏️ 콘텐츠 생성", "🕓 히스토리", "📊 월간 현황"])

# ══════════════════════════════════════════════════════════
# TAB 1: 콘텐츠 생성
# ══════════════════════════════════════════════════════════

with tab_gen:
    st.markdown("### 🏭 BNF Technology 콘텐츠 생성기")
    st.caption("산업군·독자·유형·키워드를 설정하면 네이버 블로그 / LinkedIn 포스팅을 즉시 생성합니다.")

    with st.sidebar:
        st.header("📋 콘텐츠 설정")
        is_gen = st.session_state.generating

        topic = st.text_area("✏️ 주제 입력",
            placeholder="예: 화력발전소 데이터 수집 시스템 노후화로 인한 운영 비효율 문제",
            height=110, disabled=is_gen)
        st.divider()

        channel     = st.selectbox("📢 채널", list(CHANNELS.keys()), disabled=is_gen,
                                   help="네이버 블로그: 1,500~2,500자 / LinkedIn: 800~1,200자")
        content_type = st.selectbox("📄 콘텐츠 유형", list(CONTENT_TYPES.keys()), disabled=is_gen)
        audience    = st.selectbox("👤 대상 독자", list(AUDIENCES.keys()), disabled=is_gen)
        industry    = st.selectbox("🏭 산업군", INDUSTRIES, disabled=is_gen,
                                   help="우선순위: 발전 > 제조 > 석유화학 > 방위산업 > 수처리")

        # 산업 변경 → 키워드 state 초기화
        if st.session_state.prev_industry != industry:
            prev = st.session_state.prev_industry
            if prev:
                for kw in INDUSTRY_KEYWORDS.get(prev, []):
                    st.session_state.pop(f"kw_{prev}_{kw}", None)
            st.session_state.prev_industry = industry

        st.divider()
        st.markdown("**🔑 키워드 선택**")
        suggested = INDUSTRY_KEYWORDS.get(industry, [])
        selected_keywords: list[str] = []
        cols = st.columns(2)
        for i, kw in enumerate(suggested[:5]):
            if cols[i % 2].checkbox(kw, key=f"kw_{industry}_{kw}", disabled=is_gen):
                selected_keywords.append(kw)
        if len(suggested) > 5:
            with st.expander(f"키워드 더보기 ({len(suggested)-5}개)"):
                ec = st.columns(2)
                for i, kw in enumerate(suggested[5:]):
                    if ec[i % 2].checkbox(kw, key=f"kw_{industry}_{kw}", disabled=is_gen):
                        selected_keywords.append(kw)
        custom_kw = st.text_input("직접 입력 (쉼표 구분)", key="custom_kw", disabled=is_gen)
        if custom_kw.strip():
            selected_keywords.extend([k.strip() for k in custom_kw.split(",") if k.strip()])
        if selected_keywords:
            st.caption(f"선택 {len(selected_keywords)}개: {', '.join(selected_keywords)}")

        st.divider()
        gen_btn = st.button(
            "🚀 생성하기" if not is_gen else "⏳ 생성 중...",
            type="primary", use_container_width=True, disabled=is_gen)

        st.divider()
        with st.expander("📖 유형별 구조"):
            st.markdown("""
**문해형** 문제→원인→솔루션→사례→FAQ→CTA
**사례형** 고객문제→솔루션→운영변화→정량효과→CTA
**비교형** 비교대상→기준→항목비교→추천조건→CTA
**소식형** 이벤트→중요성→독자의미→관련글→CTA""")
        with st.expander("🏷️ 팩트 태그 안내"):
            st.markdown("""
**AI가 붙이는 태그 (검토 요청)**
🟡 `[BNF확인필요]` — 제품 기능·스펙, 브로슈어 대조 필요
🟡 `[사례확인필요]` — 고객 사례, 영업팀·고객사 확인 필요
🔴 `[비교검토필요]` — 경쟁사 비교, 단정 표현 금지
🔴 `[AI추정]` — AI 생성 수치, 수정 또는 삭제 필요
🟢 `[사실/출처:○○]` — 외부 통계, URL 직접 확인 필수

**마케터만 교체하는 태그**
🔵 `[BNF자료]` — 브로슈어·홈페이지 대조 완료 후 직접 교체

⛔ **검토 필요 태그가 남아있으면 다운로드가 비활성화됩니다.**""")

    # ── 생성 실행 ──────────────────────────────────────────

    BLOCKED       = ["배터리", "반도체", "battery", "semiconductor", "2차전지", "리튬"]
    # 정치인 이름 패턴 — 생성 전 주제 스캔용 (경고만, 차단 안 함)
    POLITICIAN_PATTERN = re.compile(
        r"(이재명|윤석열|한동훈|홍준표|이준석|조국|박근혜|문재인"
        r"|더불어민주당|국민의힘|정의당|개혁신당)"
    )

    if gen_btn:
        if not topic.strip():
            st.warning("⚠️ 주제를 입력해주세요.")
            st.stop()
        if len(topic.strip()) < 10:
            st.warning("⚠️ 주제를 10자 이상 입력해주세요.")
            st.stop()

        blocked_found = [kw for kw in BLOCKED if kw.lower() in topic.lower()]
        if blocked_found:
            st.error(f"🚫 금지 키워드 감지: **{', '.join(blocked_found)}**")
            st.stop()

        # 정치인명 경고 (차단 아님 — 프롬프트에서 "현 정부"로 변환 유도)
        politician_found = POLITICIAN_PATTERN.findall(topic)
        if politician_found:
            st.warning(
                f"⚠️ 주제에 정치인·정당명이 포함되어 있습니다: **{', '.join(set(politician_found))}**\n\n"
                "생성된 콘텐츠에서는 '현 정부' 형식으로 자동 대체됩니다. "
                "주제를 직접 수정하면 더 안전합니다."
            )

        similar = find_similar_topics(topic)
        if similar:
            with st.expander(f"⚠️ 유사 주제 {len(similar)}건 존재 — 확인 후 계속하세요", expanded=True):
                for s in similar:
                    st.markdown(
                        f"- **{s.get('selected_title') or s.get('topic','')}** "
                        f"({s.get('timestamp','')} / {s.get('channel','')} / "
                        f"{REVIEW_STATUS_LABELS.get(s.get('review_status','draft'), '')})"
                    )

        st.session_state.generating = True
        st.session_state.result = None

        sys_p, usr_m = build_prompt(
            topic=topic,
            content_type_key=CONTENT_TYPES[content_type],
            audience_key=AUDIENCES[audience],
            channel_key=CHANNELS[channel],
            industry=industry,
            selected_keywords=selected_keywords or None,
        )

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("채널", channel); c2.metric("유형", content_type)
        c3.metric("독자", audience.split(" ")[0]); c4.metric("산업", industry.split(" ")[0])
        st.divider()

        stream_ph = st.empty()
        full_text = ""
        try:
            with st.spinner("콘텐츠 생성 중... (팩트 태그·규칙 적용)"):
                with client.messages.stream(
                    model="claude-sonnet-4-6", max_tokens=3500,
                    system=sys_p, messages=[{"role": "user", "content": usr_m}],
                ) as stream:
                    for chunk in stream.text_stream:
                        full_text += chunk
                        stream_ph.markdown(full_text)
        except anthropic.RateLimitError:
            st.error("API 사용량 한도 초과. 잠시 후 다시 시도하세요.")
            st.session_state.generating = False; st.stop()
        except anthropic.APIError as e:
            st.error(f"API 오류: {e}")
            st.session_state.generating = False; st.stop()
        finally:
            st.session_state.generating = False

        if not full_text.strip():
            st.error("생성된 콘텐츠가 없습니다."); st.stop()

        body_raw, checklist = split_body_checklist(full_text)
        titles    = parse_titles(body_raw)
        body_clean = strip_title_block(body_raw)
        tag_counts = count_fact_tags(body_clean)
        ch_key     = CHANNELS[channel]
        char_count = len(body_clean)
        pub, reasons = is_publishable(tag_counts, char_count, ch_key, body_clean)

        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        result = {
            "timestamp": now_str, "topic": topic,
            "channel": channel, "content_type": content_type,
            "audience": audience, "industry": industry,
            "keywords": selected_keywords, "titles": titles,
            "selected_title": titles[0] if titles else "",
            "body": body_clean, "checklist": checklist,
            "tag_counts": tag_counts, "publishable": pub,
            "publish_reasons": reasons,
            "review_status": "draft", "review_memo": "", "published_url": "",
        }
        st.session_state.result = result
        _, truncated = add_record(result)
        if truncated:
            st.toast("히스토리 50건 초과 — 가장 오래된 항목이 삭제되었습니다.", icon="⚠️")

    # ── 결과 표시 ──────────────────────────────────────────

    if st.session_state.result:
        r = st.session_state.result
        st.divider()

        # 제목 선택
        st.subheader("📝 제목 선택")
        if r["titles"]:
            opts = r["titles"] + ["직접 입력"]
            sel = st.radio("", opts, label_visibility="collapsed", key="title_radio")
            if sel == "직접 입력":
                ct = st.text_input("제목 직접 입력", key="custom_title_input")
                st.session_state.result["selected_title"] = ct
            else:
                st.session_state.result["selected_title"] = sel
        else:
            st.warning("⚠️ 제목 후보 파싱 실패 — 직접 입력해주세요.")
            ct = st.text_input("제목 직접 입력", key="custom_title_fb")
            st.session_state.result["selected_title"] = ct

        if not r.get("checklist"):
            st.warning("⚠️ 체크리스트가 생성되지 않았습니다. 재생성을 권장합니다.")

        st.divider()

        # 팩트 태그 현황
        tc  = r.get("tag_counts", {})
        pub = r.get("publishable", True)
        reasons = r.get("publish_reasons", [])

        col_tags = st.columns(6)
        tag_display = [
            ("🟡 BNF확인필요",  "BNF확인필요"),
            ("🟡 사례확인필요", "사례확인필요"),
            ("🔴 비교검토필요", "비교검토필요"),
            ("🔴 AI추정",       "AI추정"),
            ("🟢 외부출처",     "사실/출처"),
            ("🔵 BNF자료",      "BNF자료"),
        ]
        for col, (label, key) in zip(col_tags, tag_display):
            cnt = tc.get(key, 0)
            is_bad = key in UNPUBLISHABLE_TAGS and cnt > 0
            col.metric(label, cnt, "수정필요" if is_bad else ("확인필요" if key == "사실/출처" and cnt > 0 else ""),
                       delta_color="inverse" if is_bad else "off")

        if not pub:
            st.error(
                "🚫 **발행 불가** — 아래 항목을 해결해야 다운로드가 활성화됩니다:\n\n"
                + "\n".join(f"  · {r}" for r in reasons)
            )
        else:
            st.success("✅ **발행 가능** — 모든 검토 항목이 해결되었습니다.")

        # 비교 검토 필요 항목 별도 강조
        if tc.get("비교검토필요", 0) > 0:
            st.info(
                f"🔍 **경쟁사 비교 표현 {tc['비교검토필요']}건** — `[비교검토필요]` 태그가 붙은 문장은 "
                "실제 PI System 기능을 영업팀·기술팀에 확인한 후 수정하거나 서술형으로 교체하세요."
            )

        st.divider()

        # 글자 수
        body_text = r["body"]
        cwsp = len(body_text)
        cnsp = len(body_text.replace(" ", ""))
        ch_key = CHANNELS[r["channel"]]
        mn, mx = (1500, 2500) if ch_key == "naver_blog" else (800, 1200)
        in_range = mn <= cwsp <= mx

        m1, m2, m3 = st.columns(3)
        m1.metric("공백 포함", f"{cwsp:,}자", f"목표 {mn:,}~{mx:,}자",
                  delta_color="normal" if in_range else "inverse")
        m2.metric("공백 제외", f"{cnsp:,}자")
        m3.metric("상태", "✅ 적정" if in_range else "⚠️ 범위 벗어남 — 발행 불가")

        st.divider()

        # 탭
        t1, t2, t3, t4 = st.tabs(["👁️ 미리보기", "📋 복사용 텍스트", "✅ 체크리스트", "📬 검토·발행 관리"])

        with t1:
            st.caption("🟡 BNF/사례 확인필요  🔴 비교/AI추정 수정필요  🟢 외부출처  🔵 BNF자료(확인완료)")
            st.markdown(render_fact_tagged_body(body_text), unsafe_allow_html=True)

        with t2:
            st.caption(
                "편집 후 '반영' 버튼을 누르면 태그가 재계산됩니다.\n"
                "🔵 `[BNF자료]` 태그는 브로슈어·홈페이지 대조 완료 후 직접 입력하세요."
            )
            edited = st.text_area("복사용 텍스트 (편집 가능)",
                                  value=assemble_copy_text(st.session_state.result),
                                  height=420, key="editable_body")
            if st.button("✅ 편집 내용 반영 + 태그 재계산", key="apply_edit"):
                # v8 버그 수정: 제목 부분 제외하고 본문만 글자수 계산
                selected_title = st.session_state.result.get("selected_title", "").strip()
                if selected_title and edited.startswith(selected_title):
                    # "제목\n\n본문" 구조에서 본문만 추출
                    body_only = edited[len(selected_title):].lstrip("\n").strip()
                else:
                    body_only = edited.strip()
                new_tc    = count_fact_tags(body_only)
                new_cwsp  = len(body_only)
                new_pub, new_reasons = is_publishable(new_tc, new_cwsp, ch_key, body_only)
                st.session_state.result.update({
                    "body": body_only, "tag_counts": new_tc,
                    "publishable": new_pub, "publish_reasons": new_reasons,
                })
                update_record(r["timestamp"], {
                    "body": body_only, "tag_counts": new_tc,
                    "publishable": new_pub, "publish_reasons": new_reasons,
                })
                st.success(f"반영 완료 — 발행 {'가능' if new_pub else '불가'}"); st.rerun()

        with t3:
            if r.get("checklist"):
                st.markdown(f"```\n{r['checklist']}\n```")
            else:
                st.info("체크리스트가 생성되지 않았습니다.")

        with t4:
            st.markdown("**📬 검토 상태 관리**")
            current_status = r.get("review_status", "draft")
            status_options = list(REVIEW_STATUS_LABELS.keys())
            new_status = st.selectbox(
                "검토 상태",
                status_options,
                index=status_options.index(current_status),
                format_func=lambda x: REVIEW_STATUS_LABELS[x],
                key="review_status_sel",
            )
            memo = st.text_area(
                "검토자 메모 (상급자 코멘트, 수정 요청 사항 등)",
                value=r.get("review_memo", ""),
                height=100, key="review_memo_input",
            )
            pub_url = st.text_input(
                "발행 URL (발행 완료 후 입력)",
                value=r.get("published_url", ""),
                placeholder="https://blog.naver.com/bnftechnology/...",
                key="pub_url_input",
            )
            if st.button("💾 검토 상태 저장", key="save_review"):
                st.session_state.result.update({
                    "review_status": new_status,
                    "review_memo": memo,
                    "published_url": pub_url,
                })
                update_record(r["timestamp"], {
                    "review_status": new_status,
                    "review_memo": memo,
                    "published_url": pub_url,
                })
                st.success(f"저장 완료 — {REVIEW_STATUS_LABELS[new_status]}")
                st.rerun()

        st.divider()

        # 다운로드 게이트
        dl  = make_download_text(st.session_state.result)
        fn  = f"BNF_{r['channel']}_{r['content_type']}_{r['timestamp'].replace(':','-').replace(' ','_')}.txt"
        if pub:
            st.download_button("⬇️ .txt 파일로 다운로드", data=dl.encode("utf-8"),
                               file_name=fn, mime="text/plain", use_container_width=True)
        else:
            st.button("⬇️ 다운로드 불가 — 발행 불가 항목을 먼저 해결하세요",
                      disabled=True, use_container_width=True)


# ══════════════════════════════════════════════════════════
# TAB 2: 히스토리
# ══════════════════════════════════════════════════════════

with tab_hist:
    st.markdown("### 🕓 생성 히스토리")
    st.caption("세션 종료 후에도 유지. 최대 50건.")

    history = load_history()
    if not history:
        st.info("아직 생성 이력이 없습니다.")
    else:
        fc1, fc2, fc3, fc4 = st.columns(4)
        f_ch  = fc1.selectbox("채널", ["전체"] + list(CHANNELS.keys()), key="f_ch")
        f_ind = fc2.selectbox("산업", ["전체"] + [i.split(" ")[0] for i in INDUSTRIES], key="f_ind")
        f_tp  = fc3.selectbox("유형", ["전체"] + list(CONTENT_TYPES.keys()), key="f_tp")
        f_st  = fc4.selectbox("상태", ["전체"] + list(REVIEW_STATUS_LABELS.keys()),
                              format_func=lambda x: "전체" if x == "전체" else REVIEW_STATUS_LABELS[x],
                              key="f_st")

        filtered = history
        if f_ch  != "전체": filtered = [h for h in filtered if h.get("channel") == f_ch]
        if f_ind != "전체": filtered = [h for h in filtered if h.get("industry","").startswith(f_ind)]
        if f_tp  != "전체": filtered = [h for h in filtered if h.get("content_type") == f_tp]
        if f_st  != "전체": filtered = [h for h in filtered if h.get("review_status","draft") == f_st]

        st.caption(f"{len(filtered)}건 / 전체 {len(history)}건")
        st.divider()

        for i, h in enumerate(filtered):
            title_d = h.get("selected_title") or (h["titles"][0] if h.get("titles") else "(제목 없음)")
            pub_icon = "✅" if h.get("publishable", True) else "⚠️"
            status_label = REVIEW_STATUS_LABELS.get(h.get("review_status","draft"), "")

            ci, cdl, cdel = st.columns([5, 1, 1])
            with ci:
                st.markdown(
                    f"{pub_icon} **{title_d}**  \n"
                    f"`{h.get('channel','')}` · `{h.get('content_type','')}` · "
                    f"`{h.get('industry','').split(' ')[0]}` · {h.get('timestamp','')} · {status_label}"
                )
                tc = h.get("tag_counts", {})
                if tc:
                    st.caption(
                        f"🟡BNF확인:{tc.get('BNF확인필요',0)} "
                        f"🟡사례:{tc.get('사례확인필요',0)} "
                        f"🔴비교:{tc.get('비교검토필요',0)} "
                        f"🔴AI:{tc.get('AI추정',0)} "
                        f"🟢출처:{tc.get('사실/출처',0)} "
                        f"🔵BNF자료:{tc.get('BNF자료',0)}"
                    )
                if h.get("published_url"):
                    st.caption(f"🔗 {h['published_url']}")
            with cdl:
                dl_t = make_download_text(h)
                fn_h = f"BNF_{h.get('channel','')}_{h.get('timestamp','').replace(':','-').replace(' ','_')}.txt"
                st.download_button("⬇️", data=dl_t.encode("utf-8"),
                                   file_name=fn_h, mime="text/plain", key=f"hdl_{i}")
            with cdel:
                if st.button("🗑️", key=f"hdel_{i}", help="삭제"):
                    if delete_record(h.get("timestamp","")):
                        st.toast("삭제 완료", icon="🗑️"); st.rerun()
            if i < len(filtered) - 1:
                st.markdown("---")


# ══════════════════════════════════════════════════════════
# TAB 3: 월간 현황
# ══════════════════════════════════════════════════════════

with tab_stats:
    this_month = datetime.datetime.now().strftime("%Y년 %m월")
    st.markdown(f"### 📊 {this_month} 발행 현황")

    stats = get_monthly_stats()
    s1, s2, s3, s4 = st.columns(4)
    s1.metric("이번 달 총 생성", f"{stats['total']}건")
    s2.metric("네이버 블로그", f"{stats['by_channel'].get('네이버 블로그', 0)}건")
    s3.metric("LinkedIn", f"{stats['by_channel'].get('LinkedIn', 0)}건")
    top_ind = max(stats["by_industry"], key=stats["by_industry"].get) if stats["by_industry"] else "-"
    s4.metric("최다 산업", top_ind)

    st.divider()
    cl, cr = st.columns(2)

    with cl:
        st.markdown("**검토 상태별**")
        if stats["by_status"]:
            for st_key, cnt in sorted(stats["by_status"].items(), key=lambda x: -x[1]):
                label = REVIEW_STATUS_LABELS.get(st_key, st_key)
                st.markdown(f"{label} — {cnt}건")
                st.progress(int(cnt / stats["total"] * 100) if stats["total"] else 0)
        else:
            st.caption("데이터 없음")

    with cr:
        st.markdown("**산업별 분포**")
        if stats["by_industry"]:
            for ind, cnt in sorted(stats["by_industry"].items(), key=lambda x: -x[1]):
                st.markdown(f"`{ind}` — {cnt}건")
                st.progress(int(cnt / stats["total"] * 100) if stats["total"] else 0)
        else:
            st.caption("데이터 없음")

    st.divider()
    st.caption("💡 발행 현황은 생성 히스토리 기준. 실제 발행 여부는 검토·발행 관리 탭에서 URL을 기록하세요.")
