# VeriFive — 원본 대비 Python 모듈화 전체 변경 내역

## 0. 비교 기준과 범위

- 원본: `2_advancedProject/notebooks/진짜_최종_제출(서비스배포용).ipynb` (43개 셀). SHA-256: `9a06fed44eb20cc95b06696978eb5a2887bf069e0030c6a30fe54d33296af167`.
- 결과: `2_advancedProject/notebooks/verifive_module_latest/`의 `run.ipynb`, `pyproject.toml`, `verifive/` 아래 파일, `docs/`. 이 문서와 `README.md`는 제외. SHA-256(파일 경로 순서대로 `경로\0내용\0`을 이어 계산): `2aaa194cf0549a814dc5ecbae9f65682428c444793af1343d2f10f50bca77604`.
- 비교 방향: 원본 → 모듈화 결과. 셀 번호는 파일 안 실제 순번(마크다운 포함, 1부터)과 원본 주석의 CELL 번호를 구분합니다. 줄 번호는 각 셀 또는 각 파일 첫 줄부터 1로 셉니다.
- 줄 비교는 비공백 행을 앞뒤 공백을 뗀 내용으로 맞춘 것입니다. 들여쓰기 변화는 따로 표시합니다. 빈 줄 위치 차이는 변경으로 세지 않습니다.
- 이번 작업은 소스 비교입니다. GPU·Neon·네이버 API·ngrok 실연동은 실행하지 않았습니다.

## 1. 전체 결과 요약

