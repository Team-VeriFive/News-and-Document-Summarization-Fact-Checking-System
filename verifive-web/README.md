# VeriFive 공통 웹 이미지

로컬 Docker와 Google Cloud Run(서울)에서 같은 이미지(`verifive-web:v1`)를 실행합니다. 현재 HTML은 대화 세션 ID 전달·후속 질문 재작성 표시·되묻기·새 대화 초기화를 지원합니다. 팀원 각자의 실제 서비스 확인에는 `2-2 대화 이력 기반 질의응답 구현/VeriFive_2-2_통합실행.ipynb`를 사용하는 것이 가장 간단합니다. 이 실행기는 Docker 없이 Colab FastAPI가 이 HTML과 세션 스크립트를 직접 제공하도록 최신 서비스 노트북을 메모리에서 통합합니다.

## 1. 로컬 Docker (Windows PowerShell)

Docker Desktop을 Linux containers 모드로 실행합니다. 압축을 푼 폴더에서 아래 명령을 실행합니다.

```powershell
docker build --platform linux/amd64 -t verifive-web:v1 .
$COLAB_URL = Read-Host 'Colab 출력의 https:// ngrok 주소'
docker run -d --name verifive-web -p 127.0.0.1:8080:8080 -e "COLAB_URL=$COLAB_URL" verifive-web:v1
```

브라우저: http://localhost:8080

```powershell
docker logs verifive-web
curl.exe http://localhost:8080/healthz
```

`/healthz`는 웹 서버의 상태만 확인합니다. UI에서 실제 질문을 입력하여 AI 연동도 확인합니다. 기본 포트 매핑은 개인 PC에서만 접근 가능하도록 제한합니다. 다른 팀원의 외부 접근은 별도 공개 방식 및 보안 설정이 필요합니다.

Colab 주소가 변경된 경우 같은 이미지로 컨테이너만 다시 실행합니다.

```powershell
docker rm -f verifive-web
$COLAB_URL = Read-Host '새 Colab ngrok 주소'
docker run -d --name verifive-web -p 127.0.0.1:8080:8080 -e "COLAB_URL=$COLAB_URL" verifive-web:v1
```

## 2. Cloud Run (동일 이미지, 서울 리전)

Google Cloud 프로젝트, 결제 계정, gcloud CLI, 필요한 IAM 권한이 준비되어 있어야 합니다. 프로젝트 ID는 실제 값으로 입력합니다. 이 명령은 리소스를 생성하며 무료 한도를 초과하면 과금될 수 있습니다.

```powershell
gcloud auth login
$PROJECT = Read-Host 'Google Cloud 프로젝트 ID'
gcloud config set project $PROJECT
gcloud services enable run.googleapis.com artifactregistry.googleapis.com

gcloud artifacts repositories create verifive --repository-format=docker --location=asia-northeast3
gcloud auth configure-docker asia-northeast3-docker.pkg.dev
$IMAGE = "asia-northeast3-docker.pkg.dev/$PROJECT/verifive/verifive-web:v1"
docker tag verifive-web:v1 $IMAGE
docker push $IMAGE

gcloud run deploy verifive-web --image=$IMAGE --region=asia-northeast3 --port=8080 --cpu=1 --memory=512Mi --min-instances=0 --max-instances=1 --cpu-throttling --no-allow-unauthenticated --set-env-vars="COLAB_URL=$COLAB_URL"
```

초기 배포는 비공개(IAM 인증 필요)입니다. 로그인한 본인 계정에 Cloud Run Invoker 권한이 있다면 아래 프록시로 브라우저에서 테스트할 수 있습니다.

```powershell
gcloud run services proxy verifive-web --region=asia-northeast3 --port=8081
```

브라우저: http://localhost:8081

Colab 주소 변경 시 이미지 재빌드 없이 환경변수만 갱신합니다.

```powershell
$COLAB_URL = Read-Host '새 Colab ngrok 주소'
gcloud run services update verifive-web --region=asia-northeast3 --update-env-vars="COLAB_URL=$COLAB_URL"
```

## 3. 구성 및 제한

- `/` 및 `/index.html`: 대화 세션을 지원하는 현재 HTML 제공
- `/conversation_session.js`: 브라우저 세션 ID 생성·유지·재발급 스크립트 제공
- `POST /api/ask`: `session_id`를 포함한 FastAPI 질문 제출 API로 HTTPS 전달
- `GET /api/ask/status/{job_id}`: 기존 작업 상태 API로 HTTPS 전달 (12자리 16진수 ID)
- `POST /api/conversation/reset`: 서버에 저장된 해당 세션의 대화 이력 삭제 API로 HTTPS 전달
- `/healthz`: 웹 서버 상태 확인
- `GET /api/history`, `GET /api/history/{public_id}`: 저장된 Q&A 목록·상세 조회
- 대화기록은 질문·날짜·상세 보기 동작을 카드로 표시하며, 팩트체크 판정값이 실제로 있는 기록에만 `사실·사실 아님·근거 부족` 배지를 추가합니다. 판정값이 없다고 별도의 `Q&A` 판정 배지를 만들지는 않습니다. 데스크톱 두 열과 모바일 한 열에 대응하며, 상세를 열 때는 새 질문 생성 없이 저장된 답변과 출처만 사용합니다.
- `/api/db/freeze`, `/docs` 등은 웹 컨테이너에서 전달하지 않습니다. Colab의 직접 ngrok 주소에서는 기존 API가 그대로 노출됩니다.
- 기존 FastAPI에 인증이 없어 직접 ngrok URL에 대한 접근 제한이 별도로 필요합니다. 외부 공개 전 사용자 인증, API 접근 제어 및 요청 제한을 구성해야 합니다. 이 초기 이미지는 팀 내부 테스트용입니다.
- Cloud Run의 기본 HTTPS는 Google이 처리하고, Nginx→ngrok 연결은 인증서를 검증합니다. 로컬 접속은 HTTP입니다.
- 2-2 로직은 `followup/*.py`와 웹 파일에 반영했습니다. 실제 Colab 확인에는 2-2 통합 실행 노트북이 최신 서비스 노트북을 메모리에서 연결하며, 검색 알고리즘, Neon DB, 모델 자체는 변경하지 않았습니다. Docker·Cloud Run 방식을 사용할 때도 같은 API와 UI를 연결합니다.
- Cloud Run의 이미지 저장소, 네트워크, 로그, 연산은 무료 한도 초과 시 과금될 수 있습니다. 최대 인스턴스 1은 과금 상한을 보장하지 않습니다.

## 4. 제공 전 검증 범위

- 모듈형 `ConversationJobRunner`의 후속 질문·DB 비교·되묻기 분기와 정적 웹의 세션 스크립트·초기화 API 경로를 자동 테스트로 확인합니다.
- JavaScript 세션 테스트와 실제 브라우저의 질문 제출·재작성 표시·되묻기·새 대화 초기화는 가짜 API로 검증합니다.
- Docker 이미지 빌드와 최신 노트북 결합, 실제 Colab/ngrok/Cloud Run 연동은 별도로 최종 확인해야 합니다.
