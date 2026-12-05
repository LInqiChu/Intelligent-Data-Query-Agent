"""
End-to-end evaluation. Calls the full graph.invoke path, including the LLM.
Run it by hand when you cut a version.

Usage:
  python scripts/run_eval.py
  python scripts/run_eval.py --category ambiguous_time
  python scripts/run_eval.py --ids TC001,TC003
"""

import argparse
import json
import sys
import uuid
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv

load_dotenv(PROJECT_ROOT / ".env")


def _check_result(result: dict, case: dict) -> bool:
    dsl = result.get("dsl") or {}
    checks = []

    if "expected_metric" in case:
        checks.append(dsl.get("metric_id") == case["expected_metric"])
    if "expected_dimensions" in case:
        checks.append(set(dsl.get("dimensions", [])) == set(case["expected_dimensions"]))
    if "expected_time_range" in case:
        tr = dsl.get("time_range")
        checks.append(tr == tuple(case["expected_time_range"]))
    if case.get("expected_clarification"):
        checks.append(result.get("needs_clarification") is True)
    else:
        checks.append(result.get("query_result") is not None)

    return all(checks) if checks else False


def run_e2e_eval(cases: list[dict], graph) -> dict:
    results = []
    for case in cases:
        thread_id = f"eval_{case['id']}_{uuid.uuid4().hex[:6]}"
        config = {"configurable": {"thread_id": thread_id}}

        result = graph.invoke(
            {"user_input": case["input"], "messages": [("user", case["input"])]},
            config=config,
        )

        if case.get("expected_clarification") and result.get("needs_clarification"):
            clarify_input = case.get("clarify_answer", case.get("expected_metric", ""))
            result = graph.invoke(
                {"user_input": clarify_input, "messages": [("user", clarify_input)]},
                config=config,
            )

        passed = _check_result(result, case)
        results.append(
            {
                "id": case["id"],
                "category": case.get("category"),
                "passed": passed,
                "dsl": result.get("dsl"),
            }
        )

    total = len(results)
    passed_count = sum(1 for r in results if r["passed"])
    return {
        "total": total,
        "passed": passed_count,
        "accuracy": f"{passed_count / total * 100:.1f}%" if total else "N/A",
        "failures": [r for r in results if not r["passed"]],
    }


def main():
    parser = argparse.ArgumentParser(description="DataAgent end-to-end evaluation")
    parser.add_argument("--category", help="Run only this category")
    parser.add_argument("--ids", help="Run only these IDs, comma-separated")
    args = parser.parse_args()

    cases_path = PROJECT_ROOT / "tests" / "e2e" / "golden_cases.json"
    with open(cases_path, encoding="utf-8") as f:
        cases = json.load(f)

    if args.category:
        cases = [c for c in cases if c["category"] == args.category]
    if args.ids:
        ids = set(args.ids.split(","))
        cases = [c for c in cases if c["id"] in ids]

    from src.agent.graph import build_graph

    graph = build_graph()
    report = run_e2e_eval(cases, graph)

    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
