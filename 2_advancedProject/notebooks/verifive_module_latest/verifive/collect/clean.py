# 본문 정제(CELL 6) + 정제 결과 검증(CELL 7)
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
import html as htmlmod
import re
from typing import Any

from ..article import Article
from .config import KOREA_MIN_BODY_CHARS


# CELL 6. 데이터 정제 규칙·본문 정제 함수
# 처리 흐름 ②-3: Article 본문 정제 (정제 결과 검증은 CELL 7)

# ──────────────── 데이터 정제 규칙 (개인정보·노이즈 문구를 찾는 정규식 모음) ────────────────

# 해야할 일: 네이버 기사를 계속 투입해 보고, 한 번도 걸리지 않은 정제 규칙은 삭제할지 검토

# ── 개인정보 패턴 ──
PHONE_PATTERN = r"(?<!\d)(?:01[016789]-?\d{3,4}-?\d{4}|0\d{1,2}-?\d{3,4}-?\d{4})(?!\d)"
RRN_PATTERN = r"(?<!\d)\d{6}-?[1-4]\d{6}(?!\d)"
EMAIL_PATTERN = r"[\w.%+-]+@[\w-]+(?:\.[\w-]+)+"
PII_PATTERNS = [("이메일 주소 삭제", EMAIL_PATTERN), ("전화번호 삭제", PHONE_PATTERN), ("주민등록번호 삭제", RRN_PATTERN)]

# 문장 중간에 섞여 있는 노이즈
INLINE_NOISE = [
    ("인라인 사진 표지 삭제", r"<\s*(?:사진|영상|이미지)\s*>|\(\s*사진\s*\)|[·,]\s*사진(?=\))")
]

# 중복되던 사진 출처·연락처·제보 안내 정규식을 6개의 핵심 패턴으로 통폐합
NOISE_LINE = [
    ("안내·링크 전용 줄", r"^\s*[▶▷☞►■※]?\s*(?:[가-힣A-Za-z ]{0,12}[:：]\s*)?(?:https?://|www\.)\S+\s*$"),
    ("사진·자료 출처 줄", r"^\s*[\[【(（]?\s*(?:사진|영상|그래픽|자료|이미지)(?:\s+(?:출처|제공))?\s*[=:：][^\]】)）\n]{1,40}[\]】)）]?\s*$"),
    ("구독·제보 안내 줄", r"^\s*[▶▷☞►■※]?\s*(?:[^.\n]{0,40}구독해\s*주세요!?|[^.\n]{0,20}제보[^.\n]{0,60}(?:기다립니다|받습니다|됩니다|시작입니다)[.!]?)\s*$"),
    ("연락처 라벨 줄", r"^\s*[▶▷☞►■※]?\s*[\[【(]?\s*(?:이메일|e-?mail|메일|전화|카카오톡|카톡|홈페이지|연락처|제보)\s*[\]】)]?\s*[:：]?\s*$"),
    ("기사 끝 표시", r"^\W*끝\W*$"),
    ("자살예방 안내 문구", r"^\s*※[^\n]*(?:자살예방\s*상담전화|마들랜|129\.go\.kr)"),
    ("영상 재생 시각 표시 줄", r"^\s*\(\s*\d{1,2}:\d{2}(?::\d{2})?\s*\)\s*$"),
    ("영상 보기 라벨 줄",      r"^\s*(?:일반영상|수어영상)\s*$"),
    ("마이크 미사용 안내 줄",   r"^\s*※\s*마이크 미사용으로 확인되지 않는 내용은.*$"),
    ("내용 없는 질문·답변 줄",  r"^\s*<(?:질문|답변)>\s*\*+\s*$"),
]

# 제어 문자(탭·줄바꿈 LF/CR은 제외)
INVISIBLE = re.compile(r"[\u200b-\u200f\u2028\u2029\u202a-\u202e\u2060\ufeff\x00-\x08\x0b\x0c\x0e-\x1f]")


# ──────────────── 데이터 정제 함수 (본문 정제) ────────────────

# 광고·구독·채널 추가 안내 줄을 찾아 삭제하는 키워드 (줄을 소문자로 바꿔 비교하므로 소문자로 작성)
BOILERPLATE_MARKERS = ("광고 문구", "광고 보기", "[광고]", "(광고)", "구독 신청", "구독하기", "구독 안내", "무단전재", "copyright", "채널 추가", "친구 추가")

