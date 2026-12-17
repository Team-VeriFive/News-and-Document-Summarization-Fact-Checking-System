"""실제 L4 history API와 방금 생성한 Q&A 응답을 대조한다."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
BASE_URL = "https://awkward-product-ecosphere.ngrok-free.dev"
CASES = (
    ("final_01_first.json", 1, False),
    ("final_02_followup.json", 2, True),
    ("final_03_new_session.json", 1, False),
)


def get_json(path: str):
    with urlopen(BASE_URL + path, timeout=60) as response:
        return json.load(response)


def main() -> None:
    history = get_json("/api/history")
    (ROOT / "history_list.json").write_text(
        json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    report = {"base_url": BASE_URL, "cases": []}
    for filename, expected_turn, expected_followup in CASES:
        artifact = json.loads((ROOT / filename).read_text(encoding="utf-8"))
        result = artifact["job"]["result"]
        matches = [item for item in history if item["question"] == result["original_question"]]
        # 같은 원문을 쓰는 새 세션과 후속 질문은 created_at으로 대응시킨다.
        item = next(
            item for item in matches
            if artifact["started_at"] <= item["created_at"] <= artifact["finished_at"]
            and (filename != "final_02_followup.json" or item["verdict"] is None)
            and (filename != "final_03_new_session.json" or item["id"] == matches[0]["id"])
        )
        detail = get_json(f"/api/history/{item['id']}")
        (ROOT / f"history_detail_{item['id']}.json").write_text(
            json.dumps(detail, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        saved = detail["result"]
        assert detail["question"] == result["original_question"]
        assert saved["answer"] == result["answer"]
        assert saved["sources"] == result["sources"]
        assert saved["conversation"]["turn_count"] == expected_turn
        assert saved["conversation"]["is_followup"] is expected_followup
        report["cases"].append({
            "file": filename,
            "public_id": item["id"],
            "turn_count": saved["conversation"]["turn_count"],
            "is_followup": saved["conversation"]["is_followup"],
            "answer_match": True,
            "sources_match": True,
            "source_count": len(saved["sources"]),
        })
    (ROOT / "history_api_verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
