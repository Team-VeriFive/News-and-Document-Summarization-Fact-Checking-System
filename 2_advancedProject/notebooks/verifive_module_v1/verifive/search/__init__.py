"""검색 계층: 벡터, 키워드, 하이브리드 검색. 세 검색기 모두 interfaces.Searcher를 따른다.

서비스(app.py)에는 아직 벡터 검색만 연결한다. 키워드·하이브리드 연결은 나중에 정한다.
"""
from .hybrid import HybridSearchManager
from .keyword import KeywordSearchManager
from .vector import VectorSearchManager

__all__ = ["VectorSearchManager", "KeywordSearchManager", "HybridSearchManager"]
