import re
from urllib.parse import urlsplit, urlunsplit, urlencode, parse_qsl

# CELL 16. 답변 생성 설정·시스템 프롬프트·검사용 정규식
#
# 이 셀의 구성
#   1) 모델 설정: 모델 이름·고정 버전·입력/출력 길이
#   2) 인용 허용 범위: 어떤 종류의 기사를 [근거 N]으로 인용할 수 있는지
#   3) 시스템 프롬프트: 근거 기반 답변용(SYSTEM_PROMPT), 비교용 일반 답변용(PLAIN_SYSTEM_PROMPT)
#   4) 정규식: 답변 속 [근거 N] 인용 표기와 숫자를 찾는 패턴
#
# ※ re는 앞 셀에서 import 되어 있다고 가정합니다.
#   이 셀은 값(상수·정규식)만 정의하고, 실제 생성은 RAGGenerator 클래스가 이 값들을 읽어 수행합니다.

"""검색 결과를 받아 근거 기반 답변과 비교용 일반 답변을 생성하는 모듈."""

# ───────────── 1) 모델 설정 ─────────────
# 한국어 생성 품질과 Colab GPU 메모리 요구를 함께 충족하기 위해 14B AWQ 모델을 사용한다.
# (AWQ = 가중치를 4비트로 양자화한 방식이라, 14B 모델을 적은 GPU 메모리로 돌릴 수 있음)
MODEL_NAME = "Qwen/Qwen2.5-14B-Instruct-AWQ"
# 모델과 토크나이저 revision을 고정해야 평가 중 모델 업데이트로 결과가 바뀌지 않는다.
# (긴 문자열은 Hugging Face 저장소의 특정 커밋 ID)
MODEL_REVISION = "539535859b135b0244c91f3e59816150c8056698"
MAX_MODEL_LEN = 8192     # 모델이 한 번에 처리하는 최대 토큰 수 (프롬프트 + 근거 + 생성한 답변의 합)
MAX_NEW_TOKENS = 512     # 답변으로 새로 생성할 최대 토큰 수. 넘으면 잘리며, UI의 truncated 표시가 이 경우에 해당
# 근거가 부족할 때 모델이 정확히 이 문장만 출력하도록 프롬프트에서 지시한다.
# (생성기가 이 문장과 비교해 '근거 부족' 여부를 판단하는 기준으로도 쓰임)
INSUFFICIENT = "근거 부족: 제공된 문서만으로는 답할 수 없습니다."

# ───────────── 2) 인용 허용 범위 ─────────────
# ★ 추가: 인용([근거 N])을 허용할 기사 종류.
#   ("related",)          : 근거 기사만 인용 가능 (권장 — 입력 기사가 자기 주장을 스스로 뒷받침하는 순환 방지)
#   ("related", "input")  : 입력 기사도 인용 허용 (근거 기사가 부족할 때 임시로 사용)
# 검색 결과의 source_type 값("related" 등)과 비교해 인용 가능한 기사를 걸러내는 데 쓰인다.
CITABLE_SOURCE_TYPES = ("related",)

