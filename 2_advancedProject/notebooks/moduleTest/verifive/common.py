# CELL 2. import·환경 설정·Neon 연결·공통 데이터 클래스(Article) 정의
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
import csv                               # CSV 파일 입출력
import hashlib                          # 정제 본문 중복 판별용 SHA-256 해시
import json, re, html as htmlmod, requests   # JSON·정규식·HTML 엔티티 해제(htmlmod)·HTTP 요청
import os                               # 환경 변수·경로
import time                             # 대기(sleep)·시간 측정
import traceback                         # 오류 상세 내용 출력
import uuid, queue                      # 고유 ID 생성 / 작업 대기열
import threading, uvicorn                 # 스레드 / 웹 서버 실행
from abc import ABC, abstractmethod    # 추상 클래스(인터페이스) 정의
from collections import Counter          # 키워드 후보 출현 횟수 집계
from concurrent.futures import ThreadPoolExecutor   # 여러 기사 본문을 병렬로 수집
from copy import deepcopy               # 객체 깊은 복사
from dataclasses import dataclass, field   # 데이터 클래스 정의
from pathlib import Path                 # 파일·폴더 경로
from typing import Optional, Any, Callable   # 타입 힌트 및 콜백 함수 타입
from unicodedata import normalize        # 유니코드 NFKC 정규화(전각·반각 등 호환 문자 통일)
from urllib.parse import urlparse, parse_qs, parse_qsl, urlencode, urlsplit, urlunsplit   # URL 분해·조립·쿼리 처리

import cutlass                          # vLLM 구동용 CUTLASS DSL (앞 셀에서 설치·경로 등록)
import faiss                            # 벡터 인덱스 생성·유사도 검색
import numpy as np                      # 벡터 배열 연산
from bs4 import BeautifulSoup             # HTML 파싱
from fastapi import FastAPI, HTTPException   # 웹 API 프레임워크와 HTTP 오류
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse   # 응답 형식
from google.colab import userdata # Colab 보안 비밀(API 키 등) 읽기
#from google.colab import drive # Drive 마운트
from pydantic import BaseModel          # 요청 본문 데이터 모델
from pyngrok import ngrok                # 외부 접속용 ngrok 터널
from sentence_transformers import SentenceTransformer   # 임베딩 모델 로딩

# Google Drive를 /content/drive 에 마운트 (아래 SAVE_DIR 폴더에 접근하기 위함)
#drive.mount("/content/drive")

# vLLM이 별도 프로세스를 띄우지 않고 현재 프로세스 안에서 실행되도록 함 (멀티프로세싱 끔)
os.environ["VLLM_ENABLE_V1_MULTIPROCESSING"] = "0"
# 아래 3줄: 다른 프레임워크가 GPU 메모리를 미리 차지하지 않도록 설정 (GPU는 임베딩·vLLM이 사용)
os.environ["XLA_PYTHON_CLIENT_PREALLOCATE"] = "false"   # JAX가 GPU 메모리를 미리 선점하지 못하게 함
os.environ["TF_FORCE_GPU_ALLOW_GROWTH"] = "true"        # TensorFlow가 필요한 만큼만 GPU 메모리를 늘려 쓰게 함
os.environ["JAX_PLATFORMS"] = "cpu"                     # JAX는 CPU만 쓰도록 강제

# 청킹 결과·벡터 DB(인덱스·청크·설정 파일)를 저장할 Google Drive 폴더 경로
#SAVE_DIR = "/content/drive/MyDrive/VeriFive (kt 생성형 AI 팀 프로젝트 공유 문서함)/chunking_vectorDB"

