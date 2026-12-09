# cell 22. github 연동
### github 연동 코드 (예정) ###

# ~
# # ──────────────── FastAPI ────────────────
# app = FastAPI()

# ### 깃헙 연결 1
# from fastapi.middleware.cors import CORSMiddleware

# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["https://team-verifive.github.io"],
#     allow_methods=["GET", "POST"],
#     allow_headers=["Content-Type", "ngrok-skip-browser-warning"],
# )
# ###
# ~

# # ---------------------------

# ~
# ngrok.set_auth_token(userdata.get("ITF_TOKENS"))        # 반드시 본인토큰으로 적어서 사용해주세요.
# for t in ngrok.get_tunnels():
#     ngrok.disconnect(t.public_url)

# #tunnel = ngrok.connect(8000)

# ### 깃헙 연결 2
# NGROK_URL = "https://shifting-quotable-contend.ngrok-free.dev"

# tunnel = ngrok.connect(
#     addr=8000,
#     proto="http",
#     url=NGROK_URL,
# )
# print("서버 주소:", tunnel.public_url)
# ###
# ~
