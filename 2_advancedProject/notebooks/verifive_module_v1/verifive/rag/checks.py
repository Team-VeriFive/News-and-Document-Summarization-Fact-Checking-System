"""답변 자동 검사·응답용 출처 정리. 노트북 CELL 18.

검사 대상은 '형식과 숫자'뿐이며, 문장의 의미가 근거와 맞는지는 검사하지 않는다.
"""
from __future__ import annotations

from .prompts import CITATION, CITATION_BLOCK, CITATION_LIKE, INSUFFICIENT, NUMBER


def numbers(text):
    """인용 번호는 제외하고 천 단위 쉼표를 통일해 근거·답변 수치를 비교할 집합을 만든다."""
    return {value.replace(",", "") for value in NUMBER.findall(CITATION_LIKE.sub("", text))}


def validate_answer(answer, sources):
    """인용 형식·범위와 인용 근거의 숫자 포함 관계만 검사한다.
    sources: 인용 가능한 출처 목록 (번호 N의 출처가 목록의 N-1번째)"""
    errors = []
    # 모델이 '근거 부족' 문장만 답한 경우는 인용이 없는 것이 정상이므로 검사 없이 통과
    if answer.strip() == INSUFFICIENT:
        return {"auto_checks_ok": True, "errors": [], "checked_lines": 0}
    # 시스템 프롬프트가 '문장마다 새 줄'을 요구하므로 한 줄 = 한 문장
    lines = [line.strip() for line in answer.strip().splitlines() if line.strip()]
    if not lines:
        return {"auto_checks_ok": False, "errors": ["빈 답변입니다."], "checked_lines": 0}
    for index, line in enumerate(lines, 1):
        # [검사 1] 줄 끝에 올바른 형식의 [근거 N] 인용(묶음)이 있는가
        block = CITATION_BLOCK.search(line)
        if not block:
            errors.append(f"{index}행: 문장 끝의 [근거 N] 인용이 없거나 형식이 잘못됐습니다.")
            continue
        cited = [int(value) for value in CITATION.findall(block.group(0))]
        # [검사 2] 인용 번호가 1 ~ 출처 개수 범위 안에 있는가
        invalid = sorted({value for value in cited if value < 1 or value > len(sources)})
        if invalid:
            errors.append(f"{index}행: 존재하지 않는 근거 번호 {invalid}")
            continue
        # [검사 3] [근거 N] 형식은 아니지만 비슷하게 생긴 표기가 섞여 있는가
        malformed = [token for token in CITATION_LIKE.findall(line) if not CITATION.fullmatch(token)]
        if malformed:
            errors.append(f"{index}행: 비표준 인용 {malformed}")
        # [검사 4] 답변 줄의 숫자가 인용한 근거 청크 안에 실제로 있는가
        cited_chunks = [chunk for number in cited for chunk in sources[number - 1]["chunks"]]
        source_numbers = set().union(*(numbers(chunk["text"]) for chunk in cited_chunks))
        missing = sorted(numbers(line) - source_numbers)
        if missing:
            errors.append(f"{index}행: 인용한 근거에 없는 숫자 {missing}")
    return {"auto_checks_ok": not errors, "errors": errors, "checked_lines": len(lines)}


def public_sources(sources):
    """사용자 응답용 출처: 청크 원문("chunks")을 빼고 기사 메타데이터와 추적용 청크 ID만 남긴다."""
    return [{key: value for key, value in source.items() if key != "chunks"} for source in sources]
