"""
evaluation/run_eval.py

Autonomous Financial Research System Evaluation CLI Runner
============================
Scores all available Autonomous Financial Research System challenge outputs using the 22-metric
Evaluator engine and writes JSON results to evaluation/results/.

Usage:
    python -m evaluation.run_eval --all              # score all found challenges
    python -m evaluation.run_eval --challenge 1      # score a specific challenge
    python -m evaluation.run_eval --dashboard        # open the HTML dashboard
    python -m evaluation.run_eval --all --dashboard  # score + open dashboard
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from evaluation.evaluator import Evaluator

# ---------------------------------------------------------------------------
# Challenge Registry
# ---------------------------------------------------------------------------

CHALLENGES: list[dict[str, Any]] = [
    {
        "id": 1,
        "name": "Microsoft Company Profile",
        "query": "Conduct a comprehensive company profile and investment overview for Microsoft Corporation (MSFT).",
        "result_file": "results/challenge_1.md",
        "metadata_file": None,
    },
    {
        "id": 2,
        "name": "Tesla Cash Flow Analysis",
        "query": "Analyze Tesla's Q3 2024 cash flow statement, free cash flow conversion, and CAPEX trends.",
        "result_file": "results/challenge_2.md",
        "metadata_file": None,
    },
    {
        "id": 3,
        "name": "Risk Assessment (Placeholder)",
        "query": "Assess the top five risk factors disclosed in Meta Platforms' latest 10-K annual report.",
        "result_file": "results/challenge_3.md",
        "metadata_file": None,
    },
    {
        "id": 4,
        "name": "Industry Comparison (Placeholder)",
        "query": "Compare the gross margin profiles of NVIDIA, AMD, and Intel for their latest reported fiscal years.",
        "result_file": "results/challenge_4.md",
        "metadata_file": None,
    },
    {
        "id": 5,
        "name": "Contradictory Data / Synthesis Challenge",
        "query": "Synthesize the narrative around NVIDIA's competitive moat in AI accelerators vs. competing custom silicon.",
        "result_file": "results/challenge_5.md",
        "metadata_file": None,
    },
    {
        "id": 6,
        "name": "Ambiguous Query — Banking Sector",
        "query": "What's happening with the banks? Summarise the key themes across JPMorgan, Bank of America, and Wells Fargo.",
        "result_file": "results/challenge_6.md",
        "metadata_file": None,
    },
    {
        "id": 7,
        "name": "Sector Thematic + Memory Integration",
        "query": "Using memory from prior tech and banking analyses, synthesise structural margin shifts across sectors.",
        "result_file": "results/challenge_7.md",
        "metadata_file": None,
    },
    {
        "id": 8,
        "name": "Full Report + Graceful Degradation",
        "query": "Generate a unified cross-sector CapEx and interest rate risk summary across all analysed sectors.",
        "result_file": "results/challenge_8.md",
        "metadata_file": None,
    },
]

RESULTS_DIR = Path("evaluation/results")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_text(filepath: str) -> str:
    p = Path(filepath)
    if not p.exists():
        return ""
    return p.read_text(encoding="utf-8", errors="replace")


def _load_metadata(filepath: str | None) -> dict:
    if not filepath:
        return {}
    p = Path(filepath)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _default_metadata(challenge_id: int) -> dict:
    """Sensible defaults when no real metadata JSON is available."""
    return {
        "generation_time": 18.0,
        "retrieval_time": 6.0,
        "tool_calls": [1, 2, 3, 4],      # 4 tool calls assumed
        "query_complexity": 3,
        "fallback_active": False,
        "disambiguation_performed": True,
        "assumptions_listed": True,
    }


def _score_badge(score: float) -> str:
    """Simple ANSI colour badge for terminal output."""
    if score >= 0.80:
        return f"\033[92m{score:.3f}\033[0m"   # green
    elif score >= 0.65:
        return f"\033[93m{score:.3f}\033[0m"   # yellow
    else:
        return f"\033[91m{score:.3f}\033[0m"   # red


# ---------------------------------------------------------------------------
# Core Evaluation Function
# ---------------------------------------------------------------------------

def evaluate_challenge(challenge: dict, evaluator: Evaluator, verbose: bool = True) -> dict | None:
    """
    Loads a challenge's result file, scores it, and returns the result dict.
    Returns None if the result file does not exist.
    """
    cid   = challenge["id"]
    name  = challenge["name"]
    query = challenge["query"]

    report = _load_text(challenge["result_file"])
    if not report:
        if verbose:
            print(f"  [C{cid:02d}] SKIP — result file not found: {challenge['result_file']}")
        return None

    metadata = _load_metadata(challenge.get("metadata_file"))
    if not metadata:
        metadata = _default_metadata(cid)

    if verbose:
        print(f"  [C{cid:02d}] {name} — evaluating... ", end="", flush=True)

    t0     = time.time()
    result = evaluator.evaluate_report(query, report, metadata)
    elapsed = round(time.time() - t0, 1)

    overall = result["aggregated"]["overall_quality_score"]
    grade   = result["aggregated"]["letter_grade"]

    if verbose:
        badge = _score_badge(overall)
        print(f"done in {elapsed}s  |  Score: {badge}  Grade: {grade}")

    return {
        "challenge_id":   cid,
        "challenge_name": name,
        "query":          query,
        "result_file":    challenge["result_file"],
        "evaluation":     result,
    }


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

def run_all(verbose: bool = True) -> list[dict]:
    """Evaluates all challenges for which result files exist."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    evaluator = Evaluator()
    summary: list[dict] = []

    if verbose:
        print("\n" + "="*70)
        print("  Autonomous Financial Research System EVALUATION FRAMEWORK — Running all 8 challenges")
        print("="*70)

    for i, ch in enumerate(CHALLENGES):
        if i > 0:
            time.sleep(10)
        scored = evaluate_challenge(ch, evaluator, verbose=verbose)
        if scored is None:
            continue

        # Save per-challenge JSON
        out_path = RESULTS_DIR / f"challenge_{ch['id']:02d}_eval.json"
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(scored, fh, indent=2)

        summary.append({
            "challenge_id":          scored["challenge_id"],
            "challenge_name":        scored["challenge_name"],
            "overall_quality_score": scored["evaluation"]["aggregated"]["overall_quality_score"],
            "letter_grade":          scored["evaluation"]["aggregated"]["letter_grade"],
            "category_averages":     {
                k: v for k, v in scored["evaluation"]["aggregated"].items()
                if k.endswith("_avg")
            },
            "result_file":           str(out_path),
        })

    # Save summary
    summary_path = RESULTS_DIR / "evaluation_summary.json"
    with open(summary_path, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)

    if verbose and summary:
        _print_summary_table(summary)
        print(f"\n  Results saved to: {RESULTS_DIR.resolve()}/")
        print(f"  Summary: {summary_path.resolve()}\n")

    return summary


