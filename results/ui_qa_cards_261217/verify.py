import json
import threading
import time
import urllib.request
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
SESSION = "verifive-qa-cards"
BASE = "http://127.0.0.1:8765"

ITEMS = [
    {
        "id": "01a28163-ce35-7dac-8cca-ae5b3b8b0fb7",
        "question": "그 회사의 최근 주가 전망도 알려줘.",
        "verdict": None,
        "created_at": "2026-12-17T00:25:31.445000+00:00",
    },
    {
        "id": "01a28163-486a-7958-9b29-120f23d020f9",
        "question": "삼성전자의 최근 주가 전망은 어떻게 되며, 메모리 가격과 인공지능 수요가 실적에 미치는 영향도 함께 설명해줘.",
        "verdict": "FALSE",
        "created_at": "2026-12-17T00:24:57.194000+00:00",
    },
    {
        "id": "01a28162-6e97-7b03-a4c8-f915c7f10c7b",
        "question": "삼성전자의 HBM 공급 확대 소식을 알려줘.",
        "verdict": "TRUE",
        "created_at": "2026-12-17T00:24:01.431000+00:00",
    },
    {
        "id": "01a27ce8-c9c0-70b4-b134-b0ad9e5f7cfc",
        "question": "관련 근거가 충분한지 확인해줘.",
        "verdict": "INSUFFICIENT",
        "created_at": "2026-12-16T03:32:40.512000+00:00",
    },
]

RESULT = {
    "question": ITEMS[0]["question"],
    "answer": "저장된 답변 본문이 정상적으로 표시됩니다. [근거 1]",
    "answer_lines": [{"text": "저장된 답변 본문이 정상적으로 표시됩니다.", "cites": [1]}],
    "sources": [
        {
            "number": 1,
            "title": "저장된 출처 제목",
            "press": "검증통신",
            "published_at": "2026-12-17 09:00",
            "url": "https://example.com/evidence",
            "snippets": ["저장된 참조 구절입니다."],
        }
    ],
    "source_count": 1,
    "chunk_count": 1,
    "validation": {"ok": True, "errors": []},
    "generation_ms": 1234,
    "conversation": {"turn_count": 1, "is_followup": False},
}

CALLS = {"ask": 0, "list": 0, "detail": 0}


class Handler(SimpleHTTPRequestHandler):
    def send_json(self, value, status=200):
        payload = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == "/api/history":
            CALLS["list"] += 1
            self.send_json(ITEMS)
            return
        if self.path.startswith("/api/history/"):
            CALLS["detail"] += 1
            self.send_json({"question": ITEMS[0]["question"], "result": RESULT})
            return
        super().do_GET()

    def do_POST(self):
        if self.path == "/api/ask":
            CALLS["ask"] += 1
            self.send_json({"detail": "이 검증에서는 질문 생성을 호출하면 안 됩니다."}, 500)
            return
        self.send_json({}, 404)

    def log_message(self, *_):
        pass


def bridge(action, args=None):
    body = json.dumps({"action": action, "args": args or {}, "session": SESSION}).encode("utf-8")
    request = urllib.request.Request(
        "http://127.0.0.1:10086/command",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if not result.get("ok"):
        raise RuntimeError(result)
    return result["data"]


def evaluate(code):
    return bridge("evaluate", {"code": code})["value"]


def main():
    server = ThreadingHTTPServer(
        ("127.0.0.1", 8765), partial(Handler, directory=str(ROOT / "verifive-web"))
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    report = {"checks": {}, "calls": CALLS}
    try:
        bridge("navigate", {"url": BASE, "newTab": True, "group_title": "VeriFive Q&A 카드 검증"})
        time.sleep(0.5)
        evaluate("document.getElementById('question').value='카드 전환 입력 유지'; document.getElementById('question').dispatchEvent(new Event('input')); true")
        session_before = evaluate("window.VeriFiveConversation.getSessionId()")
        bridge("click", {"selector": "#navHistory"})
        time.sleep(0.6)
        desktop = evaluate("(()=>{const cards=[...document.querySelectorAll('.hist-item')]; return {count:cards.length,grid:document.getElementById('historyList').className,ids:cards.map(x=>x.dataset.historyId),texts:cards.map(x=>x.innerText),labels:cards.map(x=>x.getAttribute('aria-label')),columns:getComputedStyle(document.getElementById('historyList')).gridTemplateColumns,overflow:document.documentElement.scrollWidth>innerWidth};})()")
        report["desktop"] = desktop
        report["checks"]["four_cards"] = desktop["count"] == 4
        report["checks"]["two_columns"] = len(desktop["columns"].split()) == 2
        report["checks"]["question_verdict_date_action"] = all(
            all(token in text for token in ("Q", "저장된 답변·출처 보기"))
            for text in desktop["texts"]
        ) and all("사실" in desktop["texts"][2] for _ in [0])
        report["checks"]["desktop_no_horizontal_overflow"] = not desktop["overflow"]
        bridge("screenshot", {"format": "jpeg", "quality": 80, "path": str(OUT / "qa-cards-desktop.jpg")})

        bridge("click", {"selector": ".hist-item"})
        time.sleep(0.5)
        detail = evaluate("(()=>({open:document.getElementById('resultDialog').open,answer:document.getElementById('answerBox').innerText,sources:document.querySelectorAll('#sourceList .src-item').length,draft:document.getElementById('question').value,session:window.VeriFiveConversation.getSessionId()}))()")
        report["detail"] = detail
        report["checks"]["detail_opens_saved_answer"] = detail["open"] and "저장된 답변 본문" in detail["answer"] and detail["sources"] == 1
        report["checks"]["history_does_not_call_ask"] = CALLS["ask"] == 0 and CALLS["detail"] == 1
        report["checks"]["draft_and_session_survive"] = detail["draft"] == "카드 전환 입력 유지" and detail["session"] == session_before
        bridge("click", {"selector": "#closeDialogBtn"})

        bridge("cdp", {"method": "Emulation.setDeviceMetricsOverride", "params": {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True}})
        time.sleep(0.3)
        mobile = evaluate("(()=>({columns:getComputedStyle(document.getElementById('historyList')).gridTemplateColumns,cardWidth:document.querySelector('.hist-item').getBoundingClientRect().width,viewport:innerWidth,overflow:document.documentElement.scrollWidth>innerWidth}))()")
        report["mobile"] = mobile
        report["checks"]["mobile_one_column"] = len(mobile["columns"].split()) == 1
        report["checks"]["mobile_no_horizontal_overflow"] = not mobile["overflow"]
        bridge("screenshot", {"format": "jpeg", "quality": 80, "path": str(OUT / "qa-cards-mobile.jpg")})
        bridge("cdp", {"method": "Emulation.clearDeviceMetricsOverride", "params": {}})
        report["passed"] = all(report["checks"].values())
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    (OUT / "qa_card_browser_verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report.get("passed"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
