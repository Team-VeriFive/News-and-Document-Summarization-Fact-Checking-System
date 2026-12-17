"""기존 노트북 작업 상태와 검색 호출을 운영 지표에 연결한다."""

from __future__ import annotations

import contextvars
import functools
import time
from typing import Any, MutableMapping

from .store import MetricsStore, NeonMetricsRepository


class ServiceMonitor:
    def __init__(
        self,
        store: MetricsStore | None = None,
        repository: NeonMetricsRepository | None = None,
    ) -> None:
        self.store = store or MetricsStore()
        self.repository = repository
        self._current_job: contextvars.ContextVar[str | None] = contextvars.ContextVar(
            "verifive_monitoring_job", default=None
        )
        self._measuring_search: contextvars.ContextVar[bool] = contextvars.ContextVar(
            "verifive_monitoring_search", default=False
        )

    def initialize_storage(self) -> None:
        if self.repository:
            self.repository.initialize()

    def _record(self, event: dict[str, Any]) -> None:
        if self.repository:
            self.repository.record(event)

    @staticmethod
    def _error_details(job: dict[str, Any]) -> tuple[str, str]:
        raw = str(job.get("error") or "")
        stage = ""
        detail = raw
        if raw.startswith("[") and "]" in raw:
            stage, detail = raw[1:].split("]", 1)
            detail = detail.strip()
        error_type = detail.split(":", 1)[0].strip() if detail else "UnknownError"
        return stage.strip(), error_type

    def instrument(self, namespace: MutableMapping[str, Any]) -> None:
        """원본 ``_set``과 검색 메서드를 감싸고 원래 반환 계약은 유지한다.

        노트북 셀을 다시 실행한 경우 이전 모니터의 래퍼는 벗겨 내고 현재
        모니터 하나만 연결해 완료 이벤트와 검색 시간의 중복 기록을 막는다.
        """
        original_set = namespace["_set"]
        jobs = namespace["jobs"]

        if getattr(original_set, "_verifive_monitor", None) is not self:
            original_set = getattr(original_set, "__wrapped__", original_set)

            @functools.wraps(original_set)
            def monitored_set(job_id, **values):
                result = original_set(job_id, **values)
                try:
                    status = values.get("status")
                    if status == "running":
                        self._current_job.set(job_id)
                        self.store.start(job_id)
                    elif status == "done":
                        self._record(self.store.finish(job_id, values.get("result")))
                        self._current_job.set(None)
                    elif status == "error":
                        stage, error_type = self._error_details(jobs.get(job_id, {}))
                        self._record(self.store.fail(
                            job_id, error_stage=stage, error_type=error_type
                        ))
                        self._current_job.set(None)
                except Exception as exc:
                    print(f"⚠ 운영 지표 수집 실패({type(exc).__name__}); 답변 처리는 계속합니다.")
                return result

            monitored_set._verifive_monitor = self
            namespace["_set"] = monitored_set

        manager = namespace.get("vector_search_manager")
        if manager is not None:
            for method_name in ("search", "search_db"):
                original_search = getattr(manager, method_name, None)
                if not callable(original_search):
                    continue
                if getattr(original_search, "_verifive_monitor", None) is self:
                    continue
                original_search = getattr(original_search, "__wrapped__", original_search)

                @functools.wraps(original_search)
                def monitored_search(*args, __original=original_search, **kwargs):
                    if self._measuring_search.get():
                        return __original(*args, **kwargs)
                    started = time.perf_counter()
                    token = self._measuring_search.set(True)
                    try:
                        return __original(*args, **kwargs)
                    finally:
                        elapsed_ms = (time.perf_counter() - started) * 1000
                        self.store.add_retrieval_time(self._current_job.get(), elapsed_ms)
                        self._measuring_search.reset(token)

                monitored_search._verifive_monitor = self
                setattr(manager, method_name, monitored_search)
        namespace["_verifive_monitoring"] = self

    def summary(self) -> dict[str, Any]:
        result = self.store.summary()
        result["storage"] = self.repository.health() if self.repository else {
            "backend": "memory", "ready": True, "error_type": None,
        }
        return result

    def register_routes(self, app: Any, dashboard_html: str) -> None:
        from fastapi import HTTPException
        from fastapi.responses import HTMLResponse

        @app.get("/api/monitoring/summary")
        def monitoring_summary():
            return self.summary()

        @app.get("/api/monitoring/recent")
        def monitoring_recent(limit: int = 50):
            try:
                return self.store.recent(limit)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

        @app.get("/monitoring", response_class=HTMLResponse)
        def monitoring_dashboard():
            return dashboard_html
