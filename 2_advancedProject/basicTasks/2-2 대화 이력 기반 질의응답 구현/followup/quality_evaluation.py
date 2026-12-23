"""후속 질문 재작성과 답변 보정의 전후를 같은 조건에서 기록한다.

검색 평가는 문항마다 고정된 후보 풀을 한 번만 준비한 뒤 원문 질문과
재작성 질문을 같은 검색기에 통과시킨다. 정답 문서 ID를 사람이 확인한
문항만 지표 계산용 JSONL에 포함하며, 실제 검색 결과가 없으면 빈 순위
목록을 그대로 저장한다.

이 모듈은 품질 개선을 자동 판정하지 않는다. 원시 결과를 만들고, 기존
search_evaluator.py와 answer_evaluator.py가 소비하는 입력을 제공한다.
"""

from __future__ import annotations

import copy
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from .answer_quality import is_insufficient_answer, normalize_rag_result
from .conversation_memory import ConversationMemory, Turn
from .query_rewriter import LLMFn, rewrite

SearchFn = Callable[[str], list[dict[str, Any]]]
SearchFactory = Callable[[dict[str, Any]], SearchFn]
REVIEWED = "human_reviewed"
VALID_LABEL_STATUSES = {"draft", "ai_prelabel", REVIEWED}
VALID_SPLITS = {"development", "holdout", "unassigned"}
_CITATION_NUMBER = re.compile(r"\[근거\s+([1-9]\d*)\]")


def _read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    rows = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_number, raw in enumerate(handle, start=1):
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number} JSON 파싱 실패: {exc}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_number} 각 줄은 JSON 객체여야 합니다")
            rows.append(row)
    return rows


