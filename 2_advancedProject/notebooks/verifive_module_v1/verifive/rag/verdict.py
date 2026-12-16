"""질문 주장 판정 (⭕ 사실 / ❌ 사실 아님 / 🔺 근거 부족). 노트북 cell 23의 _judge_claim()."""
from __future__ import annotations

import traceback

from .prompts import CITATION, VERDICT_META, VERDICT_SYSTEM_PROMPT, VERDICT_WORD


class ClaimJudge:
    """근거 기반 답변이 질문 속 주장을 어떻게 다루는지 LLM으로 분류한다.

    generator: TextGenerator (답변 생성에 쓰는 같은 모델을 재사용)
    """

    def __init__(self, generator):
        self.__generator = generator

    def judge(self, text, rag, insufficient):
        """TRUE/FALSE/INSUFFICIENT 중 하나의 dict를 반환. 판정 대상이 아니거나 실패하면 None(배지 숨김).
        text: 질문, rag: create_response() 결과, insufficient: 근거 부족 여부 (노트북은 UI 응답의 "insufficient" 값)"""
        # 근거 기사 없음 / 유사도 미달 / 모델이 '근거 부족'으로 답함 → LLM 호출 없이 🔺
        if insufficient:
            return {"verdict": "INSUFFICIENT", **VERDICT_META["INSUFFICIENT"]}

        # 답변에서 [근거 N] 인용 표기를 제거해 판정 모델에 깨끗한 문장만 전달
        clean = CITATION.sub("", rag.get("answer", "")).strip()
        try:
            raw, _ = self.__generator.generate([
                {"role": "system", "content": VERDICT_SYSTEM_PROMPT},
                {"role": "user", "content": f"[질문]\n{text}\n\n[근거 기반 답변]\n{clean}"},
            ])
        except Exception:
            traceback.print_exc()          # 판정이 실패해도 답변 표시는 막지 않는다
            return None

        m = VERDICT_WORD.search(raw.upper())   # 출력에서 판정 단어 추출
        print(f"[판정 디버그] raw={raw!r} → {m.group(1) if m else None}")
        if not m or m.group(1) == "NONE":       # 판정 불가이거나 서술형 질문이면 배지를 숨김
            return None
        return {"verdict": m.group(1), **VERDICT_META[m.group(1)]}
