"""응용 계층: 근거 수집 파이프라인, 질문 응답 서비스.

인터페이스(interfaces.py)와 공통 형식에만 의존하고, 구현 객체는 조립 파일(app.py)에서 받는다.
"""
from .answer import AnswerResult, AnswerService
from .evidence import EvidencePipeline

__all__ = ["EvidencePipeline", "AnswerService", "AnswerResult"]
