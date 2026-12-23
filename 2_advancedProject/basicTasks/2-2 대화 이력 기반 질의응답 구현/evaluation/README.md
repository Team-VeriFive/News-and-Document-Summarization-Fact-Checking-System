# 2-2 후속 질문·답변 품질 평가

이 디렉터리는 **재작성 문장의 보기 좋음**이 아니라 실제 정답 문서 검색과 답변 근거가 나아졌는지 확인하기 위한 도구입니다. 기존 개인 예비 작업본의 `search_evaluator.py`, `compare_search_runs.py`, `answer_evaluator.py`를 재사용하며, 실제 검색 0건을 빈 `ranked_doc_ids`로 기록할 수 있게 확장했습니다.

## 평가 원칙

1. 원문 질문과 재작성 질문은 **같은 대화 이력, 같은 DB, 같은 후보 기사 풀, 같은 검색기·검색 설정**으로 비교합니다.
2. `search_factory`는 문항마다 한 번만 실행됩니다. 최신 서비스 어댑터는 수집도 문항마다 한 번만 하고 두 질의에 같은 `article_ids`를 전달합니다.
3. 이 비교는 **재작성 질의의 검색 품질**만 분리합니다. 후보 수집 품질, 전처리·청킹·임베딩 변경 효과, 답변 품질을 이 수치로 주장하지 않습니다.
4. `label_status=human_reviewed`이고 실제 `relevant_doc_ids`가 있는 문항만 검색 지표에 들어갑니다. `draft`와 `ai_prelabel`은 실행은 되지만 `search_cases.jsonl`에서 제외됩니다.
5. 개발 문항(`development`)으로 프롬프트·보정 규칙을 고치고, 최종 비교는 규칙 개발에 쓰지 않은 `holdout`으로 따로 보고합니다.
6. 검색 결과가 없으면 더미 ID를 넣지 않고 `[]`로 기록합니다. 평가기는 이를 정답 미검출 0점으로 처리합니다.
7. 답변 보정은 같은 RAG 결과를 deep copy해 전후를 비교합니다. 출처 문장을 추가했다는 사실만으로 품질 개선이라고 단정하지 않고 필수 사실·무근거 수치·인용·과잉 거절을 함께 봅니다.

## 문항 만들기

`multiturn_cases_template.jsonl`을 복사해 실제 서비스 대화로 채웁니다.

| 필드 | 의미 |
| --- | --- |
| `question_id` | 문항 고유 ID |
| `history` | 이전 턴의 실제 사용자 질문과 서비스 답변 |
| `question` | 현재 사용자 질문 원문 |
| `collection_query` | 선택. 고정 후보를 한 번 수집할 질의. 없으면 원문 질문 사용 |
| `gold_standalone` | 선택. 사람이 기대하는 독립형 질문. 정답 문서 ID와는 별개 |
| `relevant_doc_ids` | 사람이 실제 내용을 읽고 확인한 정답 `chunk_id` 또는 `article_id` |
| `required_facts` | 답변에 포함돼야 하는 사실 |
| `must_not_include` | 포함하면 안 되는 오답·무근거 표현 |
| `gold_answerable` | 제공 근거로 답할 수 있으면 `true`, 올바른 거절 평가는 `false` |
| `split` | 사람 검수 후 `development` 또는 `holdout` 필수 |
| `label_status` | `draft` → `ai_prelabel` → `human_reviewed` |

AI가 후보 정답을 추천했더라도 사람이 문서를 읽기 전에는 `ai_prelabel`에 둡니다. 정답 문서가 없는 문항은 검색 Hit@k에서 제외하고 답변 거절 평가에는 포함할 수 있습니다.

## L4·Neon에서 원문 vs 재작성 검색 실행

기존 2-2 통합 서비스 노트북의 모델·DB·`pipeline`·`vector_search_manager`가 준비된 같은 커널에서 실행합니다. 별도 T4/CPU 결과나 예상 수치를 쓰지 않습니다.

