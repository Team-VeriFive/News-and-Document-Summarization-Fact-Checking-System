import csv, json, re, threading
from collections import Counter

# CELL 22 평가지표구간
# ═══════════════ 답변 평가 (일반 LLM vs 근거 기반 RAG) ═══════════════
# cell_pipeline.py 다음, UI 셀보다 "앞"에서 실행하세요.
# 핵심 아이디어: 두 답변을 "같은 근거 구절"에 대고 채점해서 같은 잣대로 비교한다.
#
# 이 셀의 전체 구조
#   1) 설정(EVAL_CONFIG)과 정규식
#   2) 기본 도구: 답변 → 문장 분해, 임베딩, 글자 F1, 근거 임베딩 준비
#   3) 지표 계산: 근거 지지율, 인용 지표, 질문 관련도, 정답 비교, 종합 점수
#   4) evaluate_case: 질문 1개를 RAG/일반 LLM 양쪽으로 채점하고 비교
#   5) EvalLog: 누적 기록·요약·CSV 저장
#
# ※ re, np(numpy), Counter, threading, json, csv 등은 앞 셀에서 import 되어 있다고 가정합니다.

# 평가 설정값 모음
EVAL_CONFIG = {
    # 답변 문장이 근거 구절과 이 값 이상 유사하면 "근거가 뒷받침한다"고 본다.
    # 임베딩 모델마다 유사도 분포가 다르므로 처음 몇 건을 돌려 보고 조정하세요.
    "support_threshold": 0.55,
    "min_claim_chars": 8,                       # 이보다 짧은 문장은 채점에서 제외
    # RAG 종합점수 가중치(편의용 요약값입니다. 개별 지표를 함께 보세요)
    "weights": {"support_rate": 0.4, "citation_precision": 0.3,
                "citation_coverage": 0.2, "answer_relevancy": 0.1},
    "log_path": "eval_results.jsonl",           # 질문마다 한 줄씩 누적 저장
}

# [근거 1] / [근거 1, 2] / [근거 1][근거 2] 형식을 모두 인식. CELL 15의 인용 형식과 다르면 여기를 수정.
# 대괄호 안의 숫자(콤마·전각 콤마·공백 포함)를 한 덩어리로 잡는다.
_CITE_RE = re.compile(r"\[\s*근거\s*([\d\s,，]+?)\s*\]")
# 문장 부호(. ! ? 。) 뒤의 공백에서 문장을 나눈다 (부호는 앞 문장에 남김)
_SENT_SPLIT = re.compile(r"(?<=[.!?。])\s+")
# 줄 앞의 글머리표(-, *, •) 또는 번호(1. / 1))를 제거하기 위한 정규식
_BULLET_RE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s*")


# ───────────── 기본 도구 ─────────────
def parse_claims(answer, min_chars=8):
    """답변 → [{"text": 문장, "cites": [근거 번호]}]. 같은 줄의 문장은 그 줄의 인용을 공유한다."""
    claims, short = [], []      # claims: 충분히 긴 문장, short: min_chars보다 짧은 문장(예비)
    for line in (answer or "").splitlines():
        line = line.strip()
        if not line:
            continue
        # 줄 안의 모든 [근거 N] 에서 번호를 뽑고, 중복은 제거하되 순서는 유지
        cites = list(dict.fromkeys(int(n) for m in _CITE_RE.findall(line) for n in re.findall(r"\d+", m)))
        # 인용 표기와 글머리표를 지운 순수 문장 텍스트
        clean = _BULLET_RE.sub("", _CITE_RE.sub("", line)).strip()
        for sent in _SENT_SPLIT.split(clean):          # 한 줄을 문장 단위로 분해
            sent = sent.strip()
            if not sent:
                continue
            # 길이 기준에 따라 본 목록/예비 목록으로 분류 (둘 다 그 줄의 인용 번호를 공유)
            (claims if len(sent) >= min_chars else short).append({"text": sent, "cites": cites})
    # "네, 있습니다."처럼 짧은 문장만 있는 답변은 버리지 않고 그대로 채점한다
    return claims or short


def _bigrams(s):
    """공백을 제거한 문자열을 글자 2개씩 겹치게 자른다. 예: '안녕하세요' → ['안녕','녕하','하세','세요']"""
    s = re.sub(r"\s+", "", s or "")
    return [s[i:i + 2] for i in range(len(s) - 1)]


def char_f1(pred, ref):
    """글자 2-gram F1 (정답 문장이 있을 때만 사용). 형태소 분석기 없이 한국어에 무난하게 동작."""
    a, b = Counter(_bigrams(pred)), Counter(_bigrams(ref))   # 각 2-gram의 등장 횟수
    overlap = sum((a & b).values())                          # 두 문자열이 공통으로 가진 2-gram 개수(교집합)
    if not overlap:
        return 0.0
    p, r = overlap / sum(a.values()), overlap / sum(b.values())   # 정밀도, 재현율
    return 2 * p * r / (p + r)                                    # 둘의 조화평균 = F1

