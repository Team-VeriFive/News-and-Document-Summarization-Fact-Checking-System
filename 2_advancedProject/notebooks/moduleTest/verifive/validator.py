from __future__ import annotations
from .prompts import CITATION, CITATION_BLOCK, CITATION_LIKE, INSUFFICIENT, NUMBER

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