def _string_list(value: Any, field: str, question_id: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(
        isinstance(item, str) and item.strip() for item in value
    ):
        raise ValueError(f"{question_id}: {field}는 비어 있지 않은 문자열 목록이어야 합니다")
    return value


def load_multiturn_cases(path: str | Path) -> list[dict[str, Any]]:
    """다중 턴 평가 문항을 읽고 라벨 상태와 이력 형식을 검증한다."""
    cases = []
    seen = set()
    for row in _read_jsonl(path):
        question_id = str(row.get("question_id", "")).strip()
        if not question_id:
            raise ValueError("question_id가 필요합니다")
        if question_id in seen:
            raise ValueError(f"중복 question_id={question_id}")
        seen.add(question_id)
        question = str(row.get("question", "")).strip()
        if not question:
            raise ValueError(f"{question_id}: question이 필요합니다")
        label_status = row.get("label_status", "draft")
        if label_status not in VALID_LABEL_STATUSES:
            raise ValueError(f"{question_id}: 알 수 없는 label_status={label_status}")
        split = row.get("split", "unassigned")
        if split not in VALID_SPLITS:
            raise ValueError(f"{question_id}: 알 수 없는 split={split}")
        history = row.get("history", [])
        if not isinstance(history, list):
            raise ValueError(f"{question_id}: history는 목록이어야 합니다")
        normalized_history = []
        for turn in history:
            if not isinstance(turn, dict) or not isinstance(turn.get("user"), str):
                raise ValueError(f"{question_id}: history의 각 턴에는 문자열 user가 필요합니다")
            normalized_history.append({
                "user": turn["user"],
                "assistant": str(turn.get("assistant", "")),
            })
        if "gold_answerable" in row and not isinstance(row["gold_answerable"], bool):
            raise ValueError(f"{question_id}: gold_answerable은 true/false여야 합니다")
        normalized = {
            **row,
            "question_id": question_id,
            "question": question,
            "history": normalized_history,
            "label_status": label_status,
            "split": split,
            "relevant_doc_ids": _string_list(
                row.get("relevant_doc_ids"), "relevant_doc_ids", question_id
            ),
            "required_facts": _string_list(
                row.get("required_facts"), "required_facts", question_id
            ),
            "must_not_include": _string_list(
                row.get("must_not_include"), "must_not_include", question_id
            ),
        }
        if len(set(normalized["relevant_doc_ids"])) != len(normalized["relevant_doc_ids"]):
            raise ValueError(f"{question_id}: relevant_doc_ids에 중복이 있습니다")
        if label_status == REVIEWED and split == "unassigned":
            raise ValueError(f"{question_id}: 사람 검수 문항은 development/holdout split이 필요합니다")
        cases.append(normalized)
    if not cases:
        raise ValueError(f"{path}: 평가 문항이 없습니다")
    return cases


def memory_for_case(case: Mapping[str, Any], max_turns: int = 5) -> ConversationMemory:
    memory = ConversationMemory(max_turns=max_turns)
    for turn in case.get("history", []):
        memory.add_turn(Turn(
            user_question=turn["user"],
            answer=str(turn.get("assistant", "")),
            retrieved_doc_ids=list(turn.get("retrieved_doc_ids", [])),
        ))
    return memory


def _search_eligible(case: Mapping[str, Any]) -> bool:
    return bool(
        case.get("label_status") == REVIEWED
        and case.get("gold_answerable", True)
        and case.get("relevant_doc_ids")
    )


def _answer_eligible(case: Mapping[str, Any]) -> bool:
    return case.get("label_status") == REVIEWED and isinstance(
        case.get("gold_answerable", True), bool
    )


def _ranked_ids(hits: Iterable[Mapping[str, Any]], id_key: str) -> list[str]:
    ranked = []
    for hit in hits:
        value = hit.get(id_key)
        if value is None and id_key == "article_id":
            value = hit.get("url")
        value = str(value or "").strip()
        if value and value not in ranked:
            ranked.append(value)
    return ranked


def _hit_view(hit: Mapping[str, Any], id_key: str) -> dict[str, Any]:
    """사람 라벨링과 오류 분석에 필요한 공개 필드만 남긴다."""
    return {
        key: hit.get(key)
        for key in (
            id_key, "chunk_id", "article_id", "url", "title", "press",
            "published_at", "chunk_index", "rank", "score", "text",
        )
        if key in hit
    }


def _run_search(
    search: SearchFn,
    query: str,
    id_key: str,
    clock: Callable[[], float],
) -> dict[str, Any]:
    started = clock()
    try:
        hits = search(query)
        if not isinstance(hits, list) or not all(isinstance(hit, dict) for hit in hits):
            raise TypeError("검색기는 dict 목록을 반환해야 합니다")
        return {
            "query": query,
            "ranked_doc_ids": _ranked_ids(hits, id_key),
            "latency_ms": round((clock() - started) * 1000, 3),
            "hits": [_hit_view(hit, id_key) for hit in hits],
            "error": None,
        }
    except Exception as exc:
        return {
            "query": query,
            "ranked_doc_ids": [],
            "latency_ms": round((clock() - started) * 1000, 3),
            "hits": [],
            "error": f"{type(exc).__name__}: {exc}",
        }


def _result_row(question_id: str, retriever: str, result: Mapping[str, Any], case: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "question_id": question_id,
        "retriever": retriever,
        "ranked_doc_ids": result["ranked_doc_ids"],
        "latency_ms": result["latency_ms"],
        "query": result["query"],
        "split": case["split"],
        "error": result["error"],
    }


def run_paired_search_evaluation(
    cases: list[dict[str, Any]],
    rewrite_llm: LLMFn,
    search_factory: SearchFactory,
    output_dir: str | Path,
    *,
    id_key: str = "chunk_id",
    run_metadata: Mapping[str, Any] | None = None,
    clock: Callable[[], float] = time.perf_counter,
) -> dict[str, Any]:
    """원문/재작성 검색을 나란히 실행하고 평가기 입력과 원시 결과를 저장한다.

    search_factory는 문항당 정확히 한 번 호출된다. 반환된 같은 검색 함수를 두
    질의에 사용하므로 어댑터는 수집 기사·DB 스냅숏·검색 설정을 고정해야 한다.
    """
    if not cases:
        raise ValueError("평가 문항이 없습니다")
    if id_key not in {"chunk_id", "article_id"}:
        raise ValueError("id_key는 chunk_id 또는 article_id여야 합니다")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    eligible = [case for case in cases if _search_eligible(case)]

    summary = {
        "question_count": len(cases),
        "search_scored_question_count": len(eligible),
        "excluded_unreviewed_or_unlabeled_count": len(cases) - len(eligible),
        "rewrite_fallback_count": 0,
        "clarification_count": 0,
        "search_error_count": 0,
        "changed_query_count": 0,
        "id_key": id_key,
    }
    raw_path = out / "paired_raw.jsonl"
    original_path = out / "original_results.jsonl"
    rewritten_path = out / "rewritten_results.jsonl"
    cases_path = out / "search_cases.jsonl"
    review_path = out / "review_queue.jsonl"

    with (
        raw_path.open("w", encoding="utf-8") as raw_handle,
        original_path.open("w", encoding="utf-8") as original_handle,
        rewritten_path.open("w", encoding="utf-8") as rewritten_handle,
        cases_path.open("w", encoding="utf-8") as cases_handle,
        review_path.open("w", encoding="utf-8") as review_handle,
    ):
        for case in cases:
            question_id = case["question_id"]
            rewrite_started = clock()
            rewritten = rewrite(
                case["question"], memory_for_case(case), llm_fn=rewrite_llm
            )
            rewrite_latency = round((clock() - rewrite_started) * 1000, 3)
            summary["rewrite_fallback_count"] += int(rewritten.used_fallback)
            summary["clarification_count"] += int(rewritten.needs_clarification)
            summary["changed_query_count"] += int(
                rewritten.search_query != case["question"]
            )

            original = rewritten_result = None
            preparation_error = None
            if rewritten.needs_clarification:
                empty = {
                    "query": case["question"],
                    "ranked_doc_ids": [],
                    "latency_ms": None,
                    "hits": [],
                    "error": None,
                    "skipped_reason": "needs_clarification",
                }
                original = empty
                rewritten_result = {**empty, "query": rewritten.search_query}
            else:
                try:
                    search = search_factory(case)
                    if not callable(search):
                        raise TypeError("search_factory는 호출 가능한 검색 함수를 반환해야 합니다")
                    original = _run_search(search, case["question"], id_key, clock)
                    rewritten_result = _run_search(search, rewritten.search_query, id_key, clock)
                except Exception as exc:
                    preparation_error = f"{type(exc).__name__}: {exc}"
                    failed = {
                        "ranked_doc_ids": [], "latency_ms": None, "hits": [],
                        "error": preparation_error,
                    }
                    original = {"query": case["question"], **failed}
                    rewritten_result = {"query": rewritten.search_query, **failed}

            summary["search_error_count"] += sum(
                bool(result["error"]) for result in (original, rewritten_result)
            )
            raw = {
                "question_id": question_id,
                "split": case["split"],
                "label_status": case["label_status"],
                "history": case["history"],
                "original_question": case["question"],
                "rewritten_question": rewritten.search_query,
                "gold_standalone": case.get("gold_standalone", ""),
                "is_followup": rewritten.is_followup,
                "needs_clarification": rewritten.needs_clarification,
                "clarification_question": rewritten.clarification_question,
                "used_fallback": rewritten.used_fallback,
                "rewrite_note": rewritten.note,
                "rewrite_latency_ms": rewrite_latency,
                "relevant_doc_ids": case["relevant_doc_ids"],
                "collection_query": case.get("collection_query", case["question"]),
                "candidate_pool_preparation_error": preparation_error,
                "original": original,
                "rewritten": rewritten_result,
            }
            raw_handle.write(json.dumps(raw, ensure_ascii=False, default=str) + "\n")
            raw_handle.flush()

            if _search_eligible(case):
                cases_handle.write(json.dumps(case, ensure_ascii=False) + "\n")
                original_handle.write(json.dumps(
                    _result_row(question_id, "original_question", original, case),
                    ensure_ascii=False,
                ) + "\n")
                rewritten_handle.write(json.dumps(
                    _result_row(question_id, "rewritten_question", rewritten_result, case),
                    ensure_ascii=False,
                ) + "\n")
            else:
                review_handle.write(json.dumps({
                    **raw,
                    "review_instruction": (
                        "원문·재작성 결과의 실제 문서를 읽고 cases 원본의 "
                        "relevant_doc_ids를 채운 뒤 label_status를 human_reviewed로 변경하세요. "
                        "이 파일을 직접 정답셋으로 쓰지 마세요."
                    ),
                }, ensure_ascii=False, default=str) + "\n")
            for handle in (original_handle, rewritten_handle, cases_handle, review_handle):
                handle.flush()

    metadata = {
        "schema_version": "verifive-multiturn-search-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "run": dict(run_metadata or {}),
        "summary": summary,
        "scope": (
            "같은 후보 풀에서 원문/재작성 질의의 검색 순위만 비교. "
            "수집 품질과 답변 품질 개선은 이 수치로 판단하지 않음."
        ),
        "files": {
            "raw": raw_path.name,
            "cases": cases_path.name,
            "original": original_path.name,
            "rewritten": rewritten_path.name,
            "review_queue": review_path.name,
        },
    }
    (out / "run.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )
    return metadata


def fixed_pool_search_factory(namespace: Mapping[str, Any]) -> SearchFactory:
    """최신 서비스 namespace를 고정 후보 풀 검색 어댑터로 변환한다.

    collection_query가 있으면 그 질의로 기사를 한 번 수집하고, 없으면 원문
    질문을 사용한다. 두 검색은 같은 info["article_ids"]와 동일한
    vector_search_manager 인스턴스를 공유한다. 이는 수집 품질이 아닌 재작성
    질의의 검색 품질을 분리해 보기 위한 계약이다.
    """
    pipeline = namespace["pipeline"]
    manager = namespace["vector_search_manager"]

    def prepare(case: dict[str, Any]) -> SearchFn:
        collection_query = str(case.get("collection_query") or case["question"])
        qid = f"quality-eval:{case['question_id']}"
        info = pipeline.run(collection_query, qid)
        article_ids = list(info["article_ids"])

        def search(query: str) -> list[dict[str, Any]]:
            return manager.search(query, article_ids)

        return search

    return prepare


def _answer_status(
    rag: Mapping[str, Any], sentinel: str, *, infer_from_answer: bool = True
) -> str:
    status = rag.get("status")
    if status in {"answered", "partial", "insufficient"}:
        return str(status)
    if (
        rag.get("insufficient_evidence")
        or rag.get("insufficient")
        or (
            infer_from_answer
            and is_insufficient_answer(str(rag.get("answer", "")), sentinel)
        )
    ):
        return "insufficient"
    return "answered"


def to_answer_evaluator_output(
    question_id: str,
    rag: Mapping[str, Any],
    sentinel: str,
    *,
    infer_from_answer: bool = True,
) -> dict[str, Any]:
    """현재 RAG 출처 번호를 answer_evaluator의 1 기반 context index로 변환한다."""
    sources = rag.get("sources", [])
    contexts = []
    number_to_index = {}
    for position, source in enumerate(sources, start=1):
        number = source.get("number", position)
        snippets = source.get("snippets", [])
        if isinstance(snippets, str):
            snippets = [snippets]
        text = "\n".join(str(snippet) for snippet in snippets).strip()
        if not text:
            text = str(source.get("text", ""))
        number_to_index[int(number)] = len(contexts) + 1
        contexts.append({
            "id": str(source.get("chunk_id") or source.get("article_id") or source.get("url") or number),
            "title": str(source.get("title", "")),
            "text": text,
        })

    answer = str(rag.get("answer", ""))
    cited_numbers = [int(value) for value in _CITATION_NUMBER.findall(answer)]
    for line in rag.get("answer_lines", []):
        cited_numbers.extend(line.get("cites", []))
    citations = list(dict.fromkeys(
        number_to_index[number] for number in cited_numbers if number in number_to_index
    ))
    return {
        "question_id": question_id,
        "status": _answer_status(
            rag, sentinel, infer_from_answer=infer_from_answer
        ),
        "answer": answer,
        "citations": citations,
        "contexts": contexts,
    }


def _attach_source_text(rag: dict[str, Any], retrieved: Any) -> dict[str, Any]:
    """chunk_ids만 있는 낮은 수준 RAG 결과에 검색 당시 청크 원문을 연결한다."""
    chunks = retrieved if isinstance(retrieved, list) else rag.get("retrieved", [])
    text_by_chunk = {
        str(chunk.get("chunk_id")): str(chunk.get("text", ""))
        for chunk in chunks
        if isinstance(chunk, dict) and chunk.get("chunk_id") is not None
    }
    for source in rag.get("sources", []):
        texts = []
        if text_by_chunk:
            texts = [
                text_by_chunk[str(chunk_id)]
                for chunk_id in source.get("chunk_ids", [])
                if str(chunk_id) in text_by_chunk
            ]
        elif isinstance(source.get("chunks"), list):
            texts = [
                str(chunk.get("text", ""))
                for chunk in source["chunks"]
                if isinstance(chunk, dict) and chunk.get("text")
            ]
        if texts:
            # UI의 잘린 미리보기보다 검색 당시 전체 청크를 우선 사용한다.
            source["snippets"] = texts
    return rag


def write_paired_answer_outputs(
    rows: list[dict[str, Any]],
    output_dir: str | Path,
    *,
    sentinel: str = "근거 부족: 제공된 문서만으로는 답할 수 없습니다.",
) -> dict[str, Any]:
    """저장된 RAG 결과를 deep copy해 보정 전후 답변을 한 쌍으로 저장한다."""
    if not rows:
        raise ValueError("답변 결과가 없습니다")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    before_path = out / "before_outputs.jsonl"
    after_path = out / "after_outputs.jsonl"
    paired_path = out / "paired_answers.jsonl"
    seen = set()
    summary = {"question_count": 0, "changed_answer_count": 0, "changed_status_count": 0}
    with (
        before_path.open("w", encoding="utf-8") as before_handle,
        after_path.open("w", encoding="utf-8") as after_handle,
        paired_path.open("w", encoding="utf-8") as paired_handle,
    ):
        for row in rows:
            question_id = str(row.get("question_id", "")).strip()
            if not question_id or question_id in seen:
                raise ValueError(f"답변 question_id가 비어 있거나 중복됐습니다: {question_id!r}")
            seen.add(question_id)
            source = row.get("rag", row)
            if not isinstance(source, dict):
                raise ValueError(f"{question_id}: rag는 JSON 객체여야 합니다")
            original = _attach_source_text(
                copy.deepcopy(source), row.get("retrieved", [])
            )
            normalized = normalize_rag_result(copy.deepcopy(original), sentinel)
            # 보정 전에는 원래 서비스 플래그를 유지하고, 보정 후에만 문장 기반
            # 근거 부족 정규화를 반영해야 상태 변화를 실제대로 비교할 수 있다.
            before = to_answer_evaluator_output(
                question_id, original, sentinel, infer_from_answer=False
            )
            after = to_answer_evaluator_output(question_id, normalized, sentinel)
            before_handle.write(json.dumps(before, ensure_ascii=False) + "\n")
            after_handle.write(json.dumps(after, ensure_ascii=False) + "\n")
            changed_answer = before["answer"] != after["answer"]
            changed_status = before["status"] != after["status"]
            summary["question_count"] += 1
            summary["changed_answer_count"] += int(changed_answer)
            summary["changed_status_count"] += int(changed_status)
            paired_handle.write(json.dumps({
                "question_id": question_id,
                "question": original.get("question", row.get("question", "")),
                "before": before,
                "after": after,
                "changed_answer": changed_answer,
                "changed_status": changed_status,
                "forecast_evidence_supplemented": bool(
                    normalized.get("forecast_evidence_supplemented")
                ),
            }, ensure_ascii=False) + "\n")
    metadata = {
        "schema_version": "verifive-answer-normalization-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "summary": summary,
        "note": (
            "전후 파일은 형식·필수 사실·인용·수치 근거 검사용이다. "
            "출처 문장을 추가했다는 사실만으로 품질 개선을 뜻하지 않는다."
        ),
    }
    (out / "run.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return metadata


def answer_cases_for_evaluator(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """사람 검수가 끝난 문항만 답변 평가기 입력으로 변환한다."""
    return [{
        "question_id": case["question_id"],
        "question": case["question"],
        "gold_answerable": case.get("gold_answerable", True),
        "required_facts": case.get("required_facts", []),
        "must_not_include": case.get("must_not_include", []),
        "category": case.get("category", case["split"]),
        "split": case["split"],
    } for case in cases if _answer_eligible(case)]
