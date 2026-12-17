"""최종 L4 서비스 E2E 결과에서 검증 항목만 추출하고 계약을 확인한다."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
FILES = ["final_01_first.json", "final_02_followup.json", "final_03_new_session.json"]
rows = [json.loads((ROOT / name).read_text(encoding="utf-8")) for name in FILES]
results = [row["job"]["result"] for row in rows]

assert results[0]["conversation"]["turn_count"] == 1
assert results[0]["conversation"]["is_followup"] is False
assert results[1]["conversation"]["turn_count"] == 2
assert results[1]["conversation"]["is_followup"] is True
assert "삼성전자" in results[1]["search_query"]
assert results[2]["conversation"]["turn_count"] == 1
assert results[2]["conversation"]["is_followup"] is False
assert results[2]["search_query"] == results[2]["original_question"]
assert all(row["job"]["status"] == "done" for row in rows)
assert all(result["model"] == "Qwen/Qwen2.5-14B-Instruct-AWQ" for result in results)
assert all(result["source_count"] > 0 for result in results)

final = rows[-1]
assert final["monitoring_summary"]["request_count"] == 3
assert final["monitoring_summary"]["success_count"] == 3
assert final["monitoring_summary"]["error_count"] == 0
assert final["monitoring_summary"]["storage"]["ready"] is True
recent_by_id = {row["job_id"]: row for row in final["monitoring_recent"]}
for row in rows:
    metric = recent_by_id[row["accepted"]["job_id"]]
    for field in ("total_ms", "generation_ms", "retrieval_ms"):
        assert metric[field] is not None and metric[field] >= 0
assert recent_by_id[rows[1]["accepted"]["job_id"]]["is_followup"] is True

summary = {
    "gpu": "NVIDIA L4",
    "model": results[0]["model"],
    "storage": final["monitoring_summary"]["storage"],
    "cases": [
        {
            "job_id": row["accepted"]["job_id"],
            "session_id": row["request"]["session_id"],
            "original_question": result["original_question"],
            "search_query": result["search_query"],
            "conversation": result["conversation"],
            "source_count": result["source_count"],
            "source_fields": sorted({key for source in result["sources"] for key in source}),
            "total_ms": result["total_ms"],
            "generation_ms": result["generation_ms"],
            "retrieval_ms": recent_by_id[row["accepted"]["job_id"]]["retrieval_ms"],
        }
        for row, result in zip(rows, results)
    ],
    "monitoring_summary": final["monitoring_summary"],
    "assertions": "모든 세션·모델·지표·후속 질문 플래그 검증 통과",
}
(ROOT / "service_e2e_summary.json").write_text(
    json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(json.dumps(summary, ensure_ascii=False, indent=2))
