# 심화 프로젝트 노트북

## 실행 전 준비 (최초 1회)

[서비스 노트북](진짜_최종_제출%28서비스배포용%29.ipynb)은 GPU가 필요해 **Colab 런타임에서만** 실행됩니다.
API 키와 DB 접속 정보는 각자 내 Google Drive의 `.env` 파일에서 읽습니다.

1. 저장소 루트의 `.env.example`을 복사해 이름을 `.env`로 바꾸고 값을 채웁니다.
2. 내 Drive에 `secrets` 폴더를 만들고 `.env`를 넣습니다. → `MyDrive/secrets/.env`
3. 노트북을 실행하면 Drive가 마운트되고 `.env`를 자동으로 읽습니다.

| 키 | 설명 |
| --- | --- |
| `NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET` | 네이버 뉴스 검색 API |
| `DB_HOST`, `DB_NAME`, `DB_SERVICE_USER`, `DB_SERVICE_PASSWORD` | Neon DB 접속 정보 |
| `NGROK_TOKEN` | ngrok 인증 토큰 |

> `.env`는 GitHub에 올리지 말고, 공유 폴더가 아닌 **내 Drive**에만 두세요.
