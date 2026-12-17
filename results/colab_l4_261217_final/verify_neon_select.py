"""Neon 직접 SELECT 결과를 실제 L4 API 응답 및 실패 이력과 대조한다."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUCCESS_CASES = (
    ("final_01_first.json", "01a2831c-1201-75ad-8acc-30497022256b"),
    ("final_02_followup.json", "01a28323-08b3-7053-a74a-72fdc73c8871"),
    ("final_03_new_session.json", "01a28323-b011-7521-8b5b-0d639139f26e"),
)
FAILED_CASES = (
    ("failed_before_evidence_fix.json", "eaf556c4808c"),
    ("failed_before_reranker_reload.json", "634a46b0ca7d"),
)


def load(filename: str):
    return json.loads((ROOT / filename).read_text(encoding="utf-8"))


def recent_metric(artifact: dict, job_id: str) -> dict:
    return next(
        row for row in artifact["monitoring_recent"] if row["job_id"] == job_id
    )


def main() -> None:
    question_rows = {
        row["id"]: row for row in load("neon_select_rows.json")
    }
    metric_rows = {
        row["job_id"]: row for row in load("neon_metrics_rows.json")
    }
    report = {
        "source": "Colab L4에서 DATABASE.connect()로 Neon 직접 SELECT",
        "success_cases": [],
        "failed_before_fix_cases": [],
    }

    for filename, public_id in SUCCESS_CASES:
        artifact = load(filename)
        job_id = artifact["accepted"]["job_id"]
        result = artifact["job"]["result"]
        question = question_rows[public_id]
        metric = metric_rows[job_id]
        recent = recent_metric(artifact, job_id)
        conversation = result["conversation"]
        expected_verdict = (result.get("claim_verdict") or {}).get("verdict")

        assert question["question"] == result["original_question"]
        assert question["answer_sha256"] == hashlib.sha256(
            result["answer"].encode()
        ).hexdigest()
        assert question["source_count"] == len(result["sources"])
        assert question["turn_count"] == conversation["turn_count"]
        assert question["is_followup"] is conversation["is_followup"]
        assert question["verdict"] == expected_verdict

        assert artifact["job"]["status"] == metric["status"] == "done"
        assert metric["total_ms"] == result["total_ms"] == recent["total_ms"]
        assert metric["generation_ms"] == result["generation_ms"] == recent["generation_ms"]
        assert metric["retrieval_ms"] == recent["retrieval_ms"]
        assert metric["source_count"] == len(result["sources"]) == recent["source_count"]
        assert metric["is_followup"] is conversation["is_followup"]
        assert metric["error_stage"] is None
        assert metric["error_type"] is None

        report["success_cases"].append({
            "file": filename,
            "job_id": job_id,
            "public_id": public_id,
            "question_match": True,
            "answer_sha256_match": True,
            "source_count": question["source_count"],
            "turn_count": question["turn_count"],
            "is_followup": question["is_followup"],
            "verdict": question["verdict"],
            "total_ms": metric["total_ms"],
            "generation_ms": metric["generation_ms"],
            "retrieval_ms": metric["retrieval_ms"],
            "metrics_match": True,
        })

    for filename, job_id in FAILED_CASES:
        artifact = load(filename)
        metric = metric_rows[job_id]
        recent = recent_metric(artifact, job_id)
        assert artifact["job"]["status"] == metric["status"] == "error"
        assert metric["error_stage"] == recent["error_stage"] == "관련 구절 검색 중"
        assert metric["error_type"] == recent["error_type"] == "TypeError"
        assert metric["retrieval_ms"] == recent["retrieval_ms"]
        assert "article_ids" in artifact["job"]["error"]
        report["failed_before_fix_cases"].append({
            "file": filename,
            "job_id": job_id,
            "status": metric["status"],
            "error_stage": metric["error_stage"],
            "error_type": metric["error_type"],
            "historical_failure_preserved": True,
        })

    assert len(report["success_cases"]) == 3
    assert len(report["failed_before_fix_cases"]) == 2
    report["passed"] = True
    report["notes"] = [
        "오류 2건은 수정 전 실패 이력이며 최종 성공 3건과 분리했다.",
        "재정렬 점수는 API 응답과 Neon 조회 필드에 없어 실측하지 않았다.",
    ]
    (ROOT / "neon_select_verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
