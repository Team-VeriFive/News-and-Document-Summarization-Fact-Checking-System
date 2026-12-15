# 공통 데이터 클래스(Article) 정의 (노트북 CELL 2)
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
from dataclasses import dataclass, field
from typing import Optional

# 기사 한 건을 담는 공통 데이터 형식 (수집 → 정제 → 검증 단계가 같은 객체를 주고받음)
@dataclass
class Article:
    url: Optional[str] = None                     # 기사 주소(네이버 기사 URL)
    title: Optional[str] = None                   # 기사 제목
    raw_body: str = ""                            # 정제 전 본문
    body: str = ""                                # 정제 후 본문
    published_at: Optional[str] = None            # 발행 일시
    press: Optional[str] = None                   # 언론사명
    doc_type: str = "news"
    clean_log: list = field(default_factory=list) # 정제 로그
    warnings: list = field(default_factory=list)  # 경고 목록
