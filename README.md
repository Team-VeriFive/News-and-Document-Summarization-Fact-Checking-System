# VeriFive

### RAG 기반 뉴스 팩트체크 시스템

Retrieval-Augmented Generation Based News Fact-Checking System

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![Google Colab](https://img.shields.io/badge/Google_Colab-F9AB00?style=flat-square&logo=googlecolab&logoColor=white)
![Hugging Face](https://img.shields.io/badge/Hugging_Face-FFD21E?style=flat-square&logo=huggingface&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![FAISS](https://img.shields.io/badge/FAISS-0467DF?style=flat-square)
![vLLM](https://img.shields.io/badge/vLLM-555555?style=flat-square)

**kt cloud TECH UP 생성형 AI 과정 팀 프로젝트 · 2026**

## 목차

- [프로젝트 소개](#1-프로젝트-소개)
- [주요 기능](#2-주요-기능)
- [시스템 아키텍처](#3-시스템-아키텍처)
- [기술 스택](#4-기술-스택)
- [프로젝트 구조](#5-프로젝트-구조)
- [실행 방법](#6-실행-방법)
- [사용 방법](#7-사용-방법)
- [핵심 구현](#8-핵심-구현)
- [소프트웨어 설계](#9-소프트웨어-설계)
- [웹 서비스 구현 및 API 연동](#10-웹-서비스-구현-및-api-연동)
- [기본 과업 및 도전 과업](#11-기본-과업-및-도전-과업)
- [테스트 결과 및 성능 평가](#12-테스트-결과-및-성능-평가)
- [문제 해결](#13-문제-해결)
- [한계 및 개선 방향](#14-한계-및-개선-방향)
- [팀원 소개 및 역할](#15-팀원-소개-및-역할)

## 1. 프로젝트 소개

VeriFive는 사용자의 자연어 질문이나 주장을 바탕으로 관련 뉴스 기사를 수집하고, 검색된 기사 근거를 활용해 한국어 답변과 출처를 제공하는 RAG 기반 뉴스 팩트체크 시스템입니다.

뉴스 정보의 시효성, 정보의 파편화, 여러 기사를 직접 대조하는 데 필요한 검증 비용, 일반 LLM의 최신 정보 부족 및 환각 문제를 줄이는 것을 목표로 합니다. 기사 수집부터 전처리, 청킹, 임베딩, 벡터 검색, 답변 생성 및 평가까지 하나의 파이프라인으로 구성하였습니다. 유료 생성 API 대신 Hugging Face의 모델을 Colab GPU에서 실행합니다.

## 2. 주요 기능

| 기능 | 설명 |
| --- | --- |
| 질문 분석 및 기사 수집 | LLM으로 검색어를 생성하고 NAVER API Hub 뉴스 검색을 통해 기사 후보 수집 |
| 데이터 전처리 | 기사 본문 및 메타데이터 추출, 노이즈 정제, URL 정규화와 데이터 검증 |
| 하이브리드 청킹 | 문단·의미 경계와 토큰 크기 제한을 결합한 분할 |
| 임베딩 및 검색 | BGE-M3와 FAISS IndexFlatIP를 활용한 근거 검색 |
| 영속적 저장 | Google Drive에 인덱스, 청크, 설정 누적 저장 및 불러오기 |
| RAG 답변 | 기사 근거 기반 한국어 답변, 인용 검사 및 출처 제공 |
| 팩트체크 | 생성된 근거 기반 답변을 활용한 주장 판정 |
| 답변 비교 | 실시간 수집 기반 RAG, 일반 LLM, 기존 저장 DB 기반 RAG 비교 |
| 자동 및 배치 평가 (평가용) | 답변 품질 지표 계산, 여러 질문의 순차 평가 및 CSV 출력 |

## 3. 시스템 아키텍처

```mermaid
flowchart TD
    U[사용자] --> WEB[Web UI / FastAPI]
    subgraph COLAB[Google Colab]
        WEB --> Q[질문 처리 및 작업 큐]
        Q --> S[검색어 생성 및 기사 수집]
        S --> P[전처리 및 검증]
        P --> C[Hybrid Chunking]
        C --> E[BGE-M3 Embedding]
        E --> V[FAISS IndexFlatIP]
        Q --> R[질문 임베딩 및 벡터 검색]
        V --> R
        R --> G[Qwen2.5 / vLLM RAG]
        G --> A[인용 검사 및 판정]
        Q --> N[일반 LLM 비교]
        Q --> D[저장 DB 기반 RAG 비교]
        V --> D
        A --> X[응답 및 출처]
        N --> X
        D --> X
        X --> WEB
    end
    S <--> API[NAVER API Hub]
    V <--> DRIVE[(Google Drive)]
```

Colab에서 Python 파이프라인과 FastAPI 서버를 실행합니다. HTML·CSS·JavaScript 기반 화면은 FastAPI가 직접 제공하며, 실행 중인 Colab 서버에는 ngrok을 통해 접속합니다. GitHub는 코드 및 결과물 관리에만 사용합니다.

Google Drive는 팀 공동 작업 및 운영 데이터 저장소로 사용하며 GitHub는 최종 코드, 문서, 실험 및 공개 가능한 데이터 스냅샷을 관리하는 저장소로 구성합니다.

[프로젝트 가이드 아키텍처 구성도](basicTasks/1-3%20RAG%20%EC%84%9C%EB%B9%84%EC%8A%A4%20%EC%95%84%ED%82%A4%ED%85%8D%EC%B2%98%20%EC%84%A4%EA%B3%84/RAG%20%EC%8B%9C%EC%8A%A4%ED%85%9C%20%EC%95%84%ED%82%A4%ED%85%8D%EC%B2%98%20%EA%B5%AC%EC%84%B1%EB%8F%84.jpg) (설계 결과물)

## 4. 기술 스택

| 구분 | 기술 |
| --- | --- |
| 개발 언어 | Python, JavaScript, HTML, CSS |
| 실행 환경 | Google Colab, NVIDIA L4 GPU 권장 |
| 기사 수집·정제 | NAVER API Hub, Requests, BeautifulSoup4, lxml |
| 임베딩 | BAAI/bge-m3, Sentence Transformers, Transformers |
| 벡터 검색 | FAISS IndexFlatIP, NumPy |
| 키워드 검색 실험 | BM25 |
| 생성 모델 | Qwen/Qwen2.5-14B-Instruct-AWQ |
| 모델 서빙 | vLLM |
| 웹 서비스 | FastAPI, Uvicorn, JavaScript, ngrok |
| 데이터 저장 | Google Drive |
| 코드 및 결과물 관리 | Git, GitHub |

## 5. 프로젝트 구조

```text
News-and-Document-Summarization-Fact-Checking-System/
├── README.md
├── notebooks/
│   ├── code(for_service).ipynb          # 서비스 실행 및 최종 발표
│   └── code(for_eval).ipynb             # 성능 평가 및 실험
├── docs/
│   └── VeriFive_최종발표.pptx
├── basicTasks/
│   ├── 1-1 문서 데이터 수집 및 전처리/
│   ├── 1-2 문서 청킹 및 임베딩 구성/
│   ├── 1-3 RAG 서비스 아키텍처 설계/
│   ├── 2-1 벡터 검색 기능 구현/
│   ├── 2-2 RAG 기반 답변 생성/
│   ├── 2-3 챗봇 서비스 및 API 연동/
│   ├── 3-1 챗봇 서비스 배포 및 테스트/
│   ├── 3-2 RAG 검색 및 응답 품질 평가/
│   └── 3-3 오류 분석 및 품질 개선/
├── challengeTasks/
│   ├── 1. 청킹 전략 비교/
│   ├── 2. 키워드 검색 기능 추가/
│   └── 3. 검색 성능 정량 평가/
└── data/
    ├── README.md
    └── chunking_vectorDB/
        ├── article_vector.index
        ├── article_chunks.json
        ├── vector_config.json
        └── db_snapshot_ids.json         # DB-only RAG 검색 대상 기사 ID
```

| 경로 | 설명 |
| --- | --- |
| [notebooks/](notebooks/) | 서비스 실행·발표용 코드 및 성능 평가용 코드 |
| [docs/](docs/) | 최종 발표 자료 |
| [basicTasks/](basicTasks/) | 기본 과업별 구현 코드·결과·보고서·시연 영상 |
| [challengeTasks/](challengeTasks/) | 도전 과업의 비교 실험 및 평가 |
| [data/](data/) | 벡터 저장소 및 DB-only 비교용 스냅샷 정보 |

[서비스용 노트북](notebooks/code%28for_service%29.ipynb)은 서비스 실행 및 최종 발표에 사용하며, [평가용 노트북](notebooks/code%28for_eval%29.ipynb)은 동일한 핵심 처리 구조를 기반으로 자동 평가 및 배치 평가 기능을 제공합니다.

## 6. 실행 방법

### 실행 환경

- Google Colab GPU 런타임 (NVIDIA L4 권장)
- Google Drive
- NAVER API Hub 뉴스 검색 이용 권한
- ngrok 계정 및 인증 토큰

### 환경 설정 및 실행

1. [notebooks/code(for_service).ipynb](notebooks/code%28for_service%29.ipynb)를 내려받아 Colab에서 엽니다.
2. GPU 런타임을 설정한 뒤 패키지 설치 셀을 실행합니다.
3. Colab 보안 비밀에 아래 인증 정보 이름을 등록하고 노트북 접근을 허용합니다.
4. Google Drive를 마운트하고 `SAVE_DIR`을 자신의 환경에 맞게 설정합니다.
5. 수집·전처리, 청킹·임베딩, 벡터 저장·불러오기·검색, RAG 및 파이프라인 관련 셀을 순서대로 실행합니다.
6. 서비스용 노트북의 CELL 23(UI 구현부)을 실행합니다.
7. ngrok URL을 통해 웹 인터페이스에 접속합니다. Colab 런타임 및 서버가 실행 중이어야 합니다. 고정 배포 URL은 제공하지 않으며 실행 시 출력된 URL을 사용합니다.

| Colab Secret | 설명 |
| --- | --- |
| `NAVER_CLIENT_ID` | NAVER API Hub Client ID |
| `NAVER_CLIENT_SECRET` | NAVER API Hub Client Secret |
| `NGROK_TOKEN` | ngrok 인증 토큰 |

인증 정보는 Colab 보안 비밀로 관리합니다. 외부 접속용 터널은 개발·시연 환경에 해당하며, 공개 운영 환경에는 인증 및 접근 제어가 필요합니다.

### 평가용 노트북 실행

[평가용 노트북](notebooks/code%28for_eval%29.ipynb)은 동일한 실행 환경과 인증 정보를 사용합니다. 평가 기능(CELL 22)을 초기화한 뒤 CELL 24(UI 구현부)를 실행하면 자동 평가 및 배치 평가를 이용할 수 있습니다.

## 7. 사용 방법

### 7.1. 질문 입력 및 팩트체크

1. 실행 방법에 따라 ngrok URL로 서비스에 접속합니다.
2. **질의응답** 탭에서 질문이나 확인할 주장을 입력합니다.
3. **근거 수집 및 답변 생성** 버튼을 누릅니다.
4. 기사 수집, 검색 및 생성 진행률을 확인한 뒤 RAG 답변과 기사 출처를 확인합니다. 주장에 대해서는 사실·사실 아님·근거 부족 등의 판정을 확인할 수 있으며, 서술형 질문에는 판정이 표시되지 않을 수 있습니다.

**입력 예시**

```text
삼성전자와 SK하이닉스의 HBM 공급 확대 소식을 알려줘.
```

답변과 출처는 실행 시점의 기사 수집 결과에 따라 달라집니다.

### 7.2. 답변 비교

- **일반 LLM과 비교**: 동일 모델의 근거 기반 RAG 답변과 근거 없는 일반 LLM 답변을 확인합니다.
- **DB 보관 기사만 쓴 RAG와 비교**: 실시간 기사 수집 이전에 고정된 기사 집합을 대상으로 검색한 결과와 실시간 수집 기반 답변을 비교합니다.
- 답변과 인용 출처를 비교합니다. DB-only 검색 범위는 스냅샷 설정에 따라 달라집니다.

### 7.3. 배치 평가 (평가용 노트북)

1. 평가용 노트북을 실행하고 **평가** 탭에서 질문을 한 줄에 하나씩 입력합니다.
2. 정답 문장을 함께 입력하려면 `질문 ||| 정답 문장` 형식을 사용합니다.
3. **평가 실행**을 누르고 진행 상태와 결과 표를 확인합니다.
4. 완료 후 평가 결과를 CSV로 내려받을 수 있습니다.

```text
삼성전자와 SK하이닉스의 HBM 공급 확대 소식을 알려줘.
한국은행의 기준금리 결정에 대해 알려줘.
```

### 7.4. 실행 화면 및 시연

[RAG 답변 생성 결과 화면](basicTasks/2-2%20RAG%20%EA%B8%B0%EB%B0%98%20%EB%8B%B5%EB%B3%80%20%EC%83%9D%EC%84%B1/2-2.png) · [서비스 실행 영상](basicTasks/2-3%20%EC%B1%97%EB%B4%87%20%EC%84%9C%EB%B9%84%EC%8A%A4%20%EB%B0%8F%20API%20%EC%97%B0%EB%8F%99/%EC%84%9C%EB%B9%84%EC%8A%A4%20%EC%8B%A4%ED%96%89%20%EC%98%81%EC%83%81.mp4)

![RAG 답변 생성 결과](basicTasks/2-2%20RAG%20%EA%B8%B0%EB%B0%98%20%EB%8B%B5%EB%B3%80%20%EC%83%9D%EC%84%B1/2-2.png)

## 8. 핵심 구현

### 8.1. 기사 수집 및 전처리

질문으로부터 검색어를 생성하고 검색 API 결과에서 관련 네이버 뉴스 URL을 확보합니다. 기사 제목, 본문, 언론사, 발행일 등 메타데이터를 추출하고 불필요한 문구, 빈 본문 및 중복 기사를 처리합니다. 이미 저장된 기사는 재사용할 수 있도록 구성합니다.

### 8.2. 하이브리드 청킹

문단 단위 분할, 인접 텍스트의 임베딩 거리 기반 의미 경계 검출, 토큰 상한에 따른 재분할을 결합합니다. 오버랩은 문맥 연속성을 유지하기 위해 적용합니다.

| 설정 | 값 |
| --- | --- |
| 기본 분할 단위 | 문단 |
| 청크 상한 | 500토큰 (제목 접두어 포함) |
| 최대 오버랩 | 50토큰 |
| 의미 경계 거리 백분위수 | 95 |
| Buffer size | 1 |
| Tokenizer | BAAI/bge-m3 |

### 8.3. 임베딩 및 벡터 저장

기사 제목과 청크 본문을 결합해 BGE-M3로 1024차원 Dense Vector를 생성하고 L2 정규화를 적용합니다. FAISS 인덱스와 청크 목록의 순서를 일치시켜 벡터 검색 결과를 원문에 연결합니다.

| 저장 파일 | 역할 |
| --- | --- |
| `article_vector.index` | FAISS IndexFlatIP 인덱스 |
| `article_chunks.json` | 청크 본문 및 기사 메타데이터 |
| `vector_config.json` | 벡터 저장 및 검증 설정 |

Google Drive에 세 파일을 함께 저장하고 불러옵니다. IndexFlatIP는 정규화된 float32 벡터를 인덱스 자체에 저장합니다. 데이터 파일의 구조는 [data/README.md](data/README.md)에 정리되어 있습니다.

### 8.4. 벡터 검색

질문을 동일한 임베딩 모델로 변환하고 L2 정규화된 벡터 간 내적을 계산합니다. 이때 내적은 코사인 유사도에 해당합니다. 실시간 수집 경로에서는 현재 질문과 연결된 기사 ID를 기준으로 검색 결과를 제한합니다.

| 설정 | 값 |
| --- | --- |
| 인덱스 | IndexFlatIP |
| 차원 | 1024 |
| Top-k | 4 |
| 최소 유사도 | 0.2 |

### 8.5. RAG 답변 생성

| 설정 | 값 |
| --- | --- |
| 모델 | Qwen2.5-14B-Instruct-AWQ |
| 양자화 | AWQ 4-bit |
| 서빙 | vLLM |
| 최대 모델 길이 | 8192토큰 |
| 최대 생성 길이 | 512토큰 |
| GPU 메모리 사용 설정 | 0.65 |

검색된 기사 청크와 인용 지시를 프롬프트에 전달하고, 생성 결과에서 인용 번호 및 출처를 검사합니다. 검색 근거가 없는 경우 RAG 답변 생성을 중단할 수 있습니다.

| 비교 항목 | 실시간 RAG | no-RAG | DB-only RAG |
| --- | --- | --- | --- |
| 실시간 기사 수집 | 사용 (캐시 재사용 가능) | 미사용 | 미사용 |
| 기사 근거 | 수집 기사 | 없음 | 저장 기사 |
| 생성 모델 | Qwen2.5 | Qwen2.5 | Qwen2.5 |
| 출처 제공 | 지원 | 미지원 | 지원 |

DB-only RAG는 고정된 기사 ID 집합을 사용해 실시간 수집 이전의 데이터로 답변을 생성합니다. `db_snapshot_ids.json`은 DB-only RAG의 검색 대상 기사 ID를 기록하는 파일입니다.

## 9. 소프트웨어 설계

클래스 기반 추상화와 기능별 책임 분리를 적용하여 데이터 처리 및 검색·생성 흐름의 유지보수성을 높이고자 하였습니다.

| 클래스 | 책임 |
| --- | --- |
| `Article` | 공통 기사 데이터 구조 |
| `ArticleSource` | 기사 수집 인터페이스 |
| `NaverNewsSource` | 네이버 뉴스 수집 구현 |
| `ChunkConfig` | 청킹 파라미터 관리 |
| `ArticleChunker` | 기사 청킹 |
| `ChunkEmbedder` | 임베딩 및 인덱스 생성 |
| `VectorStoreManager` | 벡터 저장 및 누적 관리 |
| `VectorLoadManager` | 저장 데이터 불러오기 |
| `VectorSearchManager` | 질문 임베딩 및 벡터 검색 (평가용 호출 경로) |
| `VectorRepository` | 벡터 저장소 통합 관리 |
| `EvidencePipeline` | 기사 수집부터 벡터 저장까지의 처리 흐름 관리 |
| `RAGGenerator` | 모델 적재 및 RAG/no-RAG 답변 생성 |
| `EvalLog` | 평가 결과 기록 및 집계 (평가용) |

공통 데이터 구조, 생성자·메서드 인자를 통한 의존성 전달, 내부 로직의 은닉화, 수집원 인터페이스 등을 활용합니다. Colab 기반 개발 환경에 맞춰 최종 구현은 노트북 형식으로 구성하였습니다.

서비스용은 `_search_evidence()` 함수를 통해 벡터 검색을 수행하고, 평가용은 `VectorSearchManager.search()`를 호출합니다. 두 코드의 핵심 검색 방식은 L2 정규화 및 FAISS 내적 검색으로 동일합니다.

## 10. 웹 서비스 구현 및 API 연동

FastAPI가 웹 화면과 API를 제공하고 Uvicorn으로 서버를 실행합니다. ngrok은 Colab 서버의 외부 접속을 담당합니다. 사용자 요청을 작업 큐에 등록하고 Job ID를 반환합니다. 프론트엔드는 진행률과 작업 상태를 조회하며 백엔드는 작업을 순차적으로 처리합니다.

### 공통 API

| Method | Endpoint | 기능 |
| --- | --- | --- |
| GET | `/` | 메인 화면 |
| POST | `/api/ask` | 질문 처리 요청 |
| GET | `/api/ask/status/{job_id}` | 작업 상태 및 결과 조회 |
| POST | `/api/db/freeze` | DB 스냅샷 기사 ID 갱신 |

### 평가용 추가 API

| Method | Endpoint | 기능 |
| --- | --- | --- |
| POST | `/api/eval/batch` | 배치 평가 요청 |
| GET | `/api/eval/summary` | 누적 평가 결과 |
| GET | `/api/eval/csv/{job_id}` | 평가 결과 CSV 다운로드 |

## 11. 기본 과업 및 도전 과업

### 기본 과업 결과물

| 번호 | 과업 | 결과물 |
| --- | --- | --- |
| 기본 1-1 | 문서 데이터 수집 및 전처리 | [결과물](basicTasks/1-1%20%EB%AC%B8%EC%84%9C%20%EB%8D%B0%EC%9D%B4%ED%84%B0%20%EC%88%98%EC%A7%91%20%EB%B0%8F%20%EC%A0%84%EC%B2%98%EB%A6%AC/) |
| 기본 1-2 | 문서 청킹 및 임베딩 구성 | [결과물](basicTasks/1-2%20%EB%AC%B8%EC%84%9C%20%EC%B2%AD%ED%82%B9%20%EB%B0%8F%20%EC%9E%84%EB%B2%A0%EB%94%A9%20%EA%B5%AC%EC%84%B1/) |
| 기본 1-3 | RAG 서비스 아키텍처 설계 | [결과물](basicTasks/1-3%20RAG%20%EC%84%9C%EB%B9%84%EC%8A%A4%20%EC%95%84%ED%82%A4%ED%85%8D%EC%B2%98%20%EC%84%A4%EA%B3%84/) |
| 기본 2-1 | 벡터 검색 기능 구현 | [결과물](basicTasks/2-1%20%EB%B2%A1%ED%84%B0%20%EA%B2%80%EC%83%89%20%EA%B8%B0%EB%8A%A5%20%EA%B5%AC%ED%98%84/) |
| 기본 2-2 | RAG 기반 답변 생성 | [결과물](basicTasks/2-2%20RAG%20%EA%B8%B0%EB%B0%98%20%EB%8B%B5%EB%B3%80%20%EC%83%9D%EC%84%B1/) |
| 기본 2-3 | 챗봇 서비스 및 API 연동 | [결과물](basicTasks/2-3%20%EC%B1%97%EB%B4%87%20%EC%84%9C%EB%B9%84%EC%8A%A4%20%EB%B0%8F%20API%20%EC%97%B0%EB%8F%99/) |
| 기본 3-1 | 챗봇 서비스 배포 및 테스트 | [결과물](basicTasks/3-1%20%EC%B1%97%EB%B4%87%20%EC%84%9C%EB%B9%84%EC%8A%A4%20%EB%B0%B0%ED%8F%AC%20%EB%B0%8F%20%ED%85%8C%EC%8A%A4%ED%8A%B8/) |
| 기본 3-2 | RAG 검색 및 응답 품질 평가 | [결과물](basicTasks/3-2%20RAG%20%EA%B2%80%EC%83%89%20%EB%B0%8F%20%EC%9D%91%EB%8B%B5%20%ED%92%88%EC%A7%88%20%ED%8F%89%EA%B0%80/) |
| 기본 3-3 | 오류 분석 및 품질 개선 | [결과물](basicTasks/3-3%20%EC%98%A4%EB%A5%98%20%EB%B6%84%EC%84%9D%20%EB%B0%8F%20%ED%92%88%EC%A7%88%20%EA%B0%9C%EC%84%A0/) |

### 도전 과업 결과물

| 번호 | 과업 | 결과물 |
| --- | --- | --- |
| 기본 1 도전 | 청킹 전략 비교 | [결과물](challengeTasks/1.%20%EC%B2%AD%ED%82%B9%20%EC%A0%84%EB%9E%B5%20%EB%B9%84%EA%B5%90/) |
| 기본 2 도전 | 키워드 검색 기능 추가 | [결과물](challengeTasks/2.%20%ED%82%A4%EC%9B%8C%EB%93%9C%20%EA%B2%80%EC%83%89%20%EA%B8%B0%EB%8A%A5%20%EC%B6%94%EA%B0%80/) |
| 기본 3 도전 | 검색 성능 정량 평가 | [결과물](challengeTasks/3.%20%EA%B2%80%EC%83%89%20%EC%84%B1%EB%8A%A5%20%EC%A0%95%EB%9F%89%20%ED%8F%89%EA%B0%80/) |

기본 과업과 도전 과업은 수행 당시의 코드, 평가 결과 및 보고서를 보관합니다. 실험용 코드와 서비스 구현 코드를 구분하여 관리합니다.

## 12. 테스트 결과 및 성능 평가

### 12.1. 청킹 전략 비교

기사 6건·질문 7개, 상위 4개 청크 및 최소 점수 0.3 기준의 비교 실험입니다. 동일한 500/50토큰 조건에서 다음 결과를 얻었습니다.

| 지표 | 기존 방식 C1 | 의미 기반 C2 (선정) |
| --- | ---: | ---: |
| Hit@4 | 1.000 | 1.000 |
| MRR@4 | 1.000 | 1.000 |
| 필수 근거 회수율 | 100% | 100% |
| 평균 검색 토큰 | 1,509.6 | 1,292.6 |
| 준비 시간 | 0.195초 | 0.671초 |
| 청크 수 | 13 | 19 |

C2는 검색 토큰을 약 14.4% 줄였으나 준비 시간은 증가했습니다. 문맥 보존과 토큰 크기 제어를 고려하여 500/50 조건을 선정하였습니다.

[청킹 전략 비교 보고서](challengeTasks/1.%20%EC%B2%AD%ED%82%B9%20%EC%A0%84%EB%9E%B5%20%EB%B9%84%EA%B5%90/VeriFive_%EA%B8%B0%EB%B3%B81_%EB%8F%84%EC%A0%84_%EC%B2%AD%ED%82%B9_%EC%A0%84%EB%9E%B5_%EB%B9%84%EA%B5%90.pdf)

### 12.2. BM25와 벡터 검색 비교

기사 242건·청크 871개에서 동일한 질문 18개를 비교하였습니다. 필수 근거 지표는 정확한 용어 및 우회 표현 질문 12개를 대상으로 산출했으며, 검색 시간은 전체 18개 질문 기준입니다.

| 지표 | 벡터 검색 | BM25 |
| --- | ---: | ---: |
| 필수 근거 확보율@4 | 77.1% | 68.8% |
| 전체 근거 충족 질문 | 8/12 | 7/12 |
| 검색 시간 중앙값 | 24.80 ms | 2.95 ms |

검색 시간은 색인 준비 후 질문 처리부터 상위 4개 청크 반환까지 측정한 것으로, 기사 수집·색인 생성·답변 생성 시간은 제외합니다. 의미 기반 벡터 검색은 이 실험에서 근거 확보율이 높았고, BM25는 검색 시간이 짧았습니다.

[BM25 비교 보고서](challengeTasks/2.%20%ED%82%A4%EC%9B%8C%EB%93%9C%20%EA%B2%80%EC%83%89%20%EA%B8%B0%EB%8A%A5%20%EC%B6%94%EA%B0%80/VeriFive_%EA%B8%B0%EB%B3%B82_%EB%8F%84%EC%A0%84_%ED%82%A4%EC%9B%8C%EB%93%9C_%EA%B2%80%EC%83%89_%EA%B8%B0%EB%8A%A5_%EC%B6%94%EA%B0%80.pdf)

### 12.3. 검색 성능 정량 평가 (Hit@k)

도전 과업 3에서는 화면에 나타난 4개 질문의 관련 기사 포함 여부를 수동 확인했습니다. 참고용 Hit@4는 4/4(100%)였으나, 정답 기사를 사전에 지정한 정식 검색 평가가 아니므로 전체 검색 정확도나 일반화된 성능으로 해석하지 않습니다. 정답 근거 데이터에 대한 정식 Hit@k·MRR 측정은 실험 코드와 구분합니다.

[검색 성능 평가 보고서](challengeTasks/3.%20%EA%B2%80%EC%83%89%20%EC%84%B1%EB%8A%A5%20%EC%A0%95%EB%9F%89%20%ED%8F%89%EA%B0%80/%EA%B2%80%EC%83%89%20%EC%84%B1%EB%8A%A5%20%EC%A0%95%EB%9F%89%20%ED%8F%89%EA%B0%80%20%E2%80%93%20Hit%40k%20%EA%B2%B0%EA%B3%BC%ED%91%9C%20%EB%B0%8F%20%EB%B6%84%EC%84%9D%20%EB%B3%B4%EA%B3%A0%EC%84%9C.docx) · [평가 코드](challengeTasks/3.%20%EA%B2%80%EC%83%89%20%EC%84%B1%EB%8A%A5%20%EC%A0%95%EB%9F%89%20%ED%8F%89%EA%B0%80/%EA%B8%B0%EB%B3%B8_3_%EB%8F%84%EC%A0%84_%EA%B2%80%EC%83%89_%EC%84%B1%EB%8A%A5_%EC%A0%95%EB%9F%89_%ED%8F%89%EA%B0%80%28%EC%BD%94%EB%93%9C%29.ipynb)

### 12.4. RAG와 no-RAG 비교

2026년 11월 11일 비교 실험: 기사 7건, 질문 6개, RAG와 no-RAG 각각 2회 반복, 총 24회 생성.

| 지표 | RAG | no-RAG |
| --- | ---: | ---: |
| 핵심사실 완전 재현율 | 31.8% (7/22) | 0.0% (0/22) |
| 기사 기준 근거 지지율 | 100.0% (10/10) | 23.8% (5/21) |

위 수치는 최종 발표 자료에 수록된 특정 실험 결과로, 전체 서비스의 정확도 또는 최신 코드의 재평가 결과를 의미하지 않습니다.

### 12.5. 자동 평가 기능

평가용 노트북은 근거 지지율, 평균 지지 유사도, 답변 관련도, 인용 정밀도 및 인용 포함 비율 등의 평가를 지원합니다. 정답 문장이 주어진 경우 추가 비교 지표를 계산하며 배치 평가 결과는 CSV로 출력할 수 있습니다. 기본 근거 지지율은 임베딩 유사도 기준이므로 독립적인 사실 검증과 동일하지 않습니다.

### 12.6. 서비스 및 응답 품질 테스트

질문별 검색 결과, RAG 응답 품질 실측 자료, 서비스 시연 및 오류 분석을 별도 결과물로 확인할 수 있습니다.

[질문별 벡터 검색](basicTasks/2-1%20%EB%B2%A1%ED%84%B0%20%EA%B2%80%EC%83%89%20%EA%B8%B0%EB%8A%A5%20%EA%B5%AC%ED%98%84/) · [RAG 검색 및 응답 품질 평가](basicTasks/3-2%20RAG%20%EA%B2%80%EC%83%89%20%EB%B0%8F%20%EC%9D%91%EB%8B%B5%20%ED%92%88%EC%A7%88%20%ED%8F%89%EA%B0%80/) · [서비스 시연](basicTasks/2-3%20%EC%B1%97%EB%B4%87%20%EC%84%9C%EB%B9%84%EC%8A%A4%20%EB%B0%8F%20API%20%EC%97%B0%EB%8F%99/%EC%84%9C%EB%B9%84%EC%8A%A4%20%EC%8B%A4%ED%96%89%20%EC%98%81%EC%83%81.mp4) · [오류 분석 보고서](basicTasks/3-3%20%EC%98%A4%EB%A5%98%20%EB%B6%84%EC%84%9D%20%EB%B0%8F%20%ED%92%88%EC%A7%88%20%EA%B0%9C%EC%84%A0/%EC%98%A4%EB%A5%98%20%EC%9C%A0%ED%98%95%EB%B3%84%20%EB%B6%84%EC%84%9D%20%EB%B3%B4%EA%B3%A0%EC%84%9C.pdf)

## 13. 문제 해결

| 문제 | 개선 내용 |
| --- | --- |
| SQ8 양자화 이후 유사도 고정 | IndexFlatIP로 전환, 원본 청크 임베딩 재생성 및 저장본 검증 |
| Colab 종료 이후 데이터 유실 및 반복 처리 | Drive 누적 저장·불러오기, 기사 중복 검사 |
| GPU 메모리 부족 | AWQ 모델 활용, vLLM 메모리 비율 및 모델 길이 설정, 메모리 선점 제한 |
| 다중 Agent 운영 복잡도 | 비교 실험 이후 단일 RAG를 기본 구조로 채택 |
| 기능 간 코드 의존성 | 클래스 기반 추상화 및 파이프라인 책임 분리 |

IndexFlatIP는 원본 float32 벡터를 압축하지 않고 저장하여 전체 벡터에 대한 정확한 내적 검색을 수행합니다. SQ8에서 IndexFlatIP로 전환한 사례는 특정 프로젝트에서 발생한 양자화 문제를 해결한 것이며, 모든 SQ8 인덱스에 동일한 오류가 발생한다는 뜻은 아닙니다.

## 14. 한계 및 개선 방향

- PostgreSQL 및 pgvector 등 데이터베이스 도입과 저장 데이터 갱신·동기화 개선
- 다중 사용자 환경의 동시성 제어 및 접근 제어
- 복합 주장별 독립적인 근거 검색 고도화
- 키워드 생성 시 신조어·합성어 및 고유명사 처리 개선
- 근거 부족, 기사 수집 실패, 판정과 생성 답변 간 불일치에 대한 품질 검사 강화
- 평가 데이터셋 및 검색·생성 품질 검증 범위 확대
- GPU 자원 및 응답 시간 최적화

팩트체크 결과는 수집 가능한 뉴스와 생성 모델의 분석에 의존하며 절대적인 사실 판정을 보장하지 않습니다. 원문 출처와 보도 시점을 함께 확인해야 합니다.

## 15. 팀원 소개 및 역할

| 이름 | 역할 | 담당 내용 |
| --- | --- | --- |
| 손창일 | 팀장 | 기사 수집·전처리·정제, 키워드 추출, 통합 일정 관리, 결과 정리·발표 |
| 마승민 | 팀원 | BGE-M3·FAISS·저장 안정화, 서비스 UI/UX 전반, 답변 평가지표 작성, 파이프라인 구성 |
| 이강혁 | 팀원 | 기사 청킹 전략·청킹 코드 구현, 추상화 메서드 작업, Github 연동, Google Drive 마운트작업 |
| 이상훈 | 팀원 | RAG 아키텍처·답변 생성, no-RAG 비교·근거 검증.LLM모델선정 |

## References
- [BAAI/bge-m3](https://huggingface.co/BAAI/bge-m3)
- [Qwen2.5-14B-Instruct-AWQ](https://huggingface.co/Qwen/Qwen2.5-14B-Instruct-AWQ)
- [FAISS](https://github.com/facebookresearch/faiss)
- [vLLM](https://github.com/vllm-project/vllm)
- [Sentence Transformers](https://github.com/UKPLab/sentence-transformers)
- [FastAPI](https://github.com/fastapi/fastapi)
- [BM25S](https://github.com/xhluca/bm25s)

---

**Team VeriFive · 2026**
