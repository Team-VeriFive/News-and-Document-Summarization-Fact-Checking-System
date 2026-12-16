"""수집 계층: 네이버 검색, 본문 추출, 정제, 검증.

밖에는 수집처 NaverNewsSource만 공개한다. 검색 API·HTML 파싱·정제 규칙은 내부 구현이다.
"""
from .naver_source import NaverNewsSource

__all__ = ["NaverNewsSource"]
