from collections import Counter
import csv
from pathlib import Path

from evaluation import evaluate, load_cases, render_markdown, summarize
from khopca.matching import Matcher


def test_synthetic_splits_keep_case_targets_and_scenario_families_separate():
    development = load_cases("development")
    evaluation = load_cases("evaluation")
    expected_counts = {"exact": 15, "semantic": 20, "ambiguous": 15, "ineligible": 10}

    for cases in (development, evaluation):
        assert Counter(case.category for case in cases) == expected_counts
        assert len({case.case_id for case in cases}) == 60
        for case in cases:
            if case.category in {"exact", "semantic"}:
                assert len(case.expected_pairs) == 1
                transaction_id, order_id = next(iter(case.expected_pairs))
                assert transaction_id in {row["transaction_id"] for row in case.transactions}
                assert order_id in {row["order_id"] for row in case.orders}
            else:
                assert not case.expected_pairs

    for field in ("store", "family"):
        assert {getattr(case, field) for case in development}.isdisjoint(
            getattr(case, field) for case in evaluation
        )


def test_metrics_count_wrong_pairs_and_use_case_level_coverage():
    summary = summarize(
        [
            ({("T1", "A1")}, {("T1", "A1"), ("T2", "A2")}),
            (set(), {("T3", "A3")}),
            ({("T4", "A4")}, set()),
            (set(), set()),
        ]
    )

    assert summary.total_cases == 4
    assert summary.suggested_cases == 2
    assert summary.abstained_cases == 2
    assert summary.suggested_pairs == 3
    assert summary.correct_pairs == 1
    assert summary.precision == 1 / 3
    assert summary.coverage == 1 / 2
    assert summary.abstain_rate == 1 / 2


def test_challenge_runs_the_same_comparison_with_its_own_controls():
    report = evaluate("challenge", Matcher(), ("exact",))
    exact = report["methods"]["exact"]

    assert {group: metrics["total_cases"] for group, metrics in exact["by_category"].items()} == {
        "exact": 2, "semantic": 12, "ambiguous": 10, "ineligible": 2,
    }
    assert exact["overall"]["correct_pairs"] == exact["overall"]["suggested_pairs"] == 2
    assert exact["overall"]["abstained_cases"] == 24


def test_no_suggestions_reports_undefined_precision():
    summary = summarize([(set(), set())])

    assert summary.precision is None
    assert summary.coverage == 0
    assert summary.abstain_rate == 1


def test_demo_variants_change_only_the_lead_transaction_memo():
    demo_directory = Path(__file__).resolve().parents[1] / "data" / "demo"
    with (demo_directory / "transactions.csv").open(encoding="utf-8", newline="") as original:
        original_rows = list(csv.DictReader(original))
    with (demo_directory / "transactions_ambiguous.csv").open(encoding="utf-8", newline="") as variant:
        variant_rows = list(csv.DictReader(variant))

    assert original_rows[0]["memo"] == "2 phan khong thit giao cong"
    assert variant_rows == [{**original_rows[0], "memo": "chuyen tien"}, *original_rows[1:]]


def test_report_counts_exact_matches_and_keeps_competition_reasons():
    report = evaluate("evaluation", Matcher(), ("exact",))
    exact = report["methods"]["exact"]

    assert exact["overall"]["correct_pairs"] == 15
    assert exact["overall"]["suggested_pairs"] == 15
    assert exact["overall"]["abstained_cases"] == 45
    assert exact["by_category"]["ineligible"]["suggested_cases"] == 0
    competing_case = next(case for case in exact["cases"] if case["case_id"] == "E041")
    assert competing_case["predicted_pairs"] == []
    assert [row["reason_code"] for row in competing_case["transactions"]] == [
        "competing_transactions",
        "competing_transactions",
    ]


def test_markdown_shows_counts_for_precision_and_abstention():
    rendered = render_markdown([evaluate("evaluation", Matcher(), ("exact",))])

    assert "mô phỏng" in rendered
    assert "15/15 (100.0%)" in rendered
    assert "45/60 (75.0%)" in rendered