def run_single(challenge_id: int, verbose: bool = True) -> dict | None:
    """Evaluates a single challenge by ID."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    challenge = next((c for c in CHALLENGES if c["id"] == challenge_id), None)
    if challenge is None:
        print(f"Challenge {challenge_id} not found in registry.")
        return None

    evaluator = Evaluator()
    return evaluate_challenge(challenge, evaluator, verbose=verbose)


def _print_summary_table(summary: list[dict]) -> None:
    """Pretty-prints a terminal summary table."""
    print("\n" + "="*70)
    print(f"  {'ID':>3}  {'Challenge':<38}  {'Score':>6}  {'Grade':>5}")
    print("  " + "-"*64)
    for row in sorted(summary, key=lambda r: r["challenge_id"]):
        cid   = row["challenge_id"]
        name  = row["challenge_name"][:36]
        score = row["overall_quality_score"]
        grade = row["letter_grade"]
        badge = _score_badge(score)
        print(f"  {cid:>3}  {name:<38}  {badge}  {grade:>5}")
    avg_score = sum(r["overall_quality_score"] for r in summary) / len(summary)
    print("  " + "-"*64)
    print(f"  {'':>3}  {'AVERAGE':38}  {_score_badge(avg_score)}  ")
    print("="*70)


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Autonomous Financial Research System Evaluation Framework CLI"
    )
    parser.add_argument("--all",       action="store_true", help="Evaluate all challenges")
    parser.add_argument("--challenge", type=int,             help="Evaluate a single challenge by ID (1–8)")
    parser.add_argument("--dashboard", action="store_true", help="Open the HTML dashboard after evaluation")
    parser.add_argument("--quiet",     action="store_true", help="Suppress verbose terminal output")
    args = parser.parse_args()

    verbose = not args.quiet

    if args.all:
        run_all(verbose=verbose)
    elif args.challenge:
        run_single(args.challenge, verbose=verbose)
    else:
        parser.print_help()
        sys.exit(0)

    if args.dashboard:
        from evaluation.dashboard import build_and_open
        build_and_open()
