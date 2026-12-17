"""Compare the direct Neon SELECT output with the original Q&A API responses."""

import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
CASES = {
    "01a28162-6e97-7b03-a4c8-f915c7f10c7b": "final_01_first.json",
    "01a28163-486a-7958-9b29-120f23d020f9": "final_02_followup.json",
    "01a28163-ce35-7dac-8cca-ae5b3b8b0fb7": "final_03_new_session.json",
}


def main():
    rows = json.loads((HERE / "neon_select_rows.json").read_text(encoding="utf-8"))
    assert {row["id"] for row in rows} == set(CASES)
    comparisons = []
    for row in sorted(rows, key=lambda item: item["id"]):
        response = json.loads((HERE / CASES[row["id"]]).read_text(encoding="utf-8"))
        result = response["job"]["result"]
        claim_verdict = result.get("claim_verdict") or {}
        checks = {
            "question": response["request"]["question"] == row["question"],
            "answer_sha256": hashlib.sha256(result["answer"].encode()).hexdigest()
            == row["answer_sha256"],
            "source_count": len(result["sources"]) == row["source_count"],
            "turn_count": result["conversation"]["turn_count"] == row["turn_count"],
            "is_followup": result["conversation"]["is_followup"] == row["is_followup"],
            "verdict": claim_verdict.get("verdict") == row["verdict"],
        }
        comparisons.append({"id": row["id"], "checks": checks, "passed": all(checks.values())})

    report = {
        "environment": {
            "gpu": "NVIDIA L4",
            "commit": "789418155ec45fab7a7fdbfefb8ffe9fcf3de5f5",
            "model": "Qwen/Qwen2.5-14B-Instruct-AWQ",
        },
        "query": "SELECT public_id, question_text, answer_json, verdict FROM evaluation.questions WHERE public_id = ANY(%s::uuid[]) ORDER BY public_id",
        "row_count": len(rows),
        "comparisons": comparisons,
        "passed": all(item["passed"] for item in comparisons),
    }
    (HERE / "neon_select_verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    assert report["passed"]


if __name__ == "__main__":
    main()