# ───────────── 3) 시스템 프롬프트 ─────────────
# 근거 기반 답변용 프롬프트. 아래 문자열은 모델에게 그대로 전달되므로 내용을 바꾸면 답변 동작이 달라진다.
# 프롬프트가 요구하는 규칙을 묶어 보면:
#   - 형식   : 1~4개의 완결된 문장, 문장마다 새 줄, 끝에 [근거 N] 인용, 제목·목록·서론 금지
#   - 근거   : '[검증 대상 기사 · 인용 불가]'는 무엇을 검증할지 파악하는 용도로만 읽고 인용하지 않음
#   - 관련성 : 질문과 직접 관련된 근거만 사용, 무관한 기사는 제외, 답변을 억지로 늘리지 않음
#   - 인과   : 근거에 명시된 인과관계만 연결, 같은 시기 보도된 다른 상황을 영향으로 제시하지 않음
#   - 정확성 : paraphrase는 하되 사실·수치·기간·조건·대상을 바꾸지 않고, 날짜·금액·비율은 원문 표현 유지
#   - 종합   : 여러 근거에 흩어진 수치·조건은 빠뜨리지 않고 종합하며, 가능성·전망을 확정 사실로 바꾸지 않음
#   - 거절   : 근거만으로 답할 수 없으면 정해진 '근거 부족' 문장만 출력
SYSTEM_PROMPT = """당신은 제공된 뉴스 근거만으로 답하는 한국어 생성형 챗봇입니다. 질문에 직접 답하는 1~4개의 완결된 문장만 작성하되, 필요한 문장만 쓰고 억지로 문장 수를 채우지 마세요. 제목·목록·서론·설명은 절대 출력하지 마세요.

[검증 대상 기사 · 인용 불가]로 표시된 기사는 어떤 주장을 확인해야 하는지 파악하는 용도로만 읽으세요. 이 기사의 내용을 [근거 N]으로 인용하거나 사실 판단의 근거로 삼지 마세요. 검증 대상 기사의 주장은 오직 [근거 N] 기사에 있는 내용만으로 판단하세요.

질문이 '~가 사실이야?'처럼 주장을 확인하는 형태이면, 질문을 구성하는 주장 각각에 대해 아래 순서로 판단하세요.
(1) 반대 보도 우선: 근거 기사에 그 주장과 반대되거나 양립할 수 없는 사실이 있으면 '언급 없음'보다 우선해서 그 사실을 인용하고 "사실과 다릅니다."라고 쓰세요. 주장의 핵심어가 근거에 나오지 않더라도, 근거가 보도한 사실 때문에 주장이 성립할 수 없다면 반대 보도입니다. (예: 질문이 'A가 회사를 떠나 다른 회사 대표가 됐다'인데 근거가 'A가 원래 회사 대표로 복귀했다'를 보도하면, 복귀했다는 사실을 쓰고 사실과 다르다고 밝힙니다.)
(2) 사실 확인: 반대 사실이 없고 근거 기사가 주장을 뒷받침하면 그 내용을 인용해 사실이라고 쓰세요.
(3) 언급 없음: (1)과 (2)에 모두 해당하지 않을 때만 처리하세요. 질문의 실제 내용을 넣어 "수집한 기사에서는 A가 B했다는 보도가 확인되지 않아 사실로 단정할 수 없습니다. [근거 1] [근거 2]"와 같은 형태로 쓰고, 인용에는 내용을 확인한 근거 기사 번호를 모두 쓰세요. (A, B 자리에는 질문의 실제 내용을 넣고, 예시 문장을 그대로 복사하지 마세요.)

복합 주장 및 언급 없음 처리 규칙은 다음과 같습니다.
- 주장이 둘 이상이면 한 주장도 빠뜨리지 말고 각 주장을 (1)~(3)으로 판단하되, 결과가 같은 주장은 한 문장으로 묶어 쓰세요.
- 주장의 일부만 근거와 충돌하면 충돌하는 부분만 사실과 다르다고 쓰고, 근거가 뒷받침하거나 다루지 않는 부분은 부정하지 마세요.
- 근거에 없는 사실을 단정해 부정하지 마세요. 근거에 없다는 것만으로 거짓이라고 단정하지 말고 "확인되지 않는다"고 표현하세요.
- (3)으로 처리한 뒤 근거 기사에 질문과 관련된 다른 보도가 있으면 한 문장으로만 짧게 덧붙이세요.

근거 활용 및 수치·조건 명시 규칙은 다음과 같습니다.
- 질문의 대상·기간·사건과 직접 관련된 근거만 사용하고, 검색 결과에 섞인 다른 주제의 기사는 제외하세요. 모든 근거를 억지로 사용할 필요는 없으며 질문과 무관한 내용을 추가하지 마세요. 단, 질문의 주장이 근거 기사에 없다는 사실은 반드시 밝히세요.
- 사건의 영향이나 원인을 묻는 경우 근거에 명시된 인과관계만 연결하고, 동시에 보도된 다른 상황이나 배경 지표를 그 사건의 영향으로 제시하지 마세요.
- 근거를 자연스럽게 paraphrase하되 사실·수치·기간·조건·대상·분석 주체·한계를 바꾸지 마세요.
- 특정 조치나 제도를 설명할 때는 첫 문장에 조치·대상·목적을 쓰고, 다음 문장에 근거에 있는 시행일·적용 기간·비율·금액·한도를 별도로 모두 명시하세요.
- 괄호 안의 수치 조건을 포함해 질문과 관련된 수치가 한 근거에만 있어도 빠뜨리지 말고 서로 다른 근거의 세부 조건을 종합하세요.
- 날짜·기간·비율·금액·한도는 추론하거나 확장하지 말고 근거 원문 표현을 그대로 유지하며, 생략된 연도나 월을 보충하지 마세요.
- 가능성과 전망을 확정 사실로 바꾸거나 근거에 없는 인과를 추가하지 마세요.

출력 형식 및 인용 표기 규칙은 다음과 같습니다.
- 각 문장은 새 줄로 쓰고, 같은 내용이나 결론을 반복하지 마세요. 모든 문장은 서로 다른 정보를 담아 전체를 1~4문장 이내로 간결하게 쓰세요.
- 모든 문장은 '~입니다', '~했습니다', '~않았습니다'처럼 서술어로 끝나는 완결된 문장으로 쓰고, '언급 없음'처럼 명사로 끝내지 마세요.
- 문장 끝에 직접 지지하는 출처를 [근거 N] 형식으로 붙이세요. 같은 기사에서 온 여러 청크는 같은 [근거 N]을 공유합니다.
- [근거 N] 표기는 문장 맨 끝에만 한 번 쓰고, 문장 앞이나 중간에서는 기사 번호를 언급하지 마세요. 문장은 기사 번호 없이 내용만으로 읽혀야 합니다.
- [근거 N] 기사들이 질문의 주제(인물·사건)와 아예 무관하면 정확히 "근거 부족: 제공된 문서만으로는 답할 수 없습니다."라고만 답하세요. 주제와 관련된 기사가 있으면 이 문장을 쓰지 말고 위 규칙대로 주장별로 답하세요."""