def _citation_metrics(claims, sims, rag, ev, thr):
    """RAG 전용. 인용 포함 비율 / 인용 번호 유효율 / 인용 정확도(인용한 출처가 실제로 그 문장을 뒷받침하는가)."""
    # 출처 번호 → 그 출처에 속한 청크들의 임베딩 행 번호 목록
    sources = {s.get("number"): [ev["rows"][cid] for cid in s.get("chunk_ids", []) if cid in ev["rows"]]
               for s in rag.get("sources", [])}
    out = {"citation_coverage": None, "citation_valid_rate": None, "citation_precision": None}
    if not claims:
        return out
    cited = [(i, c) for i, c in enumerate(claims) if c["cites"]]   # 인용이 달린 문장만
    out["citation_coverage"] = len(cited) / len(claims)            # 문장 중 인용이 있는 비율
    nums = {n for _, c in cited for n in c["cites"]}               # 답변에서 사용된 인용 번호 집합
    if nums:
        # 존재하지 않는 출처 번호를 인용한 경우를 걸러내는 유효율
        out["citation_valid_rate"] = sum(n in sources for n in nums) / len(nums)
    if cited and sims is not None:
        good = 0
        for i, c in cited:
            # 이 문장이 인용한 출처들의 청크 행 번호(중복 제거, 정렬)
            rows = sorted({r for n in c["cites"] for r in sources.get(n, [])})
            # 인용한 청크 중 하나라도 문장과 임계값 이상 유사하면 '정확한 인용'으로 인정
            if rows and sims[i, rows].max() >= thr:
                good += 1
        out["citation_precision"] = good / len(cited)
    return out

def _overall(metrics, weights):
    """값이 있는 지표만으로 가중 평균(가중치는 재정규화)."""
    pairs = [(weights[k], metrics[k]) for k in weights if metrics.get(k) is not None]
    if not pairs:
        return None
    return sum(w * v for w, v in pairs) / sum(w for w, _ in pairs)   # 없는 지표의 가중치는 분모에서 제외


def _round(d):
    """dict 안의 float 값을 소수 넷째 자리로 반올림 (저장/표시용)."""
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in d.items()}


# ───────────── 한 질문 평가 ─────────────


# ───────────── 누적 기록·요약 ─────────────
# 요약(평균)을 낼 지표 이름 목록
_METRICS = ["support_rate", "mean_support", "answer_relevancy", "citation_precision",
            "citation_coverage", "citation_valid_rate", "generation_ms", "ref_f1", "ref_sim"]


def flatten(rec):
    """기록 1건을 CSV 한 줄(평평한 dict)로."""
    row = {"question": rec["question"], "reference": rec.get("reference") or ""}
    for side in ("rag", "plain"):
        for k, v in (rec.get(side) or {}).items():
            if not isinstance(v, (list, dict)):       # 리스트/딕셔너리 값(예: unsupported_claims)은 CSV에서 제외
                row[f"{side}.{k}"] = v                # 열 이름 예: rag.support_rate, plain.support_rate
    for k, v in (rec.get("comparison") or {}).items():
        row[f"cmp.{k}"] = v
    return row


class EvalLog:
    """평가 기록을 메모리에 쌓고, 파일 저장·평균 요약·CSV 내보내기를 담당한다."""
    def __init__(self, path=None):
        # path가 None이면 파일에 저장하지 않고 메모리에만 보관 (배치 평가용 임시 기록)
        self.records, self.path, self._lock = [], path, threading.Lock()

    def add(self, rec):
        with self._lock:                      # API 스레드와 워커가 동시에 접근해도 안전하도록 잠금
            self.records.append(rec)
        if self.path:
            try:
                # JSON Lines 형식: 질문 1건 = 1줄
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            except Exception:
                pass                                   # 저장 실패가 서비스를 막지 않도록

    @staticmethod
    def _mean(vals):
        """None과 bool을 제외하고 평균을 낸다. 값이 하나도 없으면 None."""
        vals = [float(v) for v in vals if v is not None and not isinstance(v, bool)]
        return round(sum(vals) / len(vals), 4) if vals else None

    def summary(self):
        """누적 기록 전체의 평균 지표를 계산한다."""
        with self._lock:
            recs = list(self.records)     # 복사본으로 작업해 잠금 시간을 줄임
        rag = [r["rag"] for r in recs]
        plain = [r["plain"] for r in recs if r.get("plain")]
        # RAG와 일반 LLM 둘 다 근거 지지율이 있는 질문만 (승률 계산용 쌍)
        both = [(r["rag"]["support_rate"], r["plain"]["support_rate"]) for r in recs
                if r.get("plain") and r["rag"]["support_rate"] is not None and r["plain"]["support_rate"] is not None]
        return {
            "n": len(recs),
            "rag": {**{k: self._mean(x.get(k) for x in rag) for k in _METRICS},
                    "overall": self._mean(x.get("overall") for x in rag)},
            "plain": {k: self._mean(x.get(k) for x in plain) for k in _METRICS},
            "insufficient_rate": self._mean(float(x["insufficient"]) for x in rag) if rag else None,   # 근거 부족 비율
            "validator_ok_rate": self._mean(float(x["validator_ok"]) for x in rag) if rag else None,   # 자동 검증 통과율
            "support_win_rate": round(sum(a > b for a, b in both) / len(both), 4) if both else None,   # RAG가 더 높았던 비율
            "mean_support_gain": self._mean(a - b for a, b in both),                                    # 평균 지지율 차이
            "n_compared": len(both),
        }

    def to_csv(self, path):
        """누적 기록을 CSV로 저장하고 경로를 반환한다."""
        with self._lock:
            rows = [flatten(r) for r in self.records]
        cols = list(dict.fromkeys(k for r in rows for k in r))   # 모든 행의 키를 모아 열 목록 생성(순서 유지)
        with open(path, "w", newline="", encoding="utf-8-sig") as f:   # utf-8-sig: 엑셀에서 한글 깨짐 방지
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
        return path


# 전역 평가 기록. 셀을 다시 실행해도 기존 기록이 유지되도록 globals()에서 먼저 찾는다
eval_log = globals().get("eval_log") or EvalLog(EVAL_CONFIG["log_path"])   # 셀을 다시 실행해도 기록 유지