# 약어(Mr.·Dr.·U.S.·Inc. 등), 대문자 한 글자 약어(A.), 줄 시작이나 공백 뒤의 1~2자리 번호(1., 12.) 뒤에서는 자르지 않는다. (!·?는 기준이 아님)
SENT_SPLIT = re.compile(r"(?<!Mr\.)(?<!Mrs\.)(?<!Ms\.)(?<!Dr\.)(?<!Prof\.)(?<!U\.S\.)(?<![A-Z]\.)(?<!Inc\.)(?<!Co\.)(?<!Ltd\.)(?<!Corp\.)(?<!No\.)(?<!St\.)(?<!vs\.)(?<!^\d\.)(?<!^\d\d\.)(?<!\s\d\.)(?<!\s\d\d\.)(?<=\.)\s+")

# 기사 첫머리의 머리말 패턴 2종 (동적 생성 대신 범용 패턴으로 단순화)
# ① (지역=언론사) 또는 [언론사] + 선택적 기자 바이라인  ② (매체명) OOO 기자 =
HEAD_PATTERNS = [
    ("언론사·지역 머리말", r"^\s*[(\[【<][^)\]\】>\n]{1,30}[)\]】>]\s*(?:[가-힣]{2,5}(?:[\s,·]+[가-힣]{2,5}){0,2}\s*(?:인턴\s+)?(?:기자|특파원)\s*[=:|ㅣ·/\-]?\s*)?"),
    ("기자 바이라인", r"^\s*(?:[가-힣A-Za-z0-9]{1,15}\s+)?[가-힣]{2,5}(?:[\s,·]+[가-힣]{2,5}){0,2}\s*(?:인턴\s+)?(?:기자|특파원)\s*[=:|ㅣ·/\-]\s*"),
]

def clean_news_body(text: str, meta: dict) -> tuple[str, list[dict]]:
    """구조 기반 정제. 처리 순서: 문자 정리 → 문장 속 노이즈·개인정보 삭제 → 짧은 노이즈·광고·구독 줄 삭제
    → 문장 분리 → 기사 머리말 삭제 → 중복 문장 삭제.
    meta(title/press)에 이미 있는 정보(제목 반복, 언론사 머리말)는 본문에서 제거한다.
    반환: (정제된 본문, 정제 로그 목록[{type, detail, value}])"""
    title = meta.get("title")
    log = []    # 정제 로그: 삭제·변경한 내용을 규칙별로 기록
    # 대상 항목(items)이 있을 때만 로그에 한 줄 추가. 여러 건이면 detail 뒤에 건수를 붙임
    def note(kind, detail, items):
        if items:
            log.append({"type": kind, "detail": detail if len(items) == 1 else f"{detail} ({len(items)}건)", "value": str(items)})

    # 1) 문자 정리: HTML 엔티티 해제 → 전각 문장부호(．！？)·′″‥를 일반 문자로 통일 → 보이지 않는 문자 삭제
    #    → 탭·특수 공백(nbsp·전각 공백)을 일반 공백 한 칸으로
    t = htmlmod.unescape(text)
    punctuation = re.findall(r"[．！？′″‥]", t)
    note("불필요한 문자 정제", "전각·인용 문장 부호를 표준 형태로 통일", punctuation)
    t = t.translate(str.maketrans({"．": ".", "！": "!", "？": "?", "′": "'", "″": '"', "‥": ".."}))
    junk = INVISIBLE.findall(t)
    note("불필요한 문자 정제", "보이지 않는 제어/깨짐 문자 삭제", [f"{len(junk)}자"] if junk else [])
    t = re.sub(r"[ \t\xa0\u3000]+", " ", INVISIBLE.sub("", t))

    # 2) 문장 속 노이즈(인라인 사진 표지 등)와 개인정보(이메일·전화번호·주민등록번호) 삭제. 삭제한 값은 로그에 기록
    for kind, rules in (("노이즈 정제", INLINE_NOISE), ("개인정보 정제", PII_PATTERNS)):
        for detail, pat in rules:
            note(kind, detail, [m.group(0) for m in re.finditer(pat, t)])
            t = re.sub(pat, "", t)

    # 3) 줄(문단) 단위로, 150자 이하이면서 NOISE_LINE 규칙에 걸리거나 100자 이하이면서 BOILERPLATE_MARKERS가 든 줄을 삭제하고 빈 줄도 함께 제거
    paras, dropped = [], {}
    for p in (x.strip() for x in t.split("\n")):
        hit = next((n for n, pat in NOISE_LINE if p and len(p) <= 150 and re.search(pat, p)), None)
        if not hit and is_boilerplate(p): hit = "광고·구독 문구"
        if hit:
            dropped.setdefault(hit, []).append(p)
        elif p:
            paras.append(p)
    for n, items in dropped.items():
        note("노이즈 정제", f"{n} 삭제", items)

    # 4) 머리말·중복 판정을 위해 문단을 문장으로 나누되, 각 문장이 속한 원문 문단 번호를 함께 보관한다. (뒤에서 문단 경계를 복원하기 위함)
    #    (문장 단위로 NOISE_LINE을 다시 적용하지 않는다: 문단 중간의 본문 문장 오삭제 방지)
    lines, line_paragraphs = [], []
    for paragraph_index, paragraph in enumerate(paras):
        for sentence in (x.strip() for x in SENT_SPLIT.split(paragraph)):
            if sentence:
                lines.append(sentence)
                line_paragraphs.append(paragraph_index)

    # 5) 기사 머리말 삭제: 처음 10개 문장 안에서 (지역=언론사)·[언론사]·'OOO 기자 =' 등 머리말 패턴을 패턴별로 1회만 지운다.
    done = set()
    for i in range(min(10, len(lines))):
        for name, pat in HEAD_PATTERNS:
            m = re.match(pat, lines[i])
            if m and name not in done:
                done.add(name)
                note("노이즈 정제", f"기사 {name} 삭제", [m.group(0)])
                lines[i] = lines[i][m.end():].strip()

    # 머리말을 지운 뒤 빈 문장이 된 항목을 문단 번호 목록과 함께 제거
    pairs = [(line, pi) for line, pi in zip(lines, line_paragraphs) if line]
    lines = [line for line, _ in pairs]
    line_paragraphs = [pi for _, pi in pairs]

    # 6) 중복 문장 삭제: 제목과 같은 문장, 그리고 앞에서 이미 나온 20자 이상 문장(공백 무시 비교)을 삭제한다.
    #    이어서 같은 문단의 문장은 공백으로, 문단이 바뀌면 줄바꿈 1번으로 이어 붙인다.
    title_key = re.sub(r"\s+", "", title) if title else ""
    seen = {title_key} if title_key else set()
    out, out_paragraphs, dups = [], [], []
    for line, paragraph_index in zip(lines, line_paragraphs):
        key = re.sub(r"\s+", "", line)
        if key in seen and (len(key) >= 20 or key == title_key):
            dups.append(line)
            continue
        out.append(line)
        out_paragraphs.append(paragraph_index)
        if len(key) >= 20:
            seen.add(key)
    note("중복 정제", "반복 문장/제목 중복 삭제", dups)

    cleaned_parts = []
    for index, line in enumerate(out):
        if index:
            cleaned_parts.append("\n" if out_paragraphs[index] != out_paragraphs[index - 1] else " ")
        cleaned_parts.append(line)
    body = "".join(cleaned_parts).strip()
    return body, log


