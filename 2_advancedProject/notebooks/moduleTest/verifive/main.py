from __future__ import annotations
from .common import Path, ngrok, threading, time, userdata, uvicorn
from .generator import load_generator
from . import api

def run():
    global server
    api.initialize()
    from .api import app, _worker, _job_queue

    # ──────────────── 서버 실행 및 ngrok 터널링 ────────────────
    # 셀을 다시 실행했을 때 이전 서버가 남아 있으면 종료시켜 포트 충돌을 막는다
    _prev = globals().get("server")
    if _prev is not None:
        _prev.should_exit = True
        time.sleep(1)

    # uvicorn 서버를 만들고 별도 스레드에서 실행 (메인 스레드는 GPU 워커용으로 비워둠)
    server = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=8000, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()

    ###
    if not Path("~/.config/ngrok/ngrok.yml").expanduser().exists():
        ngrok.set_auth_token(userdata.get("NGROK_TOKEN"))        # 반드시 본인토큰으로 적어서 사용해주세요.
    ###

    ngrok.set_auth_token(userdata.get("NGROK_TOKEN"))        # 반드시 본인토큰으로 적어서 사용해주세요.

    for t in ngrok.get_tunnels():                            # 기존 터널이 있으면 모두 닫고 새로 연결
        ngrok.disconnect(t.public_url)
    tunnel = ngrok.connect(8000)                             # 8000 포트를 외부 공개 URL로 연결
    print("접속 주소:", tunnel.public_url)
    print("서버 실행 중입니다. 이 셀은 계속 실행 상태로 두세요. 종료하려면 셀의 ■ 중지 버튼을 누르세요.")

    # GPU 작업(임베딩·vLLM 생성)은 모델을 적재한 메인 스레드에서 처리합니다.
    # vLLM이 프로세스 안에서 실행 중이라(멀티프로세싱 꺼짐) 다른 스레드에서 호출하면 CUDA 오류가 날 수 있습니다.
    try:
        _worker(_job_queue)          # 여기서 블로킹: 셀이 계속 실행 상태로 유지됨
    except KeyboardInterrupt:        # ■ 중지 버튼을 누르면 정상 종료 경로로 진입
        pass
    finally:
        server.should_exit = True    # uvicorn 서버 종료 신호
        try:
            ngrok.disconnect(tunnel.public_url)   # 터널 해제
        except Exception:
            pass
        print("서버를 종료했습니다.")

if __name__ == "__main__":
    load_generator()
    run()
