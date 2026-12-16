"""실제 L4 FastAPI 서비스에 질문을 별도 세션으로 별도 실행하고 결과를 보관한다."""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen


def request_json(base_url: str, path: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    request = Request(
        base_url + path,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST" if data is not None else "GET",
    )
    with urlopen(request, timeout=60) as response:
        return json.load(response)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--question", required=True)
    parser.add_argument("--session-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=600)
    args = parser.parse_args()

    started_at = datetime.now(timezone.utc)
    accepted = request_json(args.base_url, "/api/ask", {
        "question": args.question,
        "session_id": args.session_id,
        "compare": False,
        "compare_db": False,
    })
    job_id = accepted["job_id"]
    print(f"job_id={job_id}", flush=True)
    deadline = time.monotonic() + args.timeout
    last_status = None
    while time.monotonic() < deadline:
        job = request_json(args.base_url, f"/api/ask/status/{job_id}")
        status = job.get("status")
        if status != last_status:
            print(f"status={status} stage={job.get('stage')} percent={job.get('percent')}", flush=True)
            last_status = status
        if status in {"done", "error"}:
            break
        time.sleep(2)
    else:
        raise TimeoutError(f"작업이 {args.timeout}초 안에 끝나지 않았습니다: {job_id}")

    artifact = {
        "started_at": started_at.isoformat(),
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "base_url": args.base_url,
        "request": {
            "question": args.question,
            "session_id": args.session_id,
            "compare": False,
            "compare_db": False,
        },
        "accepted": accepted,
        "job": job,
        "monitoring_summary": request_json(args.base_url, "/api/monitoring/summary"),
        "monitoring_recent": request_json(args.base_url, "/api/monitoring/recent?limit=50"),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(artifact, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "status": status,
        "result_keys": sorted((job.get("result") or {}).keys()),
        "monitoring_request_count": artifact["monitoring_summary"]["request_count"],
        "storage": artifact["monitoring_summary"]["storage"],
    }, ensure_ascii=False, indent=2), flush=True)
    if status != "done":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
