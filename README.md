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

<!-- 대표 서비스 화면 등록 후 아래에 이미지 삽입: ![서비스 화면](assets/service_input.png) -->

## 목차

- [프로젝트 소개](#1-프로젝트-소개)
- [주요 기능](#2-주요-기능)
- [시스템 아키텍처](#3-시스템-아키텍처)
- [기술 스택](#4-기술-스택)
- [핵심 구현](#5-핵심-구현)
- [소프트웨어 설계](#6-소프트웨어-설계)
- [서비스 및 API](#7-서비스-및-api)
- [기본 과업 및 도전 과업](#8-기본-과업-및-도전-과업)
- [성능 평가](#9-성능-평가)
- [문제 해결](#10-문제-해결)
- [프로젝트 구조](#11-프로젝트-구조)
- [실행 방법](#12-실행-방법)
- [한계 및 개선 방향](#13-한계-및-개선-방향)
- [팀 구성](#14-팀-구성)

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
| 영속적 저장 | Google Drive에 인덱스, 청크, 설정 누적 저장 및 복원 |
| RAG 답변 | 기사 근거 기반 한국어 답변, 인용 검사 및 출처 제공 |
| 팩트체크 | 생성된 근거 기반 답변을 활용한 주장 판정 |
| 답변 비교 | 실시간 수집 기반 RAG, 일반 LLM, 기존 저장 DB 기반 RAG 비교 |
| 배치 평가 | 여러 질문에 대한 순차 평가, 결과 집계 및 CSV 출력 |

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
        A --> X[응답 및 평가]
        N --> X
        D --> X
        X --> WEB
    end
    S <--> API[NAVER API Hub]
    V <--> DRIVE[(Google Drive)]
```

Colab에서 Python 파이프라인과 FastAPI 서버를 실행합니다. HTML·CSS·JavaScript 기반 화면은 FastAPI가 직접 제공합니다. 외부 접속이 필요한 경우 ngrok을 이용하며 GitHub Pages는 필수 실행 조건이 아닙니다.

Google Drive는 팀 공동 작업 및 운영 데이터 저장소로 사용하며 GitHub는 최종 코드, 문서, 실험 및 공개 가능한 데이터 스냅샷을 관리하는 저장소로 구성합니다.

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

## 5. 핵심 구현

### 5.1. 기사 수집 및 전처리

질문으로부터 검색어를 생성하고 검색 API 결과에서 관련 네이버 뉴스 URL을 확보합니다. 기사 제목, 본문, 언론사, 발행일 등 메타데이터를 추출하고 불필요한 문구, 빈 본문 및 중복 기사를 처리합니다. 이미 저장된 기사는 재사용할 수 있도록 구성합니다.

### 5.2. 하이브리드 청킹

문단 단위 분할, 인접 텍스트의 임베딩 거리 기반 의미 경계 검출, 토큰 상한에 따른 재분할을 결합합니다. 오버랩은 문맥 연속성을 유지하기 위해 적용합니다.

| 설정 | 값 |
| --- | --- |
| 기본 분할 단위 | 문단 |
| 청크 상한 | 500토큰 (제목 접두어 포함) |
| 최대 오버랩 | 50토큰 |
| 의미 경계 거리 백분위수 | 95 |
| Buffer size | 1 |
| Tokenizer | BAAI/bge-m3 |

### 5.3. 임베딩 및 벡터 저장

기사 제목과 청크 본문을 결합해 BGE-M3로 1024차원 Dense Vector를 생성하고 L2 정규화를 적용합니다. FAISS 인덱스와 청크 목록의 순서를 일치시켜 벡터 검색 결과를 원문에 연결합니다.

| 저장 파일 | 역할 |
| --- | --- |
| `article_vector.index` | FAISS IndexFlatIP 인덱스 |
| `article_chunks.json` | 청크 본문 및 기사 메타데이터 |
| `vector_config.json` | 벡터 저장 및 검증 설정 |

Google Drive에 세 파일을 함께 저장·복원합니다. 공개용 데이터 구성 및 복원 방법은 [data/README.md](data/README.md)를 참고합니다.

### 5.4. 벡터 검색

질문을 동일한 임베딩 모델로 변환하고 L2 정규화된 벡터 간 내적을 계산합니다. 이때 내적은 코사인 유사도에 해당합니다. 실시간 수집 경로에서는 현재 질문과 연결된 기사 ID를 기준으로 검색 결과를 제한합니다.

| 설정 | 값 |
| --- | --- |
| 인덱스 | IndexFlatIP |
| 차원 | 1024 |
| Top-k | 4 |
| 최소 유사도 | 0.2 |

### 5.5. RAG 답변 생성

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

DB-only RAG는 고정된 기사 ID 집합을 사용해 실시간 수집 이전의 데이터로 답변을 생성합니다.

## 6. 소프트웨어 설계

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
| `VectorLoadManager` | 저장 데이터 복원 |
| `VectorSearchManager` | 질문 임베딩 및 벡터 검색 |
| `VectorRepository` | 벡터 저장소 통합 관리 |
| `EvidencePipeline` | 기사 수집부터 벡터 저장까지의 처리 흐름 관리 |
| `RAGGenerator` | 모델 적재 및 RAG/no-RAG 답변 생성 |
| `EvalLog` | 평가 결과 기록 및 집계 |

공통 데이터 구조, 생성자·메서드 인자를 통한 의존성 전달, 내부 로직의 은닉화, 수집원 인터페이스 등을 활용합니다. Colab 기반 개발 환경을 고려하여 최종 구현은 노트북 형식으로 유지합니다.

## 7. 서비스 및 API

사용자 요청을 작업 큐에 등록하고 Job ID를 반환합니다. 프론트엔드는 진행률과 작업 상태를 조회하며 백엔드는 작업을 순차적으로 처리합니다.

| Method | Endpoint | 기능 |
| --- | --- | --- |
| GET | `/` | 메인 화면 |
| POST | `/api/ask` | 질문 처리 요청 |
| GET | `/api/ask/status/{job_id}` | 작업 상태 및 결과 조회 |
| POST | `/api/eval/batch` | 배치 평가 요청 |
| POST | `/api/db/freeze` | DB 스냅샷 기사 ID 갱신 |
| GET | `/api/eval/summary` | 누적 평가 결과 |
| GET | `/api/eval/csv/{job_id}` | 평가 결과 CSV 다운로드 |

<!-- assets/ 및 demo/에 공개 가능한 자료를 배치한 후 아래에 이미지와 영상 링크를 추가합니다. -->

## 8. 기본 과업 및 도전 과업

### 기본 과업 결과물

| 번호 | 과업 | 결과물 배치 위치 |
| --- | --- | --- |
| 기본 1-1 | 문서 데이터 수집 및 전처리 | `deliverables/01-1_data_preprocessing/` |
| 기본 1-2 | 문서 청킹 및 임베딩 구성 | `deliverables/01-2_chunking_embedding/` |
| 기본 1-3 | RAG 서비스 아키텍처 설계 | `docs/architecture/` |
| 기본 2-1 | 질문별 벡터 검색 | `deliverables/02-1_vector_retrieval/` |
| 기본 2-2 | RAG 기반 답변 생성 | `deliverables/02-2_rag_generation/` |
| 기본 2-3 | 챗봇 서비스 및 API 연동 | `deliverables/02-3_service_integration/`, `demo/` |
| 기본 3-1 | 챗봇 서비스 배포 및 테스트 | `deliverables/03-1_deployment_test/` |
| 기본 3-2 | RAG 검색 및 응답 품질 평가 | `deliverables/03-2_quality_evaluation/` |
| 기본 3-3 | 오류 분석 및 품질 개선 | `deliverables/03-3_error_analysis/` |

### 도전 과업 결과물

| 번호 | 과업 | 결과물 배치 위치 |
| --- | --- | --- |
| 기본 1 도전 | 청킹 전략 비교 | `experiments/01_chunking_comparison/` |
| 기본 2 도전 | 키워드 검색 기능 추가 (BM25) | `experiments/02_keyword_retrieval/` |
| 기본 3 도전 | 검색 성능 정량 평가 (Hit@k) | `experiments/03_retrieval_evaluation/` |

기본 과업과 도전 과업은 수행 당시의 코드, 평가 결과 및 보고서를 함께 보관합니다. 실험용 코드와 최신 서비스 구현 코드는 구분합니다.

## 9. 성능 평가

### 9.1. 청킹 전략 비교

크기 기반, 의미 기반, 하이브리드 청킹을 비교하여 문맥 보존과 토큰 크기 제어를 고려한 하이브리드 청킹을 최종 적용하였습니다. 상세 비교 결과는 기본 1 도전 과업 보고서에서 다룹니다.

### 9.2. 검색 방식 및 성능 비교

BM25의 키워드 기반 검색과 BGE-M3의 의미 기반 벡터 검색을 비교하였습니다. 검색 성능 정량 평가에서는 정답 근거에 대한 Hit@k 등을 다룹니다. 해당 실험은 기본 2·3 도전 과업 결과물과 구분하여 확인할 수 있습니다.

### 9.3. RAG와 no-RAG 비교

2026년 11월 11일 비교 실험: 기사 7건, 질문 6개, RAG와 no-RAG 각각 2회 반복, 총 24회 생성.

| 지표 | RAG | no-RAG |
| --- | ---: | ---: |
| 핵심사실 완전 재현율 | 31.8% (7/22) | 0.0% (0/22) |
| 기사 기준 근거 지지율 | 100.0% (10/10) | 23.8% (5/21) |

위 수치는 최종 발표 자료에 수록된 특정 실험 결과로, 전체 서비스의 정확도 또는 최신 코드의 재평가 결과를 의미하지 않습니다.

### 9.4. 자동 평가 기능

최신 노트북은 근거 지지율, 평균 지지 유사도, 답변 관련도, 인용 정밀도 및 인용 포함 비율 등의 평가를 지원합니다. 정답 문장이 주어진 경우 추가 비교 지표를 계산하며 배치 평가 결과는 CSV로 출력할 수 있습니다. 기본 근거 지지율은 임베딩 유사도 기준이므로 독립적인 사실 검증과 동일하지 않습니다.

## 10. 문제 해결

| 문제 | 개선 내용 |
| --- | --- |
| SQ8 양자화 이후 유사도 고정 | IndexFlatIP로 전환, 원본 청크 임베딩 재생성 및 저장본 검증 |
| Colab 종료 이후 데이터 유실 및 반복 처리 | Drive 누적 저장·복원, 기사 중복 검사 |
| GPU 메모리 부족 | AWQ 모델 활용, vLLM 메모리 비율 및 모델 길이 설정, 메모리 선점 제한 |
| 다중 Agent 운영 복잡도 | 비교 실험 이후 단일 RAG를 기본 구조로 채택 |
| 기능 간 코드 의존성 | 클래스 기반 추상화 및 파이프라인 책임 분리 |

IndexFlatIP는 원본 float32 벡터를 압축하지 않고 저장하여 전체 벡터에 대한 정확한 내적 검색을 수행합니다. SQ8 전환 사례는 특정 프로젝트에서 발생한 양자화 문제를 해결한 것이며, 모든 SQ8 인덱스에 동일한 오류가 발생한다는 뜻은 아닙니다.

## 11. 프로젝트 구조

```text
VeriFive/
├── README.md
├── notebooks/
│   └── VeriFive.ipynb                        # 최신 평가용 (6) 배치 예정
├── docs/
│   ├── 프로젝트_기획서.pdf
│   ├── 최종_발표자료.pptx
│   └── architecture/
├── deliverables/
│   ├── 01-1_data_preprocessing/
│   ├── 01-2_chunking_embedding/
│   │   └── results/
│   ├── 02-1_vector_retrieval/
│   │   └── results/
│   │       ├── json/
│   │       └── screenshots/
│   ├── 02-2_rag_generation/
│   ├── 02-3_service_integration/
│   ├── 03-1_deployment_test/
│   ├── 03-2_quality_evaluation/
│   │   └── results/
│   └── 03-3_error_analysis/
├── experiments/
│   ├── 01_chunking_comparison/
│   │   └── results/
│   ├── 02_keyword_retrieval/
│   │   └── results/
│   └── 03_retrieval_evaluation/
├── data/
│   ├── README.md
│   ├── vector_store/
│   └── samples/
├── assets/
└── demo/
```

최신 평가용 노트북에는 서비스 실행 기능이 포함되어 있습니다. 이전 서비스 배포용 노트북은 최신 버전이 아니므로 메인 코드로 사용하지 않습니다.

<!-- 저장소에 파일을 배치한 후 위 경로 및 파일명을 실제 구성과 일치시키고, 보고서와 화면의 상대 링크를 추가합니다. 공개 전 .gitignore를 별도로 구성하고 비밀값 및 실행 출력 내용을 확인합니다. -->

## 12. 실행 방법

### 실행 환경

- Google Colab GPU 런타임 (NVIDIA L4 권장)
- Google Drive
- NAVER API Hub 뉴스 검색 이용 권한
- ngrok 계정 및 인증 토큰

### 환경 설정 및 실행

1. `notebooks/VeriFive.ipynb`를 Colab에서 엽니다.
2. GPU 런타임을 설정한 뒤 패키지 설치 셀을 실행합니다.
3. Colab 보안 비밀에 아래 인증 정보 이름을 등록하고 노트북 접근을 허용합니다.
4. Google Drive를 마운트하고 `SAVE_DIR`을 자신의 환경에 맞게 설정합니다.
5. 수집·전처리, 청킹·임베딩, 벡터 저장·복원·검색, RAG 및 파이프라인 관련 셀을 순서대로 실행합니다.
6. 평가 기능(CELL 22)을 초기화한 뒤 CELL 24의 UI 구현부를 실행합니다. 주석 처리된 GitHub 연동 셀은 필수 실행 단계가 아닙니다.
7. ngrok URL을 통해 웹 인터페이스에 접속합니다. Colab 런타임 및 서버가 실행 중이어야 합니다.

| Colab Secret | 설명 |
| --- | --- |
| `NAVER_CLIENT_ID` | NAVER API Hub Client ID |
| `NAVER_CLIENT_SECRET` | NAVER API Hub Client Secret |
| `NGROK_TOKEN` | ngrok 인증 토큰 |

인증 정보는 GitHub에 저장하지 않습니다. 외부 접속용 터널과 평가 API는 개발·시연 환경에 해당하며, 공개 운영 전 인증과 접근 제어 등의 보완이 필요합니다.

## 13. 한계 및 개선 방향

- PostgreSQL 및 pgvector 등 데이터베이스 도입과 저장 데이터 갱신·동기화 개선
- 다중 사용자 환경의 동시성 제어 및 접근 제어
- 복합 주장별 독립적인 근거 검색 고도화
- 키워드 생성 시 신조어·합성어 및 고유명사 처리 개선
- 근거 부족, 기사 수집 실패, 판정과 생성 답변 간 불일치에 대한 품질 검사 강화
- 평가 데이터셋 및 검색·생성 품질 검증 범위 확대
- GPU 자원 및 응답 시간 최적화

팩트체크 결과는 수집 가능한 뉴스와 생성 모델의 분석에 의존하며 절대적인 사실 판정을 보장하지 않습니다. 원문 출처와 보도 시점을 함께 확인해야 합니다.

## 14. 팀 구성

| 이름 | 역할 | 담당 내용 |
| --- | --- | --- |
| 손창일 | 팀장 | 기사 수집·전처리·정제, 프로젝트 관리 |
| 마승민 | 팀원 | 임베딩·벡터 DB, UI/UX, 답변 평가 |
| 이강혁 | 팀원 | 청킹 전략·구현, 코드 추상화, Google Drive 연동 |
| 이상훈 | 팀원 | RAG 아키텍처, 답변 생성 및 근거 검증 |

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
