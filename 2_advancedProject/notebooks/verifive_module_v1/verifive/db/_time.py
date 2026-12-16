"""db 계층 내부용 시간대 도우미."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone


def _load_kst():
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo("Asia/Seoul")
    except Exception:
        # 시간대 데이터(tzdata)가 없는 환경(예: Windows 기본 Python)용. 한국은 1988년 이후 서머타임이 없어 결과가 같다.
        return timezone(timedelta(hours=9), "KST")


KST = _load_kst()


def parse_published_at(value):
    """기사 발행 시각 문자열 → timezone 있는 datetime. 시간대 없는 네이버 시각은 KST로 해석. 없으면 None."""
    published_at = datetime.fromisoformat(value) if value else None
    if published_at is not None and published_at.tzinfo is None:
        published_at = published_at.replace(tzinfo=KST)
    return published_at


def format_published_at(value):
    """DB timestamptz → KST "YYYY-MM-DD HH:MM:SS" 문자열. 없으면 None."""
    return value.astimezone(KST).strftime("%Y-%m-%d %H:%M:%S") if value is not None else None