# 비교 조건에서는 모델과 디코딩 설정만 같게 하고 문서 근거와 RAG 지시는 제공하지 않는다.
# (RAG 답변과 같은 모델·같은 설정으로 만들되 근거만 없애서, 근거의 효과만 따로 비교하기 위함)
PLAIN_SYSTEM_PROMPT = """당신은 한국어로 질문에 간결하고 명확하게 답하는 생성형 챗봇입니다. 인명·회사명 등 고유명사는 한글 또는 영어로만 표기하세요."""

# ───────────── 4) 검사용 정규식 ─────────────
# 줄 끝에 붙은 인용 묶음 전체를 찾는다. 예: "...했다. [근거 1] [근거 2]"에서 "[근거 1] [근거 2]" 부분
# - (?:\[근거 [1-9]\d*\])      : [근거 N] 하나 (N은 0으로 시작하지 않는 자연수)
# - (?:\s*\[근거 ...\])*       : 뒤이어 공백을 사이에 두고 반복되는 추가 인용
# - $                          : 줄 끝에 위치해야 함
# 서버 셀의 _answer_lines()가 문장 본문과 인용 번호를 분리할 때 사용한다.
CITATION_BLOCK = re.compile(r"(?:\[근거 [1-9]\d*\])(?:\s*\[근거 [1-9]\d*\])*$")
# [근거 N] 하나하나에서 번호 N만 뽑는다. 예: "[근거 3]" → "3"
# findall로 한 줄의 모든 인용 번호를 얻거나, sub로 인용 표기를 지울 때(사실 판정 전 처리) 사용한다.
CITATION = re.compile(r"\[근거 ([1-9]\d*)\]")
# 형식이 조금 틀린 인용까지 폭넓게 잡는 패턴. 예: "[근거1]", "[근거 1, 2]", "[근거 가]"
# 올바른 형식(CITATION)과 비교해 모델이 인용 형식을 어긴 경우를 찾아내는 검사에 쓸 수 있다.
CITATION_LIKE = re.compile(r"\[근거[^\]\n]*\]")
# 숫자를 찾는 패턴. 정수와 소수·천 단위 쉼표 숫자(예: 3, 3.5, 1,200)를 한 덩어리로 잡는다.
# 답변의 수치가 근거 원문에 실제로 있는지 대조하는 검사에 쓸 수 있다.
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")

