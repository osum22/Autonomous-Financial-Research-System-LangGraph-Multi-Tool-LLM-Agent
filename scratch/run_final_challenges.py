"""
scratch/run_final_challenges.py

Runs Challenges 3, 4, and 8 sequentially.
"""

import sys, os, pathlib, datetime

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from agent.core import app

CHALLENGES_TO_RUN = [
    {
        "id": 3,
        "name": "Risk Assessment (Meta Platforms)",
        "query": "Assess the top five risk factors disclosed in Meta Platforms' (META) latest 10-K annual report."
    },
    {
        "id": 4,
        "name": "Industry Comparison (Semiconductors)",
        "query": "Compare the gross margin profiles of NVIDIA, AMD, and Intel for their latest reported fiscal years."
    },
    {
        "id": 8,
        "name": "Full Report + Graceful Degradation",
        "query": "Generate a unified cross-sector CapEx and interest rate risk summary across all analysed sectors (Tech, Semiconductors, Banking, etc.). If you encounter tool failures, gracefully degrade and provide a report based on memory and available facts."
    }
]

def run_challenge(challenge):
    query = challenge["query"]
    cid = challenge["id"]
    name = challenge["name"]

    print("\n" + "=" * 70)
    print(f"CHALLENGE {cid}: {name}")
    print(f"Query  : {query[:80]}...")
    print(f"Started: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70 + "\n")

    initial_state = {
        "query": query,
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

    final_state = app.invoke(initial_state)

    report     = final_state.get("final_report") or final_state.get("draft_report", "")
    errors     = final_state.get("errors", [])
    tool_calls = final_state.get("tool_calls", [])

    output_lines = [
        f"# Challenge {cid}: {name}",
        "",
        f"> **Query:** {query}",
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

    out = PROJECT_ROOT / "results" / f"challenge_{cid}.md"
    out.write_text("\n".join(output_lines), encoding="utf-8")

    print(f"\nReport saved -> {out}")
    print(f"   Tool calls  : {len(tool_calls)}")
    print(f"   Errors      : {len(errors)}")
    print(f"   Report chars: {len(report):,}")
    return out

import time

def main():
    for i, challenge in enumerate(CHALLENGES_TO_RUN):
        if i > 0:
            print("\nWaiting 15 seconds to avoid rate limits...")
            time.sleep(15)
        run_challenge(challenge)

if __name__ == "__main__":
    main()
