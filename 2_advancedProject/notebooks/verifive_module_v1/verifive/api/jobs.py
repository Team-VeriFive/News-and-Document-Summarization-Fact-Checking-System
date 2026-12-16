"""작업 상태·작업 큐·워커. 노트북 cell 23의 jobs, _job_queue, _set(), _run_job(), _worker(), ask()의 작업 등록 부분.

API 스레드가 submit()으로 작업을 넣고, 메인 스레드의 run_worker()가 하나씩 꺼내 처리한다.
GPU 작업(임베딩·vLLM 생성)은 모델을 적재한 메인 스레드에서만 실행해야 한다 (vLLM이 프로세스 안에서 실행되기 때문).
"""
from __future__ import annotations

import queue
import traceback
import uuid

from .payload import to_ui_payload

_MAX_JOBS = 100       # 작업 기록이 이보다 많아지면
_DROP_JOBS = 50       # 오래된 것부터 이만큼 지운다


class JobManager:
    """공개 인터페이스: submit(question, compare) -> job_id, status(job_id), run_worker(), stop().

    service: AnswerService (answer(text, compare, on_progress) -> AnswerResult)
    config: AskConfig (응답 변환에 사용)
    """

    def __init__(self, service, config=None):
        self.__service = service
        self.__config = config
        self.__jobs = {}                    # {job_id: {"status", "percent", "stage", "error", "result"}}
        self.__queue = queue.Queue()

    def submit(self, question, compare=False):
        """작업을 큐에 넣고 job_id를 즉시 돌려준다. (실제 처리는 워커)"""
        if len(self.__jobs) > _MAX_JOBS:                     # 오래된 작업 기록 정리
            for old_id in list(self.__jobs)[:_DROP_JOBS]:
                self.__jobs.pop(old_id, None)
        job_id = uuid.uuid4().hex[:12]
        self.__jobs[job_id] = {"status": "queued", "percent": 0, "stage": "대기 중", "error": None,
                               "result": None}
        self.__queue.put((job_id, question, compare))
        return job_id

    def status(self, job_id):
        """작업 상태 dict. 없으면 None. 완료되면 result에 최종 결과가 들어 있다."""
        return self.__jobs.get(job_id)

    def run_worker(self):
        """작업 큐 소비자. 메인 스레드에서 실행하며, stop()이 올 때까지 작업을 하나씩 순서대로 처리한다 (블로킹)."""
        while True:
            task = self.__queue.get()
            if task is None:      # None은 종료 신호
                break
            job_id, text, compare = task
            try:
                self.__run_job(job_id, text, compare)
            except Exception as e:
                # 어떤 단계에서 실패했는지 stage와 함께 에러 메시지에 담아 UI로 전달
                traceback.print_exc()
                failed_at = self.__jobs[job_id].get("stage") or ""
                self.__set(job_id, status="error", stage="실패", error=f"[{failed_at}] {type(e).__name__}: {e}")

    def stop(self):
        """워커에 종료 신호를 보낸다."""
        self.__queue.put(None)

    def __set(self, job_id, **kw):
        self.__jobs[job_id].update(kw)

    def __run_job(self, job_id, text, compare):
        """질문 1개를 처음부터 끝까지 처리한다. 결과는 jobs[job_id]["result"]에 저장."""
        self.__set(job_id, status="running")

        def progress(percent, stage=None):
            # 서비스가 호출하는 콜백. 진행률과 단계 문구를 작업 상태에 반영
            self.__set(job_id, percent=percent, **({"stage": stage} if stage else {}))

        res = self.__service.answer(text, compare, on_progress=progress)
        result = to_ui_payload(res.rag, res.retrieved, res.plain, res.elapsed_ms, res.info, self.__config)
        result["claim_verdict"] = res.verdict   # ⭕/❌/🔺 배지
        self.__set(job_id, status="done", percent=100, stage="완료", result=result)