- 원본 셀 43개 → 실행 노트북 9개 셀 + `verifive/` 아래 Python 파일 32개(`__init__.py` 포함) + `service/index.html` + `pyproject.toml` + `docs/` 문서 3개.
- 원본에서 옮겨진 비공백 소스 행: 2744개 (그중 위치를 옮긴 행 5개, 들여쓰기가 바뀐 행 36개).
- 옮긴 범위 안에서 빠진 원본 행: 371개 (주석으로 남아 있던 옛 코드, "앞 셀에서 import 가정" 주석, 이름이 바뀐 줄의 원래 줄). 전부 [4.2절](#42-옮긴-범위-안에서-빠진-원본-행)에 원문으로 적었습니다.
- 옮긴 범위 밖이라 옮기지 않은 원본 행: 120개 (브리핑 코드, CELL 2 import, GitHub 연동 셀 등). 전부 [4.4절](#44-옮기지-않은-원본-행)에 원문으로 적었습니다.
- 새로 추가된 행: 155개 (import, 연결 코드, 바뀐 줄의 새 줄, 설명 주석). 전부 [4.1절](#41-추가된-행)에 적었습니다.
- 원본 함수·클래스·메서드·중첩 함수 정의 115개: AST 동일 98개, 이름 변경(`_load`→`load`, `_generate`→`generate`) 외 동일 8개, 다름 5개, 옮기지 않음 4개. 새 함수: `load_generator`, `run_server`.
- Python 주석 토큰: 옮긴 범위의 원본 1090개 중 799개가 그대로 있음. 빠진 291개, 추가된 30개 (모두 4.1·4.2절의 행에 포함).
- 화면 HTML 문자열: `service/index.html` 내용이 원본 `HTML` 문자열과 완전히 같음.
- 검색 고도화, SQL 변경, DB 스키마 변경, 프롬프트 변경, 모델 교체 없음.

## 2. 셀 단위 전체 대응표

| 원본 실제 순번 | 원본 CELL | 원본 줄 수 | 결과 위치(실제 줄 범위) | 변화 |
|---:|---|---:|---|---|
| 1 | CELL 1 | 10 | 1–2, 4, 8–10 → run.ipynb 셀 2:1–2, 4, 9–11 | 설치 셀. 주석으로 남은 옛 설치 줄 삭제, `bm25s kiwipiepy` 추가, GitHub main에서 `verifive` 설치 줄 추가 |
| 2 | CELL 2 | 64 | 21, 34–35, 37–40, 42–47 → run.ipynb 셀 3:3, 7–8, 10–13, 15–20<br>52–63 → `article.py`:6–17 | import는 각 파일로 나누어 다시 씀. Drive·.env·환경 변수는 run.ipynb, `Article`은 `article.py` |
| 3 | CELL 3 | 47 | 1, 3–12, 14–17, 19–20, 23–25, 27, 30–40, 47 → `collect/config.py`:1, 3–12, 14–17, 19–20, 23–25, 27, 30–40, 43 | 요청 헤더·네이버 수집 설정. 브리핑 설정은 `KOREA_MIN_BODY_CHARS`만 남김 |
| 4 | CELL 4 | 152 | 1–2, 4–5, 7–12, 14–17, 19–31, 33–36, 38–49, 51–55, 58–62, 64–67, 69–72, 75–80, 82–88, 90–97, 99–100, 102–104, 106–118, 120–152 → `collect/keywords.py`:1–2, 15–16, 18–23, 25–28, 30–42, 44–47, 49–60, 62–66, 69–73, 75–78, 80–83, 86–91, 93–99, 101–108, 110–111, 113–115, 117–129, 131–163 | LLM 검색어 생성·네이버 검색 유틸. `_generate` → `generate` |
| 5 | CELL 5 | 128 | 1–2, 4–12, 14–26, 28–33, 36, 38–48, 50–74, 76–84, 86–87, 89–93 → `collect/extract.py`:1–2, 14–22, 24–36, 38–43, 46, 48–58, 60–84, 86–94, 96–97, 99–103 | HTML 수집·기사 추출. 브리핑 추출은 옮기지 않음 |
| 6 | CELL 6 | 149 | 1–2, 4, 6, 8–12, 14–17, 19–31, 33–34, 37, 39–40, 42–43, 45–50, 52–62, 64–72, 74–78, 80–90, 92–99, 101–109, 111–114, 116–130, 132–138, 141–144, 146–148 → `collect/clean.py`:1–2, 9, 11, 13–17, 19–22, 24–36, 38–39, 42, 44–45, 47–48, 50–55, 57–67, 69–77, 79–83, 85–95, 97–104, 106–114, 116–119, 121–135, 137–143, 146–149, 151–153 | 정제 규칙·본문 정제 |
| 7 | CELL 7 | 15 | 1–2, 4–5, 7–15 → `collect/validate.py`:1–2, 9–10, 12–20 | 정제 결과 검증 |
| 8 | CELL 8 | 151 | 1–2, 4–13, 15–19, 21–56, 58–60, 62–72, 74–109 → `collect/related.py`:1–2, 14–23, 25–29, 31–66, 68–70, 72–82, 84–119 | 관련 기사 수집. 브리핑 수집·CSV 저장은 옮기지 않음 |
| 9 | CELL 9 | 18 | 1, 3–18 → `collect/collect.py`:1, 7–22 | 질문 → 관련 기사 수집, 질문 DB 저장 |
| 10 | Markdown | 2 | 옮기지 않음 | ##**추상화메서드구간** |
| 11 | (번호 없음) | 23 | 7, 9–16, 18–22 → `database/connection.py`:8, 10–17, 19–23 | DB 연결 클래스. import는 파일 맨 위로 |
| 12 | (번호 없음) | 21 | 1–6, 8–14 → `database/connection.py`:27–32, 34–40<br>19–21 → `embedding/embedder.py`:60, 63–64 | DB 연결 객체. 설정 ID 전역은 CELL 12 파일(`embedder.py`)로 |
| 13 | CELL 10 | 10 | 1, 3–10 → `embedding/model.py`:1, 4–11 | 임베딩 모델 생성 |
| 14 | CELL 11 | 336 | 1, 3–57, 61–62, 64–68, 71–78, 80–85, 88–89, 91–95, 97–102, 104–108, 110–114, 116–120, 122–135, 137–151, 153–155, 160–161, 163, 165–168, 170–175, 177–186, 188–201, 203–211, 213–220, 222, 224–230, 232–246, 248–251, 253–257, 259–260, 262–263, 265, 267–278, 280–286, 288–290, 292–308, 310–311, 313–314, 316–331, 334–335 → `embedding/chunker.py`:1, 3–57, 66–80, 82–87, 90–91, 93–97, 99–104, 106–110, 112–116, 118–122, 124–137, 139–153, 155–159, 161–165, 167–172, 174–183, 185–198, 200–208, 210–217, 219, 221–227, 229–243, 245–248, 250–254, 256–257, 259–260, 262, 264–275, 277–283, 285–287, 289–305, 307–308, 310–311, 313–328, 331–332 | 청킹 설정·ArticleChunker. 주석으로 남은 옛 코드 삭제 |
| 15 | CELL 12 | 224 | 1–48, 50–59, 61–67, 70–71, 74–77, 80–81, 83–87, 92–96, 98–100, 102, 108–111, 113–115, 117, 121–122, 124–125, 127–128, 130–133, 136–137, 140–145, 148–180, 183–223 → `embedding/embedder.py`:1–48, 66–75, 77–83, 86–87, 89–94, 96–105, 107–110, 112–119, 121–122, 124–131, 134–135, 138–143, 146–178, 181–221 | 임베딩 설정·ChunkEmbedder·설정 ID 확인/등록. 주석으로 남은 옛 코드 삭제 |
| 16 | CELL 13 | 150 | 1–23, 25–26, 28, 30–31, 33–34, 36–40, 42, 44–47, 88–94, 96–103, 105–112, 114–120, 122–129, 131–134, 136–139, 141, 143–147, 150 → `storage/store.py`:1–23, 32–33, 35–39, 41–45, 47, 49–59, 61–68, 70–84, 86–102, 104–109 | DB 저장. 설정 ID를 `embedder.` 모듈 이름으로 읽음. 주석으로 남은 옛 코드 삭제 |
| 17 | CELL 14 | 62 | 1–12, 14–15, 17–18, 20–26, 28–30, 32–34, 36, 39–40, 42, 45, 47–53, 62 → `storage/loader.py`:1–12, 19–20, 22–36, 38–40, 42–50, 52 | DB 불러오기. 주석으로 남은 옛 코드 삭제 |
| 18 | Markdown | 1 | 옮기지 않음 | ##**벡터 검색 기능** |
| 19 | CELL 15 | 183 | 1–24, 27–28, 30–33, 132–141, 143, 145–158, 160–161, 163–170, 172–183 → `search/vector.py`:1–24, 33–34, 36–39, 41–50, 52–76, 78–89 | 벡터 검색. 주석으로 남은 옛 FAISS 검색 삭제 |
| 20 | Markdown | 1 | 옮기지 않음 | bm25설치 |
| 21 | (번호 없음) | 1 | 옮기지 않음 | bm25 설치 → run.ipynb 설치 셀에 합침 |
| 22 | Markdown | 1 | 옮기지 않음 | 키워드 검색 구현 |
| 23 | (번호 없음) | 65 | 1–2, 5–7, 9–17, 19–24, 26, 28–29, 31, 33–34, 36–37, 39–43, 45, 47–49, 51, 53–63, 65 → `search/keyword.py`:2–3, 6–8, 10–18, 20–25, 27, 29–30, 32, 34–35, 37–38, 40–44, 46, 48–50, 52, 54–64, 66 | 키워드 검색 |
| 24 | Markdown | 1 | 옮기지 않음 | 하이브리드검색 구현 |
| 25 | (번호 없음) | 60 | 1–4, 7–9, 14, 16–17, 19, 21–22, 24, 27–32, 34–35, 37–40, 42–45, 47, 49–50, 52–55, 57–60 → `search/hybrid.py`:5–8, 10–12, 14–16, 18–20, 22, 25–30, 32–33, 35–38, 40–43, 45, 47–48, 50–53, 55–58 | 하이브리드 검색. 주석으로 남은 옛 코드 삭제 |
| 26 | Markdown | 1 | 옮기지 않음 | ##**RAG 기능 구현** |
| 27 | Markdown | 7 | 옮기지 않음 | ## RAG 답변 생성 |
| 28 | CELL 16 | 94 | 1–7, 10, 12, 14–25, 27–32, 34–44, 46, 48–51, 53–57, 59–66, 68–73, 75–77, 79–94 → `rag/settings.py`:1–8, 10, 14–25, 27–32, 34–44, 46, 48–51, 53–57, 59–66, 68–73, 75–77, 79–94 | 생성 설정·프롬프트·정규식 |
| 29 | CELL 17 | 131 | 1–8, 14–26, 29–51, 54–55, 57–95, 98–99, 101–120, 122–131 → `rag/sources.py`:1–8, 14–26, 29–51, 54–55, 57–95, 98–99, 101–120, 122–131 | 출처 병합·프롬프트 구성 |
| 30 | CELL 18 | 66 | 1–9, 14–20, 23–60, 63–66 → `rag/checks.py`:1–9, 13–19, 22–59, 62–65 | 답변 자동 검사 |
| 31 | CELL 19 | 180 | 1–5, 8–11, 18–36, 38–39, 41–47, 50–65, 68–77, 79–127, 129–152, 154–166, 168–172, 174–180 → `rag/generator.py`:1–5, 8–11, 23–41, 43–44, 46–52, 55–70, 73–82, 84–132, 134–157, 159–171, 173–177, 179–185 | RAGGenerator. `_load`/`_generate` → `load`/`generate` |
| 32 | Markdown | 1 | 옮기지 않음 | ##**RAG LOAD** |
| 33 | CELL 20 | 23 | 7 → run.ipynb 셀 4:2<br>1, 3–4, 6–7, 9, 11–15, 17–19 → `rag/generator.py`:13, 187, 189–190, 192–193, 195–199, 209–211 (일부 +4칸) | 생성기 적재 실행부를 `load_generator()`로 감쌈. 호출은 run.ipynb |
| 34 | Markdown | 2 | 옮기지 않음 | ##**UI 사용 시 들어갈 파이프라인** |
| 35 | CELL 21 | 221 | 1–10, 15–16, 19–21, 24–30, 33–36, 39–40, 42–43, 46–47, 49–50, 52–54, 58–64, 67–68, 70–80, 83–85, 87–90, 92–93, 96–97, 99–109, 111–113, 117–123, 126–127, 129–130, 132–137, 139–141, 144–151, 153–163, 165–166, 168–169, 171–173, 175–183, 185–186, 188–189, 200–204, 207 → `pipeline/pipeline.py`:1–10, 22–23, 26–28, 31–37, 40–43, 46–47, 49–50, 53–54, 56–57, 59–61, 65–71, 74–75, 77–87, 90–92, 94–97, 99–100, 102–114, 116–118, 120–126, 129–130, 132–133, 135–140, 142–144, 146–153, 155–165, 167–168, 170–171, 173–175, 177–185, 187–188, 190–191, 193–198 | 파이프라인. `globals()` 조회를 `_get_generator()` import로. 주석으로 남은 옛 코드 삭제 |
| 36 | Markdown | 1 | 옮기지 않음 | ## 챗봇 서비스 연동 |
| 37 | cell 22 | 39 | 옮기지 않음 | GitHub 연동(전부 주석). 옮기지 않음 |
| 38 | cell 23 | 1016 | 609–614 → `rag/generator.py`:218–223<br>13–27, 29, 31–36, 38–40, 42–47, 49–54, 56–62, 64–70, 72–73, 75, 77–82, 84–91, 93–102, 104–105, 107–110, 112, 114–118, 120–125, 127–128, 130–131, 133–141, 143–152, 154–159, 161–167, 169–174, 176–183, 185–210, 212–232, 234–248, 250–252, 254–256, 258–268, 270–276, 278–281, 283–289, 291–296, 298–307, 309–310, 312–317, 319–326, 328–330, 332–336, 338–341, 343–348, 350–351, 353–359, 361–364, 366–388, 390–412, 414–417, 419–420, 422–429, 431–447, 449–453, 455–458, 460–474, 476–479, 481–483, 485–494, 496–505, 507–526, 528–533, 535–542, 544–553, 555–571 → `service/index.html`:2–16, 18, 20–25, 27–29, 31–36, 38–43, 45–51, 53–59, 61–62, 64, 66–71, 73–80, 82–91, 93–94, 96–99, 101, 103–107, 109–114, 116–117, 119–120, 122–130, 132–141, 143–148, 150–156, 158–163, 165–172, 174–199, 201–221, 223–237, 239–241, 243–245, 247–257, 259–265, 267–270, 272–278, 280–285, 287–296, 298–299, 301–306, 308–315, 317–319, 321–325, 327–330, 332–337, 339–340, 342–348, 350–353, 355–377, 379–401, 403–406, 408–409, 411–418, 420–436, 438–442, 444–447, 449–463, 465–468, 470–472, 474–483, 485–494, 496–515, 517–522, 524–531, 533–542, 544–560<br>1–5, 8–10, 574–582, 585, 587, 589–591, 593–594, 600–601, 604–606, 617–620, 623–634, 639–642, 645–649, 651–652, 655–656, 695–696, 698–700, 702–704, 706–707, 711–712, 714–717, 719, 721–723, 725–726, 728–730, 732–740, 742, 744–749, 751–753, 755–759, 761–769, 771–777, 779, 781–782, 785–789, 791–794, 796–801, 803–807, 810–813, 821–824, 828–829, 831, 834–847, 850–865, 868–871, 873–876, 878–886, 888–890, 892–904, 906–925, 928–929, 931–932, 934, 937–941, 944–956, 958–960, 963–969, 978–983, 985–987, 995–996, 998–1002, 1004–1016 → `service/server.py`:1, 23–26, 28–30, 35–44, 46, 48–50, 52–53, 55–56, 59–61, 64–67, 70–90, 93–97, 99–101, 103–104, 106–107, 109–112, 114, 116–123, 125–133, 135, 137–142, 144–146, 148–152, 154–162, 164–170, 172, 174–175, 178–182, 184–187, 189–194, 196–200, 203–206, 209–212, 214–215, 217, 220–233, 236–251, 254–257, 259–262, 264–272, 274–276, 278–290, 292–311, 314–315, 317–318, 320, 323–327, 330–345, 348–354, 362–363, 365–366, 368–373, 375–377, 379–380, 382–386, 388–400 (일부 +4칸) | UI·서버. HTML은 `index.html`, `_get_generator`는 `rag/generator.py`, 실행부는 `run_server()`로 감쌈. 주석으로 남은 옛 코드 삭제 |
| 39 | Markdown | 3 | 옮기지 않음 | ##GitHub Pages 웹 배포 링크 |
| 40 | Markdown | 2 | `run.ipynb` (원문 동일) | ## **중복 토큰에러시 실행해주세요** |
| 41 | CELL 23-1 | 2 | 1–2 → run.ipynb 셀 7:1–2 | ngrok 토큰 복구 |
| 42 | CELL 23-2 | 2 | 1–2 → run.ipynb 셀 8:1–2 | ngrok 토큰 복구 |
| 43 | CELL 23-3 | 2 | 1–2 → run.ipynb 셀 9:1–2 | ngrok 토큰 복구 |

※ 줄 범위는 비공백 행 기준입니다. 원본 줄 중 빠진 행은 4.2·4.4절에 있습니다.

## 3. 함수·클래스 단위 전수 대응표

클래스, 메서드, 중첩 함수까지 포함합니다. "AST 동일"은 정의·인자·실행문·리터럴·데코레이터가 같다는 뜻이고, 주석은 비교하지 않습니다.

### CELL 2 (실제 셀 2)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `Article` | 54–63 | `article.py:8–17` | AST 동일 |

### CELL 4 (실제 셀 4)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `_llm_build_queries` | 15–31 | `collect/keywords.py:26–42` | 이름 변경(_load/_generate) 외 동일 |
| `build_search_plan` | 34–55 | `collect/keywords.py:45–66` | AST 동일 |
| `_RelatedNewsAPIError` | 59–62 | `collect/keywords.py:70–73` | AST 동일 |
| `_RelatedNewsAPIError.__init__` | 60–62 | `collect/keywords.py:71–73` | AST 동일 |
| `_related_normalize_text` | 65–66 | `collect/keywords.py:76–77` | AST 동일 |
| `_related_search_text` | 70–72 | `collect/keywords.py:81–83` | AST 동일 |
| `_related_naver_url` | 76–104 | `collect/keywords.py:87–115` | AST 동일 |
| `_related_api_headers` | 107–118 | `collect/keywords.py:118–129` | AST 동일 |
| `_related_search_api` | 121–152 | `collect/keywords.py:132–163` | AST 동일 |

### CELL 5 (실제 셀 5)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `_naver_press` | 5–12 | `collect/extract.py:15–22` | AST 동일 |
| `_fetch_html` | 16–26 | `collect/extract.py:26–36` | AST 동일 |
| `_meta` | 30–33 | `collect/extract.py:40–43` | AST 동일 |
| `extract_from_url` | 38–93 | `collect/extract.py:48–103` | AST 동일 |
| `extract_from_korea_briefing` | 98–128 | — | 옮기지 않음 |

### CELL 6 (실제 셀 6)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `clean_news_body` | 52–138 | `collect/clean.py:57–143` | AST 동일 |
| `clean_news_body.note` | 60–62 | `collect/clean.py:65–67` | AST 동일 |
| `_apply_cleaning` | 141–144 | `collect/clean.py:146–149` | AST 동일 |
| `is_boilerplate` | 147–148 | `collect/clean.py:152–153` | AST 동일 |

### CELL 7 (실제 셀 7)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `validate_record_object` | 7–15 | `collect/validate.py:12–20` | AST 동일 |

### CELL 8 (실제 셀 8)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `collect_naver_related_articles` | 4–109 | `collect/related.py:14–119` | AST 동일 |
| `collect_naver_related_articles._prefetch` | 63–67 | `collect/related.py:73–77` | AST 동일 |
| `list_korea_briefing_urls` | 111–127 | — | 옮기지 않음 |
| `collect_korea_briefings` | 129–143 | — | 옮기지 않음 |
| `save_articles_csv` | 145–151 | — | 옮기지 않음 |

### CELL 9 (실제 셀 9)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `collect_articles` | 3–18 | `collect/collect.py:7–22` | AST 동일 |

### (번호 없음) (실제 셀 11)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `DatabaseConnectionManager` | 7–22 | `database/connection.py:8–23` | AST 동일 |
| `DatabaseConnectionManager.__init__` | 9–16 | `database/connection.py:10–17` | AST 동일 |
| `DatabaseConnectionManager.connect` | 19–22 | `database/connection.py:20–23` | AST 동일 |

### CELL 10 (실제 셀 13)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `create_model` | 3–10 | `embedding/model.py:4–11` | AST 동일 |

### CELL 11 (실제 셀 14)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `ChunkConfig` | 62–85 | `embedding/chunker.py:67–87` | AST 동일 |
| `ChunkConfig.read_model` | 81–85 | `embedding/chunker.py:83–87` | AST 동일 |
| `ArticleChunker` | 88–331 | `embedding/chunker.py:90–328` | AST 동일 |
| `ArticleChunker.__init__` | 91–95 | `embedding/chunker.py:93–97` | AST 동일 |
| `ArticleChunker.chunk` | 97–102 | `embedding/chunker.py:99–104` | AST 동일 |
| `ArticleChunker.__token_count` | 106–108 | `embedding/chunker.py:108–110` | AST 동일 |
| `ArticleChunker.__split_sentences` | 110–114 | `embedding/chunker.py:112–116` | AST 동일 |
| `ArticleChunker.__split_to_fit` | 116–135 | `embedding/chunker.py:118–137` | AST 동일 |
| `ArticleChunker.__tail_within_budget` | 137–151 | `embedding/chunker.py:139–153` | AST 동일 |
| `ArticleChunker.__chunk_article` | 153–331 | `embedding/chunker.py:155–328` | AST 동일 |

### CELL 12 (실제 셀 15)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `EmbeddingConfig` | 51–67 | `embedding/embedder.py:67–83` | AST 동일 |
| `EmbeddingConfig.read_model` | 62–67 | `embedding/embedder.py:78–83` | AST 동일 |
| `ChunkEmbedder` | 70–133 | `embedding/embedder.py:86–131` | AST 동일 |
| `ChunkEmbedder.__init__` | 74–81 | `embedding/embedder.py:89–94` | AST 동일 |
| `ChunkEmbedder.embed` | 83–133 | `embedding/embedder.py:96–131` | AST 동일 |
| `init_configs_from_model` | 140–145 | `embedding/embedder.py:138–143` | AST 동일 |
| `check_config_ids` | 148–180 | `embedding/embedder.py:146–178` | AST 동일 |
| `add_configs` | 183–223 | `embedding/embedder.py:181–221` | AST 동일 |

### CELL 13 (실제 셀 16)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `VectorStoreManager` | 25–147 | `storage/store.py:32–108` | 다름 |
| `VectorStoreManager.save` | 28–147 | `storage/store.py:35–108` | 다름 |

### CELL 14 (실제 셀 17)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `VectorLoadManager` | 14–62 | `storage/loader.py:19–52` | AST 동일 |
| `VectorLoadManager.load` | 17–62 | `storage/loader.py:22–52` | AST 동일 |

### CELL 15 (실제 셀 19)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `VectorSearchManager` | 27–183 | `search/vector.py:33–89` | AST 동일 |
| `VectorSearchManager.__init__` | 30–33 | `search/vector.py:36–39` | AST 동일 |
| `VectorSearchManager.search` | 132–183 | `search/vector.py:41–89` | AST 동일 |

### (번호 없음) (실제 셀 23)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `KeywordSearchManager` | 5–65 | `search/keyword.py:6–66` | AST 동일 |
| `KeywordSearchManager.__init__` | 6–7 | `search/keyword.py:7–8` | AST 동일 |
| `KeywordSearchManager.__terms` | 9–17 | `search/keyword.py:10–18` | AST 동일 |
| `KeywordSearchManager.search` | 19–65 | `search/keyword.py:20–66` | AST 동일 |

### (번호 없음) (실제 셀 25)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `HybridSearchManager` | 1–60 | `search/hybrid.py:5–58` | AST 동일 |
| `HybridSearchManager.__init__` | 2–4 | `search/hybrid.py:6–8` | AST 동일 |
| `HybridSearchManager.search` | 7–60 | `search/hybrid.py:10–58` | AST 동일 |

### CELL 17 (실제 셀 29)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `normalize_url` | 14–26 | `rag/sources.py:14–26` | AST 동일 |
| `normalize_chunks` | 29–51 | `rag/sources.py:29–51` | AST 동일 |
| `group_sources` | 54–95 | `rag/sources.py:54–95` | AST 동일 |
| `build_prompt` | 98–131 | `rag/sources.py:98–131` | AST 동일 |
| `build_prompt.block` | 103–120 | `rag/sources.py:103–120` | AST 동일 |

### CELL 18 (실제 셀 30)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `numbers` | 14–20 | `rag/checks.py:13–19` | AST 동일 |
| `validate_answer` | 23–60 | `rag/checks.py:22–59` | AST 동일 |
| `public_sources` | 63–66 | `rag/checks.py:62–65` | AST 동일 |

### CELL 19 (실제 셀 31)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `gpu_memory_used_mb` | 18–36 | `rag/generator.py:23–41` | AST 동일 |
| `RAGGenerator` | 38–180 | `rag/generator.py:43–185` | 이름 변경(_load/_generate) 외 동일 |
| `RAGGenerator.__init__` | 41–47 | `rag/generator.py:46–52` | AST 동일 |
| `RAGGenerator._load` | 49–65 | `rag/generator.py:54–70` | 이름 변경(RAGGenerator.load) 외 동일 |
| `RAGGenerator._generate` | 67–127 | `rag/generator.py:72–132` | 이름 변경(RAGGenerator.generate) 외 동일 |
| `RAGGenerator._generate.sample_gpu_memory` | 88–94 | `rag/generator.py:93–99` | 이름 변경(RAGGenerator.generate.sample_gpu_memory) 외 동일 |
| `RAGGenerator.create_response` | 129–166 | `rag/generator.py:134–171` | 이름 변경(_load/_generate) 외 동일 |
| `RAGGenerator.create_plain_response` | 168–180 | `rag/generator.py:173–185` | 이름 변경(_load/_generate) 외 동일 |

### CELL 20 (실제 셀 33)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `_fileno_fallback` | 11–15 | `rag/generator.py:195–199` | AST 동일 |

### CELL 21 (실제 셀 35)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `_noop` | 19–21 | `pipeline/pipeline.py:26–28` | AST 동일 |
| `CollectResult` | 26–30 | `pipeline/pipeline.py:33–37` | AST 동일 |
| `article_key` | 33–36 | `pipeline/pipeline.py:40–43` | AST 동일 |
| `ArticleSource` | 39–43 | `pipeline/pipeline.py:46–50` | AST 동일 |
| `ArticleSource.collect` | 43–43 | `pipeline/pipeline.py:50–50` | AST 동일 |
| `NaverNewsSource` | 46–64 | `pipeline/pipeline.py:53–71` | 다름 |
| `NaverNewsSource.__init__` | 49–50 | `pipeline/pipeline.py:56–57` | AST 동일 |
| `NaverNewsSource.collect` | 52–64 | `pipeline/pipeline.py:59–71` | 다름 |
| `apply_cleaners` | 70–80 | `pipeline/pipeline.py:77–87` | AST 동일 |
| `VectorRepository` | 84–113 | `pipeline/pipeline.py:91–118` | AST 동일 |
| `VectorRepository.__init__` | 92–93 | `pipeline/pipeline.py:99–100` | AST 동일 |
| `VectorRepository.known_article_ids` | 96–109 | `pipeline/pipeline.py:102–114` | AST 동일 |
| `VectorRepository.add` | 111–113 | `pipeline/pipeline.py:116–118` | AST 동일 |
| `IngestResult` | 119–123 | `pipeline/pipeline.py:122–126` | AST 동일 |
| `EvidencePipeline` | 126–207 | `pipeline/pipeline.py:129–198` | AST 동일 |
| `EvidencePipeline.__init__` | 132–137 | `pipeline/pipeline.py:135–140` | AST 동일 |
| `EvidencePipeline.ingest` | 140–173 | `pipeline/pipeline.py:143–175` | AST 동일 |
| `EvidencePipeline.run` | 175–207 | `pipeline/pipeline.py:177–198` | AST 동일 |

### cell 23 (실제 셀 38)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `AskInput` | 3–5 | `service/server.py:24–26` | AST 동일 |
| `_set` | 604–606 | `service/server.py:59–61` | AST 동일 |
| `_get_generator` | 609–614 | `rag/generator.py:218–223` | AST 동일 |
| `_fmt_date` | 617–620 | `service/server.py:64–67` | AST 동일 |
| `_build_pipeline` | 624–649 | `service/server.py:71–90` | AST 동일 |
| `_collect_evidence` | 695–712 | `service/server.py:93–107` | AST 동일 |
| `_collect_evidence.progress` | 702–704 | `service/server.py:99–101` | AST 동일 |
| `_answer_question` | 714–740 | `service/server.py:109–133` | AST 동일 |
| `_judge_claim` | 785–807 | `service/server.py:178–200` | 이름 변경(_load/_generate) 외 동일 |
| `_run_job` | 810–831 | `service/server.py:203–217` | AST 동일 |
| `_worker` | 834–847 | `service/server.py:220–233` | AST 동일 |
| `_answer_lines` | 851–865 | `service/server.py:237–251` | AST 동일 |
| `_to_ui_payload` | 868–925 | `service/server.py:254–311` | AST 동일 |
| `_to_ui_payload.snippet` | 873–876 | `service/server.py:259–262` | AST 동일 |
| `index` | 932–934 | `service/server.py:318–320` | 다름 |
| `all_errors` | 938–941 | `service/server.py:324–327` | AST 동일 |
| `ask` | 945–960 | `service/server.py:331–345` | AST 동일 |
| `ask_status` | 964–969 | `service/server.py:349–354` | AST 동일 |

새로 추가된 정의:

| 정의 | 위치 |
|---|---|
| `load_generator` | `rag/generator.py:206–215` |
| `run_server` | `service/server.py:359–400` |

"다름" 항목의 실제 차이:

- `VectorStoreManager`, `VectorStoreManager.save`: `config_id, model_id = CHUNK_CONFIG_ID, EMBEDDING_MODEL_ID` → `embedder.CHUNK_CONFIG_ID, embedder.EMBEDDING_MODEL_ID` (한 줄).
- `NaverNewsSource`, `NaverNewsSource.collect`: `if gen is None and "_get_generator" in globals(): gen = globals()["_get_generator"]()` → `if gen is None: gen = _get_generator()`.
- `index`: 설명 문구만 "앞 셀에서 정의한 HTML 문자열" → "index.html에서 읽은 HTML 문자열".

## 4. 행 단위 변경 전체

### 4.1 추가된 행

원본에 대응하는 행이 없는 결과 행 전부입니다.

#### `run.ipynb 셀 2`

추가 위치: 5–7행
````python
%pip install -q -c /tmp/keep.txt beautifulsoup4 lxml pandas sentence-transformers vllm transformers tokenizers huggingface-hub nvidia-cutlass-dsl cuda-python pyngrok fastapi uvicorn "psycopg[binary]" pgvector python-dotenv bm25s kiwipiepy
# 모듈화 파일 라이브러리로 설치
%pip install "verifive @ git+https://github.com/Team-VeriFive/News-and-Document-Summarization-Fact-Checking-System.git@main#subdirectory=2_advancedProject/notebooks/verifive_module_latest"
````

#### `run.ipynb 셀 3`

추가 위치: 1–2행
````python
# CELL 2. Drive 마운트·.env 읽기·실행 환경 설정
import os
````

추가 위치: 4–5행
````python
from google.colab import drive          # Drive 마운트
from dotenv import load_dotenv          # .env 파일의 값을 환경 변수로 읽기
````

추가 위치: 22행
````python
# 주의: .env를 읽은 뒤에 verifive를 import해야 합니다. (DB 접속 정보를 import할 때 읽음)
````

#### `run.ipynb 셀 4`

추가 위치: 1행
````python
# CELL 20. Generator 실행 (vLLM 엔진과 토크나이저를 GPU에 미리 적재)
````

추가 위치: 3행
````python
from verifive.rag import load_generator
````

추가 위치: 5행
````python
load_generator()
````

#### `verifive/article.py`

추가 위치: 1–4행
````python
# 공통 데이터 클래스(Article) 정의 (노트북 CELL 2)
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
from dataclasses import dataclass, field
from typing import Optional
````

#### `verifive/collect/clean.py`

추가 위치: 3–5행
````python
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
import html as htmlmod
import re
````

추가 위치: 7행
````python
from ..article import Article
````

#### `verifive/collect/collect.py`

추가 위치: 2–5행
````python
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
from ..database import DATABASE
from .config import RELATED_NEWS_CONFIG
from .related import collect_naver_related_articles
````

#### `verifive/collect/config.py`

추가 위치: 42행
````python
# 브리핑 수집 설정 중 정제 결과 검증(validate_record_object)에서 쓰는 값
````

#### `verifive/collect/extract.py`

추가 위치: 3–5행
````python
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
import re
import time
````

추가 위치: 7–8행
````python
import requests
from bs4 import BeautifulSoup
````

추가 위치: 10–12행
````python
from ..article import Article
from .clean import _apply_cleaning
from .config import HEADERS, NAVER_BODY_SELECTOR
````

#### `verifive/collect/keywords.py`

추가 위치: 3–9행
````python
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
import html as htmlmod
import os
import re
import time
from unicodedata import normalize
from urllib.parse import urlparse, parse_qs
````

추가 위치: 11행
````python
import requests
````

추가 위치: 13행
````python
from .config import NAVER_RELATED_API_URL
````

추가 위치: 29행
````python
        raw, _ = generator.generate([
````

#### `verifive/collect/related.py`

추가 위치: 3–5행
````python
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
import hashlib
from concurrent.futures import ThreadPoolExecutor
````

추가 위치: 7–12행
````python
from ..article import Article
from .extract import extract_from_url
from .keywords import (_RelatedNewsAPIError, _related_api_headers, _related_naver_url,
                       _related_normalize_text, _related_search_api, _related_search_text,
                       build_search_plan)
from .validate import validate_record_object
````

#### `verifive/collect/validate.py`

추가 위치: 3–4행
````python
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
from typing import Any
````

추가 위치: 6–7행
````python
from ..article import Article
from .config import KOREA_MIN_BODY_CHARS
````

#### `verifive/database/connection.py`

추가 위치: 1–3행
````python
# DB 연결 관리자와 서비스·개발자 계정 연결 (노트북의 DB 연결 두 셀)
import os
from contextlib import contextmanager
````

추가 위치: 5–6행
````python
import psycopg
from pgvector.psycopg import register_vector
````

추가 위치: 26행
````python
# 접속 정보는 import할 때 환경 변수에서 읽습니다. run.ipynb에서 .env를 먼저 읽은 뒤 import해야 합니다.
````

#### `verifive/embedding/chunker.py`

추가 위치: 59–62행
````python
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
import re
from dataclasses import dataclass
from typing import ClassVar
````

추가 위치: 64행
````python
import numpy as np
````

#### `verifive/embedding/embedder.py`

추가 위치: 50–53행
````python
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
import json
from dataclasses import dataclass, asdict
from typing import ClassVar
````

추가 위치: 55행
````python
import numpy as np
````

추가 위치: 57–58행
````python
from ..database import DATABASE, DEV_DATABASE
from .chunker import ChunkConfig, CHUNK_CONFIG
````

추가 위치: 61–62행
````python
# 다른 파일에서는 이 값을 import하지 말고 모듈 이름을 붙여 읽습니다. (예: embedder.CHUNK_CONFIG_ID)
# import한 값은 check_config_ids()가 나중에 바꾼 값을 따라가지 않기 때문입니다.
````

#### `verifive/embedding/model.py`

추가 위치: 2행
````python
from sentence_transformers import SentenceTransformer   # 임베딩 모델 로딩
````

#### `verifive/pipeline/pipeline.py`

추가 위치: 12–15행
````python
import traceback
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Callable, Optional
````

추가 위치: 17–20행
````python
from ..collect import collect_articles
from ..database import DATABASE
from ..rag import _get_generator
from ..storage import VectorStoreManager
````

추가 위치: 62–63행
````python
        if gen is None:
            gen = _get_generator()
````

#### `verifive/rag/checks.py`

추가 위치: 11행
````python
from .settings import NUMBER, CITATION_LIKE, CITATION_BLOCK, CITATION, INSUFFICIENT
````

#### `verifive/rag/generator.py`

추가 위치: 6–7행
````python
#     load()                 : (지연 로딩) vLLM 엔진과 토크나이저를 GPU에 적재
#     generate()             : 메시지 → 답변 텍스트 + 측정값(토큰 수, 시간, GPU 메모리, 종료 이유)
````

추가 위치: 14–15행
````python
import threading
import time
````

추가 위치: 17–20행
````python
from .checks import validate_answer, public_sources
from .settings import (MODEL_NAME, MODEL_REVISION, MAX_MODEL_LEN, MAX_NEW_TOKENS, INSUFFICIENT,
                       SYSTEM_PROMPT, PLAIN_SYSTEM_PROMPT)
from .sources import normalize_chunks, group_sources, build_prompt
````

추가 위치: 54행
````python
    def load(self):
````

추가 위치: 72행
````python
    def generate(self, messages):
````

추가 위치: 83행
````python
            self.load()     # 아직 적재 전이면 여기서 적재 (첫 호출이 오래 걸리는 이유)
````

추가 위치: 158행
````python
        answer, generation = self.generate(messages)
````

추가 위치: 178행
````python
        answer, generation = self.generate([
````

추가 위치: 191행
````python
# - generator.load(): vLLM 엔진과 토크나이저를 지금 적재.
````

추가 위치: 202–203행
````python
# 전역 생성기. load_generator()가 채우고, _get_generator()가 재사용한다.
generator = None
````

추가 위치: 206–208행
````python
def load_generator():
    """CELL 20의 실행문. run.ipynb에서 한 번 호출한다. (import만으로 GPU 적재가 시작되지 않도록 함수로 둠)"""
    global generator
````

추가 위치: 213–215행
````python
    # 1) RAGGenerator()로 객체만 만들고(지연 로딩), 2) load()로 vLLM 엔진과 토크나이저를 GPU에 즉시 적재한다.
    # 결과는 전역 변수 generator에 저장되며, 서버의 _get_generator()가 이 객체를 재사용한다.
    generator = RAGGenerator(); generator.load()
````

#### `verifive/rag/settings.py`

추가 위치: 12행
````python
import re
````

#### `verifive/rag/sources.py`

추가 위치: 10행
````python
from urllib.parse import urlsplit, urlunsplit, urlencode, parse_qsl
````

추가 위치: 12행
````python
from .settings import CITABLE_SOURCE_TYPES
````

#### `verifive/search/hybrid.py`

추가 위치: 1–2행
````python
# 하이브리드검색 구현 (벡터 검색 + 키워드 검색 점수 결합)
from ..storage import VectorLoadManager
````

#### `verifive/search/keyword.py`

추가 위치: 1행
````python
# 키워드 검색 구현 (BM25, Kiwi 형태소 분석기 사용)
````

#### `verifive/search/vector.py`

추가 위치: 26–27행
````python
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
from zoneinfo import ZoneInfo
````

추가 위치: 29행
````python
import numpy as np
````

추가 위치: 31행
````python
from ..database import DATABASE
````

#### `verifive/service/server.py`

추가 위치: 2–9행
````python
import os
import queue
import re
import threading
import time
import traceback
import uuid
from pathlib import Path
````

추가 위치: 11–15행
````python
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from pyngrok import ngrok, conf
````

추가 위치: 17–21행
````python
from ..embedding import (create_model, init_configs_from_model, check_config_ids,
                         CHUNK_CONFIG, EMBEDDING_CONFIG, ArticleChunker, ChunkEmbedder)
from ..pipeline import EvidencePipeline, NaverNewsSource, VectorRepository
from ..rag import _get_generator, CITATION, CITATION_BLOCK
from ..search import VectorSearchManager
````

추가 위치: 32–33행
````python
# 화면 HTML은 같은 폴더의 index.html에 있습니다.
HTML = Path(__file__).with_name("index.html").read_text(encoding="utf-8")
````

추가 위치: 188행
````python
        raw, _ = _get_generator().generate([
````

추가 위치: 319행
````python
    """메인 화면: index.html에서 읽은 HTML 문자열을 그대로 반환."""
````

추가 위치: 357–361행
````python
# ──────────────── 실행: 파이프라인 조립 → 서버·ngrok 실행 → 메인 스레드 작업 처리 ────────────────
# 노트북에서는 셀을 실행하면 바로 돌던 코드입니다. import만으로 서버가 뜨지 않도록 함수 안에 두고, run.ipynb에서 호출합니다.
def run_server():
    """파이프라인을 조립하고 서버를 실행한 뒤, 메인 스레드에서 작업 큐를 처리한다. (■ 중지 전까지 블로킹)"""
    global pipeline, repository, vector_search_manager, server, tunnel
````

#### `verifive/storage/loader.py`

추가 위치: 14–15행
````python
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
from zoneinfo import ZoneInfo
````

추가 위치: 17행
````python
from ..database import DATABASE
````

#### `verifive/storage/store.py`

추가 위치: 25–27행
````python
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
from datetime import datetime
from zoneinfo import ZoneInfo
````

추가 위치: 29–30행
````python
from ..database import DATABASE
from ..embedding import embedder
````

추가 위치: 48행
````python
        config_id, model_id = embedder.CHUNK_CONFIG_ID, embedder.EMBEDDING_MODEL_ID
````

### 4.2 옮긴 범위 안에서 빠진 원본 행

옮긴 범위 안에 있었지만 결과에 없는 원본 행 전부입니다. 이름이 바뀐 줄은 원래 줄이 여기에, 새 줄이 4.1절에 있습니다.

#### 실제 셀 1 (CELL 1) → `run.ipynb 셀 2`

원본 5–6행
````python
# %pip install -q -c /tmp/keep.txt beautifulsoup4 lxml pandas sentence-transformers faiss-cpu vllm transformers tokenizers huggingface-hub nvidia-cutlass-dsl cuda-python pyngrok fastapi uvicorn "psycopg[binary]" pgvector
%pip install -q -c /tmp/keep.txt beautifulsoup4 lxml pandas sentence-transformers vllm transformers tokenizers huggingface-hub nvidia-cutlass-dsl cuda-python pyngrok fastapi uvicorn "psycopg[binary]" pgvector python-dotenv
````

#### 실제 셀 2 (CELL 2) → `run.ipynb 셀 3`

원본 1–19행
````python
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
from dataclasses import dataclass, field, asdict   # 데이터 클래스 정의
from pathlib import Path                 # 파일·폴더 경로
from typing import Optional, Any, Callable, ClassVar   # 타입 힌트 및 콜백 함수 타입
from unicodedata import normalize        # 유니코드 NFKC 정규화(전각·반각 등 호환 문자 통일)
from urllib.parse import urlparse, parse_qs, parse_qsl, urlencode, urlsplit, urlunsplit   # URL 분해·조립·쿼리 처리
````

원본 22–32행
````python
# import faiss                            # 벡터 인덱스 생성·유사도 검색
import numpy as np                      # 벡터 배열 연산
from bs4 import BeautifulSoup             # HTML 파싱
from fastapi import FastAPI, HTTPException   # 웹 API 프레임워크와 HTTP 오류
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse   # 응답 형식
# from google.colab import userdata # Colab 보안 비밀(API 키 등) 읽기
from google.colab import drive # Drive 마운트
from dotenv import load_dotenv           # .env 파일의 값을 환경 변수로 읽기
from pydantic import BaseModel          # 요청 본문 데이터 모델
from pyngrok import ngrok, conf          # 외부 접속용 ngrok 터널 / 실행 설정(인증 토큰)
from sentence_transformers import SentenceTransformer   # 임베딩 모델 로딩
````

원본 49–50행
````python
# 청킹 결과·벡터 DB(인덱스·청크·설정 파일)를 저장할 Google Drive 폴더 경로
#SAVE_DIR = "/content/drive/MyDrive/VeriFive (kt 생성형 AI 팀 프로젝트 공유 문서함)/chunking_vectorDB"
````

원본 52–63행
````python
# 기사 한 건을 담는 공통 데이터 형식 (수집 → 정제 → 검증 단계가 같은 객체를 주고받음)
@dataclass
class Article:
    url: Optional[str] = None                     # 기사 주소(네이버 기사 URL)
    title: Optional[str] = None                   # 기사 제목
    raw_body: str = ""                            # 정제 전 본문
    body: str = ""                                # 정제 후 본문
    published_at: Optional[str] = None            # 발행 일시
    press: Optional[str] = None                   # 언론사명
    doc_type: str = "news"
    clean_log: list = field(default_factory=list) # 정제 로그
    warnings: list = field(default_factory=list)  # 경고 목록
````

#### 실제 셀 4 (CELL 4) → `verifive/collect/keywords.py`

원본 18행
````python
        raw, _ = generator._generate([
````

#### 실제 셀 14 (CELL 11) → `verifive/embedding/chunker.py`

원본 58–59행
````python
#
# ※ dataclass, re, np(numpy)는 앞 셀에서 import 되어 있다고 가정합니다.
````

원본 63행
````python
    # tokenizer_name: str = "BAAI/bge-m3"  # 초기화할 임베딩 모델 이름
````

원본 69–70행
````python
    # max_tokens: int = 512               # 특수 토큰을 포함한 입력 한도
    # chunk_tokens: int = 500             # 제목 접두어를 포함한 청크 상한
````

원본 156–159행
````python
        # 설정의 입력 한도와 토크나이저의 실제 한도 중 작은 값을 사용
        # maximum = min(config.max_tokens, self.__tokenizer.model_max_length)
        # 청크 상한: 설정값과 (한도 - 특수 토큰 자리) 중 작은 값
        # limit = min(config.chunk_tokens, maximum - config.reserve_tokens)
````

원본 164행
````python
        # prefix = f"기사제목: {article.title or ''}\n본문내용: "
````

#### 실제 셀 15 (CELL 12) → `verifive/embedding/embedder.py`

원본 73행
````python
    # def __init__(self, model, model_name="BAAI/bge-m3", batch_size=16):
````

원본 78–79행
````python
        # self.__model_name = model_name      # 저장본에 기록할 모델 이름 (나중에 모델 불일치 검사에 사용)
        # self.__batch_size = batch_size      # 한 번에 모델에 넣을 청크 수 (GPU 메모리와 속도의 균형)
````

원본 88–91행
````python
        # texts = [
        #     f"기사제목: {c['metadata'].get('title') or ''}\n본문내용: {c['text']}"
        #     for c in chunks
        # ]
````

원본 101행
````python
        # embeddings = np.empty((0, dimension), dtype="float32")
````

원본 104–106행
````python
        # 내적(Inner Product) 기반 인덱스. 벡터를 L2 정규화하면 내적 = 코사인 유사도.
        # IndexFlatIP는 벡터를 압축 없이 그대로 저장해 모든 벡터와 비교하는 정확 검색 방식입니다.
        # index = faiss.IndexFlatIP(dimension)
````

원본 112행
````python
                # batch_size=self.__batch_size,   # 배치 단위로 나눠 임베딩
````

원본 116행
````python
            # ).astype("float32")                 # DB에 저장할 벡터를 float32로 변환
````

원본 119–120행
````python
            # faiss.normalize_L2(embeddings)      # 벡터 길이를 1로 맞춤 (제자리 수정)
            # index.add(embeddings)               # 인덱스에 벡터 추가 (i번째 행 = 인덱스 i번 위치)
````

원본 126행
````python
            # "index": index,                                  # FAISS 인덱스 (검색용)
````

원본 129행
````python
            # "embedding_model": self.__model_name,            # 사용한 모델 이름
````

#### 실제 셀 16 (CELL 13) → `verifive/storage/store.py`

원본 29행
````python
        # global CHUNK_CONFIG_ID, EMBEDDING_MODEL_ID
````

원본 32행
````python
        # if embeddings.shape != (len(chunks), vector_store["index"].d):
````

원본 43행
````python
        config_id, model_id = CHUNK_CONFIG_ID, EMBEDDING_MODEL_ID
````

원본 48–86행
````python
            # # 변경: 첫 저장 때만 설정 중복 검사. 같은 설정이 있으면 그 ID, 없으면 INSERT ... RETURNING
            # if config_id is None:
                # if ChunkConfig.TOKENIZER_NAME is None:
                    # raise ValueError("init_configs_from_model()을 먼저 호출해야 합니다.")
                # params = asdict(CHUNK_CONFIG)
                # algorithm = params.pop("algorithm")
                # params.update(tokenizer_name=ChunkConfig.TOKENIZER_NAME,
                              # semantic_model=ChunkConfig.SEMANTIC_MODEL,
                              # semantic_model_dtype=ChunkConfig.SEMANTIC_MODEL_DTYPE)
                # cur.execute("""
                    # SELECT config_id FROM config.chunking_configs
                    # WHERE algorithm = %s AND parameters = %s::jsonb
                # """, (algorithm, json.dumps(params)))
                # row = cur.fetchone()
                # if row is None:
                    # cur.execute("""
                        # INSERT INTO config.chunking_configs (algorithm, parameters)
                        # VALUES (%s, %s::jsonb) RETURNING config_id
                    # """, (algorithm, json.dumps(params)))
                    # row = cur.fetchone()
                # config_id = row[0]
            # if model_id is None:
                # if EmbeddingConfig.MODEL_NAME is None:
                    # raise ValueError("init_configs_from_model()을 먼저 호출해야 합니다.")
                # params = asdict(EMBEDDING_CONFIG)
                # params.update(max_tokens=EmbeddingConfig.MAX_TOKENS,
                              # weight_dtype=EmbeddingConfig.WEIGHT_DTYPE)
                # cur.execute("""
                    # SELECT model_id FROM config.embedding_models
                    # WHERE model_name = %s AND dimension = %s AND parameters = %s::jsonb
                # """, (EmbeddingConfig.MODEL_NAME, EmbeddingConfig.DIMENSION, json.dumps(params)))
                # row = cur.fetchone()
                # if row is None:
                    # cur.execute("""
                        # INSERT INTO config.embedding_models (model_name, dimension, parameters)
                        # VALUES (%s, %s, %s::jsonb) RETURNING model_id
                    # """, (EmbeddingConfig.MODEL_NAME, EmbeddingConfig.DIMENSION, json.dumps(params)))
                    # row = cur.fetchone()
                # model_id = row[0]
````

원본 113행
````python
                # (기존) (SERVICE_MODEL_ID, article_id, SERVICE_CONFIG_ID)
````

원본 130행
````python
                    # (기존) (article_id, SERVICE_CONFIG_ID, chunk["chunk_index"], chunk["text"], chunk["token_count"])
````

원본 135행
````python
                    # (기존) (article_id, SERVICE_CONFIG_ID, chunk["chunk_index"])
````

원본 140행
````python
                    # embedding_rows.append((chunk_id, SERVICE_MODEL_ID, len(vector), vector, chunk["embedding_token_count"]))
````

원본 148–149행
````python
        # 변경: 저장(트랜잭션)이 성공한 뒤에만 설정 ID를 전역에 남깁니다.
        # CHUNK_CONFIG_ID, EMBEDDING_MODEL_ID = config_id, model_id
````

#### 실제 셀 17 (CELL 14) → `verifive/storage/loader.py`

원본 19행
````python
        # (기존) WHERE c.config_id = %s AND e.model_id = %s
````

원본 27행
````python
        # params = [SERVICE_CONFIG_ID, SERVICE_MODEL_ID]
````

원본 31행
````python
            # sql += " AND a.url = ANY(%s)"
````

원본 37–38행
````python
            # cur.execute("SELECT model_name, dimension FROM rag.embedding_models WHERE model_id = %s", (SERVICE_MODEL_ID,))
            # model_name, dimension = cur.fetchone()
````

원본 43–44행
````python
        # index = faiss.IndexFlatIP(dimension)
        # chunks, vectors = [], []
````

원본 46행
````python
        # for chunk_id, url, number, text, tokens, embedding_tokens, title, press, published_at, vector in rows:
````

원본 54–56행
````python
            # vectors.append(vector)
        # if vectors:
        #     index.add(np.ascontiguousarray(vectors, dtype="float32"))
````

원본 58–61행
````python
        # return {"index": index, "chunks": chunks, "embedding_model": model_name,
        #         "chunk_ids": [c["chunk_id"] for c in chunks]}
        # return {"dimension": dimension, "chunks": chunks, "embedding_model": model_name,
        #         "chunk_ids": [c["chunk_id"] for c in chunks]}
````

#### 실제 셀 19 (CELL 15) → `verifive/search/vector.py`

원본 25행
````python
# ※ DATABASE, np는 앞 셀에서 정의되어 있다고 가정합니다.
````

원본 35–45행
````python
    # def search(
    #     self,
    #     query,                # 검색할 질문 문자열
    #     vector_store,         # {"index": FAISS 인덱스, "chunks": 청크 목록} 형태의 저장소
    #     article_ids=None,     # 검색을 허용할 기사 ID (None=전체, 빈 목록=검색 안 함)
    #     top_k=4,              # 최대 반환 개수
    #     min_score=0.2,        # 이 점수 미만의 결과는 버림
    # ):
    #     # 질문이 문자열이 아니거나 공백뿐이면 검색할 수 없으므로 오류
    #     if not isinstance(query, str) or not query.strip():
    #         raise ValueError("query는 비어 있지 않은 문자열이어야 합니다.")
````

원본 47–48행
````python
    #     # 임베딩 전 질문의 앞뒤 공백 제거
    #     query = query.strip()
````

원본 50–52행
````python
    #     # top_k는 1 이상의 정수여야 한다. bool은 int의 하위 타입(True==1)이라 따로 걸러낸다.
    #     if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1:
    #         raise ValueError("top_k는 1 이상의 정수여야 합니다.")
````

원본 54–59행
````python
    #     # None은 전체 검색, 빈 목록은 검색할 기사가 없다는 의미입니다.
    #     # set으로 바꿔 두면 아래 반복문에서 포함 여부 확인(in)이 빠릅니다.
    #     allowed = None if article_ids is None else set(article_ids)
    #     # 저장소가 없거나(None) 허용 기사 목록이 비어 있으면 검색할 필요 없이 빈 결과
    #     if vector_store is None or allowed == set():
    #         return []
````

원본 61–63행
````python
    #     # 호출자가 전달한 현재 메모리 저장소를 검색합니다. DB는 조회하지 않습니다.
    #     index = vector_store["index"]      # FAISS 인덱스(벡터 검색용)
    #     chunks = vector_store["chunks"]    # 인덱스 위치와 같은 순서의 원문 청크 목록
````

원본 65–67행
````python
    #     # 인덱스가 없거나 벡터가 하나도 없으면 빈 결과
    #     if index is None or index.ntotal == 0:
    #         return []
````

원본 69–71행
````python
    #     # 인덱스의 벡터 i번째 = 청크 목록의 i번째여야 한다. 개수가 다르면 저장소가 깨진 것이므로 오류
    #     if index.ntotal != len(chunks):
    #         raise ValueError("인덱스의 벡터 수와 청크 수가 일치하지 않습니다.")
````

원본 73–79행
````python
    #     # 질문을 문서와 동일한 모델로 임베딩하고 float32로 변환합니다.
    #     # (FAISS는 float32 배열을 요구하며, 질문 1개이므로 형태는 (1, 차원))
    #     query_embedding = self.__model.encode(
    #         [query],
    #         convert_to_numpy=True,
    #         show_progress_bar=False,
    #     ).astype("float32")
````

원본 81–84행
````python
    #     # 저장된 문서 벡터와 동일하게 L2 정규화를 적용합니다.
    #     # IndexFlatIP는 정규화된 벡터 간 내적을 계산하여 코사인 유사도를 구합니다.
    #     # (faiss.normalize_L2는 배열을 제자리(in-place)에서 정규화합니다)
    #     faiss.normalize_L2(query_embedding)
````

원본 86–97행
````python
    #     # 변경: 기사 목록을 지정한 경우 검색 전에 대상 벡터 위치를 선별합니다.
    #     # 현재 수집분 전체를 검색하면 article_ids=None으로 호출하면 됩니다.
    #     if allowed is None:
    #         scores, indices = index.search(query_embedding, min(top_k, index.ntotal))
    #     else:
    #         selected = np.asarray([i for i, c in enumerate(chunks) if c.get("article_id") in allowed], dtype="int64")
    #         if not len(selected):
    #             return []
    #         # IndexFlatIP의 IDSelectorArray로 지정된 벡터만 내적 계산합니다.
    #         selector = faiss.IDSelectorArray(selected)
    #         params = faiss.SearchParameters(sel=selector)
    #         scores, indices = index.search(query_embedding, min(top_k, len(selected)), params=params)
````

원본 99–104행
````python
    #     results = []
    #     # scores[0], indices[0]: 질문이 1개이므로 첫 행만 사용
    #     for score, chunk_idx in zip(scores[0], indices[0]):
    #         # FAISS는 후보를 채우지 못한 자리를 -1로 표시하므로 건너뜁니다.
    #         if chunk_idx < 0:
    #             continue
````

원본 106–109행
````python
    #         # 내적 점수는 내림차순이므로 최소 점수 미만이면 중단합니다.
    #         # (이후 후보는 모두 더 낮은 점수라서 계속 볼 필요가 없음)
    #         if float(score) < min_score:
    #             break
````

원본 111–112행
````python
    #         # 인덱스 위치와 같은 순서로 저장된 원문 청크를 가져옵니다.
    #         chunk = chunks[int(chunk_idx)]
````

원본 114–123행
````python
    #         # 기존 UI와 RAG가 사용하는 반환 형식을 유지합니다.
    #         # 새 딕셔너리를 만들어 저장소의 원본 청크는 수정하지 않습니다.
    #         metadata = chunk.get("metadata") or {}   # 제목·언론사·날짜·URL 등 (없으면 빈 dict)
    #         results.append({
    #             **metadata,                          # 메타데이터를 먼저 펼치고
    #             **chunk,                             # 청크 필드를 덮어씀 (같은 키가 있으면 청크 값이 우선)
    #             "score": float(score),               # 이 질문과의 유사도 점수
    #             "retrieval_group": "related",        # 검색 그룹 표시 (관련 기사)
    #             "source_type": "related",            # 출처 유형 표시
    #         })
````

원본 125–127행
````python
    #         # 필요한 개수를 채웠으면 종료
    #         if len(results) >= top_k:
    #             break
````

원본 129행
````python
    #     return results
````

원본 131행
````python
    # def search_db(self, query, article_ids=None, top_k=4, min_score=0.2):
````

원본 144행
````python
        # faiss.normalize_L2(query_embedding)
````

원본 159행
````python
        # params = [query_embedding[0], SERVICE_CONFIG_ID, SERVICE_MODEL_ID]
````

원본 162행
````python
            # sql += " AND a.url = ANY(%s)"
````

#### 실제 셀 25 ((번호 없음)) → `verifive/search/hybrid.py`

원본 6행
````python
    # def search(self, query, vector_store, article_ids=None,
````

원본 11–12행
````python
        # if vector_store is None:
        #     return []
````

원본 15행
````python
            # query, vector_store, article_ids, candidate_k, min_score
````

원본 20행
````python
            # query, vector_store["chunks"], article_ids, candidate_k
````

#### 실제 셀 28 (CELL 16) → `verifive/rag/settings.py`

원본 8–9행
````python
#
# ※ re는 앞 셀에서 import 되어 있다고 가정합니다.
````

#### 실제 셀 29 (CELL 17) → `verifive/rag/sources.py`

원본 9–11행
````python
#
# ※ urlsplit, urlunsplit, urlencode, parse_qsl(urllib.parse)과 CITABLE_SOURCE_TYPES(CELL 16)는
#   앞 셀에서 정의되어 있다고 가정합니다.
````

#### 실제 셀 30 (CELL 18) → `verifive/rag/checks.py`

원본 10–11행
````python
#
# ※ NUMBER, CITATION_LIKE, CITATION_BLOCK, CITATION, INSUFFICIENT은 CELL 16에서 정의되어 있어야 합니다.
````

#### 실제 셀 31 (CELL 19) → `verifive/rag/generator.py`

원본 6–7행
````python
#     _load()                : (지연 로딩) vLLM 엔진과 토크나이저를 GPU에 적재
#     _generate()            : 메시지 → 답변 텍스트 + 측정값(토큰 수, 시간, GPU 메모리, 종료 이유)
````

원본 12–16행
````python
#
# ※ time, threading은 앞 셀에서 import 되어 있다고 가정합니다.
#   MODEL_NAME, MODEL_REVISION, MAX_MODEL_LEN, MAX_NEW_TOKENS, INSUFFICIENT, SYSTEM_PROMPT,
#   PLAIN_SYSTEM_PROMPT는 CELL 16, normalize_chunks·group_sources·build_prompt는 CELL 17,
#   validate_answer·public_sources는 CELL 18에서 정의되어 있어야 합니다.
````

원본 49행
````python
    def _load(self):
````

원본 67행
````python
    def _generate(self, messages):
````

원본 78행
````python
            self._load()    # 아직 적재 전이면 여기서 적재 (첫 호출이 오래 걸리는 이유)
````

원본 153행
````python
        answer, generation = self._generate(messages)
````

원본 173행
````python
        answer, generation = self._generate([
````

#### 실제 셀 33 (CELL 20) → `run.ipynb 셀 4`

원본 1행
````python
# CELL 20.  Generator 실행
````

원본 3–6행
````python
# 생성기 객체를 만든 뒤, 모델을 미리 GPU에 적재(사전 로딩)한다.
# - RAGGenerator(): 기본값(MODEL_NAME, MODEL_REVISION)으로 객체만 생성. 이 시점에는 모델이 아직 로드되지 않음(지연 로딩).
# - generator._load(): vLLM 엔진과 토크나이저를 지금 적재.
#   → 첫 질문 때 모델 적재 시간이 섞이지 않게 해서 cold/warm 시간 측정을 공정하게 만든다.
````

원본 9행
````python
import sys
````

원본 11–15행
````python
def _fileno_fallback(stream, fd):
    # 주피터/코랩에서는 sys.stdout, sys.stderr가 파일이 아니라 노트북이 가로채는 객체라서
    # .fileno()를 호출하면 오류가 날 수 있다. (vLLM이 적재 중 이 메서드를 호출하는 경우가 있음)
    # 그래서 fileno()가 항상 지정한 번호(fd)를 돌려주도록 덮어쓴다.
    stream.fileno = lambda: fd
````

원본 17–19행
````python
# 표준 출력(stdout)은 파일 디스크립터 1번, 표준 오류(stderr)는 2번이 관례적인 번호다.
_fileno_fallback(sys.stdout, 1)
_fileno_fallback(sys.stderr, 2)
````

원본 21–23행
````python
# 1) RAGGenerator()로 객체만 만들고(지연 로딩), 2) _load()로 vLLM 엔진과 토크나이저를 GPU에 즉시 적재한다.
# 결과는 전역 변수 generator에 저장되며, 서버 셀의 _get_generator()가 이 객체를 재사용한다.
generator = RAGGenerator(); generator._load()
````

#### 실제 셀 33 (CELL 20) → `verifive/rag/generator.py`

원본 5행
````python
# - generator._load(): vLLM 엔진과 토크나이저를 지금 적재.
````

원본 21–23행
````python
# 1) RAGGenerator()로 객체만 만들고(지연 로딩), 2) _load()로 vLLM 엔진과 토크나이저를 GPU에 즉시 적재한다.
# 결과는 전역 변수 generator에 저장되며, 서버 셀의 _get_generator()가 이 객체를 재사용한다.
generator = RAGGenerator(); generator._load()
````

#### 실제 셀 35 (CELL 21) → `verifive/pipeline/pipeline.py`

원본 11–13행
````python
#
# ※ Callable, Optional, dataclass, field, ABC, abstractmethod, Path, traceback 등은
#   앞 셀에서 import 되어 있다고 가정합니다.
````

원본 55–56행
````python
        if gen is None and "_get_generator" in globals():
            gen = globals()["_get_generator"]()
````

원본 94행
````python
        # self.store = None                     # 변경: 기존 DB 벡터를 불러오지 않음
````

원본 98행
````python
        # (기존) LEFT JOIN ... AND e.model_id = %s / WHERE c.config_id = %s / (SERVICE_MODEL_ID, SERVICE_CONFIG_ID)
````

원본 114–115행
````python
        # 현재 수집분만 보관합니다. DB 저장본 재조회·병합은 하지 않습니다.
        # self.store = new_store
````

원본 142행
````python
        # self.repository.store = None  # 변경: 이전 수집분 제거. 신규 청크가 없어도 이전 벡터가 남지 않습니다.
````

원본 191–198행
````python
        # 질문-기사 연결: 청크를 수정하지 않고 article_id 목록으로 돌려준다.
        # (검색 시 이 article_id로 필터링하면 '이 질문의 근거'만 볼 수 있다)
        # 수집된 기사 중 실제로 DB에 들어 있는 것만 이 질문의 근거로 연결한다.
        # (이미 저장돼 ingest에서 건너뛴 기사도 포함, 청킹 실패 기사는 제외)
        # stored = self.repository.known_article_ids()          # 저장 후 DB에 있는 모든 기사 ID
        # (재사용 기사 ∪ 이번에 수집한 기사) ∩ DB에 실제 저장된 기사 = 이 질문의 근거 기사
        # article_ids = sorted(
            # (set(got.reused_article_ids) | {a.url for a in fresh}) & stored)
````

원본 205–206행
````python
            # "article_ids": article_ids,                 # 이 질문에 연결된 기사 ID
            # "_used_articles": res.used,                 # 전역 상태 반영용(호출부에서 꺼내 쓰고 지움)
````

원본 210–221행
````python
# ───────────── 조립 예시 ─────────────
# model    = create_model()
# init_configs_from_model(model, CHUNK_CONFIG, EMBEDDING_CONFIG)
# chunker  = ArticleChunker(model, CHUNK_CONFIG)
# embedder = ChunkEmbedder(model, EMBEDDING_CONFIG)
# repo     = VectorRepository()  # 변경: Drive 경로 불필요
# pipeline = EvidencePipeline(
#     keyword_extractor=KeywordExtractor(analyzer, MAX_KEYWORDS),
#     source=NaverNewsSource(naver_config),
#     chunker=chunker, embedder=embedder, repository=repo)
# result = pipeline.run(text, qid, on_progress=...)
# 신규 기사 저장 후 DB를 직접 검색합니다.
````

#### 실제 셀 38 (cell 23) → `verifive/service/server.py`

원본 6행
````python
    # compare_db: bool = False   # 최신 수집 없이 DB 기사만으로 답한 RAG도 생성
````

원본 583–584행
````python
# ※ queue, time, uuid, re, traceback, threading, uvicorn, ngrok, userdata,
#   FastAPI 등은 앞 셀에서 import 되어 있다고 가정합니다.
````

원본 596–598행
````python
# 이번 세션에서 사용된 관련 기사 목록(누적). 이미 있으면 덮어쓰지 않습니다.
# if "related_articles" not in globals():
#     related_articles = []
````

원본 609–614행
````python
def _get_generator():
    """CELL 19에서 만든 generator를 재사용하고, 없으면 새로 만든다(모델은 첫 생성 때 적재)."""
    global generator
    if globals().get("generator") is None:
        generator = RAGGenerator()   # 답변 생성기(vLLM 기반) 생성
    return generator
````

원본 635–638행
````python
    # 앞 셀의 CONFIG가 ChunkConfig 타입이면 그대로 쓰고, 아니면 기본 설정 사용
    # chunk_cfg = globals().get("CONFIG")
    # if not isinstance(chunk_cfg, ChunkConfig):
    #     chunk_cfg = ChunkConfig()
````

원본 643–644행
````python
        # chunker=ArticleChunker(model, config=chunk_cfg),                            # 의미 기반 청킹
        # embedder=ChunkEmbedder(model, model_name = "BAAI/bge-m3", batch_size=16),  # 청크 임베딩(BGE-M3)
````

원본 653행
````python
# vector_store = repository.store                            # 다른 셀이 쓰는 전역과 동기화
````

원본 658–660행
````python
# ── DB 전용 RAG: 최신 수집 없이, 서버 시작 시점까지 쌓인 기사로만 답한다 ──
# 고정된 기사 ID 집합. None이면 제한 없이 DB 전체를 검색한다는 뜻.
# DB_SNAPSHOT_IDS = None
````

원본 662–666행
````python
# def freeze_db_snapshot():
    # """지금까지 저장된 기사 ID를 고정한다. DB 전용 검색은 이 범위만 본다."""
    # global DB_SNAPSHOT_IDS
    # DB_SNAPSHOT_IDS = set(pipeline.repository.known_article_ids())
    # return len(DB_SNAPSHOT_IDS)
````

원본 668–669행
````python
# 서버 시작 시점의 DB 상태를 스냅샷으로 고정하고 건수를 출력
# print(f"DB 스냅샷 기사 {freeze_db_snapshot()}건 고정")
````

원본 672–683행
````python
# def _answer_db_only(text):
    # """네이버 검색·수집 없이 스냅샷 DB만 검색해 같은 프롬프트로 RAG 답변을 만든다."""
    # 스냅샷이 없으면 None(전체 검색), 있으면 정렬된 리스트로 변환
    # ids = None if DB_SNAPSHOT_IDS is None else sorted(DB_SNAPSHOT_IDS)
    # retrieved = vector_search_manager.search_db(
        # query=text,
        # article_ids=ids,
        # top_k=ASK_CONFIG["related_top_k"],
        # min_score=ASK_CONFIG["related_min_score"],
    # )
    # rag = _get_generator().create_response(text, retrieved)   # 근거 없으면 모델 호출 없이 '근거 부족'
    # return rag, retrieved
````

원본 686–692행
````python
# def _db_only_payload(rag, retrieved):
    # """DB 전용 답변을 UI로 보낼 형식으로 변환한다. (필요한 키만 추려서 반환)"""
    # p = _to_ui_payload(rag, retrieved, None, 0.0, {})
    # if p["insufficient"]:   # 기존 문구는 '네이버 검색 실패' 기준이라 교체
        # p["insufficient_reason"] = "저장된 DB에서 이 질문과 관련된 근거를 찾지 못했습니다. (최신 수집 없이 DB만 사용)"
    # return {k: p[k] for k in ("answer", "answer_lines", "insufficient",
                              # "insufficient_reason", "sources", "source_count")}
````

원본 697행
````python
    # global vector_store
````

원본 709–710행
````python
    # vector_store = pipeline.repository.store                        # 변경: 현재 수집분 메모리 저장소 동기화
    # related_articles.extend(info.pop("_used_articles", []))         # 사용된 기사 목록은 전역에 누적하고 info에서는 제거
````

원본 724행
````python
    # retrieved = vector_search_manager.search_db(
````

원본 727행
````python
        # article_ids=info.get("article_ids", []),
````

원본 795행
````python
        raw, _ = _get_generator()._generate([
````

원본 815–819행
````python
    # db_rag = db_retrieved = None
    # if jobs[job_id].get("compare_db"):                    # 수집 '전'에 DB만으로 답변
        # 수집 전에 돌리는 이유: 스냅샷 ID로 범위를 제한하므로, 이번 수집분이 섞이지 않은 순수 DB 답변을 얻을 수 있음
        # _set(job_id, percent=3, stage="DB 보관 기사만으로 답변 생성 중")
        # db_rag, db_retrieved = _answer_db_only(text)
````

원본 825–826행
````python
    # if db_rag is not None:
        # result["db_only"] = _db_only_payload(db_rag, db_retrieved)
````

원본 933행
````python
    """메인 화면: 앞 셀에서 정의한 HTML 문자열을 그대로 반환."""
````

원본 957행
````python
                    # "result": None, "compare_db": body.compare_db}   # DB 전용 비교 여부를 작업에 기록
````

원본 972–975행
````python
# @app.post("/api/db/freeze")
# def db_freeze():
    # """스냅샷을 현재 DB 기준으로 다시 고정한다."""
    # return {"snapshot_articles": freeze_db_snapshot()}
````

원본 989–992행
````python
###
# if not Path("~/.config/ngrok/ngrok.yml").expanduser().exists():
#     ngrok.set_auth_token(os.getenv("NGROK_TOKEN"))        # 반드시 본인토큰으로 적어서 사용해주세요.
###
````

원본 994행
````python
# ngrok.set_auth_token(os.getenv("NGROK_TOKEN"))        # 반드시 본인토큰으로 적어서 사용해주세요.
````

### 4.3 위치를 옮기거나 들여쓰기가 바뀐 행

| 원본 실제 셀 | 원본 줄 | 결과 파일 | 결과 줄 | 변화 |
|---:|---|---|---|---|
| 33 | 9 | `rag/generator.py` | 13 | 위치 이동 |
| 33 | 17–19 | `rag/generator.py` | 209–211 | 들여쓰기 +4칸 |
| 38 | 651–652, 655–656 | `service/server.py` | 362–363, 365–366 | 위치 이동 들여쓰기 +4칸 |
| 38 | 978–983, 985–987, 995–996, 998–1002, 1004–1016 | `service/server.py` | 368–373, 375–377, 379–380, 382–386, 388–400 | 들여쓰기 +4칸 |

### 4.4 옮기지 않은 원본 행

결과 어디에도 옮기지 않은 원본 코드 셀의 비공백 행 전부입니다.

#### 실제 셀 3 (CELL 3)

원본 42–46행
````python
KOREA_BODY_SELECTOR = "div.article_body"      # 브리핑 본문 영역
KOREA_HEADER_SELECTOR = "div.article_wrap"    # 작성일·발표자가 들어 있는 영역
KOREA_SITEMAP_URL = "https://www.korea.kr/sitemap_briefing.xml"
KOREA_URL_KEYWORD = "policyBriefingView"      # 이 주소만 사용 (presidentView 등은 제외)
KOREA_REQUEST_INTERVAL = 1.0                  # 사이트 부담을 줄이기 위한 요청 간 대기(초)
````

#### 실제 셀 5 (CELL 5)

원본 95–128행
````python
_KOREA_DATE = re.compile(r"^(\d{4})\.(\d{2})\.(\d{2})$")
_KOREA_HEADER_NOISE = ("본문듣기", "공유", "부처별 뉴스 이동", "목록")
# korea.kr 에서 정부 브리핑 자료 추출해오기.
def extract_from_korea_briefing(url: str) -> Article:
    """정책브리핑 브리핑 URL 한 건 → Article (제목·작성일·발표자·정제 본문)"""
    art = Article(url=url, doc_type="gov_briefing")
    try:
        page = _fetch_html(url)
    except Exception as e:
        art.warnings.append(f"페이지 가져오기 실패: {e}")
        return art
    soup = BeautifulSoup(page, "lxml")
    node = soup.select_one(KOREA_BODY_SELECTOR)
    if not node:
        art.warnings.append("본문 영역을 찾지 못했습니다: korea.kr 페이지 구조 변경일 수 있습니다.")
        return art
    for junk in node.select("script, style"):
        junk.decompose()
    body = node.get_text("\n", strip=True)
    art.title = _meta(soup, "og:title", "twitter:title") or (soup.title.string if soup.title else None)
    if art.title:
        art.title = " ".join(htmlmod.unescape(art.title).split())     # &middot; &quot; 같은 HTML 기호를 일반 문자로, 공백 정리
    header = soup.select_one(KOREA_HEADER_SELECTOR)
    strings = list(header.stripped_strings) if header else []
    m = _KOREA_DATE.match(strings[0]) if strings else None
    art.published_at = f"{m[1]}-{m[2]}-{m[3]}" if m else None     # 2026.11.11 → 2026-11-11
    art.press = strings[1] if len(strings) > 1 and strings[1] not in _KOREA_HEADER_NOISE else None
    if art.press:
        art.press = " ".join(art.press.split())
    _apply_cleaning(art, body)
    for ok, msg in [(art.published_at, "작성일 추출 실패"), (art.press, "발표자·부처 추출 실패")]:
        if not ok:
            art.warnings.append(msg)
    return art
````

#### 실제 셀 8 (CELL 8)

원본 111–127행
````python
def list_korea_briefing_urls(limit=300, xml=None):
    """사이트맵에서 브리핑 URL을 최신순으로 limit개 뽑는다. 하나도 못 찾으면 오류."""
    xml = xml or requests.get(KOREA_SITEMAP_URL, headers=HEADERS, timeout=30).text
    items = []
    for block in re.findall(r"<url\b[^>]*>(.*?)</url>", xml, flags=re.DOTALL):
        loc = re.search(r"<loc>\s*(.*?)\s*</loc>", block, flags=re.DOTALL)
        mod = re.search(r"<lastmod>\s*(.*?)\s*</lastmod>", block, flags=re.DOTALL)
        if loc:
            items.append((loc.group(1), mod.group(1) if mod else ""))
    if not items:   # <url> 블록이 없는 형태면 <loc>만이라도 전부 사용
        items = [(u.strip(), "") for u in re.findall(r"<loc>(.*?)</loc>", xml, flags=re.DOTALL)]
    items = [(u, d) for u, d in items if KOREA_URL_KEYWORD in u]
    items.sort(key=lambda x: x[1], reverse=True)
    urls = list(dict.fromkeys(u for u, _ in items))[:limit]
    if not urls:
        raise RuntimeError("브리핑 URL을 하나도 찾지 못했습니다. 사이트맵 구조나 KOREA_URL_KEYWORD를 확인하세요.")
    return urls
````

원본 129–143행
````python
def collect_korea_briefings(limit=300, known_urls=(), interval=KOREA_REQUEST_INTERVAL):
    """브리핑을 limit건까지 수집해 (채택 목록, 제외 목록[(url, 사유)])로 반환한다."""
    known, kept, skipped = set(known_urls), [], []
    for url in list_korea_briefing_urls(limit):
        if url in known:
            continue
        known.add(url)
        art = extract_from_korea_briefing(url)
        time.sleep(interval)
        errors = validate_record_object(art)["errors"]
        if errors:
            skipped.append((url, "; ".join(errors + art.warnings)))
        else:
            kept.append(art)
    return kept, skipped
````

원본 145–151행
````python
def save_articles_csv(articles, path):
    cols = ["url", "title", "published_at", "press", "doc_type", "body"]
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for a in articles:
            w.writerow([getattr(a, c) for c in cols])
````

#### 실제 셀 11 ((번호 없음))

원본 1–5행
````python
import psycopg
from pgvector.psycopg import register_vector
from contextlib import contextmanager
from datetime import datetime
from zoneinfo import ZoneInfo
````

#### 실제 셀 12 ((번호 없음))

원본 16–18행
````python
# 기존 DB의 서비스용 청킹·임베딩 설정을 사용합니다.
# SERVICE_CONFIG_ID = 4
# SERVICE_MODEL_ID = 3
````

#### 실제 셀 21 ((번호 없음))

원본 1행
````python
%pip install -q bm25s kiwipiepy
````

#### 실제 셀 37 (cell 22)

원본 1–2행
````python
# cell 22. github 연동
### github 연동 코드 (예정) ###
````

원본 4–6행
````python
# ~
# # ──────────────── FastAPI ────────────────
# app = FastAPI()
````

원본 8–9행
````python
# ### 깃헙 연결 1
# from fastapi.middleware.cors import CORSMiddleware
````

원본 11–18행
````python
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["https://team-verifive.github.io"],
#     allow_methods=["GET", "POST"],
#     allow_headers=["Content-Type", "ngrok-skip-browser-warning"],
# )
# ###
# ~
````

원본 20행
````python
# # ---------------------------
````

원본 22–25행
````python
# ~
# ngrok.set_auth_token(userdata.get("ITF_TOKENS"))        # 반드시 본인토큰으로 적어서 사용해주세요.
# for t in ngrok.get_tunnels():
#     ngrok.disconnect(t.public_url)
````

원본 27행
````python
# #tunnel = ngrok.connect(8000)
````

원본 29–30행
````python
# ### 깃헙 연결 2
# NGROK_URL = "https://shifting-quotable-contend.ngrok-free.dev"
````

원본 32–39행
````python
# tunnel = ngrok.connect(
#     addr=8000,
#     proto="http",
#     url=NGROK_URL,
# )
# print("서버 주소:", tunnel.public_url)
# ###
# ~
````

#### 실제 셀 38 (cell 23)

원본 12행
````python
HTML = r"""
````

원본 572행
````python
"""
````

### 4.5 run.ipynb 셀 구성

| run.ipynb 셀 | 종류 | 첫 줄 | 원본 |
|---:|---|---|---|
| 1 | markdown | # VeriFive 서비스 실행 (모듈 버전) | 새로 작성 |
| 2 | code | # CELL 1. 패키지 버전 조회(importlib.metadata)와 import 경로 조정(sys.pa | 실제 셀 1 (CELL 1) |
| 3 | code | # CELL 2. Drive 마운트·.env 읽기·실행 환경 설정 | 실제 셀 2 (CELL 2)의 Drive·.env·환경 변수 부분 |
| 4 | code | # CELL 20. Generator 실행 (vLLM 엔진과 토크나이저를 GPU에 미리 적재) | 실제 셀 33 (CELL 20)의 주의 주석 + 새 호출 |
| 5 | code | # cell 23. UI 서버 실행 | 실제 셀 38 (cell 23)을 대신하는 새 호출 |
| 6 | markdown | ## **중복 토큰에러시 실행해주세요** | 실제 셀 40 (원문 동일) |
| 7 | code | # CELL 23-1 | 실제 셀 41 (CELL 23-1, 원문 동일) |
| 8 | code | # CELL 23-2 | 실제 셀 42 (CELL 23-2, 원문 동일) |
| 9 | code | # CELL 23-3 | 실제 셀 43 (CELL 23-3, 원문 동일) |

새로 작성한 셀 원문 (나머지 셀의 추가·삭제 행은 4.1·4.2절):

run.ipynb 셀 1
````markdown
# VeriFive 서비스 실행 (모듈 버전)

Colab GPU 런타임에서 위에서부터 순서대로 실행합니다. 코드 구조는 `docs/아키텍처.md`를 봅니다.

1. 패키지 설치 → 2. Drive·.env → 3. 생성기 적재 → 4. 서버 실행
````

run.ipynb 셀 5
````python
# cell 23. UI 서버 실행
# 파이프라인 조립(임베딩 모델 적재·설정 ID 확인) → uvicorn 서버 + ngrok 터널 → 메인 스레드에서 질문 처리
# 이 셀은 계속 실행 상태로 두세요. 종료하려면 셀의 ■ 중지 버튼을 누르세요.
from verifive.service import run_server

run_server()
````

## 5. 실행 구조 변화 및 유의사항

| 기존 | 모듈화 후 | 영향 |
|---|---|---|
| CELL 2에서 모든 import를 한 번에 함 | 각 파일이 쓰는 것만 import | 파일마다 의존하는 것이 보임. |
| 노트북 전역 `generator` (CELL 20에서 생성·적재) | `rag/generator.py`의 `generator`, `load_generator()`가 생성·적재 | import만으로 GPU 적재가 시작되지 않음. run.ipynb에서 `load_generator()` 호출. |
| cell 23의 `_get_generator()` | `rag/generator.py` | `NaverNewsSource`와 서버가 같은 함수를 import해 같은 생성기를 씀. |
| `NaverNewsSource`가 `globals()`에서 `_get_generator`를 찾음 | `_get_generator()`를 import해서 호출 | 원본은 `_get_generator`가 없으면 `generator=None`으로 수집했으나, 지금은 항상 `_get_generator()`를 부름(없으면 생성기를 새로 만듦). |
| 노트북 전역 `CHUNK_CONFIG_ID`, `EMBEDDING_MODEL_ID` | `embedding/embedder.py` 전역 | `save()`는 `embedder.CHUNK_CONFIG_ID`처럼 모듈 이름을 붙여 읽음. import한 값은 나중에 바뀐 값을 따라가지 않기 때문. |
| 노트북 전역 `DATABASE`, `DEV_DATABASE` | `database/connection.py` 전역 | import할 때 환경 변수를 읽음. `.env`를 먼저 읽은 뒤 `verifive`를 import해야 함. |
| cell 23 실행부(파이프라인 조립, 서버, ngrok, 워커) | `service/server.py`의 `run_server()` | import만으로 서버가 뜨지 않음. `pipeline`, `repository`, `vector_search_manager`, `server`, `tunnel`은 `run_server()`가 채우는 모듈 전역. |
| `RAGGenerator._load()`, `_generate()` | `load()`, `generate()` | 밖에서 부르는 메서드라 공개 이름으로 바꿈. 호출하는 곳도 함께 바꿈. |
| HTML 문자열 | `service/index.html` | `server.py`가 읽어 같은 `HTML` 변수에 넣음. 내용 동일. |
| search 폴더 | `search/__init__.py`가 키워드 검색도 불러옴 | 서버가 search를 import하면 `bm25s`도 import됨. run.ipynb 1번 셀에서 함께 설치. |
| 셀 실행 순서에 따른 전역 재정의 | Python import 캐시 | 파일을 고쳐도 이미 import한 모듈은 자동으로 바뀌지 않음. 런타임 재시작 필요. |
| Colab 작업 폴더의 노트북 | GitHub main 브랜치에서 `pip install` | 이 폴더가 main에 올라가 있어야 실행됨. |

## 6. 수정하지 않은 핵심 기능

| 구간 | 확인 결과 |
|---|---|
| 기사 수집/전처리: 네이버 API, 병렬 수집, HTML 추출, 정규식, 정제 로그, 유효성 검증 | 정의 AST 동일 (`_llm_build_queries`는 `generate` 이름 변경 외 동일) |
| 청킹/임베딩: ChunkConfig, ArticleChunker, EmbeddingConfig, ChunkEmbedder, 설정 ID 확인·등록, BGE-M3 생성 | 정의 AST 동일 |
| 저장/불러오기: DatabaseConnectionManager, VectorStoreManager, VectorLoadManager, VectorRepository 및 SQL | SQL 동일. `save()`의 설정 ID 읽는 한 줄만 다름 |
| 검색: VectorSearchManager, KeywordSearchManager, HybridSearchManager | 정의 AST 동일 |
| RAG: 프롬프트, 모델 ID/revision, vLLM 설정, 답변 생성 및 검증 | 상수 동일. RAGGenerator는 `load`/`generate` 이름 변경 외 동일 |
| UI/API: HTML, 요청·응답 구조, 판정 로직, FastAPI 라우트, 서버 실행문 | HTML 동일, 라우트·판정 AST 동일(`_judge_claim`은 `generate` 이름 변경 외 동일), 실행문은 `run_server()` 안으로 이동 |

## 7. 검증 방법 및 결과

1. 원본 코드 셀과 결과 파일의 비공백 행을 차례로 대조했습니다. 옮긴 행 2744개, 빠진 행 371개, 옮기지 않은 행 120개, 추가된 행 155개.
2. 원본 함수·클래스·메서드·중첩 함수 115개의 AST를 결과 파일과 비교했습니다. 결과는 3장.
3. Python 주석 토큰을 중복 포함해 비교했습니다. 원본 1090개 / 결과 829개 / 그대로 799개.
4. HTML 문자열 전체 일치를 확인했습니다.
5. Python 파일 전부 문법 검사를 통과했고, 외부 라이브러리를 빈 모듈로 대신해 폴더 사이 import 연결을 확인했습니다.
6. `pyproject.toml`로 wheel을 만들어 `service/index.html`과 `.py` 32개가 들어가는 것을 확인했습니다.
7. 한계: 소스 비교·문법 검사입니다. 실제 모델 추론, DB 연결, 네이버·ngrok 호출, GPU에서의 서비스 동작은 확인하지 않았습니다. 원본 주석 중 과거 CELL 번호나 실제 동작과 맞지 않는 설명도 그대로 두었습니다.

## 부록. 모든 옮긴 코드의 줄 단위 대응

비공백 행 전체를 대응시킨 표입니다. 연속된 행은 범위로 묶었습니다.

| 원본 실제 셀 | 원본 줄 | 결과 파일 | 결과 줄 | 들여쓰기 |
|---:|---|---|---|---|
| 1 | 1–2 | `run.ipynb 셀 2` | 1–2 | 동일 |
| 1 | 4 | `run.ipynb 셀 2` | 4 | 동일 |
| 1 | 8–10 | `run.ipynb 셀 2` | 9–11 | 동일 |
| 2 | 21 | `run.ipynb 셀 3` | 3 | 동일 |
| 2 | 34–35 | `run.ipynb 셀 3` | 7–8 | 동일 |
| 2 | 37–40 | `run.ipynb 셀 3` | 10–13 | 동일 |
| 2 | 42–47 | `run.ipynb 셀 3` | 15–20 | 동일 |
| 2 | 52–63 | `article.py` | 6–17 | 동일 |
| 3 | 1 | `collect/config.py` | 1 | 동일 |
| 3 | 3–12 | `collect/config.py` | 3–12 | 동일 |
| 3 | 14–17 | `collect/config.py` | 14–17 | 동일 |
| 3 | 19–20 | `collect/config.py` | 19–20 | 동일 |
| 3 | 23–25 | `collect/config.py` | 23–25 | 동일 |
| 3 | 27 | `collect/config.py` | 27 | 동일 |
| 3 | 30–40 | `collect/config.py` | 30–40 | 동일 |
| 3 | 47 | `collect/config.py` | 43 | 동일 |
| 4 | 1–2 | `collect/keywords.py` | 1–2 | 동일 |
| 4 | 4–5 | `collect/keywords.py` | 15–16 | 동일 |
| 4 | 7–12 | `collect/keywords.py` | 18–23 | 동일 |
| 4 | 14–17 | `collect/keywords.py` | 25–28 | 동일 |
| 4 | 19–31 | `collect/keywords.py` | 30–42 | 동일 |
| 4 | 33–36 | `collect/keywords.py` | 44–47 | 동일 |
| 4 | 38–49 | `collect/keywords.py` | 49–60 | 동일 |
| 4 | 51–55 | `collect/keywords.py` | 62–66 | 동일 |
| 4 | 58–62 | `collect/keywords.py` | 69–73 | 동일 |
| 4 | 64–67 | `collect/keywords.py` | 75–78 | 동일 |
| 4 | 69–72 | `collect/keywords.py` | 80–83 | 동일 |
| 4 | 75–80 | `collect/keywords.py` | 86–91 | 동일 |
| 4 | 82–88 | `collect/keywords.py` | 93–99 | 동일 |
| 4 | 90–97 | `collect/keywords.py` | 101–108 | 동일 |
| 4 | 99–100 | `collect/keywords.py` | 110–111 | 동일 |
| 4 | 102–104 | `collect/keywords.py` | 113–115 | 동일 |
| 4 | 106–118 | `collect/keywords.py` | 117–129 | 동일 |
| 4 | 120–152 | `collect/keywords.py` | 131–163 | 동일 |
| 5 | 1–2 | `collect/extract.py` | 1–2 | 동일 |
| 5 | 4–12 | `collect/extract.py` | 14–22 | 동일 |
| 5 | 14–26 | `collect/extract.py` | 24–36 | 동일 |
| 5 | 28–33 | `collect/extract.py` | 38–43 | 동일 |
| 5 | 36 | `collect/extract.py` | 46 | 동일 |
| 5 | 38–48 | `collect/extract.py` | 48–58 | 동일 |
| 5 | 50–74 | `collect/extract.py` | 60–84 | 동일 |
| 5 | 76–84 | `collect/extract.py` | 86–94 | 동일 |
| 5 | 86–87 | `collect/extract.py` | 96–97 | 동일 |
| 5 | 89–93 | `collect/extract.py` | 99–103 | 동일 |
| 6 | 1–2 | `collect/clean.py` | 1–2 | 동일 |
| 6 | 4 | `collect/clean.py` | 9 | 동일 |
| 6 | 6 | `collect/clean.py` | 11 | 동일 |
| 6 | 8–12 | `collect/clean.py` | 13–17 | 동일 |
| 6 | 14–17 | `collect/clean.py` | 19–22 | 동일 |
| 6 | 19–31 | `collect/clean.py` | 24–36 | 동일 |
| 6 | 33–34 | `collect/clean.py` | 38–39 | 동일 |
| 6 | 37 | `collect/clean.py` | 42 | 동일 |
| 6 | 39–40 | `collect/clean.py` | 44–45 | 동일 |
| 6 | 42–43 | `collect/clean.py` | 47–48 | 동일 |
| 6 | 45–50 | `collect/clean.py` | 50–55 | 동일 |
| 6 | 52–62 | `collect/clean.py` | 57–67 | 동일 |
| 6 | 64–72 | `collect/clean.py` | 69–77 | 동일 |
| 6 | 74–78 | `collect/clean.py` | 79–83 | 동일 |
| 6 | 80–90 | `collect/clean.py` | 85–95 | 동일 |
| 6 | 92–99 | `collect/clean.py` | 97–104 | 동일 |
| 6 | 101–109 | `collect/clean.py` | 106–114 | 동일 |
| 6 | 111–114 | `collect/clean.py` | 116–119 | 동일 |
| 6 | 116–130 | `collect/clean.py` | 121–135 | 동일 |
| 6 | 132–138 | `collect/clean.py` | 137–143 | 동일 |
| 6 | 141–144 | `collect/clean.py` | 146–149 | 동일 |
| 6 | 146–148 | `collect/clean.py` | 151–153 | 동일 |
| 7 | 1–2 | `collect/validate.py` | 1–2 | 동일 |
| 7 | 4–5 | `collect/validate.py` | 9–10 | 동일 |
| 7 | 7–15 | `collect/validate.py` | 12–20 | 동일 |
| 8 | 1–2 | `collect/related.py` | 1–2 | 동일 |
| 8 | 4–13 | `collect/related.py` | 14–23 | 동일 |
| 8 | 15–19 | `collect/related.py` | 25–29 | 동일 |
| 8 | 21–56 | `collect/related.py` | 31–66 | 동일 |
| 8 | 58–60 | `collect/related.py` | 68–70 | 동일 |
| 8 | 62–72 | `collect/related.py` | 72–82 | 동일 |
| 8 | 74–109 | `collect/related.py` | 84–119 | 동일 |
| 9 | 1 | `collect/collect.py` | 1 | 동일 |
| 9 | 3–18 | `collect/collect.py` | 7–22 | 동일 |
| 11 | 7 | `database/connection.py` | 8 | 동일 |
| 11 | 9–16 | `database/connection.py` | 10–17 | 동일 |
| 11 | 18–22 | `database/connection.py` | 19–23 | 동일 |
| 12 | 1–6 | `database/connection.py` | 27–32 | 동일 |
| 12 | 8–14 | `database/connection.py` | 34–40 | 동일 |
| 12 | 19 | `embedding/embedder.py` | 60 | 동일 |
| 12 | 20–21 | `embedding/embedder.py` | 63–64 | 동일 |
| 13 | 1 | `embedding/model.py` | 1 | 동일 |
| 13 | 3–10 | `embedding/model.py` | 4–11 | 동일 |
| 14 | 1 | `embedding/chunker.py` | 1 | 동일 |
| 14 | 3–57 | `embedding/chunker.py` | 3–57 | 동일 |
| 14 | 61–62 | `embedding/chunker.py` | 66–67 | 동일 |
| 14 | 64–68 | `embedding/chunker.py` | 68–72 | 동일 |
| 14 | 71–78 | `embedding/chunker.py` | 73–80 | 동일 |
| 14 | 80–85 | `embedding/chunker.py` | 82–87 | 동일 |
| 14 | 88–89 | `embedding/chunker.py` | 90–91 | 동일 |
| 14 | 91–95 | `embedding/chunker.py` | 93–97 | 동일 |
| 14 | 97–102 | `embedding/chunker.py` | 99–104 | 동일 |
| 14 | 104–108 | `embedding/chunker.py` | 106–110 | 동일 |
| 14 | 110–114 | `embedding/chunker.py` | 112–116 | 동일 |
| 14 | 116–120 | `embedding/chunker.py` | 118–122 | 동일 |
| 14 | 122–135 | `embedding/chunker.py` | 124–137 | 동일 |
| 14 | 137–151 | `embedding/chunker.py` | 139–153 | 동일 |
| 14 | 153–155 | `embedding/chunker.py` | 155–157 | 동일 |
| 14 | 160–161 | `embedding/chunker.py` | 158–159 | 동일 |
| 14 | 163 | `embedding/chunker.py` | 161 | 동일 |
| 14 | 165–168 | `embedding/chunker.py` | 162–165 | 동일 |
| 14 | 170–175 | `embedding/chunker.py` | 167–172 | 동일 |
| 14 | 177–186 | `embedding/chunker.py` | 174–183 | 동일 |
| 14 | 188–201 | `embedding/chunker.py` | 185–198 | 동일 |
| 14 | 203–211 | `embedding/chunker.py` | 200–208 | 동일 |
| 14 | 213–220 | `embedding/chunker.py` | 210–217 | 동일 |
| 14 | 222 | `embedding/chunker.py` | 219 | 동일 |
| 14 | 224–230 | `embedding/chunker.py` | 221–227 | 동일 |
| 14 | 232–246 | `embedding/chunker.py` | 229–243 | 동일 |
| 14 | 248–251 | `embedding/chunker.py` | 245–248 | 동일 |
| 14 | 253–257 | `embedding/chunker.py` | 250–254 | 동일 |
| 14 | 259–260 | `embedding/chunker.py` | 256–257 | 동일 |
| 14 | 262–263 | `embedding/chunker.py` | 259–260 | 동일 |
| 14 | 265 | `embedding/chunker.py` | 262 | 동일 |
| 14 | 267–278 | `embedding/chunker.py` | 264–275 | 동일 |
| 14 | 280–286 | `embedding/chunker.py` | 277–283 | 동일 |
| 14 | 288–290 | `embedding/chunker.py` | 285–287 | 동일 |
| 14 | 292–308 | `embedding/chunker.py` | 289–305 | 동일 |
| 14 | 310–311 | `embedding/chunker.py` | 307–308 | 동일 |
| 14 | 313–314 | `embedding/chunker.py` | 310–311 | 동일 |
| 14 | 316–331 | `embedding/chunker.py` | 313–328 | 동일 |
| 14 | 334–335 | `embedding/chunker.py` | 331–332 | 동일 |
| 15 | 1–48 | `embedding/embedder.py` | 1–48 | 동일 |
| 15 | 50–59 | `embedding/embedder.py` | 66–75 | 동일 |
| 15 | 61–67 | `embedding/embedder.py` | 77–83 | 동일 |
| 15 | 70–71 | `embedding/embedder.py` | 86–87 | 동일 |
| 15 | 74–77 | `embedding/embedder.py` | 89–92 | 동일 |
| 15 | 80–81 | `embedding/embedder.py` | 93–94 | 동일 |
| 15 | 83–87 | `embedding/embedder.py` | 96–100 | 동일 |
| 15 | 92–96 | `embedding/embedder.py` | 101–105 | 동일 |
| 15 | 98–100 | `embedding/embedder.py` | 107–109 | 동일 |
| 15 | 102 | `embedding/embedder.py` | 110 | 동일 |
| 15 | 108–111 | `embedding/embedder.py` | 112–115 | 동일 |
| 15 | 113–115 | `embedding/embedder.py` | 116–118 | 동일 |
| 15 | 117 | `embedding/embedder.py` | 119 | 동일 |
| 15 | 121–122 | `embedding/embedder.py` | 121–122 | 동일 |
| 15 | 124–125 | `embedding/embedder.py` | 124–125 | 동일 |
| 15 | 127–128 | `embedding/embedder.py` | 126–127 | 동일 |
| 15 | 130–133 | `embedding/embedder.py` | 128–131 | 동일 |
| 15 | 136–137 | `embedding/embedder.py` | 134–135 | 동일 |
| 15 | 140–145 | `embedding/embedder.py` | 138–143 | 동일 |
| 15 | 148–180 | `embedding/embedder.py` | 146–178 | 동일 |
| 15 | 183–223 | `embedding/embedder.py` | 181–221 | 동일 |
| 16 | 1–23 | `storage/store.py` | 1–23 | 동일 |
| 16 | 25–26 | `storage/store.py` | 32–33 | 동일 |
| 16 | 28 | `storage/store.py` | 35 | 동일 |
| 16 | 30–31 | `storage/store.py` | 36–37 | 동일 |
| 16 | 33–34 | `storage/store.py` | 38–39 | 동일 |
| 16 | 36–40 | `storage/store.py` | 41–45 | 동일 |
| 16 | 42 | `storage/store.py` | 47 | 동일 |
| 16 | 44–47 | `storage/store.py` | 49–52 | 동일 |
| 16 | 88–94 | `storage/store.py` | 53–59 | 동일 |
| 16 | 96–103 | `storage/store.py` | 61–68 | 동일 |
| 16 | 105–112 | `storage/store.py` | 70–77 | 동일 |
| 16 | 114–120 | `storage/store.py` | 78–84 | 동일 |
| 16 | 122–129 | `storage/store.py` | 86–93 | 동일 |
| 16 | 131–134 | `storage/store.py` | 94–97 | 동일 |
| 16 | 136–139 | `storage/store.py` | 98–101 | 동일 |
| 16 | 141 | `storage/store.py` | 102 | 동일 |
| 16 | 143–147 | `storage/store.py` | 104–108 | 동일 |
| 16 | 150 | `storage/store.py` | 109 | 동일 |
| 17 | 1–12 | `storage/loader.py` | 1–12 | 동일 |
| 17 | 14–15 | `storage/loader.py` | 19–20 | 동일 |
| 17 | 17–18 | `storage/loader.py` | 22–23 | 동일 |
| 17 | 20–26 | `storage/loader.py` | 24–30 | 동일 |
| 17 | 28–30 | `storage/loader.py` | 31–33 | 동일 |
| 17 | 32–34 | `storage/loader.py` | 34–36 | 동일 |
| 17 | 36 | `storage/loader.py` | 38 | 동일 |
| 17 | 39–40 | `storage/loader.py` | 39–40 | 동일 |
| 17 | 42 | `storage/loader.py` | 42 | 동일 |
| 17 | 45 | `storage/loader.py` | 43 | 동일 |
| 17 | 47–53 | `storage/loader.py` | 44–50 | 동일 |
| 17 | 62 | `storage/loader.py` | 52 | 동일 |
| 19 | 1–24 | `search/vector.py` | 1–24 | 동일 |
| 19 | 27–28 | `search/vector.py` | 33–34 | 동일 |
| 19 | 30–33 | `search/vector.py` | 36–39 | 동일 |
| 19 | 132–141 | `search/vector.py` | 41–50 | 동일 |
| 19 | 143 | `search/vector.py` | 52 | 동일 |
| 19 | 145–158 | `search/vector.py` | 53–66 | 동일 |
| 19 | 160–161 | `search/vector.py` | 67–68 | 동일 |
| 19 | 163–170 | `search/vector.py` | 69–76 | 동일 |
| 19 | 172–183 | `search/vector.py` | 78–89 | 동일 |
| 23 | 1–2 | `search/keyword.py` | 2–3 | 동일 |
| 23 | 5–7 | `search/keyword.py` | 6–8 | 동일 |
| 23 | 9–17 | `search/keyword.py` | 10–18 | 동일 |
| 23 | 19–24 | `search/keyword.py` | 20–25 | 동일 |
| 23 | 26 | `search/keyword.py` | 27 | 동일 |
| 23 | 28–29 | `search/keyword.py` | 29–30 | 동일 |
| 23 | 31 | `search/keyword.py` | 32 | 동일 |
| 23 | 33–34 | `search/keyword.py` | 34–35 | 동일 |
| 23 | 36–37 | `search/keyword.py` | 37–38 | 동일 |
| 23 | 39–43 | `search/keyword.py` | 40–44 | 동일 |
| 23 | 45 | `search/keyword.py` | 46 | 동일 |
| 23 | 47–49 | `search/keyword.py` | 48–50 | 동일 |
| 23 | 51 | `search/keyword.py` | 52 | 동일 |
| 23 | 53–63 | `search/keyword.py` | 54–64 | 동일 |
| 23 | 65 | `search/keyword.py` | 66 | 동일 |
| 25 | 1–4 | `search/hybrid.py` | 5–8 | 동일 |
| 25 | 7–9 | `search/hybrid.py` | 10–12 | 동일 |
| 25 | 14 | `search/hybrid.py` | 14 | 동일 |
| 25 | 16–17 | `search/hybrid.py` | 15–16 | 동일 |
| 25 | 19 | `search/hybrid.py` | 18 | 동일 |
| 25 | 21–22 | `search/hybrid.py` | 19–20 | 동일 |
| 25 | 24 | `search/hybrid.py` | 22 | 동일 |
| 25 | 27–32 | `search/hybrid.py` | 25–30 | 동일 |
| 25 | 34–35 | `search/hybrid.py` | 32–33 | 동일 |
| 25 | 37–40 | `search/hybrid.py` | 35–38 | 동일 |
| 25 | 42–45 | `search/hybrid.py` | 40–43 | 동일 |
| 25 | 47 | `search/hybrid.py` | 45 | 동일 |
| 25 | 49–50 | `search/hybrid.py` | 47–48 | 동일 |
| 25 | 52–55 | `search/hybrid.py` | 50–53 | 동일 |
| 25 | 57–60 | `search/hybrid.py` | 55–58 | 동일 |
| 28 | 1–7 | `rag/settings.py` | 1–7 | 동일 |
| 28 | 10 | `rag/settings.py` | 8 | 동일 |
| 28 | 12 | `rag/settings.py` | 10 | 동일 |
| 28 | 14–25 | `rag/settings.py` | 14–25 | 동일 |
| 28 | 27–32 | `rag/settings.py` | 27–32 | 동일 |
| 28 | 34–44 | `rag/settings.py` | 34–44 | 동일 |
| 28 | 46 | `rag/settings.py` | 46 | 동일 |
| 28 | 48–51 | `rag/settings.py` | 48–51 | 동일 |
| 28 | 53–57 | `rag/settings.py` | 53–57 | 동일 |
| 28 | 59–66 | `rag/settings.py` | 59–66 | 동일 |
| 28 | 68–73 | `rag/settings.py` | 68–73 | 동일 |
| 28 | 75–77 | `rag/settings.py` | 75–77 | 동일 |
| 28 | 79–94 | `rag/settings.py` | 79–94 | 동일 |
| 29 | 1–8 | `rag/sources.py` | 1–8 | 동일 |
| 29 | 14–26 | `rag/sources.py` | 14–26 | 동일 |
| 29 | 29–51 | `rag/sources.py` | 29–51 | 동일 |
| 29 | 54–55 | `rag/sources.py` | 54–55 | 동일 |
| 29 | 57–95 | `rag/sources.py` | 57–95 | 동일 |
| 29 | 98–99 | `rag/sources.py` | 98–99 | 동일 |
| 29 | 101–120 | `rag/sources.py` | 101–120 | 동일 |
| 29 | 122–131 | `rag/sources.py` | 122–131 | 동일 |
| 30 | 1–9 | `rag/checks.py` | 1–9 | 동일 |
| 30 | 14–20 | `rag/checks.py` | 13–19 | 동일 |
| 30 | 23–60 | `rag/checks.py` | 22–59 | 동일 |
| 30 | 63–66 | `rag/checks.py` | 62–65 | 동일 |
| 31 | 1–5 | `rag/generator.py` | 1–5 | 동일 |
| 31 | 8–11 | `rag/generator.py` | 8–11 | 동일 |
| 31 | 18–36 | `rag/generator.py` | 23–41 | 동일 |
| 31 | 38–39 | `rag/generator.py` | 43–44 | 동일 |
| 31 | 41–47 | `rag/generator.py` | 46–52 | 동일 |
| 31 | 50–65 | `rag/generator.py` | 55–70 | 동일 |
| 31 | 68–77 | `rag/generator.py` | 73–82 | 동일 |
| 31 | 79–127 | `rag/generator.py` | 84–132 | 동일 |
| 31 | 129–152 | `rag/generator.py` | 134–157 | 동일 |
| 31 | 154–166 | `rag/generator.py` | 159–171 | 동일 |
| 31 | 168–172 | `rag/generator.py` | 173–177 | 동일 |
| 31 | 174–180 | `rag/generator.py` | 179–185 | 동일 |
| 33 | 1 | `rag/generator.py` | 187 | 동일 |
| 33 | 3–4 | `rag/generator.py` | 189–190 | 동일 |
| 33 | 6–7 | `rag/generator.py` | 192–193 | 동일 |
| 33 | 7 | `run.ipynb 셀 4` | 2 | 동일 |
| 33 | 9 | `rag/generator.py` | 13 | 동일 |
| 33 | 11–15 | `rag/generator.py` | 195–199 | 동일 |
| 33 | 17–19 | `rag/generator.py` | 209–211 | +4칸 |
| 35 | 1–10 | `pipeline/pipeline.py` | 1–10 | 동일 |
| 35 | 15–16 | `pipeline/pipeline.py` | 22–23 | 동일 |
| 35 | 19–21 | `pipeline/pipeline.py` | 26–28 | 동일 |
| 35 | 24–30 | `pipeline/pipeline.py` | 31–37 | 동일 |
| 35 | 33–36 | `pipeline/pipeline.py` | 40–43 | 동일 |
| 35 | 39–40 | `pipeline/pipeline.py` | 46–47 | 동일 |
| 35 | 42–43 | `pipeline/pipeline.py` | 49–50 | 동일 |
| 35 | 46–47 | `pipeline/pipeline.py` | 53–54 | 동일 |
| 35 | 49–50 | `pipeline/pipeline.py` | 56–57 | 동일 |
| 35 | 52–54 | `pipeline/pipeline.py` | 59–61 | 동일 |
| 35 | 58–64 | `pipeline/pipeline.py` | 65–71 | 동일 |
| 35 | 67–68 | `pipeline/pipeline.py` | 74–75 | 동일 |
| 35 | 70–80 | `pipeline/pipeline.py` | 77–87 | 동일 |
| 35 | 83–85 | `pipeline/pipeline.py` | 90–92 | 동일 |
| 35 | 87–90 | `pipeline/pipeline.py` | 94–97 | 동일 |
| 35 | 92–93 | `pipeline/pipeline.py` | 99–100 | 동일 |
| 35 | 96–97 | `pipeline/pipeline.py` | 102–103 | 동일 |
| 35 | 99–109 | `pipeline/pipeline.py` | 104–114 | 동일 |
| 35 | 111–113 | `pipeline/pipeline.py` | 116–118 | 동일 |
| 35 | 117–123 | `pipeline/pipeline.py` | 120–126 | 동일 |
| 35 | 126–127 | `pipeline/pipeline.py` | 129–130 | 동일 |
| 35 | 129–130 | `pipeline/pipeline.py` | 132–133 | 동일 |
| 35 | 132–137 | `pipeline/pipeline.py` | 135–140 | 동일 |
| 35 | 139–141 | `pipeline/pipeline.py` | 142–144 | 동일 |
| 35 | 144–151 | `pipeline/pipeline.py` | 146–153 | 동일 |
| 35 | 153–163 | `pipeline/pipeline.py` | 155–165 | 동일 |
| 35 | 165–166 | `pipeline/pipeline.py` | 167–168 | 동일 |
| 35 | 168–169 | `pipeline/pipeline.py` | 170–171 | 동일 |
| 35 | 171–173 | `pipeline/pipeline.py` | 173–175 | 동일 |
| 35 | 175–183 | `pipeline/pipeline.py` | 177–185 | 동일 |
| 35 | 185–186 | `pipeline/pipeline.py` | 187–188 | 동일 |
| 35 | 188–189 | `pipeline/pipeline.py` | 190–191 | 동일 |
| 35 | 200–204 | `pipeline/pipeline.py` | 193–197 | 동일 |
| 35 | 207 | `pipeline/pipeline.py` | 198 | 동일 |
| 38 | 1 | `service/server.py` | 1 | 동일 |
| 38 | 2–5 | `service/server.py` | 23–26 | 동일 |
| 38 | 8–10 | `service/server.py` | 28–30 | 동일 |
| 38 | 13–27 | `service/index.html` | 2–16 | 동일 |
| 38 | 29 | `service/index.html` | 18 | 동일 |
| 38 | 31–36 | `service/index.html` | 20–25 | 동일 |
| 38 | 38–40 | `service/index.html` | 27–29 | 동일 |
| 38 | 42–47 | `service/index.html` | 31–36 | 동일 |
| 38 | 49–54 | `service/index.html` | 38–43 | 동일 |
| 38 | 56–62 | `service/index.html` | 45–51 | 동일 |
| 38 | 64–70 | `service/index.html` | 53–59 | 동일 |
| 38 | 72–73 | `service/index.html` | 61–62 | 동일 |
| 38 | 75 | `service/index.html` | 64 | 동일 |
| 38 | 77–82 | `service/index.html` | 66–71 | 동일 |
| 38 | 84–91 | `service/index.html` | 73–80 | 동일 |
| 38 | 93–102 | `service/index.html` | 82–91 | 동일 |
| 38 | 104–105 | `service/index.html` | 93–94 | 동일 |
| 38 | 107–110 | `service/index.html` | 96–99 | 동일 |
| 38 | 112 | `service/index.html` | 101 | 동일 |
| 38 | 114–118 | `service/index.html` | 103–107 | 동일 |
| 38 | 120–125 | `service/index.html` | 109–114 | 동일 |
| 38 | 127–128 | `service/index.html` | 116–117 | 동일 |
| 38 | 130–131 | `service/index.html` | 119–120 | 동일 |
| 38 | 133–141 | `service/index.html` | 122–130 | 동일 |
| 38 | 143–152 | `service/index.html` | 132–141 | 동일 |
| 38 | 154–159 | `service/index.html` | 143–148 | 동일 |
| 38 | 161–167 | `service/index.html` | 150–156 | 동일 |
| 38 | 169–174 | `service/index.html` | 158–163 | 동일 |
| 38 | 176–183 | `service/index.html` | 165–172 | 동일 |
| 38 | 185–210 | `service/index.html` | 174–199 | 동일 |
| 38 | 212–232 | `service/index.html` | 201–221 | 동일 |
| 38 | 234–248 | `service/index.html` | 223–237 | 동일 |
| 38 | 250–252 | `service/index.html` | 239–241 | 동일 |
| 38 | 254–256 | `service/index.html` | 243–245 | 동일 |
| 38 | 258–268 | `service/index.html` | 247–257 | 동일 |
| 38 | 270–276 | `service/index.html` | 259–265 | 동일 |
| 38 | 278–281 | `service/index.html` | 267–270 | 동일 |
| 38 | 283–289 | `service/index.html` | 272–278 | 동일 |
| 38 | 291–296 | `service/index.html` | 280–285 | 동일 |
| 38 | 298–307 | `service/index.html` | 287–296 | 동일 |
| 38 | 309–310 | `service/index.html` | 298–299 | 동일 |
| 38 | 312–317 | `service/index.html` | 301–306 | 동일 |
| 38 | 319–326 | `service/index.html` | 308–315 | 동일 |
| 38 | 328–330 | `service/index.html` | 317–319 | 동일 |
| 38 | 332–336 | `service/index.html` | 321–325 | 동일 |
| 38 | 338–341 | `service/index.html` | 327–330 | 동일 |
| 38 | 343–348 | `service/index.html` | 332–337 | 동일 |
| 38 | 350–351 | `service/index.html` | 339–340 | 동일 |
| 38 | 353–359 | `service/index.html` | 342–348 | 동일 |
| 38 | 361–364 | `service/index.html` | 350–353 | 동일 |
| 38 | 366–388 | `service/index.html` | 355–377 | 동일 |
| 38 | 390–412 | `service/index.html` | 379–401 | 동일 |
| 38 | 414–417 | `service/index.html` | 403–406 | 동일 |
| 38 | 419–420 | `service/index.html` | 408–409 | 동일 |
| 38 | 422–429 | `service/index.html` | 411–418 | 동일 |
| 38 | 431–447 | `service/index.html` | 420–436 | 동일 |
| 38 | 449–453 | `service/index.html` | 438–442 | 동일 |
| 38 | 455–458 | `service/index.html` | 444–447 | 동일 |
| 38 | 460–474 | `service/index.html` | 449–463 | 동일 |
| 38 | 476–479 | `service/index.html` | 465–468 | 동일 |
| 38 | 481–483 | `service/index.html` | 470–472 | 동일 |
| 38 | 485–494 | `service/index.html` | 474–483 | 동일 |
| 38 | 496–505 | `service/index.html` | 485–494 | 동일 |
| 38 | 507–526 | `service/index.html` | 496–515 | 동일 |
| 38 | 528–533 | `service/index.html` | 517–522 | 동일 |
| 38 | 535–542 | `service/index.html` | 524–531 | 동일 |
| 38 | 544–553 | `service/index.html` | 533–542 | 동일 |
| 38 | 555–571 | `service/index.html` | 544–560 | 동일 |
| 38 | 574–582 | `service/server.py` | 35–43 | 동일 |
| 38 | 585 | `service/server.py` | 44 | 동일 |
| 38 | 587 | `service/server.py` | 46 | 동일 |
| 38 | 589–591 | `service/server.py` | 48–50 | 동일 |
| 38 | 593–594 | `service/server.py` | 52–53 | 동일 |
| 38 | 600–601 | `service/server.py` | 55–56 | 동일 |
| 38 | 604–606 | `service/server.py` | 59–61 | 동일 |
| 38 | 609–614 | `rag/generator.py` | 218–223 | 동일 |
| 38 | 617–620 | `service/server.py` | 64–67 | 동일 |
| 38 | 623–634 | `service/server.py` | 70–81 | 동일 |
| 38 | 639–642 | `service/server.py` | 82–85 | 동일 |
| 38 | 645–649 | `service/server.py` | 86–90 | 동일 |
| 38 | 651–652 | `service/server.py` | 362–363 | +4칸 |
| 38 | 655–656 | `service/server.py` | 365–366 | +4칸 |
| 38 | 695–696 | `service/server.py` | 93–94 | 동일 |
| 38 | 698–700 | `service/server.py` | 95–97 | 동일 |
| 38 | 702–704 | `service/server.py` | 99–101 | 동일 |
| 38 | 706–707 | `service/server.py` | 103–104 | 동일 |
| 38 | 711–712 | `service/server.py` | 106–107 | 동일 |
| 38 | 714–717 | `service/server.py` | 109–112 | 동일 |
| 38 | 719 | `service/server.py` | 114 | 동일 |
| 38 | 721–723 | `service/server.py` | 116–118 | 동일 |
| 38 | 725–726 | `service/server.py` | 119–120 | 동일 |
| 38 | 728–730 | `service/server.py` | 121–123 | 동일 |
| 38 | 732–740 | `service/server.py` | 125–133 | 동일 |
| 38 | 742 | `service/server.py` | 135 | 동일 |
| 38 | 744–749 | `service/server.py` | 137–142 | 동일 |
| 38 | 751–753 | `service/server.py` | 144–146 | 동일 |
| 38 | 755–759 | `service/server.py` | 148–152 | 동일 |
| 38 | 761–769 | `service/server.py` | 154–162 | 동일 |
| 38 | 771–777 | `service/server.py` | 164–170 | 동일 |
| 38 | 779 | `service/server.py` | 172 | 동일 |
| 38 | 781–782 | `service/server.py` | 174–175 | 동일 |
| 38 | 785–789 | `service/server.py` | 178–182 | 동일 |
| 38 | 791–794 | `service/server.py` | 184–187 | 동일 |
| 38 | 796–801 | `service/server.py` | 189–194 | 동일 |
| 38 | 803–807 | `service/server.py` | 196–200 | 동일 |
| 38 | 810–813 | `service/server.py` | 203–206 | 동일 |
| 38 | 821–824 | `service/server.py` | 209–212 | 동일 |
| 38 | 828–829 | `service/server.py` | 214–215 | 동일 |
| 38 | 831 | `service/server.py` | 217 | 동일 |
| 38 | 834–847 | `service/server.py` | 220–233 | 동일 |
| 38 | 850–865 | `service/server.py` | 236–251 | 동일 |
| 38 | 868–871 | `service/server.py` | 254–257 | 동일 |
| 38 | 873–876 | `service/server.py` | 259–262 | 동일 |
| 38 | 878–886 | `service/server.py` | 264–272 | 동일 |
| 38 | 888–890 | `service/server.py` | 274–276 | 동일 |
| 38 | 892–904 | `service/server.py` | 278–290 | 동일 |
| 38 | 906–925 | `service/server.py` | 292–311 | 동일 |
| 38 | 928–929 | `service/server.py` | 314–315 | 동일 |
| 38 | 931–932 | `service/server.py` | 317–318 | 동일 |
| 38 | 934 | `service/server.py` | 320 | 동일 |
| 38 | 937–941 | `service/server.py` | 323–327 | 동일 |
| 38 | 944–956 | `service/server.py` | 330–342 | 동일 |
| 38 | 958–960 | `service/server.py` | 343–345 | 동일 |
| 38 | 963–969 | `service/server.py` | 348–354 | 동일 |
| 38 | 978–983 | `service/server.py` | 368–373 | +4칸 |
| 38 | 985–987 | `service/server.py` | 375–377 | +4칸 |
| 38 | 995–996 | `service/server.py` | 379–380 | +4칸 |
| 38 | 998–1002 | `service/server.py` | 382–386 | +4칸 |
| 38 | 1004–1016 | `service/server.py` | 388–400 | +4칸 |
| 41 | 1–2 | `run.ipynb 셀 7` | 1–2 | 동일 |
| 42 | 1–2 | `run.ipynb 셀 8` | 1–2 | 동일 |
| 43 | 1–2 | `run.ipynb 셀 9` | 1–2 | 동일 |

## 8. 2026-12-20 업데이트

이 절은 위 0~7절과 부록보다 우선합니다. 위 절들은 2026-12-15 노트북(43개 셀) 기준이며 고치지 않았습니다. 이 절은 2026-12-18 노트북(47개 셀, 커밋 b057a22)에 맞춘 업데이트만 적습니다. 설명은 [업데이트 로그](../업데이트%20로그/2026-12-20_모듈화_업데이트_로그.md)를 봅니다.

### 8.1 바뀐 파일

| 파일 | 변화 |
|---|---|
| `verifive/database/connection.py` | 연결 풀(`ConnectionPool`, 잠금, 처음 `connect()` 때 생성). `import psycopg` 삭제 |
| `verifive/storage/loader.py` | `load(article_ids=None, with_embedding=False)`, 파일 맨 위 설명을 노트북 CELL 14와 같게 |
| `verifive/search/vector.py` | `search()`에 `article_ids is None`일 때 HNSW 쿼리, `search_briefings()` 추가 |
| `verifive/search/keyword.py` | `return results` 위 설명 주석 한 줄 |
| `verifive/search/hybrid.py` | `search(query, vector_article_ids=None, keyword_article_ids=None, ...)` |
| `verifive/search/evidence.py` | 새 파일: `EvidenceSearchManager`, `ASK_CONFIG` |
| `verifive/search/__init__.py` | 공개 이름 `EvidenceSearchManager`, `ASK_CONFIG` 추가 |
| `verifive/collect/collect.py` | `RETURNING public_id`, 결과에 `question_id`, 실패 시 traceback |
| `verifive/pipeline/pipeline.py` | `run()` 반환에 `"article_ids"` |
| `verifive/service/server.py` | `EvidenceSearchManager` 연결, `ASK_CONFIG` import, 대화기록 함수·API, `_run_job`에서 `save_answer` |
| `verifive/service/index.html` | 대화기록 탭·CSS·JS 추가, 주석 처리된 옛 코드 삭제 |
| `run.ipynb` | 설치 목록에 `psycopg-pool`, ngrok 복구 셀 4개(마크다운 1 + 코드 3) 삭제 |

### 8.2 함수·클래스 비교 (노트북 12-18 버전과 AST 비교, 주석 제외)

| 정의 | 위치 | 비교 |
|---|---|---|
| `DatabaseConnectionManager` (`__init__`, `connect`) | `database/connection.py` | AST 동일 |
| `VectorLoadManager.load` | `storage/loader.py` | AST 동일 |
| `VectorSearchManager.search` | `search/vector.py` | AST 동일 |
| `VectorSearchManager.search_briefings` | `search/vector.py` | AST 동일 (새 메서드) |
| `KeywordSearchManager.search` | `search/keyword.py` | AST 동일 |
| `HybridSearchManager.search` | `search/hybrid.py` | AST 동일 |
| `EvidenceSearchManager` (`__init__`, `search`) | `search/evidence.py` | AST 동일 (새 클래스) |
| `collect_articles` | `collect/collect.py` | AST 동일 |
| `EvidencePipeline.run` | `pipeline/pipeline.py` | AST 동일 |
| `AskInput`, `_answer_question`, `_run_job` | `service/server.py` | AST 동일 |
| `save_answer`, `list_history`, `get_history_item` | `service/server.py` | AST 동일 (새 함수) |
| `api_history`, `api_history_item` | `service/server.py` | AST 동일 (새 엔드포인트) |

위 21개 외에 노트북과 다른 정의는 위 3장의 "다름"·"이름 변경" 항목과 같습니다 (`_load`→`load`, `_generate`→`generate`, `NaverNewsSource`, `VectorStoreManager.save`, `index`).

상수: `ASK_CONFIG`는 노트북 cell 23의 값과 같습니다. 위치만 `search/evidence.py`입니다.

### 8.3 노트북과 다른 점 (이번 업데이트)

1. `ASK_CONFIG` 위치: cell 23 → `search/evidence.py` (`server.py`가 import). 순환 import를 피하기 위함 (사용자 결정).
2. `collect/collect.py` 첫 줄 `# CELL 9. 질문 → 관련 기사 수집 (collect_articles 정의)`을 남김. 노트북에서는 지워짐 (사용자에게 묻지 않고 정함, 맞출지 미정).
3. `database/connection.py`에 `import psycopg` 없음. 노트북에는 있음 (사용자에게 묻지 않고 정함, 맞출지 미정).
4. 옮기지 않음 (사용자 결정): 주석 처리된 옛 코드, `.env.example` 읽기, `uuid6` 설치·`uuid7`·`dict_row` import, CELL 23-1~3과 제목 마크다운, 브리핑 수집 코드.

### 8.4 run.ipynb 셀 구성 (업데이트 후)

| run.ipynb 셀 | 종류 | 첫 줄 | 변화 |
|---:|---|---|---|
| 1 | markdown | # VeriFive 서비스 실행 (모듈 버전) | 없음 |
| 2 | code | # CELL 1. … | 설치 줄 끝에 `psycopg-pool   # 변경: 연결 풀 추가` |
| 3 | code | # CELL 2. Drive 마운트·.env 읽기·실행 환경 설정 | 없음 |
| 4 | code | # CELL 20. Generator 실행 … | 없음 |
| 5 | code | # cell 23. UI 서버 실행 | 없음 |
| (6~9) | markdown·code | ## **중복 토큰에러시 실행해주세요**, # CELL 23-1~3 | 삭제 |

바뀐 설치 줄 원문:

이전
````python
%pip install -q -c /tmp/keep.txt beautifulsoup4 lxml pandas sentence-transformers vllm transformers tokenizers huggingface-hub nvidia-cutlass-dsl cuda-python pyngrok fastapi uvicorn "psycopg[binary]" pgvector python-dotenv bm25s kiwipiepy
````

이후
````python
%pip install -q -c /tmp/keep.txt beautifulsoup4 lxml pandas sentence-transformers vllm transformers tokenizers huggingface-hub nvidia-cutlass-dsl cuda-python pyngrok fastapi uvicorn "psycopg[binary]" pgvector python-dotenv bm25s kiwipiepy psycopg-pool   # 변경: 연결 풀 추가
````

### 8.5 행 단위 변경 원문

업데이트 전 모듈(마지막 커밋 77294e3)과 업데이트 후 파일의 차이입니다. `-`는 빠진 행, `+`는 추가된 행입니다 (`git diff -U0` 출력 그대로). `search/evidence.py`는 새 파일이라 전체가 추가된 행입니다.

#### `verifive/database/connection.py`

````diff
@@ -2,0 +3 @@ import os
+import threading                          # 추가: 풀을 한 번만 만들기 위한 잠금
@@ -5 +5,0 @@ from contextlib import contextmanager
-import psycopg
@@ -6,0 +7 @@ from pgvector.psycopg import register_vector
+from psycopg_pool import ConnectionPool   # 추가: 연결 재사용(연결 풀)
@@ -17,0 +19,2 @@ class DatabaseConnectionManager:
+        self.__pool = None                   # 추가: 연결 풀 (처음 connect() 때 만듦)
+        self.__pool_lock = threading.Lock()  # 추가: 두 스레드가 동시에 풀을 만들지 않게 함
@@ -21,2 +24,12 @@ class DatabaseConnectionManager:
-        with psycopg.connect(**self.__connection_info) as conn:
-            register_vector(conn)
+        # 변경: 매번 새 연결을 여는 대신 연결 풀에서 꺼내 쓰고 돌려줍니다.
+        #       블록이 끝나면 commit(오류 시 rollback)하는 동작은 기존과 같습니다.
+        with self.__pool_lock:
+            if self.__pool is None:
+                self.__pool = ConnectionPool(
+                    kwargs=self.__connection_info,          # 접속 정보 (기존과 같음)
+                    min_size=1, max_size=4,                 # 평소 1개 유지, 동시에 쓰면 4개까지
+                    configure=register_vector,              # 새 연결마다 pgvector 타입 등록 (기존과 같음)
+                    check=ConnectionPool.check_connection,  # 꺼낼 때 연결 확인 (Neon이 닫은 연결이면 새로 연결)
+                    open=True,                              # 만들면서 바로 열기 (지정하지 않으면 경고, 이후 버전은 기본값 False)
+                )
+        with self.__pool.connection() as conn:
````

#### `verifive/storage/loader.py`

````diff
@@ -1 +1 @@
-# CELL 14. VectorLoadManager — PostgreSQL 저장 데이터 불러오기 (수동 호출용)
+# CELL 14. VectorLoadManager — PostgreSQL 저장 데이터 불러오기
@@ -4,2 +4,2 @@
-#   ➔ Drive 파일 복원 대신 Neon에서 저장된 청크·메타데이터를 조회합니다.
-#   ➔ 외부에서 load()를 명시적으로 호출할 때만 동작합니다.
+#   ➔ Neon에서 저장된 청크·메타데이터를 조회합니다.
+#   ➔ 하이브리드 검색(HybridSearchManager)이 키워드 검색용 청크를 불러올 때 호출합니다.
@@ -8,2 +8,4 @@
-# - load(self, article_ids=None)
-#   ➔ article_ids: 기사 URL 목록. None이면 전체 데이터, 빈 목록이면 빈 저장소입니다.
+# - load(self, article_ids=None, with_embedding=False)
+#   ➔ article_ids: 기사 URL 목록. None이면 전체 데이터, 빈 목록이면 빈 결과입니다.
+#   ➔ with_embedding: True면 news.embeddings도 JOIN해 embedding_token_count를 함께 가져옵니다.
+#      False(기본)면 JOIN하지 않고, 청크에 embedding_token_count 키를 넣지 않습니다.
@@ -11,2 +13 @@
-#   ➔ chunks, chunk_ids를 반환합니다. (변경: dimension, embedding_model 제외)
-#   ➔ 서버 초기화·신규 저장·벡터 검색에서는 이 클래스를 호출하지 않습니다.
+#   ➔ {"chunks", "chunk_ids"}를 반환합니다. (변경: dimension, embedding_model 제외)
@@ -20 +21 @@ class VectorLoadManager:
-    """공개 인터페이스: load(article_ids=None) -> vector_store."""
+    """공개 인터페이스: load(article_ids=None, with_embedding=False) -> {"chunks", "chunk_ids"}."""
@@ -22 +23 @@ class VectorLoadManager:
-    def load(self, article_ids=None):
+    def load(self, article_ids=None, with_embedding=False):
@@ -24,7 +25,7 @@ class VectorLoadManager:
-        sql = """
-            SELECT c.chunk_id, a.url, c.chunk_index, c.chunk_text,
-                   c.token_count, e.embedding_token_count, a.title, a.press, a.published_at
-            FROM news.embeddings e
-            JOIN news.chunks c ON c.chunk_id = e.chunk_id
-            JOIN news.articles a ON a.article_id = c.article_id
-        """
+        # 변경: with_embedding일 때만 news.embeddings를 JOIN합니다. (embedding_token_count는 마지막 열)
+        columns = "c.chunk_id, a.url, c.chunk_index, c.chunk_text, c.token_count, a.title, a.press, a.published_at"
+        joins = "FROM news.chunks c JOIN news.articles a ON a.article_id = c.article_id"
+        if with_embedding:
+            columns += ", e.embedding_token_count"
+            joins += " JOIN news.embeddings e ON e.chunk_id = c.chunk_id"
+        sql = f"SELECT {columns} {joins}"
@@ -44 +45,3 @@ class VectorLoadManager:
-        for chunk_id, url, number, text, tokens, embedding_tokens, title, press, published_at in rows:
+        # 변경: 열 순서가 바뀌었습니다. embedding_token_count는 with_embedding일 때만 마지막 열로 옵니다.
+        for row in rows:
+            chunk_id, url, number, text, tokens, title, press, published_at = row[:8]
@@ -48,3 +51,5 @@ class VectorLoadManager:
-            chunks.append({"chunk_id": str(chunk_id), "article_id": url, "chunk_index": number,
-                           "text": text, "token_count": tokens, "embedding_token_count": embedding_tokens,
-                           "metadata": metadata})
+            chunk = {"chunk_id": str(chunk_id), "article_id": url, "chunk_index": number,
+                     "text": text, "token_count": tokens, "metadata": metadata}
+            if with_embedding:
+                chunk["embedding_token_count"] = row[8]
+            chunks.append(chunk)
````

#### `verifive/search/vector.py`

````diff
@@ -73,0 +74,20 @@ class VectorSearchManager:
+        # 추가: article_ids가 없으면 HNSW 인덱스를 타는 쿼리로 검색합니다. (있으면 위의 기존 정확 검색 그대로)
+        #   인덱스(news_embeddings_hnsw_ip)와 같은 식(embedding::vector(1024) <#> 질문)으로 정렬해야 인덱스를 탑니다.
+        #   인덱스로 상위 K개 청크를 먼저 고른 뒤 조인합니다. 반환 열·점수·정렬은 기존과 같습니다.
+        if allowed is None:
+            sql = """
+                WITH nearest AS MATERIALIZED (
+                    SELECT e.chunk_id, e.embedding_token_count,
+                           -(e.embedding::vector(1024) <#> %s) AS score
+                    FROM news.embeddings e
+                    ORDER BY e.embedding::vector(1024) <#> %s
+                    LIMIT %s
+                )
+                SELECT c.chunk_id, a.url, c.chunk_index, c.chunk_text, c.token_count,
+                       n.embedding_token_count, a.title, a.press, a.published_at, n.score
+                FROM nearest n
+                JOIN news.chunks c ON c.chunk_id = n.chunk_id
+                JOIN news.articles a ON a.article_id = c.article_id
+                ORDER BY n.score DESC, c.chunk_id
+            """
+            params = [query_embedding[0], query_embedding[0], top_k]
@@ -89,0 +110,48 @@ class VectorSearchManager:
+
+    def search_briefings(self, query, top_k=4, min_score=0.2):
+        """추가: 정부 브리핑 청크를 pgvector로 검색합니다. search()와 같은 방식이며 테이블만 press_briefings입니다."""
+        # search()와 같은 입력 조건과 질문 임베딩 방식을 사용합니다.
+        if not isinstance(query, str) or not query.strip():
+            raise ValueError("query는 비어 있지 않은 문자열이어야 합니다.")
+        if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1:
+            raise ValueError("top_k는 1 이상의 정수여야 합니다.")
+
+        query_embedding = self.__model.encode([query.strip()], convert_to_numpy=True, show_progress_bar=False).astype("float32")
+        norm = np.linalg.norm(query_embedding)
+        if norm:
+            query_embedding /= norm
+        # 브리핑은 질문별 수집이 없으므로 전체 브리핑에서 검색합니다.
+        # 변경: HNSW 인덱스(press_briefings_embeddings_hnsw_ip)를 타는 쿼리로 검색합니다.
+        #   인덱스와 같은 식(embedding::vector(1024) <#> 질문)으로 정렬해야 인덱스를 탑니다.
+        #   인덱스로 상위 K개 청크를 먼저 고른 뒤 조인합니다. 반환 열·점수·정렬은 기존과 같습니다.
+        sql = """
+            WITH nearest AS MATERIALIZED (
+                SELECT e.chunk_id, e.embedding_token_count,
+                       -(e.embedding::vector(1024) <#> %s) AS score
+                FROM press_briefings.embeddings e
+                ORDER BY e.embedding::vector(1024) <#> %s
+                LIMIT %s
+            )
+            SELECT c.chunk_id, t.url, c.chunk_index, c.chunk_text, c.token_count,
+                   n.embedding_token_count, t.title, t.press, t.published_at, n.score
+            FROM nearest n
+            JOIN press_briefings.chunks c ON c.chunk_id = n.chunk_id
+            JOIN press_briefings.transcripts t ON t.transcript_id = c.transcript_id
+            ORDER BY n.score DESC, c.chunk_id
+        """
+        with DATABASE.connect() as conn, conn.cursor() as cur:
+            cur.execute(sql, [query_embedding[0], query_embedding[0], top_k])   # 변경: 질문 벡터를 점수·정렬에 두 번 사용
+            rows = cur.fetchall()
+
+        # 결과 형식은 search()와 같습니다. (article_id 자리에는 브리핑 URL)
+        results = []
+        for chunk_id, url, number, text, tokens, embedding_tokens, title, press, published_at, score in rows:
+            if score < min_score:
+                break
+            metadata = {"title": title, "url": url, "press": press,
+                        "published_at": published_at.astimezone(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S") if published_at is not None else None}
+            results.append({**metadata, "chunk_id": str(chunk_id), "article_id": url,
+                            "chunk_index": number, "text": text, "token_count": tokens,
+                            "embedding_token_count": embedding_tokens, "metadata": metadata,
+                            "score": float(score), "retrieval_group": "related", "source_type": "related"})
+        return results
````

#### `verifive/search/keyword.py`

````diff
@@ -65 +65 @@ class KeywordSearchManager:
-
+        # 변경: 결과를 모두 모은 뒤 반환합니다. (기존에는 for 문 안에 있어 첫 결과만 반환)
````

#### `verifive/search/hybrid.py`

````diff
@@ -10,2 +10,3 @@ class HybridSearchManager:
-    def search(self, query, article_ids=None,
-           top_k=4, candidate_k=8, min_score=0.3,       
+    # 변경: 벡터·키워드 검색 대상 기사를 따로 받습니다. (None이면 전체)
+    def search(self, query, vector_article_ids=None, keyword_article_ids=None,
+           top_k=4, candidate_k=8, min_score=0.3,
@@ -15 +16 @@ class HybridSearchManager:
-            query, article_ids, candidate_k, min_score
+            query, vector_article_ids, candidate_k, min_score
@@ -19 +20 @@ class HybridSearchManager:
-            query, VectorLoadManager().load(article_ids)["chunks"], article_ids, candidate_k
+            query, VectorLoadManager().load(keyword_article_ids)["chunks"], keyword_article_ids, candidate_k
````

#### `verifive/search/__init__.py`

````diff
@@ -1 +1 @@
-"""벡터·키워드·하이브리드 검색 (노트북 CELL 15, 키워드 검색·하이브리드검색 셀)."""
+"""벡터·키워드·하이브리드 검색, 기사·브리핑 검색 결과 합치기 (노트북 CELL 15, 키워드 검색·하이브리드검색 셀, EvidenceSearchManager 셀)."""
@@ -4,0 +5 @@ from .hybrid import HybridSearchManager
+from .evidence import EvidenceSearchManager, ASK_CONFIG
@@ -6 +7,2 @@ from .hybrid import HybridSearchManager
-__all__ = ["VectorSearchManager", "KeywordSearchManager", "HybridSearchManager"]
+__all__ = ["VectorSearchManager", "KeywordSearchManager", "HybridSearchManager",
+           "EvidenceSearchManager", "ASK_CONFIG"]
````

#### `verifive/collect/collect.py`

````diff
@@ -8 +7,0 @@ def collect_articles(question, known_urls, generator):
-    """질문 한 건에 대해 LLM 검색어 생성 후 네이버 관련 기사 수집을 실행하고 결과 dict를 반환한다."""
@@ -10,2 +9 @@ def collect_articles(question, known_urls, generator):
-    # 변경: 질문을 기록용으로 DB에 저장합니다. (question_id는 DB 자동 번호, dataset_id는 비움)
-    # 저장이 실패해도 기사 수집은 계속합니다. DATABASE는 CELL 2에서 생성합니다.
+    question_id = None
@@ -14 +12,6 @@ def collect_articles(question, known_urls, generator):
-            cur.execute("INSERT INTO evaluation.questions (question_text) VALUES (%s)", (question,))
+            # DB의 컬럼명은 public_id → RETURNING도 public_id
+            cur.execute(
+                "INSERT INTO evaluation.questions (question_text) VALUES (%s) RETURNING public_id",
+                (question,),
+            )
+            question_id = cur.fetchone()[0]
@@ -16,2 +19,5 @@ def collect_articles(question, known_urls, generator):
-        print(f"질문 DB 저장 실패: {exc}")
-    return collect_naver_related_articles(
+        import traceback
+        traceback.print_exc()
+        print(f"⚠ 질문 DB 저장 실패 → 대화기록에 남지 않습니다: {exc}")
+
+    collected = collect_naver_related_articles(
@@ -22,0 +29,3 @@ def collect_articles(question, known_urls, generator):
+    # UUID 객체는 JSON 직렬화가 안 되므로 문자열로 변환
+    collected["question_id"] = str(question_id) if question_id else None
+    return collected
````

#### `verifive/pipeline/pipeline.py`

````diff
@@ -197,0 +198,2 @@ class EvidencePipeline:
+            # 추가: 이번 수집 결과 기사 ID(= URL) 전부 (새로 받은 기사 ∪ DB에 이미 있던 기사). 키워드 검색 대상
+            "article_ids": sorted({a.url for a in got.articles} | set(got.reused_article_ids)),
````

#### `verifive/service/server.py`

````diff
@@ -15,0 +16 @@ from pyngrok import ngrok, conf
+from psycopg.types.json import Jsonb   # 답변 dict를 JSONB 컬럼에 넣을 때 사용
@@ -16,0 +18 @@ from pyngrok import ngrok, conf
+from ..database import DATABASE
@@ -21 +23,2 @@ from ..rag import _get_generator, CITATION, CITATION_BLOCK
-from ..search import VectorSearchManager
+# ASK_CONFIG는 search/evidence.py에 정의되어 있습니다. (EvidenceSearchManager도 같은 값을 읽음)
+from ..search import EvidenceSearchManager, ASK_CONFIG
@@ -28 +30,0 @@ class AskInput(BaseModel):
-ASK_CONFIG = {"related_top_k": 4, "related_min_score": 0.2}   # CELL 16와 같은 값
@@ -119,5 +121,3 @@ def _answer_question(job_id, text, compare):
-    retrieved = vector_search_manager.search(
-        query=text,
-        top_k=ASK_CONFIG["related_top_k"],
-        min_score=ASK_CONFIG["related_min_score"],
-    )
+    # 변경: 기사·브리핑을 검색해 합친 결과를 받습니다. (개수·기준 점수는 ASK_CONFIG)
+    # 변경: 키워드 검색 대상으로 이번 질문의 수집 기사 ID(= URL)를 넘깁니다.
+    retrieved = vector_search_manager.search(text, info["article_ids"])
@@ -216,0 +217,2 @@ def _run_job(job_id, text, compare):
+    save_answer(text, result)    # 질문 원문과 결과를 함께 저장
+
@@ -312,0 +315,46 @@ def _to_ui_payload(rag, retrieved, plain, elapsed_ms, info):
+#============ DB에 답변 저장 ====================
+def save_answer(question_text, result: dict):
+    """질문+답변을 한 행으로 INSERT. public_id는 DB 기본값(uuidv7)이 채운다."""
+    verdict = (result.get("claim_verdict") or {}).get("verdict")
+    try:
+        with DATABASE.connect() as conn, conn.cursor() as cur:
+            cur.execute(
+                """INSERT INTO evaluation.questions (question_text, answer_json, verdict)
+                   VALUES (%s, %s, %s)""",
+                (question_text, Jsonb(result), verdict),
+            )
+    except Exception as exc:
+        import traceback
+        traceback.print_exc()
+        print(f"⚠ 답변 DB 저장 실패: {exc}")
+
+
+def list_history(limit=50):
+    """대화기록 목록 (최신순). 날짜는 UUID v7에서 추출한다."""
+    with DATABASE.connect() as conn, conn.cursor() as cur:
+        cur.execute(
+            """SELECT public_id, question_text, verdict,
+                      uuid_extract_timestamp(public_id) AS created_at
+               FROM evaluation.questions
+               WHERE answer_json IS NOT NULL
+               ORDER BY public_id DESC LIMIT %s""",
+            (limit,),
+        )
+        return [
+            {"id": str(r[0]), "question": r[1], "verdict": r[2], "created_at": r[3].isoformat()}
+            for r in cur.fetchall()
+        ]
+
+
+def get_history_item(public_id):
+    """기록 하나의 질문과 전체 답변."""
+    with DATABASE.connect() as conn, conn.cursor() as cur:
+        cur.execute(
+            """SELECT question_text, answer_json FROM evaluation.questions
+               WHERE public_id = %s""",
+            (public_id,),
+        )
+        row = cur.fetchone()
+        return {"question": row[0], "result": row[1]} if row else None
+
+
@@ -355,0 +404,11 @@ def ask_status(job_id: str):
+@app.get("/api/history")
+def api_history():
+    return list_history()
+
+@app.get("/api/history/{public_id}")
+def api_history_item(public_id: uuid.UUID):
+    item = get_history_item(public_id)
+    if not item:
+        raise HTTPException(status_code=404, detail="기록을 찾을 수 없습니다.")
+    return item
+
@@ -366 +425,2 @@ def run_server():
-    vector_search_manager = VectorSearchManager(model)
+    # 변경: 기사·브리핑 검색과 합치기를 하는 객체 생성 (안에서 VectorSearchManager를 만듦)
+    vector_search_manager = EvidenceSearchManager(model)
````

#### `verifive/service/index.html`

````diff
@@ -209,0 +210,7 @@
+            .hist-item { display:flex; gap:12px; align-items:center; width:100%; text-align:left;
+             background:var(--panel); border:1px solid var(--line); border-radius:8px;
+             padding:14px 16px; margin-bottom:10px }
+            .hist-item:hover { border-color: var(--green); background:#fff }
+            .hist-q { flex:1; font-weight:700; overflow:hidden; text-overflow:ellipsis; white-space:nowrap }
+            .hist-date { color:var(--muted); font-size:12px; flex-shrink:0 }
+            .hist-empty { color:var(--muted); text-align:center; padding:40px 0 }
@@ -226,0 +234 @@
+                    <button id="navHistory" onclick="switchTab('history')">🕘 대화기록</button>
@@ -251,3 +258,0 @@
-                            <!-- <label class="check">
-                                <input id="compareDb" type="checkbox" >RAG를 사용한 답변
-                            </label> -->
@@ -258,0 +264,9 @@
+                <section id="history" class="page">
+                <div class="hero">
+                 <div class="eyebrow">HISTORY</div>
+                 <h1>지난 질문과 답변</h1>
+                 <p>질문을 누르면 당시의 답변과 출처를 다시 볼 수 있습니다.</p>
+                     </div>
+                     <div id="historyList"></div>
+                      </section>
+
@@ -321,5 +334,0 @@
-                <!-- <div id="dbBox" hidden style="margin-top: 20px;">
-                    <h3>RAG 를 사용한 답변(DB에 없으면 실시간 답변만 생성)</h3>
-                    <div class="answer-box"><p id="dbText" class="pre" style="margin:0"></p></div>
-                    <p id="dbMeta" class="src-meta"></p>
-                </div> -->
@@ -342,7 +351,53 @@
-            const TABS = { qa: 'navQa', guide: 'navGuide' };
-            function switchTab(tabName) {
-                Object.keys(TABS).forEach(name => {
-                    $(name).classList.toggle('active', name === tabName);
-                    $(TABS[name]).classList.toggle('active', name === tabName);
-                });
-            }
+            const TABS = { qa: 'navQa', history: 'navHistory', guide: 'navGuide' };
+function switchTab(tabName) {
+    Object.keys(TABS).forEach(name => {
+        $(name).classList.toggle('active', name === tabName);
+        $(TABS[name]).classList.toggle('active', name === tabName);
+    });
+    if (tabName === 'history') loadHistory();
+}
+
+const VERDICT_EMOJI = { TRUE: '⭕', FALSE: '❌', INSUFFICIENT: '🔺' };
+
+async function loadHistory() {
+    const list = $('historyList');
+    list.replaceChildren(el('div', 'hist-empty', '불러오는 중...'));
+    try {
+        const res = await fetch('/api/history');
+        if (!res.ok) throw new Error('HTTP ' + res.status);
+        const items = await res.json();
+        list.replaceChildren();
+        if (!items.length) {
+            list.appendChild(el('div', 'hist-empty', '아직 대화기록이 없습니다.'));
+            return;
+        }
+        items.forEach(it => {
+            const b = el('button', 'hist-item');
+            b.type = 'button';
+            b.appendChild(el('span', null, VERDICT_EMOJI[it.verdict] || '💬'));
+            b.appendChild(el('span', 'hist-q', it.question));
+            b.appendChild(el('span', 'hist-date', new Date(it.created_at).toLocaleString('ko-KR')));
+            b.addEventListener('click', () => openHistory(it.id));
+            list.appendChild(b);
+        });
+    } catch (e) {
+        list.replaceChildren(el('div', 'hist-empty', '❌ 기록을 불러오지 못했습니다.'));
+    }
+}
+
+async function openHistory(id) {
+    $('loadingState').hidden = true;
+    $('errorState').hidden = true;
+    $('result').hidden = true;
+    $('resultDialog').showModal();
+    try {
+        const res = await fetch('/api/history/' + id);
+        if (!res.ok) throw new Error('HTTP ' + res.status);
+        const item = await res.json();
+        renderResult(item.result);
+        $('result').hidden = false;
+    } catch (e) {
+        $('errorState').textContent = '❌ 기록을 불러오지 못했습니다.';
+        $('errorState').hidden = false;
+    }
+}
@@ -474,11 +528,0 @@
-                // RAG 를 사용한 답변
-                // $('dbBox').hidden = !data.db_only;
-                // if (data.db_only) {
-                    // $('dbText').textContent = data.db_only.answer;
-                    // $('dbMeta').textContent = data.db_only.insufficient
-                        // ? data.db_only.insufficient_reason
-                        // : data.db_only.sources.map(s =>
-                            // '[근거 ' + s.number + '] ' + (s.published_at || '날짜 미확인') + ' ' + (s.press || '') + ' · ' + s.title
-                        // ).join('  /  ');
-                // }
-
@@ -537 +580,0 @@
-                        // body: JSON.stringify({ question: question, compare: $('compare').checked, compare_db: $('compareDb').checked })
@@ -543 +586 @@
-
+                    
@@ -545,0 +589 @@
+                    loadHistory();      // ← 추가: 새 기록을 목록에 반영
````

#### `verifive/search/evidence.py` (새 파일)

````diff
@@ -0,0 +1,87 @@
+# 기사·브리핑 검색 결과 합치기 — EvidenceSearchManager
+#
+# - class EvidenceSearchManager
+#   ➔ 기사 하이브리드 검색과 브리핑 벡터 검색을 한 뒤 두 결과를 합칩니다.
+#   ➔ 외부에서는 search()를 호출해 답변 근거 목록을 받습니다.
+#
+# - __init__(self, model)
+#   ➔ 문서를 임베딩할 때 사용한 모델을 전달합니다.
+#   ➔ 이 모델로 VectorSearchManager를, Kiwi 형태소 분석기로 KeywordSearchManager를 만들고
+#      둘을 묶은 HybridSearchManager를 내부에 만듭니다.
+#
+# - search(self, query, keyword_article_ids)
+#   ➔ keyword_article_ids: 키워드 검색 대상 기사 ID(= URL) 목록입니다. (이번 질문의 수집 기사)
+#      벡터 검색은 DB 전체에서 합니다.
+#   ➔ 기사 검색(related_top_k, related_min_score)과 브리핑 검색(briefing_top_k, briefing_min_score)을 합니다.
+#   ➔ 합친 결과의 청크 ID로 DB에서 임베딩을 가져와 질문과의 점수를 다시 계산합니다.
+#   ➔ 종류별 상위 min_k_per_source개를 먼저 넣고, 남은 자리는 점수순으로 채워
+#      total_top_k개를 점수 높은 순으로 반환합니다.
+#   ➔ 반환 형식은 VectorSearchManager.search()와 같습니다. (score는 다시 계산한 점수)
+#
+# ※ ASK_CONFIG는 노트북에서는 UI 셀(cell 23)에 있지만, 모듈에서는 이 파일에 두고 service/server.py가 import해서 씁니다.
+#   (search가 service를 import하면 순환 import가 되기 때문) search()를 호출할 때 읽습니다.
+
+import numpy as np
+from kiwipiepy import Kiwi   # 키워드 검색용 형태소 분석기
+
+from ..database import DATABASE
+from .hybrid import HybridSearchManager
+from .keyword import KeywordSearchManager
+from .vector import VectorSearchManager
+
+# 변경: 브리핑 검색 개수·기준 점수와 기사·브리핑 합치기 설정 추가
+ASK_CONFIG = {"related_top_k": 4, "related_min_score": 0.2,     # CELL 16와 같은 값
+              "briefing_top_k": 4, "briefing_min_score": 0.2,   # 브리핑 검색
+              "total_top_k": 4, "min_k_per_source": 1}          # 합친 최종 개수 / 종류별 최소 포함 수
+
+
+class EvidenceSearchManager:
+    """공개 인터페이스: search(query, keyword_article_ids) -> 검색 결과 목록."""
+
+    def __init__(self, model):
+        self.__model = model
+        self.__vector = VectorSearchManager(model)
+        # 추가: 기사 하이브리드 검색 (키워드 검색은 Kiwi 형태소 분석기 사용)
+        self.__hybrid = HybridSearchManager(self.__vector, KeywordSearchManager(Kiwi()))
+
+    def search(self, query, keyword_article_ids):
+        # 1) 기사·브리핑을 각각 검색합니다.
+        # 변경: 기사는 하이브리드 검색. 키워드는 수집 기사, 벡터는 DB 전체(vector_article_ids=None)입니다.
+        article_hits = self.__hybrid.search(
+            query, vector_article_ids=None, keyword_article_ids=keyword_article_ids,
+            top_k=ASK_CONFIG["related_top_k"], min_score=ASK_CONFIG["related_min_score"])
+        briefing_hits = self.__vector.search_briefings(
+            query, top_k=ASK_CONFIG["briefing_top_k"], min_score=ASK_CONFIG["briefing_min_score"])
+        if not article_hits and not briefing_hits:
+            return []
+
+        # 2) 질문 임베딩 (검색과 같은 방식)
+        query_embedding = self.__model.encode([query.strip()], convert_to_numpy=True, show_progress_bar=False).astype("float32")[0]
+        norm = np.linalg.norm(query_embedding)
+        if norm:
+            query_embedding /= norm
+
+        # 3) 청크 ID로 DB에서 임베딩을 가져옵니다.
+        embeddings = {}
+        with DATABASE.connect() as conn, conn.cursor() as cur:
+            for table, hits in (("news.embeddings", article_hits), ("press_briefings.embeddings", briefing_hits)):
+                if not hits:
+                    continue
+                cur.execute(f"SELECT chunk_id, embedding::real[] FROM {table} WHERE chunk_id = ANY(%s::uuid[])",
+                            ([hit["chunk_id"] for hit in hits],))
+                for chunk_id, embedding in cur.fetchall():
+                    embeddings[str(chunk_id)] = np.asarray(embedding, dtype="float32")
+
+        # 4) 질문과의 점수를 다시 계산하고 점수 높은 순으로 정렬합니다.
+        def rescore(hits):
+            scored = [{**hit, "score": float(np.dot(query_embedding, embeddings[hit["chunk_id"]]))} for hit in hits]
+            return sorted(scored, key=lambda hit: -hit["score"])
+
+        article_hits, briefing_hits = rescore(article_hits), rescore(briefing_hits)
+
+        # 5) 종류별 상위 min_k_per_source개를 먼저 넣고, 남은 자리는 점수순으로 채웁니다.
+        total_k, min_k = ASK_CONFIG["total_top_k"], ASK_CONFIG["min_k_per_source"]
+        selected = article_hits[:min_k] + briefing_hits[:min_k]
+        rest = sorted(article_hits[min_k:] + briefing_hits[min_k:], key=lambda hit: -hit["score"])
+        selected += rest[:max(0, total_k - len(selected))]
+        return sorted(selected, key=lambda hit: -hit["score"])[:total_k]
````

## 9. 2026-12-21 업데이트

이 절은 위 0~8절과 부록보다 우선합니다. 기준 원본은 커밋 32c65b7의 노트북(47개 셀)입니다. 설명은 [업데이트 로그](../업데이트%20로그/2026-12-21_모듈화_업데이트_로그.md)를 봅니다.

### 9.1 바뀐 파일

| 파일 | 변화 |
|---|---|
| `verifive/collect/config.py` | `KOREA_*` 설정 5개 추가 (CELL 3), 설명 주석 한 줄 삭제 |
| `verifive/collect/extract.py` | `_KOREA_DATE`, `_KOREA_HEADER_NOISE`, `extract_from_korea_briefing` 추가 (CELL 5) |
| `verifive/collect/related.py` | `list_korea_briefing_urls`, `collect_korea_briefings`, `save_articles_csv` 추가 (CELL 8) |
| `verifive/collect/__init__.py` | 공개 이름 5개 추가 |
| `verifive/collect/collect.py` | 첫 줄 `# CELL 9.` 삭제, 설명 주석 3개 |
| `verifive/briefing/__init__.py`, `briefing.py` | 새 파일: 셀 38, 셀 39(`run_briefing_update()`), 셀 40(주석) |
| `verifive/pipeline/pipeline.py` | `ingest(..., known_article_ids=None)`, `run()`의 URL 조회 한 번 (CELL 21) |
| `verifive/search/keyword.py`, `hybrid.py` | 설명 주석 |
| `verifive/service/server.py` | `save_answer` SQL 공백, 대화기록 함수·API 설명 주석 |
| `verifive/database/connection.py` | `import psycopg` 추가 |
| `run.ipynb` | 4번 셀(브리핑 수집) 추가, 첫 셀 순서 안내 수정 |

### 9.2 함수·클래스 비교 (노트북 커밋 32c65b7과 AST 비교, 주석 제외)

노트북 전체 정의(함수·클래스·메서드·대문자 상수)를 비교한 결과는 160개 같음, 14개 다름입니다. 다른 것은 아래뿐입니다.

| 정의 | 차이 |
|---|---|
| `RAGGenerator`, `create_response`, `create_plain_response`, `_llm_build_queries`, `_judge_claim` | `_load`/`_generate` → `load`/`generate` (이전 결정) |
| `NaverNewsSource`, `NaverNewsSource.collect` | `globals()` 조회 → `_get_generator()` import (이전 결정) |
| `VectorStoreManager`, `VectorStoreManager.save` | 설정 ID를 `embedder.`로 읽음 (이전 결정) |
| `index`, `HTML` | 설명 문구, `index.html` 파일에서 읽음 (이전 결정) |
| `saved_briefing_ids`, `save_press_briefing` | 설정 ID를 `embedder.`로 읽음 (이번) |
| `scheduler` | 함수 안에서 `_job_queue` import (이번) |

이번 두 가지를 되돌리면 셀 38의 함수 6개는 모두 같습니다. 셀 39 실행문과 `run_briefing_update()` 본문도 같고, 셀 38 상수와 CELL 3·5 상수도 같습니다. 셀 40 주석은 원문 그대로 들어 있습니다.

### 9.3 행 단위 변경 원문

업데이트 전 모듈(마지막 커밋 e3486ce)과 업데이트 후 파일의 차이입니다. `-`는 빠진 행, `+`는 추가된 행입니다(`git diff -U0` 출력 그대로). `briefing/`은 새 파일이라 전체가 추가된 행입니다.

#### `verifive/collect/config.py`

````diff
@@ -42 +42,5 @@ RELATED_NEWS_CONFIG = {
-# 브리핑 수집 설정 중 정제 결과 검증(validate_record_object)에서 쓰는 값
+KOREA_BODY_SELECTOR = "div.article_body"      # 브리핑 본문 영역
+KOREA_HEADER_SELECTOR = "div.article_wrap"    # 작성일·발표자가 들어 있는 영역
+KOREA_SITEMAP_URL = "https://www.korea.kr/sitemap_briefing.xml"
+KOREA_URL_KEYWORD = "policyBriefingView"      # 이 주소만 사용 (presidentView 등은 제외)
+KOREA_REQUEST_INTERVAL = 1.0                  # 사이트 부담을 줄이기 위한 요청 간 대기(초)
````

#### `verifive/collect/extract.py`

````diff
@@ -3,0 +4 @@ from __future__ import annotations   # 타입 힌트를 문자열로 지연 평
+import html as htmlmod
@@ -12 +13 @@ from .clean import _apply_cleaning
-from .config import HEADERS, NAVER_BODY_SELECTOR
+from .config import HEADERS, NAVER_BODY_SELECTOR, KOREA_BODY_SELECTOR, KOREA_HEADER_SELECTOR
@@ -103,0 +105,35 @@ def extract_from_url(url: str) -> Article:
+
+_KOREA_DATE = re.compile(r"^(\d{4})\.(\d{2})\.(\d{2})$")
+_KOREA_HEADER_NOISE = ("본문듣기", "공유", "부처별 뉴스 이동", "목록")
+# korea.kr 에서 정부 브리핑 자료 추출해오기.
+def extract_from_korea_briefing(url: str) -> Article:
+    """정책브리핑 브리핑 URL 한 건 → Article (제목·작성일·발표자·정제 본문)"""
+    art = Article(url=url, doc_type="gov_briefing")
+    try:
+        page = _fetch_html(url)
+    except Exception as e:
+        art.warnings.append(f"페이지 가져오기 실패: {e}")
+        return art
+    soup = BeautifulSoup(page, "lxml")
+    node = soup.select_one(KOREA_BODY_SELECTOR)
+    if not node:
+        art.warnings.append("본문 영역을 찾지 못했습니다: korea.kr 페이지 구조 변경일 수 있습니다.")
+        return art
+    for junk in node.select("script, style"):
+        junk.decompose()
+    body = node.get_text("\n", strip=True)
+    art.title = _meta(soup, "og:title", "twitter:title") or (soup.title.string if soup.title else None)
+    if art.title:
+        art.title = " ".join(htmlmod.unescape(art.title).split())     # &middot; &quot; 같은 HTML 기호를 일반 문자로, 공백 정리
+    header = soup.select_one(KOREA_HEADER_SELECTOR)
+    strings = list(header.stripped_strings) if header else []
+    m = _KOREA_DATE.match(strings[0]) if strings else None
+    art.published_at = f"{m[1]}-{m[2]}-{m[3]}" if m else None     # 2026.11.11 → 2026-11-11
+    art.press = strings[1] if len(strings) > 1 and strings[1] not in _KOREA_HEADER_NOISE else None
+    if art.press:
+        art.press = " ".join(art.press.split())
+    _apply_cleaning(art, body)
+    for ok, msg in [(art.published_at, "작성일 추출 실패"), (art.press, "발표자·부처 추출 실패")]:
+        if not ok:
+            art.warnings.append(msg)
+    return art
````

#### `verifive/collect/related.py`

````diff
@@ -3,0 +4 @@ from __future__ import annotations   # 타입 힌트를 문자열로 지연 평
+import csv
@@ -4,0 +6,2 @@ import hashlib
+import re
+import time
@@ -6,0 +10,2 @@ from concurrent.futures import ThreadPoolExecutor
+import requests
+
@@ -8 +13,2 @@ from ..article import Article
-from .extract import extract_from_url
+from .config import HEADERS, KOREA_SITEMAP_URL, KOREA_URL_KEYWORD, KOREA_REQUEST_INTERVAL
+from .extract import extract_from_url, extract_from_korea_briefing
@@ -119,0 +126,42 @@ def collect_naver_related_articles(question_text, config, known_urls, generator)
+
+def list_korea_briefing_urls(limit=300, xml=None):
+    """사이트맵에서 브리핑 URL을 최신순으로 limit개 뽑는다. 하나도 못 찾으면 오류."""
+    xml = xml or requests.get(KOREA_SITEMAP_URL, headers=HEADERS, timeout=30).text
+    items = []
+    for block in re.findall(r"<url\b[^>]*>(.*?)</url>", xml, flags=re.DOTALL):
+        loc = re.search(r"<loc>\s*(.*?)\s*</loc>", block, flags=re.DOTALL)
+        mod = re.search(r"<lastmod>\s*(.*?)\s*</lastmod>", block, flags=re.DOTALL)
+        if loc:
+            items.append((loc.group(1), mod.group(1) if mod else ""))
+    if not items:   # <url> 블록이 없는 형태면 <loc>만이라도 전부 사용
+        items = [(u.strip(), "") for u in re.findall(r"<loc>(.*?)</loc>", xml, flags=re.DOTALL)]
+    items = [(u, d) for u, d in items if KOREA_URL_KEYWORD in u]
+    items.sort(key=lambda x: x[1], reverse=True)
+    urls = list(dict.fromkeys(u for u, _ in items))[:limit]
+    if not urls:
+        raise RuntimeError("브리핑 URL을 하나도 찾지 못했습니다. 사이트맵 구조나 KOREA_URL_KEYWORD를 확인하세요.")
+    return urls
+
+def collect_korea_briefings(limit=300, known_urls=(), interval=KOREA_REQUEST_INTERVAL):
+    """브리핑을 limit건까지 수집해 (채택 목록, 제외 목록[(url, 사유)])로 반환한다."""
+    known, kept, skipped = set(known_urls), [], []
+    for url in list_korea_briefing_urls(limit):
+        if url in known:
+            continue
+        known.add(url)
+        art = extract_from_korea_briefing(url)
+        time.sleep(interval)
+        errors = validate_record_object(art)["errors"]
+        if errors:
+            skipped.append((url, "; ".join(errors + art.warnings)))
+        else:
+            kept.append(art)
+    return kept, skipped
+
+def save_articles_csv(articles, path):
+    cols = ["url", "title", "published_at", "press", "doc_type", "body"]
+    with open(path, "w", newline="", encoding="utf-8-sig") as f:
+        w = csv.writer(f)
+        w.writerow(cols)
+        for a in articles:
+            w.writerow([getattr(a, c) for c in cols])
````

#### `verifive/collect/__init__.py`

````diff
@@ -1 +1 @@
-"""기사 수집·정제·검증 (노트북 CELL 3~9). 다른 폴더에는 collect_articles()만 공개합니다."""
+"""기사 수집·정제·검증 (노트북 CELL 3~9). 다른 폴더에는 아래 이름만 공개합니다."""
@@ -3 +3,4 @@ from .collect import collect_articles
-from .config import RELATED_NEWS_CONFIG
+from .config import RELATED_NEWS_CONFIG, KOREA_REQUEST_INTERVAL
+from .extract import extract_from_korea_briefing
+from .related import list_korea_briefing_urls, collect_korea_briefings
+from .validate import validate_record_object
@@ -5 +8,4 @@ from .config import RELATED_NEWS_CONFIG
-__all__ = ["collect_articles", "RELATED_NEWS_CONFIG"]
+__all__ = ["collect_articles", "RELATED_NEWS_CONFIG",
+           # 정부 브리핑 수집 (briefing 폴더에서 사용)
+           "KOREA_REQUEST_INTERVAL", "extract_from_korea_briefing", "list_korea_briefing_urls",
+           "collect_korea_briefings", "validate_record_object"]
````

#### `verifive/collect/collect.py`

````diff
@@ -1 +0,0 @@
-# CELL 9. 질문 → 관련 기사 수집 (collect_articles 정의)
@@ -11 +10 @@ def collect_articles(question, known_urls, generator):
-        with DATABASE.connect() as conn, conn.cursor() as cur:
+        with DATABASE.connect() as conn, conn.cursor() as cur: # DB에 연동
@@ -14 +13 @@ def collect_articles(question, known_urls, generator):
-                "INSERT INTO evaluation.questions (question_text) VALUES (%s) RETURNING public_id",
+                "INSERT INTO evaluation.questions (question_text) VALUES (%s) RETURNING public_id", # INSERT INTO = DB에 연결하는부분  , evaluation.questions = 질문데이터가 들어갈 DB테이블경로
@@ -20 +19 @@ def collect_articles(question, known_urls, generator):
-        traceback.print_exc()
+        traceback.print_exc() # 어디서 예러가 났는지 정보 출력
````

#### `verifive/pipeline/pipeline.py`

````diff
@@ -143 +143 @@ class EvidencePipeline:
-    def ingest(self, articles, on_progress: ProgressFn = _noop) -> IngestResult:
+    def ingest(self, articles, on_progress: ProgressFn = _noop, known_article_ids=None) -> IngestResult:
@@ -148 +148,2 @@ class EvidencePipeline:
-        seen = self.repository.known_article_ids()      # 이미 저장된 ID로 시작
+        # run()에서 받은 같은 질문의 조회 결과를 재사용해 DB 전체 URL 집계를 중복 실행하지 않습니다.
+        seen = set(known_article_ids) if known_article_ids is not None else self.repository.known_article_ids()
@@ -179,0 +181,2 @@ class EvidencePipeline:
+        # 같은 질문의 수집·저장에서 저장 기사 URL 집합을 한 번만 조회합니다.
+        known_article_ids = self.repository.known_article_ids()
@@ -182 +185 @@ class EvidencePipeline:
-            got = self.source.collect(text, self.repository.known_article_ids())
+            got = self.source.collect(text, known_article_ids)
@@ -191 +194 @@ class EvidencePipeline:
-        res = self.ingest(fresh, on_progress)                 # 청킹 → 임베딩 → 저장
+        res = self.ingest(fresh, on_progress, known_article_ids=known_article_ids)  # 청킹 → 임베딩 → 저장
````

#### `verifive/search/keyword.py`

````diff
@@ -7 +7 @@ class KeywordSearchManager:
-    def __init__(self, analyzer):
+    def __init__(self, analyzer):  # Kiwi 같은 한국어 형태소 분석기
@@ -10 +10 @@ class KeywordSearchManager:
-    def __terms(self, text):
+    def __terms(self, text): # 텍스트를 검색용 단어 목록으로 변환
@@ -12 +12 @@ class KeywordSearchManager:
-            token.form.casefold()
+            token.form.casefold() # 소문자로 통일
@@ -14 +14 @@ class KeywordSearchManager:
-                normalize("NFKC", text or "").casefold()
+                normalize("NFKC", text or "").casefold()  # NFKC 정규화: 전각/반각, 호환 문자 등을 표준 형태로 통일
@@ -22 +22 @@ class KeywordSearchManager:
-            allowed = set(article_ids)
+            allowed = set(article_ids)  # set을 써서 조회속도 향상
@@ -29 +29 @@ class KeywordSearchManager:
-        if not chunks or not query_terms:
+        if not chunks or not query_terms:  # 청크나 쿼리 단어가 없으면 빈 리스트를 반환
@@ -37 +37 @@ class KeywordSearchManager:
-        index = bm25s.BM25(method="lucene")
+        index = bm25s.BM25(method="lucene")  # BM25 라이브러리
@@ -46 +46 @@ class KeywordSearchManager:
-        results = []
+        results = [] # 키워드 검색 결과 값을 담는 리스트
@@ -48 +48 @@ class KeywordSearchManager:
-        for pos, score in zip(positions[0], scores[0]):
+        for pos, score in zip(positions[0], scores[0]): # 점수 0 이하는 제외
@@ -59 +59 @@ class KeywordSearchManager:
-                "matched_terms": sorted(
+                "matched_terms": sorted(                                                    # 쿼리와 문서가 실제로 겹친 단어(교집합)
````

#### `verifive/search/hybrid.py`

````diff
@@ -7,2 +7,2 @@ class HybridSearchManager:
-        self._vector = vector_searcher
-        self._keyword = keyword_searcher
+        self._vector = vector_searcher    # 벡터 검색기 객체를 인스턴스 속성에 저장   ,  인스턴스 속성(쉽게말하면 객체 자기자신을지정한다)
+        self._keyword = keyword_searcher  # 키워드 검색기 객체를 인스턴스 속성에 저장
@@ -12,2 +12,2 @@ class HybridSearchManager:
-           top_k=4, candidate_k=8, min_score=0.3,
-           vector_weight=0.7, keyword_weight=0.3):
+           top_k=4, candidate_k=8, min_score=0.3,       
+           vector_weight=0.7, keyword_weight=0.3):  # 가중치 지정 
@@ -15 +15 @@ class HybridSearchManager:
-        vector_hits = self._vector.search(
+        vector_hits = self._vector.search(                                      #  vector_hit : 벡터 검색기의 query, article_ids, candidate_k, min_score 가져온다
@@ -19 +19 @@ class HybridSearchManager:
-        keyword_hits = self._keyword.search(
+        keyword_hits = self._keyword.search(                                    # keyword_hits : 키워드 검색기의  query, VectorLoadManager 에서 (article_ids,chunks), candidate_k 를 가져온다
@@ -23 +23 @@ class HybridSearchManager:
-        combined = {}
+        combined = {} # 하이브리드 최종검색(결과)을 담는 딕셔너리
@@ -26 +26 @@ class HybridSearchManager:
-        for hits, weight in (
+        for hits, weight in (                   # 여기서 weight : 위에서 지정한 가중치
@@ -33,2 +33,2 @@ class HybridSearchManager:
-            min_s = min(hit["score"] for hit in hits)
-            max_s = max(hit["score"] for hit in hits)
+            min_s = min(hit["score"] for hit in hits)   # 최소값
+            max_s = max(hit["score"] for hit in hits)   # 최대값
@@ -41 +41 @@ class HybridSearchManager:
-                normalized_score = (
+                normalized_score = (                                 # 점수 계산 
@@ -43 +43 @@ class HybridSearchManager:
-                    if max_s != min_s else 1.0
+                    if max_s != min_s else 1.0               # 최대값이랑 최소값이 같으면 1.0을 반환해라
@@ -46 +46 @@ class HybridSearchManager:
-                entry["score"] += weight * normalized_score
+                entry["score"] += weight * normalized_score  # 최종 점수
@@ -52,2 +52,2 @@ class HybridSearchManager:
-            combined.values(),
-            key=lambda h: (-h["score"], h["chunk_id"])
+            combined.values(),          # chunk_id별로 점수를 합산해 둔 딕셔너리(청크 정보 + 최종점수)
+            key=lambda h: (-h["score"], h["chunk_id"]) # key가 알려주는 기준대로 정렬한 새 리스트를 만들기 , lambda h : 각 항목에 h(정수,청크id) 에대해 튜플 기준값
@@ -57,2 +57,2 @@ class HybridSearchManager:
-            {**hit, "rank": i}
-            for i, hit in enumerate(ranked[:top_k], 1)
+            {**hit, "rank": i}   # 기존 딕셔너리 hit의 모든 키를 복사하고 "rank"를 추가한 새 딕셔너리를 만든다 (hit 원본은 수정하지않음)
+            for i, hit in enumerate(ranked[:top_k], 1) # 정렬된 리스트에서 top_k개 만큼 다른다 , enumerate : 1부터 시작(기존값0부터)
````

#### `verifive/service/server.py`

````diff
@@ -316 +316 @@ def _to_ui_payload(rag, retrieved, plain, elapsed_ms, info):
-def save_answer(question_text, result: dict):
+def save_answer(question_text, result: dict): # 질문과 답변을 저장하고 list_history 에서 목록 조회
@@ -318 +318,2 @@ def save_answer(question_text, result: dict):
-    verdict = (result.get("claim_verdict") or {}).get("verdict")
+    verdict = (result.get("claim_verdict") or {}).get("verdict") # result 딕셔너리에서 claim_verdict 값을 꺼내온다
+    # 에러방지 코드 
@@ -319,0 +321,3 @@ def save_answer(question_text, result: dict):
+        # with로 연결과 커서를 열고, 블록이 끝나면 자동으로 정리해요. psycopg3 기준으로 정상 종료 시 커밋, 예외 시 롤백한다
+        # %s = SQL 인젝션이 방지
+        # Jsonb(result) = 파이썬 딕셔너리를 PostgreSQL의 JSONB 컬럼에 저장할 수 있게 감싸주는 psycopg의 어댑터
@@ -322,2 +326,2 @@ def save_answer(question_text, result: dict):
-                """INSERT INTO evaluation.questions (question_text, answer_json, verdict)
-                   VALUES (%s, %s, %s)""",
+                """INSERT INTO evaluation.questions (question_text, answer_json, verdict) 
+                   VALUES (%s, %s, %s)""",   
@@ -329 +333 @@ def save_answer(question_text, result: dict):
-        print(f"⚠ 답변 DB 저장 실패: {exc}")
+        print(f"⚠ 답변 DB 저장 실패: {exc}")   # 저장이 실패해도 예외를 밖으로 던지지 않고 로그만 출
@@ -332 +336 @@ def save_answer(question_text, result: dict):
-def list_history(limit=50):
+def list_history(limit=50): # limit=50 : 기본 50개 까지만 가져오는 코드
@@ -333,0 +338,2 @@ def list_history(limit=50):
+    # uuid_extract_timestamp(public_id) = UUID v7에는 생성 시각이 들어 있어서, 별도의 created_at 컬럼 없이 ID에서 날짜추출
+    # WHERE answer_json IS NOT NULL = 답변이 저장되지 않은 행은 제외
@@ -340 +346 @@ def list_history(limit=50):
-               ORDER BY public_id DESC LIMIT %s""",
+               ORDER BY public_id DESC LIMIT %s""",  
@@ -349,0 +356,3 @@ def get_history_item(public_id):
+    # ID로 질문 텍스트와 전체 답변 JSON을 가져옵니다.
+    # 가져오는 값 : "question": row[0], "result": row[1] 
+    # answer_json = SONB라서 psycopg가 자동으로 딕셔너리 반환
@@ -404 +413 @@ def ask_status(job_id: str):
-@app.get("/api/history")
+@app.get("/api/history")  # history에서 요청을받으면 아래 함수실행
@@ -406 +415 @@ def api_history():
-    return list_history()
+    return list_history() # 저장된 기록(DB에 저장된 JSON파일)을 불러오는 코드
@@ -408,3 +417,3 @@ def api_history():
-@app.get("/api/history/{public_id}")
-def api_history_item(public_id: uuid.UUID):
-    item = get_history_item(public_id)
+@app.get("/api/history/{public_id}")  # DB에 public_id 컬럼 경로 이동 
+def api_history_item(public_id: uuid.UUID): # FastAPI가 자동으로 UUID 형식 검증 UID 형식이 아니면 422 에러  자동 반환
+    item = get_history_item(public_id) # 해당 ID의 기록을 조회
@@ -412 +421 @@ def api_history_item(public_id: uuid.UUID):
-        raise HTTPException(status_code=404, detail="기록을 찾을 수 없습니다.")
+        raise HTTPException(status_code=404, detail="기록을 찾을 수 없습니다.")  # 저장된 기록이 없으면  404 에러 출력
````

#### `verifive/database/connection.py`

````diff
@@ -5,0 +6 @@ from contextlib import contextmanager
+import psycopg
````

#### `verifive/briefing/__init__.py` (새 파일)

````diff
@@ -0,0 +1,4 @@
+"""정부 브리핑 수집·저장 (노트북 정부 브리핑 수집 함수·함수 실행 부분·스케줄러 셀)."""
+from .briefing import run_briefing_update, run_update
+
+__all__ = ["run_briefing_update", "run_update"]
````

#### `verifive/briefing/briefing.py` (새 파일)

````diff
@@ -0,0 +1,205 @@
+# 정부 브리핑 수집 함수 (DEV_DATABASE 개발자 계정 사용)
+import json, re, threading, time, traceback, uuid
+from datetime import datetime, timedelta
+from pathlib import Path
+from zoneinfo import ZoneInfo
+import numpy as np
+from types import SimpleNamespace        # 셀 39(함수 실행 부분)에서 사용
+
+from ..collect import (KOREA_REQUEST_INTERVAL, extract_from_korea_briefing, list_korea_briefing_urls,
+                       validate_record_object)
+from ..database import DEV_DATABASE
+from ..embedding import (create_model, init_configs_from_model, check_config_ids,
+                         CHUNK_CONFIG, EMBEDDING_CONFIG, ArticleChunker, ChunkEmbedder)
+# 설정 ID(CHUNK_CONFIG_ID, EMBEDDING_MODEL_ID)는 check_config_ids()가 나중에 채우므로 모듈 이름을 붙여 읽습니다. (storage/store.py와 같음)
+from ..embedding import embedder
+
+KST = ZoneInfo("Asia/Seoul")          # Colab 시계는 UTC라서 꼭 지정
+STATE_PATH = Path("/content/drive/MyDrive/gov_briefing_state.json")  # 시작 글번호·실패 횟수
+MAX_TRY = 3                           # 본문 검증에 이 횟수만큼 실패하면 포기
+
+def news_id(url):
+    m = re.search(r"newsId=(\d+)", url)
+    return int(m.group(1)) if m else 0
+
+def saved_briefing_ids():
+    """press_briefings DB에 청크와 임베딩까지 저장된 브리핑의 글번호"""
+    with DEV_DATABASE.connect() as conn, conn.cursor() as cur:
+        cur.execute("""
+            SELECT t.url FROM press_briefings.transcripts t
+            JOIN press_briefings.chunks c ON c.transcript_id = t.transcript_id AND c.config_id = %s
+            JOIN press_briefings.embeddings e ON e.chunk_id = c.chunk_id AND e.model_id = %s
+            WHERE t.url LIKE %s
+            GROUP BY t.url
+        """, (embedder.CHUNK_CONFIG_ID, embedder.EMBEDDING_MODEL_ID, "%policyBriefingView%"))
+        return {news_id(r[0]) for r in cur.fetchall()}
+
+def save_press_briefing(art, chunks, embeddings):
+    """개발자 계정(DEV_DATABASE)으로 press_briefings 스키마에 직접 저장"""
+    transcript_id = str(uuid.uuid4())
+    pub_at = getattr(art, "published_at", None) or datetime.now(KST)
+    press_name = getattr(art, "press", None) or getattr(art, "source", None) or "대한민국 정책브리핑"
+    cleaned_text = art.body                              
+
+    with DEV_DATABASE.connect() as conn, conn.cursor() as cur:
+        # 1. transcripts 저장
+        cur.execute("""
+            INSERT INTO press_briefings.transcripts
+                (transcript_id, url, title, press, published_at, cleaned_text)
+            VALUES (%s, %s, %s, %s, %s, %s)
+        """, (transcript_id, art.url, art.title, press_name, pub_at, cleaned_text))
+
+        # 2. chunks & embeddings 저장
+        for ch, emb in zip(chunks, embeddings):
+            chunk_id = str(uuid.uuid4())
+            ch_text = ch["text"]                           
+            ch_idx = ch["chunk_index"]                     
+            tok_cnt = ch["token_count"]                   
+
+            cur.execute("""
+                INSERT INTO press_briefings.chunks
+                    (chunk_id, transcript_id, config_id, chunk_index, chunk_text, token_count)
+                VALUES (%s, %s, %s, %s, %s, %s)
+            """, (chunk_id, transcript_id, embedder.CHUNK_CONFIG_ID, ch_idx, ch_text, tok_cnt))
+
+            vec = np.asarray(emb, dtype="float32")
+            dim = int(vec.shape[0])
+            etok_cnt = ch["embedding_token_count"]         
+
+            cur.execute("""
+                INSERT INTO press_briefings.embeddings
+                    (embedding_id, chunk_id, model_id, dimension, embedding, embedding_token_count)
+                VALUES (%s, %s, %s, %s, %s, %s)
+            """, (str(uuid.uuid4()), chunk_id, embedder.EMBEDDING_MODEL_ID, dim, vec.tolist(), etok_cnt))
+
+        conn.commit()
+
+def run_update(trigger="수동"):
+    saved = saved_briefing_ids()
+    if STATE_PATH.exists():
+        state = json.loads(STATE_PATH.read_text())
+    else:   # 최초 1회: DB의 가장 최신 글번호를 기준점으로 고정 (그보다 과거 글은 받지 않음)
+        if not saved:
+            raise RuntimeError("DB에서 저장된 정부 브리핑을 찾지 못했습니다. 접속 정보와 설정을 확인하세요.")
+        state = {"start": max(saved), "fail": {}}
+        STATE_PATH.write_text(json.dumps(state))
+
+    todo = [u for u in list_korea_briefing_urls(limit=100000)
+            if news_id(u) > state["start"] and news_id(u) not in saved
+            and state["fail"].get(str(news_id(u)), 0) < MAX_TRY]
+    added = 0
+    for url in todo:
+        try:
+            art = extract_from_korea_briefing(url)
+            time.sleep(KOREA_REQUEST_INTERVAL)
+            if any(w.startswith("페이지 가져오기 실패") for w in art.warnings):
+                continue                      # 다음 실행 때 재시도
+            if validate_record_object(art)["errors"]:
+                key = str(news_id(url))       # 본문이 늦게 올라올 수 있어 몇 번 더 시도
+                state["fail"][key] = state["fail"].get(key, 0) + 1
+                STATE_PATH.write_text(json.dumps(state))
+                continue
+            chunks = pipeline.chunker.chunk([art])
+            embeddings, _ = pipeline.embedder.embed(chunks)
+            save_press_briefing(art, chunks, embeddings)
+            added += 1
+        except Exception:
+            traceback.print_exc()             # 한 건이 실패해도 나머지는 진행
+    print(f"[{datetime.now(KST):%m-%d %H:%M} {trigger}] 새 글 후보 {len(todo)}건 → press_briefings 저장 {added}건")
+
+def seconds_until_9():
+    now = datetime.now(KST)
+    nxt = now.replace(hour=9, minute=0, second=0, microsecond=0)
+    if nxt <= now:
+        nxt += timedelta(days=1)
+    return (nxt - now).total_seconds()
+
+def scheduler(stop):
+    # 작업 큐(_job_queue)는 서버 파일(service/server.py)에 있습니다. 서버 파일 전체를 미리 불러오지 않도록 여기서 import합니다.
+    from ..service.server import _job_queue
+    while not stop.wait(seconds_until_9()):
+        _job_queue.put("update")    # 여기서는 요청만 넣고, 실제 작업은 메인 스레드가 처리
+
+
+# 함수 실행 부분
+# 최신 정부 브리핑만 수집해 임베딩 → Neon DB 저장 (한 번 실행하고 다음 셀로 넘어감)
+# 노트북에서는 셀을 실행하면 바로 돌던 코드입니다. import만으로 수집이 시작되지 않도록 함수 안에 두고, run.ipynb에서 호출합니다.
+
+# 셀 39가 채우는 전역. run_update()가 pipeline을 읽습니다.
+model = None
+pipeline = None
+
+
+def run_briefing_update():
+    """셀 39의 실행문. run.ipynb에서 서버 실행 전에 한 번 호출한다."""
+    global model, pipeline
+    if globals().get("model") is None:
+        model = create_model()            # 아래 UI 셀에서도 이 모델을 그대로 사용
+    init_configs_from_model(model, CHUNK_CONFIG, EMBEDDING_CONFIG)
+    check_config_ids()
+    pipeline = SimpleNamespace(chunker=ArticleChunker(model, config=CHUNK_CONFIG),
+                               embedder=ChunkEmbedder(model, config=EMBEDDING_CONFIG))
+    try:
+        run_update("모두 실행")
+    except Exception:
+        traceback.print_exc()             # 수집이 실패해도 UI는 실행되도록
+
+
+# 독자 서버 가정 하에 스케줄러로 매일 9시에 정기적으로 최신 브리핑 수집
+# (서버 배포용: apscheduler 설치 필요, STATE_PATH를 서버 경로로 변경)
+
+# import traceback
+# from types import SimpleNamespace
+# from zoneinfo import ZoneInfo
+# from apscheduler.schedulers.blocking import BlockingScheduler
+# from apscheduler.triggers.cron import CronTrigger
+
+# def prepare_pipeline():
+#     """수집에 필요한 모델과 청킹·임베딩 도구를 준비 (모델은 최초 1회만 생성)"""
+#     global model, pipeline
+#     if globals().get("model") is None:
+#         model = create_model()
+#     init_configs_from_model(model, CHUNK_CONFIG, EMBEDDING_CONFIG)
+#     check_config_ids()
+#     pipeline = SimpleNamespace(
+#         chunker=ArticleChunker(model, config=CHUNK_CONFIG),
+#         embedder=ChunkEmbedder(model, config=EMBEDDING_CONFIG))
+
+# def scheduled_briefing_job():
+#     """매일 정해진 시각에 실행되는 단일 작업 단위"""
+#     print("[스케줄러] 정기 브리핑 수집 작업을 시작합니다.")
+#     try:
+#         # 1. 모델과 청킹·임베딩 도구 준비
+#         prepare_pipeline()
+#         # 2. DB에 없는 새 브리핑만 수집 및 임베딩 저장
+#         run_update("9시 자동")
+#     except Exception:
+#         # 에러가 발생해도 스케줄러 자체는 죽지 않고 로그만 남김
+#         print("[스케줄러] 작업 중 오류가 발생했습니다:")
+#         traceback.print_exc()
+#     finally:
+#         print("[스케줄러] 작업을 종료하고 다음 실행 시각까지 대기합니다.")
+
+# def start_scheduler():
+#     # 타임존을 한국 표준시(KST)로 명확히 고정
+#     kst = ZoneInfo("Asia/Seoul")
+#     scheduler = BlockingScheduler(timezone=kst)
+
+#     # 매일 09:00 정각에 실행 (이전 작업이 안 끝났으면 중복 실행 방지: max_instances=1)
+#     scheduler.add_job(
+#         scheduled_briefing_job,
+#         trigger=CronTrigger(hour=9, minute=0, timezone=kst),
+#         id="daily_gov_briefing_update",
+#         max_instances=1,
+#         misfire_grace_time=3600  # 1시간 이내 지연 시 즉시 보완 실행
+#     )
+
+#     print("정부 브리핑 자동 수집 스케줄러가 등록되었습니다. (매일 KST 09:00 실행)")
+#     try:
+#         scheduler.start()
+#     except (KeyboardInterrupt, SystemExit):
+#         print("스케줄러가 안전하게 종료되었습니다.")
+
+# 독자 서버 운영 시 실행 진입점 (코랩에서는 주석 처리 유지)
+# if __name__ == "__main__":
+#     start_scheduler()
````

#### `run.ipynb`

````diff
@@ -11 +11 @@
-    "1. 패키지 설치 → 2. Drive·.env → 3. 생성기 적재 → 4. 서버 실행"
+    "1. 패키지 설치 → 2. Drive·.env → 3. 생성기 적재 → 4. 정부 브리핑 수집 → 5. 서버 실행"
@@ -75,0 +76,13 @@
+  {
+   "cell_type": "code",
+   "execution_count": null,
+   "metadata": {},
+   "outputs": [],
+   "source": [
+    "# 함수 실행 부분\n",
+    "# 최신 정부 브리핑만 수집해 임베딩 → Neon DB 저장 (한 번 실행하고 다음 셀로 넘어감)\n",
+    "from verifive.briefing import run_briefing_update\n",
+    "\n",
+    "run_briefing_update()"
+   ]
+  },
````
