"""Run the production matcher against labeled, synthetic reconciliation cases."""

import json
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

from khopca.matching import MODEL_NAME, MODEL_REVISION, Matcher, Method, Order, Transaction


BENCHMARK_DIRECTORY = Path(__file__).resolve().parents[1] / "data" / "benchmark"
SPLITS = ("development", "evaluation", "challenge")
METHODS: tuple[Method, ...] = ("exact", "lexical", "hybrid")
SYNTHETIC_NOTICE = (
    "Dữ liệu mô phỏng tiếng Việt do Codex soạn cho Khớp Ca. Nhãn được công khai cùng ca thử."
)
CATEGORY_NAMES = {
    "overall": "Tất cả",
    "exact": "Có mã đúng",
    "semantic": "Thiếu mã, đủ manh mối",
    "ambiguous": "Mơ hồ hoặc tranh cùng đơn",
    "ineligible": "Thiếu dữ liệu phù hợp",
}
Pair = tuple[str, str]


@dataclass(frozen=True)
class Case:
    case_id: str
    store: str
    family: str
    category: str
    orders: list[Order]
    transactions: list[Transaction]
    expected_pairs: frozenset[Pair]


def load_cases(split: str) -> list[Case]:
    if split not in SPLITS:
        raise ValueError(f"Unknown benchmark split: {split}")
    with (BENCHMARK_DIRECTORY / f"{split}.jsonl").open(encoding="utf-8") as source:
        cases = []
        for line in source:
            record = json.loads(line)
            pairs = frozenset(tuple(pair) for pair in record.pop("expected_pairs"))
            cases.append(Case(expected_pairs=pairs, **record))
    return cases


@dataclass(frozen=True)
class Summary:
    total_cases: int
    suggested_cases: int
    abstained_cases: int
    suggested_pairs: int
    correct_pairs: int
    precision: float | None
    coverage: float | None
    abstain_rate: float | None


def summarize(results: Iterable[tuple[set[Pair] | frozenset[Pair], set[Pair]]]) -> Summary:
    total_cases = suggested_cases = suggested_pairs = correct_pairs = 0
    for expected, predicted in results:
        total_cases += 1
        suggested_cases += bool(predicted)
        suggested_pairs += len(predicted)
        correct_pairs += len(expected & predicted)
    abstained_cases = total_cases - suggested_cases
    return Summary(
        total_cases=total_cases,
        suggested_cases=suggested_cases,
        abstained_cases=abstained_cases,
        suggested_pairs=suggested_pairs,
        correct_pairs=correct_pairs,
        precision=correct_pairs / suggested_pairs if suggested_pairs else None,
        coverage=suggested_cases / total_cases if total_cases else None,
        abstain_rate=abstained_cases / total_cases if total_cases else None,
    )


def evaluate(split: str, matcher: Matcher, methods: Sequence[Method] = METHODS) -> dict:
    cases = load_cases(split)
    method_reports = {}
    for method in methods:
        details = []
        outcomes = []
        by_category = {category: [] for category in CATEGORY_NAMES if category != "overall"}
        for case in cases:
            analyses = matcher.analyze(case.orders, case.transactions, method=method)
            predicted = {
                (analysis["transaction_id"], analysis["candidates"][0]["order_id"])
                for analysis in analyses
                if analysis["status"] == "suggested"
            }
            outcome = (case.expected_pairs, predicted)
            outcomes.append(outcome)
            by_category[case.category].append(outcome)
            details.append({
                "case_id": case.case_id,
                "category": case.category,
                "expected_pairs": sorted(case.expected_pairs),
                "predicted_pairs": sorted(predicted),
                "transactions": analyses,
            })

        method_reports[method] = {
            "overall": asdict(summarize(outcomes)),
            "by_category": {
                category: asdict(summarize(results)) for category, results in by_category.items()
            },
            "cases": details,
        }
    return {
        "split": split,
        "synthetic": True,
        "source": SYNTHETIC_NOTICE,
        "model": {"name": MODEL_NAME, "revision": MODEL_REVISION} if "hybrid" in methods else None,
        "thresholds": asdict(matcher.thresholds),
        "methods": method_reports,
    }


def _fraction(numerator: int, denominator: int, rate: float | None) -> str:
    fraction = f"{numerator}/{denominator}"
    return fraction if rate is None else f"{fraction} ({rate:.1%})"


def render_markdown(reports: Sequence[dict]) -> str:
    lines = [
        "# Đánh giá ghép khoản thu trên dữ liệu mô phỏng",
        "",
        SYNTHETIC_NOTICE,
        "",
        "Độ chính xác đếm trên số cặp được gợi ý. Độ bao phủ và tỷ lệ dừng đếm trên số ca. "
        "Tỷ lệ phần trăm để trống khi mẫu số bằng 0.",
    ]
    for report in reports:
        lines.extend([
            "",
            f"## {report['split']}",
            "",
            "| Cách ghép | Nhóm ca | Độ chính xác | Độ bao phủ | Không gợi ý |",
            "| --- | --- | ---: | ---: | ---: |",
        ])
        for method, result in report["methods"].items():
            summaries = {"overall": result["overall"], **result["by_category"]}
            for category, summary in summaries.items():
                precision = _fraction(summary["correct_pairs"], summary["suggested_pairs"], summary["precision"])
                coverage = _fraction(summary["suggested_cases"], summary["total_cases"], summary["coverage"])
                abstain = _fraction(summary["abstained_cases"], summary["total_cases"], summary["abstain_rate"])
                lines.append(f"| {method} | {CATEGORY_NAMES[category]} | {precision} | {coverage} | {abstain} |")
        if report["model"] is not None:
            model = report["model"]
            lines.extend(["", f"Mô hình `{model['name']}` tại revision `{model['revision']}`."])
        thresholds = ", ".join(f"`{key}={value}`" for key, value in report["thresholds"].items())
        lines.extend(["", f"Cấu hình ghép {thresholds}."])
    return "\n".join(lines)
