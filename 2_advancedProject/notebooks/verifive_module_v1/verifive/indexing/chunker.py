"""ArticleChunker — 기사 객체 목록을 의미 기반 청크 목록으로 변환. 노트북 CELL 11.

__chunk_article 처리 흐름 요약 (5단계)
  1) 토큰 예산 계산: 청크 상한, 제목 접두어를 뺀 본문 상한, 문맥 임베딩 상한
  2) 문장 분해: 본문 → 문단 → 문장 (너무 긴 문장은 토큰 단위로 쪼갬), 문장마다 소속 위치(positions) 기록
  3) 의미 경계 탐지: 문장별로 앞뒤 문맥을 임베딩 → 인접 문맥 간 코사인 거리 → 상위 백분위 거리를 경계로
  4) 묶기: 소속 위치가 바뀌거나 의미 경계를 만나면 새 단위(units)로 끊음
  5) 청크 확정: 토큰 상한을 넘거나 의미 경계를 만나면 청크를 확정하고, 뒤쪽 일부를 다음 청크에 겹침(오버랩)
"""
from __future__ import annotations

import re

import numpy as np

from ..settings import ChunkConfig


class ArticleChunker:
    """공개 인터페이스: chunk(articles) -> list[dict] (청크 형식은 domain.py 참고).

    model: 문맥 임베딩을 계산하는 모델 (SentenceTransformer 형태, tokenizer 속성 사용)
    config: ChunkConfig. 생략하면 기본값
    """

    def __init__(self, model, config=None):
        self.__model = model                  # 문맥 임베딩용 모델
        self.__tokenizer = model.tokenizer    # 토큰 수 계산용 토크나이저 (모델에 딸린 것을 그대로 사용)
        self.__config = config if config is not None else ChunkConfig()

    def chunk(self, articles):
        chunks = []
        for article in articles:
            chunks.extend(self.__chunk_article(article))   # 기사마다 청킹해서 하나의 목록으로 합침
        return chunks

    def __token_count(self, text):
        # 특수 토큰을 빼고 순수 텍스트의 토큰 수만 센다
        return len(self.__tokenizer.encode(text, add_special_tokens=False))

    def __split_sentences(self, text):
        # 문장 부호(. ! ? 。 ！ ？) 바로 뒤이면서, 그 뒤가 공백이거나 문자열 끝인 위치에서 자른다.
        # "3.5%"처럼 부호 뒤에 공백이 바로 오지 않으면 자르지 않는다. 빈 조각은 제거.
        return [part for part in re.split(r"(?<=[.!?。！？])(?=\s|$)", text) if part]

    def __split_to_fit(self, text, limit):
        # 상한 이내의 텍스트는 그대로 반환 (빈 문자열이면 빈 목록)
        if self.__token_count(text) <= limit:
            return [text] if text else []

        parts = []
        for sentence in self.__split_sentences(text):                      # 먼저 문장 단위로 나눠 보고
            ids = self.__tokenizer.encode(sentence, add_special_tokens=False)
            if len(ids) <= limit:
                parts.append(sentence)                                     # 문장 하나가 상한 이내면 그대로 사용
            else:
                # 문장 하나도 상한을 넘으면 토큰 id를 limit개씩 잘라 다시 텍스트로 복원
                parts.extend(
                    self.__tokenizer.decode(ids[i:i + limit], skip_special_tokens=True)
                    for i in range(0, len(ids), limit)
                )
        return parts

    def __tail_within_budget(self, text, budget):
        # 다음 청크에 겹칠 뒤쪽 텍스트. 1순위: 문장 단위 / 2순위: 단어 단위(공백 + 비공백 덩어리)
        for parts in (
            self.__split_sentences(text),
            re.findall(r"\s*\S+", text),
        ):
            tail = ""
            for part in reversed(parts):                            # 뒤에서부터 하나씩 앞에 붙여 나감
                if self.__token_count(part + tail) > budget:        # 예산을 넘으면 중단
                    break
                tail = part + tail
            if tail:
                return tail
        return ""                                                   # 단어 하나도 예산에 안 들어가면 겹침 없음

    def __chunk_article(self, article):
        config = self.__config
        # ── 1단계: 토큰 예산 계산 ──
        # 청크 상한 = 설정값과 (토크나이저 한도 - 특수 토큰 자리) 중 작은 값. 설정값이 그대로 상한이 된다.
        limit = min(config.max_tokens, self.__tokenizer.model_max_length - config.reserve_tokens)

        # 임베딩할 때 본문 앞에 붙는 제목 접두어: input_template에서 {text} 앞부분 (ChunkEmbedder와 같은 형식)
        prefix = config.input_template.split("{text}")[0].format(title=article.title or "")
        # 본문이 쓸 수 있는 토큰 수 = 청크 상한 - 접두어 토큰 수
        body_limit = limit - self.__token_count(prefix)

        # 의미 분석용 문맥(앞뒤 문장을 합친 텍스트)이 넘지 말아야 할 토큰 수
        context_limit = min(
            self.__tokenizer.model_max_length,
            self.__model.max_seq_length,
        )
        context_limit -= self.__tokenizer.num_special_tokens_to_add(pair=False)   # 특수 토큰 자리 제외

        # ── 2단계: 문장 분해 ──
        # sentences: 문장 목록, positions: 각 문장이 속한 '기본 단위'의 번호
        sentences, positions = [], []
        # 본문을 빈 줄 기준으로 문단으로 나누고, 공백뿐인 문단은 제거
        paragraphs = [
            p.strip()
            for p in re.split(r"\n\s*\n", article.body)
            if p.strip()
        ]

        for paragraph in paragraphs:
            # 기본 단위: 'sentence' 전략이면 문단을 문장들로, 'paragraph' 전략이면 문단 전체를 하나로
            units = (
                self.__split_sentences(paragraph)
                if config.split_strategy == "sentence"
                else [paragraph]
            )
            for unit in units:
                base = len(positions)    # 이 기본 단위에 속하는 문장들이 공유할 번호
                for sentence in self.__split_sentences(unit):
                    # 문장이 문맥 한도를 넘으면 토큰 단위로 쪼갬
                    parts = self.__split_to_fit(sentence, context_limit)
                    sentences.extend(parts)
                    positions.extend([base] * len(parts))   # 쪼개진 조각들도 같은 단위 번호를 가짐

        # ── 3단계: 의미 경계 탐지 ──
        boundaries = set()      # 새 청크가 시작되어야 할 문장 번호 집합
        if len(sentences) > 1:
            contexts = []
            for i in range(len(sentences)):
                # i번째 문장 기준으로 앞뒤 buffer_size개 문장을 포함하는 범위
                left = max(0, i - config.buffer_size)
                right = min(len(sentences), i + config.buffer_size + 1)

                # 문맥이 토큰 한도를 넘으면 더 먼 쪽부터 한 문장씩 줄임 (i번째 문장은 항상 유지)
                while self.__token_count(
                    " ".join(sentences[left:right])
                ) > context_limit:
                    if i - left >= right - i - 1 and left < i:
                        left += 1       # 왼쪽이 더 멀거나 같으면 왼쪽을 줄임
                    else:
                        right -= 1      # 아니면 오른쪽을 줄임

                contexts.append(" ".join(sentences[left:right]))

            # 문맥별 임베딩 (문장 하나보다 주변 흐름을 반영해 경계 판단이 안정적)
            vectors = self.__model.encode(
                contexts,
                batch_size=config.batch_size,
                show_progress_bar=False,
                convert_to_numpy=True,
            ).astype("float32")

            vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)   # 길이를 1로 맞춤 (내적 = 코사인 유사도)
            # 인접한 두 문맥의 코사인 거리 = 1 - 유사도. 값이 클수록 주제가 많이 바뀐 지점
            distances = np.clip(
                1 - np.sum(vectors[:-1] * vectors[1:], axis=1),
                0,
                2,
            )
            # 거리 분포의 상위 (100 - 백분위)% 지점을 경계로 삼는 임계값. 기본 95 → 상위 5%
            threshold = np.percentile(
                distances, config.breakpoint_percentile
            )
            # 거리가 임계값을 넘는 지점의 '다음 문장 번호'를 경계로 기록 (i번과 i+1번 사이 → i+1번부터 새 청크)
            boundaries = set(
                (np.flatnonzero(distances > threshold) + 1).tolist()
            )

        # ── 4단계: 묶기 ──
        units, breaks = [], set()      # units: 묶인 텍스트 조각들, breaks: 의미 경계로 시작하는 units 위치
        group, previous_base = "", None

        for i, sentence in enumerate(sentences):
            # 소속 단위가 바뀌었거나 의미 경계를 만나면, 지금까지 모은 group을 확정
            if group and (positions[i] != previous_base or i in boundaries):
                units.extend(self.__split_to_fit(group, body_limit))   # 본문 상한을 넘으면 더 쪼개서 추가
                group = ""

            if i in boundaries:
                breaks.add(len(units))     # 다음에 추가될 unit의 위치를 '의미 경계'로 기록

            group += sentence
            previous_base = positions[i]

        units.extend(self.__split_to_fit(group, body_limit))   # 마지막 group도 확정

        # ── 5단계: 청크 확정 + 오버랩 ──
        segments, current = [], ""    # segments: 완성된 청크 텍스트들, current: 만들고 있는 청크
        for i, unit in enumerate(units):
            # current와 unit 사이에 공백이 필요하면 한 칸 넣음 (이미 공백이 있으면 생략)
            glue = (
                " "
                if current
                and not current[-1].isspace()
                and not unit[0].isspace()
                else ""
            )

            # 의미 경계가 아니고, 붙여도 본문 상한 이내면 현재 청크에 이어 붙이고 다음으로
            if (
                i not in breaks
                and self.__token_count(current + glue + unit) <= body_limit
            ):
                current += glue + unit
                continue

            # 여기까지 왔다면 현재 청크를 확정해야 함 (의미 경계이거나 상한 초과)
            if current:
                segments.append(current)

            # 확정한 청크의 뒤쪽 일부를 다음 청크의 앞부분으로 겹침
            tail = self.__tail_within_budget(
                current, config.overlap_tokens
            )
            glue = (
                " "
                if tail
                and not tail[-1].isspace()
                and not unit[0].isspace()
                else ""
            )
            # 겹침 + 새 unit이 상한 이내면 함께 쓰고, 넘으면 겹침 없이 unit만 사용
            current = (
                tail + glue + unit
                if self.__token_count(tail + glue + unit) <= body_limit
                else unit
            )

        if current:
            segments.append(current)    # 마지막 청크 확정

        article_id = article.url    # 기사 ID로 URL을 사용

        return [{
            "chunk_id": f"{article_id}_chunk{i:04d}",       # 청크 고유 ID: URL + 4자리 번호
            "article_id": article_id,                       # 소속 기사 ID
            "chunk_index": i,                               # 기사 안에서의 청크 순번
            "text": text,                                   # 청크 본문 (제목 접두어 제외)
            "token_count": self.__token_count(text),        # 본문만의 토큰 수
            "embedding_token_count": self.__token_count(prefix + text),   # 제목 접두어 포함 토큰 수 (모델 입력 기준)
            "metadata": {
                "title": article.title,
                "url": article.url,
                "press": article.press,
                "published_at": article.published_at,
                "warnings": list(article.warnings),         # 전처리에서 생긴 경고 목록 복사
            },
        } for i, text in enumerate(segments)]
