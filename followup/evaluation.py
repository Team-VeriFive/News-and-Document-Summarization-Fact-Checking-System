"""3B와 14B에서 동일하게 사용하는 후속 질문 재작성 평가."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from .conversation_memory import ConversationMemory, Turn
from .query_rewriter import LLMFn, rewrite

CASES: list[dict[str, Any]] = [
    {
        "question_id": "M01",
        "history": [("연차 휴가 규정 알려줘", "1년간 80% 이상 출근 시 15일입니다.")],
        "question": "그럼 반차는?",
        "gold_standalone": "연차와 반차 규정의 차이는 무엇인가요?",
        "expected_is_followup": True,
    },
    {
        "question_id": "M02",
        "history": [
            ("연차 휴가 규정 알려줘", "15일입니다."),
            ("그럼 반차는?", "반차는 연차에서 차감됩니다."),
        ],
        "question": "그거 신청 기한이 어떻게 돼?",
        "gold_standalone": "반차 사용 신청 기한은 어떻게 되나요?",
        "expected_is_followup": True,
    },
    {
        "question_id": "M03",
        "history": [("연차 휴가 규정 알려줘", "15일입니다.")],
        "question": "부산 여행 맛집 추천해줘",
        "gold_standalone": "부산 여행 맛집 추천해줘",
        "expected_is_followup": False,
    },
    {
        "question_id": "M04",
        "history": [("2026년 최저시급 알려줘", "2026년 최저시급은 10,320원입니다.")],
        "question": "그럼 월급으로 환산하면 얼마야?",
        "gold_standalone": "2026년 최저시급 10,320원을 월급(월 환산액)으로 환산하면 얼마인가요?",
        "expected_is_followup": True,
    },
    {
        "question_id": "M05",
        "history": [("2026년 최저시급 알려줘", "2026년 최저시급은 10,320원입니다.")],
        "question": "그거 언제부터 적용돼?",
        "gold_standalone": "2026년 최저시급은 언제부터 적용되나요?",
        "expected_is_followup": True,
    },
]


def run_evaluation(
    llm_fn: LLMFn,
    model_id: str,
    output_path: str | Path,
    evaluation_scope: str,
) -> list[dict[str, Any]]:
    """문항마다 결과를 즉시 JSONL로 저장하고 전체 결과를 반환한다."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []

    with path.open("w", encoding="utf-8") as handle:
        for case in CASES:
            memory = ConversationMemory(max_turns=5)
            for user, assistant in case["history"]:
                memory.add_turn(Turn(user_question=user, answer=assistant))

            started = time.perf_counter()
            row = {
                "question_id": case["question_id"],
                "model": model_id,
                "evaluation_scope": evaluation_scope,
                "original_question": case["question"],
                "gold_standalone": case["gold_standalone"],
                "expected_is_followup": case["expected_is_followup"],
            }
            try:
                result = rewrite(case["question"], memory, llm_fn=llm_fn)
                row.update(
                    {
                        "rewritten": result.standalone_question,
                        "is_followup": result.is_followup,
                        "needs_clarification": result.needs_clarification,
                        "clarification_question": result.clarification_question,
                        "used_fallback": result.used_fallback,
                        "note": result.note,
                    }
                )
            except Exception as exc:  # 개별 문항 실패도 원시 결과에 남긴다.
                row["error"] = f"{type(exc).__name__}: {exc}"
            row["latency_sec"] = round(time.perf_counter() - started, 3)
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            handle.flush()
            rows.append(row)

    return rows
