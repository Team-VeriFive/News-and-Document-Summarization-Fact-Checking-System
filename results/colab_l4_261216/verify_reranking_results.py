import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "2_advancedProject/challengeTasks/2. 검색 결과 재정렬 (Re-ranking)/results/colab_l4_261216"

with (ROOT / "reranking_metrics.csv").open(encoding="utf-8-sig", newline="") as handle:
    metric_rows = {row["method"]: row for row in csv.DictReader(handle)}
with (ROOT / "reranking_detail.csv").open(encoding="utf-8-sig", newline="") as handle:
    detail_rows = list(csv.DictReader(handle))
with (ROOT / "reranking_rankings.jsonl").open(encoding="utf-8") as handle:
    rankings = [json.loads(line) for line in handle if line.strip()]

expected_ids = [f"Q{i:02d}" for i in range(1, 17)]
assert len(detail_rows) == len(rankings) == 16
assert [row["question_id"] for row in detail_rows] == expected_ids
assert [row["question_id"] for row in rankings] == expected_ids


def first_gold_rank(items, gold_ids):
    ranks = [int(item["rank"]) for item in items if item["article_id"] in gold_ids]
    return min(ranks) if ranks else None


computed = {"before": [], "after": []}
for detail, ranking in zip(detail_rows, rankings):
    gold_ids = set(ranking["gold_article_ids"])
    assert gold_ids == set(detail["gold_article_ids"].split("|"))
    assert not ranking["missing_gold_article_ids"]
    assert detail["missing_gold_article_ids"] == ""
    assert detail["db_membership_checked"] == "True"
    assert int(detail["n_gold"]) == int(detail["n_gold_in_db"]) == len(gold_ids)
    assert int(detail["candidate_chunk_count"]) == 100
    assert detail["rank_status"] == "both_ranked"

    for method in ("before", "after"):
        items = ranking[method]
        article_ids = [item["article_id"] for item in items]
        assert len(article_ids) == len(set(article_ids))
        assert [int(item["rank"]) for item in items] == list(range(1, len(items) + 1))
        rank = first_gold_rank(items, gold_ids)
        assert rank == int(detail[f"{method}_first_gold_rank"])
        assert rank == int(ranking[f"{method}_first_gold_rank"])
        computed[method].append(rank)
        if method == "after":
            assert all(isinstance(item["rerank_score"], (int, float)) for item in items)
        else:
            assert all(item["rerank_score"] is None for item in items)

assert computed["before"][6] == 2 and computed["after"][6] == 1
assert all(before == after == 1 for i, (before, after) in enumerate(zip(computed["before"], computed["after"])) if i != 6)

for method in ("before", "after"):
    ranks = computed[method]
    expected_metrics = {
        "Hit@1": sum(rank <= 1 for rank in ranks) / 16,
        "Hit@3": sum(rank <= 3 for rank in ranks) / 16,
        "Hit@5": sum(rank <= 5 for rank in ranks) / 16,
        "Hit@10": sum(rank <= 10 for rank in ranks) / 16,
        "MRR@10": sum(1 / rank if rank <= 10 else 0 for rank in ranks) / 16,
    }
    for name, value in expected_metrics.items():
        assert abs(float(metric_rows[method][name]) - value) < 1e-9, (method, name)
    print(method, json.dumps(expected_metrics, ensure_ascii=False))

print("검증 완료: 16문항, 전후 지표·순위·점수·중복 제거·DB 정답 존재가 서로 일치합니다.")
