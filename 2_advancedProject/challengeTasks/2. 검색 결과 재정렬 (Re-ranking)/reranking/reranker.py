"""기존 pgvector 후보를 Cross-Encoder로 다시 정렬한다."""

from __future__ import annotations

import inspect
import math
from collections.abc import Mapping, Sequence
from typing import Any


DEFAULT_MODEL_NAME = "BAAI/bge-reranker-v2-m3"


def _positive_int(name: str, value: Any) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ValueError(f"{name}는 1 이상의 정수여야 합니다.")
    return value


def _validate_query(query: Any) -> str:
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query는 비어 있지 않은 문자열이어야 합니다.")
    return query.strip()


class CrossEncoderReranker:
    """질문·청크 쌍의 관련성을 계산해 안정적으로 재정렬한다.

    모델은 첫 ``load()`` 또는 첫 비어 있지 않은 ``rerank()`` 호출 때만 적재한다.
    모델 오류를 기존 검색 순위로 숨기는 폼백은 의도적으로 제공하지 않는다.
    """

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL_NAME,
        *,
        revision: str | None = None,
        device: str | None = None,
        batch_size: int = 16,
        max_length: int = 512,
        model: Any = None,
    ) -> None:
        if not isinstance(model_name, str) or not model_name.strip():
            raise ValueError("model_name은 비어 있지 않은 문자열이어야 합니다.")
        self.model_name = model_name.strip()
        self.revision = revision
        self.device = device
        self.batch_size = _positive_int("batch_size", batch_size)
        self.max_length = _positive_int("max_length", max_length)
        self._model = model

    def load(self) -> "CrossEncoderReranker":
        """모델을 한 번만 적재하고 자신을 반환한다."""
        if self._model is None:
            from sentence_transformers import CrossEncoder

            kwargs: dict[str, Any] = {
                "device": self.device,
                "max_length": self.max_length,
            }
            if self.revision:
                kwargs["revision"] = self.revision
            self._model = CrossEncoder(self.model_name, **kwargs)
        return self

    @staticmethod
    def _flatten_scores(raw_scores: Any, expected: int) -> list[float]:
        if hasattr(raw_scores, "detach"):
            raw_scores = raw_scores.detach().cpu().numpy()
        if hasattr(raw_scores, "tolist"):
            raw_scores = raw_scores.tolist()
        if isinstance(raw_scores, (int, float)):
            raw_scores = [raw_scores]

        scores: list[float] = []
        for value in list(raw_scores):
            if isinstance(value, (list, tuple)):
                if len(value) != 1:
                    raise ValueError("재정렬 모델은 후볼당 하나의 점수를 반환해야 합니다.")
                value = value[0]
            score = float(value)
            if not math.isfinite(score):
                raise ValueError("재정렬 모델이 유한하지 않은 점수를 반환했습니다.")
            scores.append(score)
        if len(scores) != expected:
            raise ValueError(
                f"재정렬 점수 수({len(scores)})가 후보 수({expected})와 다릅니다."
            )
        return scores

    def rerank(
        self,
        query: str,
        candidates: Sequence[Mapping[str, Any]],
        *,
        top_k: int = 4,
    ) -> list[dict[str, Any]]:
        """원본 후보를 변경하지 않고 최대 ``top_k``개의 사본을 반환한다."""
        query = _validate_query(query)
        top_k = _positive_int("top_k", top_k)
        if not candidates:
            return []

        prepared: list[dict[str, Any]] = []
        pairs: list[list[str]] = []
        for original_rank, candidate in enumerate(candidates, 1):
            if not isinstance(candidate, Mapping):
                raise TypeError("각 검색 후보는 매핑(dict) 형태여야 합니다.")
            text = candidate.get("text") or candidate.get("chunk_text")
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"{original_rank}번 후보에 비어 있지 않은 text가 필요합니다.")
            item = dict(candidate)
            item["retrieval_rank"] = original_rank
            item["retrieval_score"] = candidate.get("score")
            prepared.append(item)
            pairs.append([query, text])

        self.load()
        raw_scores = self._model.predict(
            pairs,
            batch_size=self.batch_size,
            show_progress_bar=False,
        )
        scores = self._flatten_scores(raw_scores, len(prepared))
        for item, score in zip(prepared, scores):
            item["rerank_score"] = score

        prepared.sort(
            key=lambda item: (
                -item["rerank_score"],
                item["retrieval_rank"],
                str(item.get("chunk_id") or ""),
            )
        )
        selected = prepared[:top_k]
        for rank, item in enumerate(selected, 1):
            item["rank"] = rank
        return selected

    def metadata(self) -> dict[str, Any]:
        """실행 결과에 함께 저장할 실제 모델·장치 정보를 반환한다."""
        config = getattr(self._model, "config", None)
        if config is None:
            config = getattr(getattr(self._model, "model", None), "config", None)
        resolved_revision = self.revision or getattr(config, "_commit_hash", None)
        resolved_device = self.device or getattr(self._model, "device", None)
        return {
            "reranker_model": self.model_name,
            "reranker_revision": resolved_revision or "unresolved",
            "reranker_device": str(resolved_device) if resolved_device is not None else "not_loaded",
            "reranker_batch_size": self.batch_size,
            "reranker_max_length": self.max_length,
        }


class SearchDBReranker:
    """pgvector·기사/브리핑 결합 검색기를 현재 호출 계약 그대로 재정렬한다."""

    def __init__(
        self,
        search_backend: Any,
        reranker: CrossEncoderReranker,
        *,
        candidate_k: int = 100,
    ) -> None:
        search_db = getattr(search_backend, "search_db", None)
        search = getattr(search_backend, "search", None)
        self._search_db = search_db or search or search_backend
        if not callable(self._search_db):
            raise TypeError(
                "search_backend는 search_db/search 메서드나 호출 가능한 객체여야 합니다."
            )
        parameters = tuple(inspect.signature(self._search_db).parameters)
        self._query_only = search_db is None and parameters == ("query",)
        self._keyword_article_ids = (
            search_db is None
            and "keyword_article_ids" in parameters
            and "article_ids" not in parameters
        )
        self.reranker = reranker
        self.candidate_k = _positive_int("candidate_k", candidate_k)

    def search(
        self,
        query: str,
        article_ids: Sequence[str] | None = None,
        top_k: int = 4,
        min_score: float = 0.2,
    ) -> list[dict[str, Any]]:
        """현재 서비스의 ``search`` 호출 계약을 유지한다."""
        return self.search_db(query, article_ids, top_k, min_score)

    def search_db(
        self,
        query: str,
        article_ids: Sequence[str] | None = None,
        top_k: int = 4,
        min_score: float = 0.2,
    ) -> list[dict[str, Any]]:
        query = _validate_query(query)
        top_k = _positive_int("top_k", top_k)
        if self._query_only:
            # 기사·브리핑 후보를 자체 설정으로 조합하는 구버전 결합 검색기.
            candidates = self._search_db(query)
        elif self._keyword_article_ids:
            # 최신 EvidenceSearchManager는 키워드 검색 대상 기사만 외부에서 받는다.
            # top_k/min_score는 이 검색기의 자체 설정을 사용하므로 지원하지 않는 인자를 넘기지 않는다.
            candidates = self._search_db(
                query=query,
                keyword_article_ids=article_ids,
            )
        else:
            if self.candidate_k < top_k:
                raise ValueError("candidate_k는 top_k보다 크거나 같아야 합니다.")
            candidates = self._search_db(
                query=query,
                article_ids=article_ids,
                top_k=self.candidate_k,
                min_score=min_score,
            )
        return self.reranker.rerank(query, candidates, top_k=top_k)