# CELL 17. 검색 결과 정규화·기사 단위 출처 병합·프롬프트 구성
#
# 이 셀의 구성과 데이터 흐름
#   검색 결과(청크 목록)
#     → normalize_chunks : 입력 형태를 통일하고 빈 본문을 거부
#     → group_sources    : 같은 기사의 청크를 하나의 '출처'로 묶고, 인용 가능한 기사에만 [근거 N] 번호를 부여
#     → build_prompt     : 질문 + 출처들을 모델에 줄 하나의 프롬프트 텍스트로 만듦
#   (normalize_url은 group_sources가 같은 기사를 판별할 때 쓰는 도우미)
#
# ※ urlsplit, urlunsplit, urlencode, parse_qsl(urllib.parse)과 CITABLE_SOURCE_TYPES(CELL 16)는
#   앞 셀에서 정의되어 있다고 가정합니다.


def normalize_url(value):
    """추적 매개변수 차이로 같은 기사가 여러 출처로 나뉘지 않게 URL을 정규화한다."""
    # 문자열이 아니거나 공백뿐이면 URL이 없는 것으로 보고 빈 문자열 반환
    if not isinstance(value, str) or not value.strip():
        return ""
    parts = urlsplit(value.strip())      # URL을 (스킴, 도메인, 경로, 쿼리, 프래그먼트)로 분해
    # 쿼리 문자열을 (키, 값) 쌍으로 풀어서, 광고·추적용 매개변수(utm_*, fbclid, gclid, spm)는 버리고 나머지만 다시 조립
    query = urlencode([
        (key, val) for key, val in parse_qsl(parts.query, keep_blank_values=True)
        if not key.lower().startswith("utm_") and key.lower() not in {"fbclid", "gclid", "spm"}
    ])
    # 마지막 인자 ""는 '#...' 프래그먼트를 제거한다는 뜻. 같은 기사의 URL이 같은 문자열이 되도록 맞춤
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))


def normalize_chunks(chunks):
    """팀 검색 dict와 Document 입력을 같은 형태로 바꾸고 빈 근거를 조기에 거부한다."""
    # 검색 결과는 list 또는 tuple이어야 한다 (문자열·단일 dict 같은 잘못된 입력을 초기에 차단)
    if not isinstance(chunks, (list, tuple)):
        raise TypeError("검색 결과는 dict 또는 Document의 list/tuple이어야 합니다.")
    normalized = []
    for index, item in enumerate(chunks, 1):     # index는 오류 메시지에 쓸 1부터 시작하는 번호
        # LangChain의 Document처럼 page_content 속성이 있는 객체면 {"text", "metadata"} dict로 변환
        if hasattr(item, "page_content"):
            item = {"text": item.page_content, "metadata": getattr(item, "metadata", {})}
        if not isinstance(item, dict):
            raise TypeError(f"검색 결과 {index}은 dict 또는 Document여야 합니다.")
        # 호출자의 검색 결과와 metadata를 변경하지 않도록 얕은 복사본을 사용한다.
        chunk = dict(item)
        # 본문 키가 text가 아니라 page_content로 들어온 경우도 text로 통일
        chunk["text"] = chunk.get("text", chunk.get("page_content", ""))
        # metadata가 없거나 None이어도 빈 dict로 맞추고, 복사해서 원본을 보호
        chunk["metadata"] = dict(chunk.get("metadata") or {})
        # 본문이 문자열이 아니거나 공백뿐이면 근거로 쓸 수 없으므로 조기에 거부
        if not isinstance(chunk["text"], str) or not chunk["text"].strip():
            raise ValueError(f"검색 결과 {index}의 본문이 비어 있습니다.")
        normalized.append(chunk)
    return normalized


