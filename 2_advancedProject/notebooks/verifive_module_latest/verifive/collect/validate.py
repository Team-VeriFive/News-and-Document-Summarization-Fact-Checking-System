# CELL 7. 정제 결과 검증 (데이터 정제·검증 함수 중 검증 부분)
# 처리 흐름 ②-4: 정제 결과 검증 → 채택 심사 (CELL 8에서 validate_record_object 호출)
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
from typing import Any

from ..article import Article
from .config import KOREA_MIN_BODY_CHARS

# 비어 있으면 검증 오류로 처리하는 필수 필드
REQUIRED_TEXT_FIELDS = ("title", "body")

def validate_record_object(art: Article) -> dict[str, Any]:
    """필수 필드 누락 검사. 뉴스 외 문서(gov_briefing)는 본문 최소 글자수도 검사한다."""
    errors = []
    missing = [f for f in REQUIRED_TEXT_FIELDS if not (getattr(art, f) or "").strip()]
    if missing:
        errors.append("필수 값 누락: " + ", ".join(missing))
    elif art.doc_type != "news" and len(art.body.strip()) < KOREA_MIN_BODY_CHARS:
        errors.append(f"본문이 너무 짧음({len(art.body.strip())}자 < {KOREA_MIN_BODY_CHARS}자)")
    return {"errors": errors}
