"""운영 요청 지표의 인메모리 집계와 Neon 영속 기록."""

from __future__ import annotations

import math
import threading
from collections import Counter, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return round(result, 3) if math.isfinite(result) else None


def _percentile(values: list[float], ratio: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, math.ceil(ratio * len(ordered)) - 1)
    return round(ordered[index], 3)


def _timing(values: list[float]) -> dict[str, float | None]:
    if not values:
        return {"avg": None, "p50": None, "p95": None, "max": None}
    return {
        "avg": round(sum(values) / len(values), 3),
        "p50": _percentile(values, 0.50),
        "p95": _percentile(values, 0.95),
        "max": round(max(values), 3),
    }


class MetricsStore:
    """최근 완료 요청과 현재 활성 요청을 스레드 안전하게 보관한다."""

    def __init__(self, max_records: int = 1000) -> None:
        if not isinstance(max_records, int) or isinstance(max_records, bool) or max_records < 1:
            raise ValueError("max_records는 1 이상의 정수여야 합니다.")
        self._events: deque[dict[str, Any]] = deque(maxlen=max_records)
        self._active: dict[str, dict[str, Any]] = {}
        self._lock = threading.RLock()

    def start(self, job_id: str) -> None:
        with self._lock:
            self._active.setdefault(job_id, {
                "started_at": utc_now(),
                "retrieval_ms": 0.0,
            })

    def add_retrieval_time(self, job_id: str | None, elapsed_ms: float) -> None:
        value = _number(elapsed_ms)
        if not job_id or value is None:
            return
        with self._lock:
            active = self._active.get(job_id)
            if active is not None:
                active["retrieval_ms"] += value

    def finish(self, job_id: str, result: dict[str, Any] | None) -> dict[str, Any]:
        result = result or {}
        with self._lock:
            active = self._active.pop(job_id, None)
            started_at = active["started_at"] if active else utc_now()
            measured_retrieval = active["retrieval_ms"] if active else None
        conversation = result.get("conversation") or {}
        event = {
            "job_id": job_id,
            "status": "done",
            "started_at": started_at.isoformat(),
            "finished_at": utc_now().isoformat(),
            "total_ms": _number(result.get("total_ms")),
            "generation_ms": _number(result.get("generation_ms")),
            "retrieval_ms": _number(result.get("retrieval_ms")) if result.get("retrieval_ms") is not None else _number(measured_retrieval),
            "model": result.get("model"),
            "source_count": result.get("source_count"),
            "insufficient": bool(result.get("insufficient")),
            "is_followup": bool(conversation.get("is_followup")),
            "error_stage": None,
            "error_type": None,
        }
        with self._lock:
            self._events.append(event)
        return event

    def fail(self, job_id: str, *, error_stage: str = "", error_type: str = "") -> dict[str, Any]:
        with self._lock:
            active = self._active.pop(job_id, None)
            started_at = active["started_at"] if active else utc_now()
            measured_retrieval = active["retrieval_ms"] if active else None
        event = {
            "job_id": job_id,
            "status": "error",
            "started_at": started_at.isoformat(),
            "finished_at": utc_now().isoformat(),
            "total_ms": None,
            "generation_ms": None,
            "retrieval_ms": _number(measured_retrieval),
            "model": None,
            "source_count": None,
            "insufficient": None,
            "is_followup": None,
            "error_stage": (error_stage or "알 수 없음")[:100],
            "error_type": (error_type or "UnknownError")[:100],
        }
        with self._lock:
            self._events.append(event)
        return event

    def summary(self) -> dict[str, Any]:
        with self._lock:
            events = list(self._events)
            active_count = len(self._active)
        durations = [v for event in events if (v := _number(event.get("total_ms"))) is not None]
        generation = [v for event in events if (v := _number(event.get("generation_ms"))) is not None]
        retrieval = [v for event in events if (v := _number(event.get("retrieval_ms"))) is not None]
        errors = [event for event in events if event["status"] == "error"]
        error_types = Counter(event["error_type"] for event in errors)
        request_count = len(events)
        return {
            "request_count": request_count,
            "success_count": request_count - len(errors),
            "error_count": len(errors),
            "error_rate": round(len(errors) / request_count * 100, 2) if request_count else 0.0,
            "active_count": active_count,
            "total_ms": _timing(durations),
            "generation_ms": _timing(generation),
            "retrieval_ms": _timing(retrieval),
            "error_types": dict(error_types.most_common()),
            "generated_at": utc_now().isoformat(),
        }

    def recent(self, limit: int = 50) -> list[dict[str, Any]]:
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 200:
            raise ValueError("limit는 1~200 사이의 정수여야 합니다.")
        with self._lock:
            return list(reversed(self._events))[:limit]


class NeonMetricsRepository:
    """기존 DATABASE 연결로 지표를 남기되 장애가 서비스 답변을 막지 않게 한다."""

    def __init__(self, database: Any) -> None:
        self.database = database
        self.schema_path = Path(__file__).resolve().parents[1] / "schema.sql"
        self._ready = False
        self._error_type: str | None = None

    def initialize(self) -> None:
        try:
            with self.database.connect() as conn, conn.cursor() as cur:
                cur.execute("SELECT 1 FROM evaluation.service_metrics LIMIT 0")
            self._ready = True
            self._error_type = None
            return
        except Exception:
            # 테이블이 없는 환경에서만 초기 DDL을 시도한다. 기존 테이블을 쓰는
            # 서비스 계정에는 schema CREATE 권한을 요구하지 않는다.
            pass

        try:
            with self.database.connect() as conn, conn.cursor() as cur:
                cur.execute(self.schema_path.read_text(encoding="utf-8"))
            self._ready = True
            self._error_type = None
        except Exception as exc:
            self._ready = False
            self._error_type = type(exc).__name__

    def record(self, event: dict[str, Any]) -> None:
        if not self._ready:
            return
        try:
            with self.database.connect() as conn, conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO evaluation.service_metrics (
                        job_id, status, started_at, finished_at,
                        total_ms, generation_ms, retrieval_ms,
                        model, source_count, insufficient, is_followup,
                        error_stage, error_type
                    ) VALUES (
                        %s, %s, %s::timestamptz, %s::timestamptz,
                        %s, %s, %s, %s, %s, %s, %s, %s, %s
                    )
                    """,
                    (
                        event["job_id"], event["status"], event["started_at"], event["finished_at"],
                        event["total_ms"], event["generation_ms"], event["retrieval_ms"],
                        event["model"], event["source_count"], event["insufficient"],
                        event["is_followup"], event["error_stage"], event["error_type"],
                    ),
                )
        except Exception as exc:
            self._ready = False
            self._error_type = type(exc).__name__

    def health(self) -> dict[str, Any]:
        return {
            "backend": "Neon evaluation.service_metrics",
            "ready": self._ready,
            "error_type": self._error_type,
        }
