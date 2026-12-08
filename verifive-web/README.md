# VeriFive 공통 웹 이미지

로컬 Docker와 Google Cloud Run(서울)에서 같은 이미지(`verifive-web:v1`)를 실행합니다. 기존 `DB_연결_테스트 (1).ipynb` CELL 23의 HTML을 그대로 추출했으며, 노트북은 변경하지 않습니다. Colab에서 CELL 23까지 실행한 상태여야 실제 질문에 답할 수 있습니다.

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

- `/` 및 `/index.html`: 기존 HTML 제공
- `POST /api/ask`: 기존 FastAPI 질문 제출 API로 HTTPS 전달
- `GET /api/ask/status/{job_id}`: 기존 작업 상태 API로 HTTPS 전달 (12자리 16진수 ID)
- `/healthz`: 웹 서버 상태 확인
- `/api/db/freeze`, `/docs` 등은 웹 컨테이너에서 전달하지 않습니다. Colab의 직접 ngrok 주소에서는 기존 API가 그대로 노출됩니다.
- 기존 FastAPI에 인증이 없어 직접 ngrok URL에 대한 접근 제한이 별도로 필요합니다. 외부 공개 전 사용자 인증, API 접근 제어 및 요청 제한을 구성해야 합니다. 이 초기 이미지는 팀 내부 테스트용입니다.
- Cloud Run의 기본 HTTPS는 Google이 처리하고, Nginx→ngrok 연결은 인증서를 검증합니다. 로컬 접속은 HTTP입니다.
- Colab, Neon DB, 모델, 검색, 작업 큐, 기존 HTML 코드는 수정하지 않았습니다. HTML 내부의 문구도 원본 그대로입니다.
- Cloud Run의 이미지 저장소, 네트워크, 로그, 연산은 무료 한도 초과 시 과금될 수 있습니다. 최대 인스턴스 1은 과금 상한을 보장하지 않습니다.

## 4. 제공 전 검증 범위

- 원본 CELL 23 HTML과 추출된 HTML의 일치 확인.
- JavaScript 및 셸 문법 검사 통과.
- Nginx 1.26.3 설정 검사 통과.
- 로컬 Nginx와 모의 HTTPS API를 연결하여 질문 POST, 상태 GET, JSON 본문, Host 헤더, TLS 인증서 검증, 관리자 경로 차단, 장애 시 503 응답 검증.
- 제공 환경에 Docker 엔진이 없어 Docker 이미지 빌드 및 실제 Colab/ngrok, Cloud Run 연동은 실행하지 않았습니다. 위 빌드 및 실행 명령으로 최종 확인해야 합니다.