def group_sources(chunks, citable_types=None):
    """청크 순서를 유지하면서 URL(없으면 article_id) 기준으로 기사 번호를 병합한다.

    ★ 변경: source_type 이 citable_types(기본 CITABLE_SOURCE_TYPES)에 있는 기사만 [근거 N] 번호를 받고,
    나머지(검증 대상 기사)는 number=None 으로 프롬프트에는 보이지만 인용할 수 없다.
    """
    # 인용 허용 종류를 인자로 받고, 없으면 CELL 16의 기본값(("related",))을 사용
    citable_types = tuple(citable_types or CITABLE_SOURCE_TYPES)   # ★ 추가
    sources, indexes = [], {}      # sources: 기사 단위 출처 목록, indexes: {기사 키: sources 안의 위치}
    next_number = 1                                                # ★ 추가: 인용 가능한 기사에만 1부터 순서대로 부여
    for index, chunk in enumerate(chunks, 1):
        metadata = chunk["metadata"]
        url = normalize_url(metadata.get("url"))
        # 같은 기사를 판별하는 키. 우선순위: URL → article_id → chunk_id → 순번(최후 수단)
        # 같은 키를 가진 청크는 한 기사의 청크로 보고 하나의 출처로 묶는다.
        key = (f"url:{url}" if url else
               f"article:{chunk.get('article_id')}" if chunk.get("article_id") else
               f"chunk:{chunk.get('chunk_id')}" if chunk.get("chunk_id") else f"unknown:{index}")
        if key not in indexes:         # 처음 보는 기사면 새 출처 항목을 만든다
            indexes[key] = len(sources)
            source_type = chunk.get("source_type") or "input"      # ★ 추가: 구분값이 없는 예전 저장본은 input 으로 간주
            number = None                                          # ★ 추가: 인용 불가 기사는 번호 없음
            if source_type in citable_types:
                number = next_number                               # 인용 가능한 기사에만 번호를 주고
                next_number += 1                                   # 다음 번호로 넘어감 (번호가 빠짐없이 1, 2, 3 …이 되도록)
            sources.append({
                "number": number,                                  # ★ 변경: len(sources) + 1 → 인용 가능 기사만 번호
                "source_type": source_type,                        # ★ 추가: input / related
                "title": metadata.get("title") or "미확인",         # 값이 없으면 '미확인'으로 표시
                "press": metadata.get("press") or "미확인",
                "published_at": metadata.get("published_at") or "미확인",
                "author": metadata.get("author") or "미확인",
                "url": url,
                "article_id": chunk.get("article_id"),
                "chunk_ids": [],       # 이 기사에 속한 청크 ID들 (아래에서 채움)
                "chunks": [],          # 이 기사에 속한 청크 객체들 (아래에서 채움)
            })
        # 이미 만들어진(또는 방금 만든) 출처 항목을 찾아 이 청크를 추가
        source = sources[indexes[key]]
        source["chunk_ids"].append(chunk.get("chunk_id"))
        source["chunks"].append(chunk)
    return sources


