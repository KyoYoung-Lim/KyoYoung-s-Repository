"""
storage.py v7

v5 대비 추가:
- review_status 필드: draft / in_review / approved / published
- review_memo: 검토자 메모
- published_url: 발행 후 URL
- update_record(): 특정 레코드 필드 업데이트
- by_status 월간 통계
- 팀 공유 shared_history.json 구조 준비 (장기 과제)
"""

import json
from datetime import datetime
from pathlib import Path

DATA_DIR = Path("data")
HISTORY_FILE = DATA_DIR / "history.json"
SHARED_HISTORY_FILE = DATA_DIR / "shared_history.json"
MAX_HISTORY = 50

REVIEW_STATUS_LABELS = {
    "draft":      "📝 초안",
    "in_review":  "🔍 검토 중",
    "approved":   "✅ 승인됨",
    "published":  "🚀 발행 완료",
}


def _ensure_dir():
    DATA_DIR.mkdir(exist_ok=True)


def load_history(shared: bool = False) -> list[dict]:
    _ensure_dir()
    file = SHARED_HISTORY_FILE if shared else HISTORY_FILE
    if not file.exists():
        return []
    try:
        with open(file, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return []


def save_history(history: list[dict], shared: bool = False):
    _ensure_dir()
    file = SHARED_HISTORY_FILE if shared else HISTORY_FILE
    with open(file, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)


def add_record(record: dict, shared: bool = False) -> tuple[list[dict], bool]:
    record.setdefault("review_status", "draft")
    record.setdefault("review_memo", "")
    record.setdefault("published_url", "")
    history = load_history(shared)
    history.insert(0, record)
    was_truncated = len(history) > MAX_HISTORY
    if was_truncated:
        history = history[:MAX_HISTORY]
    save_history(history, shared)
    return history, was_truncated


def update_record(timestamp: str, updates: dict, shared: bool = False) -> bool:
    history = load_history(shared)
    for i, h in enumerate(history):
        if h.get("timestamp") == timestamp:
            history[i].update(updates)
            save_history(history, shared)
            return True
    return False


def delete_record(timestamp: str, shared: bool = False) -> bool:
    history = load_history(shared)
    original_len = len(history)
    history = [h for h in history if h.get("timestamp") != timestamp]
    if len(history) < original_len:
        save_history(history, shared)
        return True
    return False


def find_similar_topics(topic: str, threshold: int = 15) -> list[dict]:
    history = load_history()
    similar = []
    topic_set = set(topic.replace(" ", ""))
    for item in history:
        existing_set = set(item.get("topic", "").replace(" ", ""))
        if len(topic_set & existing_set) >= threshold:
            similar.append(item)
    return similar[:3]


def get_monthly_stats() -> dict:
    history = load_history()
    this_month = datetime.now().strftime("%Y-%m")
    monthly = [h for h in history if h.get("timestamp", "").startswith(this_month)]
    by_channel: dict[str, int] = {}
    by_industry: dict[str, int] = {}
    by_type: dict[str, int] = {}
    by_status: dict[str, int] = {}
    for h in monthly:
        for key, target in [
            (h.get("channel", "기타"), by_channel),
            (h.get("industry", "기타").split(" ")[0], by_industry),
            (h.get("content_type", "기타"), by_type),
            (h.get("review_status", "draft"), by_status),
        ]:
            target[key] = target.get(key, 0) + 1
    return {
        "total": len(monthly),
        "by_channel": by_channel,
        "by_industry": by_industry,
        "by_type": by_type,
        "by_status": by_status,
    }
