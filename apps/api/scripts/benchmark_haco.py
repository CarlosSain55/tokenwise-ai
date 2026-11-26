"""Reproducible benchmark for HACO context selection."""

import json
from pathlib import Path
from time import perf_counter

from app.engine.composer import compose_prompt
from app.engine.quality import evaluate_selection
from app.engine.token_budget import select_contexts
from app.engine.tokenizer import count_tokens

MODEL = "gpt-4o-mini"

# Required indices are human-labelled ground truth for these examples.
CASES = [
    {
        "name": "Python async documentation",
        "query": "Explain Python async functions",
        "contexts": [
            "Database indexing improves SQL queries.",
            "Python async functions use async and await.",
            "CSS controls website styling.",
            "Python event loops schedule coroutines.",
        ],
        "required": [1, 3],
        "budget": 50,
    },
    {
        "name": "Important negative instruction",
        "query": "Explain library usage restrictions",
        "contexts": [
            "External libraries provide reusable packages.",
            "Do not use external libraries in this project.",
            "CSS defines visual layouts.",
        ],
        "required": [1],
        "budget": 15,
    },
    {
        "name": "Python traceback investigation",
        "query": "Fix Python TypeError",
        "contexts": [
            "The application uses a blue interface.",
            "Python raises TypeError for incompatible operations.",
            "The stack trace identifies the failing function.",
        ],
        "required": [1, 2],
        "budget": 50,
    },
    {
        "name": "Restricted token budget",
        "query": "Python asynchronous task scheduling",
        "contexts": [
            "Python asynchronous functions return coroutines.",
            "Python event loops schedule asynchronous tasks.",
            "Python task cancellation requires careful handling.",
        ],
        "required": [0, 1, 2],
        "budget": 8,
    },
]


def run_case(case: dict) -> dict:
    start = perf_counter()

    selection = select_contexts(
        query=case["query"],
        contexts=case["contexts"],
        model=MODEL,
        token_budget=case["budget"],
    )

    quality = evaluate_selection(
        query=case["query"],
        contexts=case["contexts"],
        selected_indices=selection.selected_indices,
    )

    original_prompt = compose_prompt(case["query"], case["contexts"])
    optimized_prompt = compose_prompt(
        case["query"],
        [case["contexts"][index] for index in selection.selected_indices],
    )

    original_tokens = count_tokens(original_prompt, MODEL)
    optimized_tokens = count_tokens(optimized_prompt, MODEL)

    elapsed_ms = round((perf_counter() - start) * 1000, 3)

    selected = set(selection.selected_indices)
    required = set(case["required"])
    true_positive = len(selected & required)

    recall = true_positive / len(required) if required else 1.0
    precision = true_positive / len(selected) if selected else 0.0

    saved = original_tokens - optimized_tokens
    reduction = round(saved / original_tokens * 100, 2) if original_tokens else 0.0

    return {
        "case": case["name"],
        "model": MODEL,
        "budget": case["budget"],
        "selected_indices": selection.selected_indices,
        "required_indices": case["required"],
        "missing_required_indices": sorted(required - selected),
        "original_prompt_tokens": original_tokens,
        "optimized_prompt_tokens": optimized_tokens,
        "tokens_saved": saved,
        "reduction_percentage": reduction,
        "required_context_recall": round(recall, 4),
        "relevant_block_precision": round(precision, 4),
        "query_term_coverage": quality.query_term_coverage,
        "review_required": quality.review_required,
        "latency_ms": elapsed_ms,
    }


def main() -> None:
    results = [run_case(case) for case in CASES]

    report = {
        "benchmark": "HACO v1.0 baseline",
        "model": MODEL,
        "case_count": len(results),
        "average_reduction_percentage": round(
            sum(r["reduction_percentage"] for r in results) / len(results), 2
        ),
        "average_required_context_recall": round(
            sum(r["required_context_recall"] for r in results) / len(results), 4
        ),
        "cases": results,
    }

    output = Path("reports/haco_benchmark.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")

    for result in results:
        print(
            f"{result['case']}: "
            f"{result['reduction_percentage']}% reduction | "
            f"{result['required_context_recall']:.0%} recall | "
            f"{result['latency_ms']} ms"
        )

    print(f"\nReport saved: {output}")


if __name__ == "__main__":
    main()