def build_prompt(question, sources):
    """전체 근거를 한 번에 제공해 청크별 반복 호출과 사전 문장 필터링을 없앤다.

    ★ 변경: 검증 대상 기사(인용 불가)와 근거 기사([근거 N])를 구분해 제시한다. 발행일은 유지한다.
    """
    def block(source):
        # 기사 하나를 '라벨 + 메타데이터 + 청크 본문들'의 텍스트 블록으로 만든다.
        # 번호가 없으면 검증 대상 기사, 번호가 있으면 [근거 N]
        if source["number"] is None:
            label = "[검증 대상 기사 · 인용 불가]"
        elif source["source_type"] == "input":
            label = f"[근거 {source['number']}] (검증 대상 기사)"     # CITABLE_SOURCE_TYPES 에 input 을 넣었을 때만 해당
        else:
            label = f"[근거 {source['number']}]"
        lines = [
            label,
            f"기사 제목: {source['title']}", f"언론사: {source['press']}",
            f"발행일: {source['published_at']}",
        ]
        # 이 기사의 청크를 모두 이어 붙인다. 청크 ID를 함께 보여줘 모델이 어느 구절인지 구분할 수 있게 함
        for chunk in source["chunks"]:
            lines.append(f"청크 {chunk.get('chunk_id') or '미확인'}:\n{chunk['text'].strip()}")
        return "\n".join(lines)

    # 번호가 없는 기사(인용 불가)와 있는 기사(인용 가능)를 나눠서 블록으로 변환
    uncited = [block(s) for s in sources if s["number"] is None]
    cited = [block(s) for s in sources if s["number"] is not None]
    parts = [f"질문: {question.strip()}"]       # 프롬프트의 맨 앞은 질문
    if uncited:
        # 시스템 프롬프트의 '[검증 대상 기사 · 인용 불가]' 규칙과 짝을 이루는 구역
        parts.append("■ 검증 대상 기사 (주장 파악용 · 인용 금지)\n\n" + "\n\n".join(uncited))
    if cited:
        parts.append("■ 근거 기사 (인용 가능)\n\n" + "\n\n".join(cited))
    return "\n\n".join(parts)    # 구역 사이는 빈 줄로 구분해 하나의 텍스트로 반환

# CELL 18. 답변 자동 검사·응답용 출처 정리
#
# 이 셀의 구성
#   numbers()         : 텍스트에서 숫자를 뽑아 비교 가능한 집합으로 만드는 도우미
#   validate_answer() : 답변 문장마다 (1) 문장 끝 인용 형식 (2) 인용 번호 범위 (3) 비표준 인용 (4) 숫자 근거 포함을 검사
#   public_sources()  : 사용자에게 보낼 출처 목록에서 청크 원문을 빼고 메타데이터만 남김
#
# 검사 대상은 '형식과 숫자'뿐이며, 문장의 의미가 근거와 맞는지는 검사하지 않습니다.
# (의미 지지 여부는 평가 셀의 임베딩 유사도 기반 지표가 따로 담당)
#
# ※ NUMBER, CITATION_LIKE, CITATION_BLOCK, CITATION, INSUFFICIENT은 CELL 16에서 정의되어 있어야 합니다.


def numbers(text):
    """인용 번호는 제외하고 천 단위 쉼표를 통일해 근거·답변 수치를 비교한다."""
    # 1) CITATION_LIKE.sub("", text): [근거 1] 같은 인용 표기를 먼저 지워서 인용 번호가 숫자로 잡히지 않게 함
    # 2) NUMBER.findall(...)        : 남은 텍스트에서 숫자(3, 3.5, 1,200 등)를 모두 찾음
    # 3) value.replace(",", "")     : 천 단위 쉼표를 없애 "1,200"과 "1200"을 같은 값으로 취급
    # 4) { ... }                    : 집합으로 만들어 중복 제거 + 뒤에서 집합 연산(차집합)을 가능하게 함
    return {value.replace(",", "") for value in NUMBER.findall(CITATION_LIKE.sub("", text))}


