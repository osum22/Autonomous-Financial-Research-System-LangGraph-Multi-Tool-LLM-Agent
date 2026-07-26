"""
scratch/rerun_challenge_2.py

Re-run Challenge 2: Tesla Q3 2024 Cash Flow, FCF & CAPEX Analysis
The previous results/challenge_2.md contained an Apple report (wrong entity).
This script overwrites it with the correct Tesla analysis.
"""

import sys, os, pathlib, datetime

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from agent.core import app

QUERY = (
    "Analyze Tesla's (TSLA) Q3 2024 cash flow statement in detail. "
    "Calculate free cash flow (FCF = Operating Cash Flow minus CAPEX), "
    "assess FCF conversion efficiency relative to net income, "
    "and identify multi-quarter CAPEX trends and what they signal about "
    "Tesla's investment cycle and factory expansion strategy."
)

INITIAL_STATE = {
    "query": QUERY,
    "query_analysis": {},
    "memory_context": [],
    "plan": [],
    "plan_revisions": 0,
    "current_step_index": 0,
    "gathered_data": {},
    "tool_calls": [],
    "errors": [],
    "conflicts": [],
    "synthesis_notes": "",
    "draft_report": "",
    "verification_results": [],
    "final_report": "",
    "metadata": {}
}


def main():
    print("\n" + "=" * 70)
    print("CHALLENGE 2 RE-RUN: Tesla Q3 2024 Cash Flow & CAPEX Analysis")
    print(f"Query  : {QUERY[:80]}...")
    print(f"Started: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70 + "\n")

    final_state = app.invoke(INITIAL_STATE)

    report    = final_state.get("final_report") or final_state.get("draft_report", "")
    errors    = final_state.get("errors", [])
    tool_calls = final_state.get("tool_calls", [])

    output_lines = [
        "# Challenge 2: Tesla Q3 2024 Cash Flow, FCF & CAPEX Analysis",
        "",
        f"> **Query:** {QUERY}",
        ">",
        "> **Spec requirement:** Detailed cash flow statement analysis, FCF calculation",
        "> (Operating CF − CAPEX), FCF/net income conversion ratio, and multi-quarter",
        "> CAPEX trend analysis to assess Tesla's investment cycle.",
        "",
        "---",
        "",
        "## Research Report",
        "",
        report,
        "",
        "---",
        "",
        "## Agent Execution Metadata",
        "",
        f"- **Total tool calls:** {len(tool_calls)}",
        f"- **Errors encountered:** {len(errors)}",
        f"- **Plan revisions:** {final_state.get('plan_revisions', 0)}",
        f"- **Timestamp:** {datetime.datetime.now().isoformat()}",
        "",
    ]

    if errors:
        output_lines += ["### Error Log", ""]
        for e in errors:
            output_lines.append(
                f"- **Step `{e.get('step_id', 'N/A')}`** | Tool: `{e.get('tool_name')}` | "
                f"Error: {e.get('error', 'N/A')}"
            )
        output_lines.append("")

    if tool_calls:
        output_lines += ["### Tool Call Trace", ""]
        for tc in tool_calls:
            badge = {"success": "OK", "fallback": "FALLBACK", "failed": "FAILED",
                     "skeleton_fallback": "SKELETON"}.get(tc.get("status", ""), "UNKNOWN")
            output_lines.append(
                f"- [{badge}] **{tc.get('tool_name')}** | Step: `{tc.get('step_id')}` | "
                f"Status: `{tc.get('status')}`"
            )
        output_lines.append("")

    out = PROJECT_ROOT / "results" / "challenge_2.md"
    out.write_text("\n".join(output_lines), encoding="utf-8")

    print(f"\nReport saved -> {out}")
    print(f"   Tool calls  : {len(tool_calls)}")
    print(f"   Errors      : {len(errors)}")
    print(f"   Report chars: {len(report):,}")
    return out


if __name__ == "__main__":
    main()