```python
from followup.quality_evaluation import (
    fixed_pool_search_factory,
    load_multiturn_cases,
    run_paired_search_evaluation,
)
from followup.service_integration import rag_generator_llm

cases = load_multiturn_cases("/content/drive/MyDrive/eval/multiturn_cases.jsonl")
metadata = run_paired_search_evaluation(
    cases=cases,
    rewrite_llm=rag_generator_llm(_get_generator()),
    search_factory=fixed_pool_search_factory(globals()),
    output_dir="/content/drive/MyDrive/eval/run_14b_holdout",
    id_key="chunk_id",  # 정답 ID가 기사 URL이면 article_id
    run_metadata={
        "commit": "실행한 git commit 전체 해시",
        "model": "Qwen/Qwen2.5-14B-Instruct-AWQ",
        "gpu": "NVIDIA L4",
        "candidate_pool": "문항당 원문 또는 collection_query로 1회 수집 후 고정",
        "search_config": str(ASK_CONFIG),
    },
)
metadata["summary"]
```

원시 `paired_raw.jsonl`에는 원문·재작성 질의, 후속 여부, 폼백, 문항별 순위·지연, 후보 문서와 오류가 남습니다. `run.json`에 실행 커밋과 검색 설정을 함께 보관합니다. 비밀 값은 `run_metadata`에 넣지 않습니다.

결과 비교:

```bash
python evaluation/compare_search_runs.py \
  --cases /path/to/run/search_cases.jsonl \
  --run original=/path/to/run/original_results.jsonl \
  --run rewritten=/path/to/run/rewritten_results.jsonl \
  --ks 1,3,5 \
  --out-dir /path/to/run/comparison
```

`search_scored_question_count=0`이면 사람 검수 정답이 없다는 뜻이므로 지표를 만들지 말고 `review_queue.jsonl`의 실제 후보 문서를 먼저 검수해야 합니다. 개발·홀드아웃은 각각 따로 실행해 비교표를 합치지 않습니다.

## 답변 보정 전후 비교

저장된 RAG 결과가 `{"question_id":"A01", "rag":{...}}` 형태의 JSONL이라면 다음 명령으로 전후 입력을 만듭니다. `rag` 키가 없으면 각 줄 전체를 RAG 결과로 읽습니다. 낮은 수준 RAG 결과가 출처의 `chunk_ids`만 갖는 경우 같은 줄에 `"retrieved":[...]`를 넣으면 청크 ID를 대조해 전체 원문을 연결합니다. UI 응답의 `sources[].snippets`도 그대로 지원합니다.

```bash
python -m followup.quality_cli \
  --input /path/to/raw_rag.jsonl \
  --output-dir /path/to/answer_pair
```

사람 검수 문항에서 평가기 입력 만들기:

```python
import json
from followup.quality_evaluation import answer_cases_for_evaluator, load_multiturn_cases

cases = answer_cases_for_evaluator(load_multiturn_cases("/path/to/multiturn_cases.jsonl"))
with open("/path/to/answer_cases.jsonl", "w", encoding="utf-8") as handle:
    for case in cases:
        handle.write(json.dumps(case, ensure_ascii=False) + "\n")
```

전후를 각각 같은 정답 기준으로 검사합니다.

```bash
python evaluation/answer_evaluator.py \
  --cases /path/to/answer_cases.jsonl \
  --outputs /path/to/answer_pair/before_outputs.jsonl \
  --out-dir /path/to/answer_eval --prefix before

python evaluation/answer_evaluator.py \
  --cases /path/to/answer_cases.jsonl \
  --outputs /path/to/answer_pair/after_outputs.jsonl \
  --out-dir /path/to/answer_eval --prefix after
```

`paired_answers.jsonl`에서 보정으로 추가·삭제된 문장과 상태를 직접 확인합니다. 특히 필수 사실 포함률이 올라도 무근거 수치가 새로 생기거나 잘못된 출처를 붙이면 개선으로 판정하지 않습니다.