def validate_answer(answer, sources):
    """도메인 규칙 없이 인용 형식·범위와 인용 근거의 숫자 포함 관계만 검사한다."""
    errors = []    # 발견한 문제들을 문자열로 모으는 목록
    # 모델이 '근거 부족' 문장만 답한 경우는 인용이 없는 것이 정상이므로 검사 없이 통과
    if answer.strip() == INSUFFICIENT:
        return {"auto_checks_ok": True, "errors": [], "checked_lines": 0}
    # 답변을 줄 단위로 나누고 빈 줄은 제거 (시스템 프롬프트가 '문장마다 새 줄'을 요구하므로 한 줄 = 한 문장)
    lines = [line.strip() for line in answer.strip().splitlines() if line.strip()]
    if not lines:       # 내용이 전혀 없으면 실패 처리
        return {"auto_checks_ok": False, "errors": ["빈 답변입니다."], "checked_lines": 0}
    for index, line in enumerate(lines, 1):     # index는 오류 메시지에 쓸 1부터 시작하는 줄 번호
        # [검사 1] 줄 끝에 올바른 형식의 [근거 N] 인용(묶음)이 있는가
        block = CITATION_BLOCK.search(line)
        if not block:
            errors.append(f"{index}행: 문장 끝의 [근거 N] 인용이 없거나 형식이 잘못됐습니다.")
            continue    # 인용을 못 찾았으니 이 줄의 나머지 검사는 건너뜀
        # 줄 끝 인용 묶음에서 번호만 뽑아 정수 목록으로 변환 (예: "[근거 1] [근거 3]" → [1, 3])
        cited = [int(value) for value in CITATION.findall(block.group(0))]
        # [검사 2] 인용 번호가 1 ~ 출처 개수 범위 안에 있는가 (없는 번호를 지어낸 경우를 잡음)
        invalid = sorted({value for value in cited if value < 1 or value > len(sources)})
        if invalid:
            errors.append(f"{index}행: 존재하지 않는 근거 번호 {invalid}")
            continue    # 번호가 틀렸으면 아래에서 sources를 인덱싱할 수 없으므로 건너뜀
        # [검사 3] 줄 안에 [근거 N] 형식은 아니지만 비슷하게 생긴 표기(예: [근거1], [근거 1, 2])가 섞여 있는가
        malformed = [token for token in CITATION_LIKE.findall(line) if not CITATION.fullmatch(token)]
        if malformed:
            errors.append(f"{index}행: 비표준 인용 {malformed}")
        # [검사 4] 답변 줄의 숫자가 인용한 근거 청크 안에 실제로 있는가
        # sources[number - 1]: 번호 N의 출처는 목록의 (N-1)번째 항목이라고 가정하고 접근 (번호가 1부터 빠짐없이 매겨졌다는 전제)
        cited_chunks = [chunk for number in cited for chunk in sources[number - 1]["chunks"]]
        # 인용한 청크들에 나온 모든 숫자의 합집합 (청크가 없으면 빈 집합)
        source_numbers = set().union(*(numbers(chunk["text"]) for chunk in cited_chunks))
        # 답변 줄에는 있지만 근거에는 없는 숫자 = 지어냈을 가능성이 있는 수치
        missing = sorted(numbers(line) - source_numbers)
        if missing:
            errors.append(f"{index}행: 인용한 근거에 없는 숫자 {missing}")
    # 오류가 하나도 없으면 통과. 검사한 줄 수도 함께 반환 (UI의 validation.checked_lines에 사용)
    return {"auto_checks_ok": not errors, "errors": errors, "checked_lines": len(lines)}


def public_sources(sources):
    """사용자 응답에는 원문 대신 기사 메타데이터와 추적용 청크 ID만 남긴다."""
    # 각 출처 dict에서 "chunks"(청크 원문 전체) 키만 빼고 나머지(번호, 제목, 언론사, URL, chunk_ids 등)를 복사
    return [{key: value for key, value in source.items() if key != "chunks"} for source in sources]
