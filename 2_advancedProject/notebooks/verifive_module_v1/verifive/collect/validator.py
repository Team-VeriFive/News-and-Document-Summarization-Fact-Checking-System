"""정제 결과 검증. 노트북 CELL 7."""
from __future__ import annotations

from typing import Any

# 비어 있으면 검증 오류로 처리하는 필수 필드
REQUIRED_TEXT_FIELDS = ("title", "body")

# 뉴스 외 문서의 본문 최소 글자수 (노트북의 KOREA_MIN_BODY_CHARS. 브리핑 수집은 제외했지만 검증 규칙은 유지)
MIN_BODY_CHARS_NON_NEWS = 200


def validate_record_object(art) -> dict[str, Any]:
    """필수 필드 누락 검사. 뉴스 외 문서는 본문 최소 글자수도 검사한다. 반환: {"errors": [...]}"""
    errors = []
    missing = [f for f in REQUIRED_TEXT_FIELDS if not (getattr(art, f) or "").strip()]
    if missing:
        errors.append("필수 값 누락: " + ", ".join(missing))
    elif art.doc_type != "news" and len(art.body.strip()) < MIN_BODY_CHARS_NON_NEWS:
        errors.append(f"본문이 너무 짧음({len(art.body.strip())}자 < {MIN_BODY_CHARS_NON_NEWS}자)")
    return {"errors": errors}