def _apply_cleaning(art: Article, raw: str):
    """정제 전 본문을 raw_body에 보존하고, 정제 결과(body)와 정제 로그(clean_log)를 Article에 기록한다."""
    art.raw_body = raw
    art.body, art.clean_log = clean_news_body(raw, {'title': art.title, 'press': art.press})

# 문단 단위 광고·구독 문구 탐지: 100자 이하이고 BOILERPLATE_MARKERS 중 하나가 들어 있으면 True
def is_boilerplate(p: str) -> bool:
    return len(p) <= 100 and any(marker in p.lower() for marker in BOILERPLATE_MARKERS)


# CELL 7. 정제 결과 검증 (데이터 정제·검증 함수 중 검증 부분)
# 처리 흐름 ②-4: 정제 결과 검증 → 채택 심사 (CELL 8에서 validate_record_object 호출)

# 비어 있으면 검증 오류로 처리하는 필수 필드
REQUIRED_TEXT_FIELDS = ("title", "body")

def validate_record_object(art: Article) -> dict[str, Any]:
    """필수 필드 누락 검사. 뉴스 외 문서(gov_briefing)는 본문 최소 글자수도 검사한다."""
    errors = []
    missing = [f for f in REQUIRED_TEXT_FIELDS if not (getattr(art, f) or "").strip()]
    if missing:
        errors.append("필수 값 누락: " + ", ".join(missing))
    elif art.doc_type != "news" and len(art.body.strip()) < KOREA_MIN_BODY_CHARS:
        errors.append(f"본문이 너무 짧음({len(art.body.strip())}자 < {KOREA_MIN_BODY_CHARS}자)")
    return {"errors": errors}
