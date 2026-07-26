"""
scratch/rerun_challenge_7.py

Re-run Challenge 7: Cross-Sector Structural Margin Shift Synthesis (Tech vs Banking)
The previous results/challenge_7.md was tech-only and missed the banking comparison.
This script overwrites it with a proper cross-sector margin analysis using memory.
"""

import sys, os, pathlib, datetime

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from agent.core import app

QUERY = (
    "Using long-term memory from prior analyses of Microsoft, NVIDIA/AMD, Tesla, "
    "and JPMorgan/Bank of America, synthesise the STRUCTURAL MARGIN SHIFTS happening "
    "across technology and banking sectors. Specifically: "
    "(1) Compare gross margin trajectories — semiconductor vs cloud software vs banking NIM. "
    "(2) How is AI infrastructure CAPEX expanding in tech while compressing net interest margin "
    "in banking via higher funding costs? "
    "(3) Which sector shows stronger operating leverage entering 2025? "
    "Present a comparative margin table (tech vs banking) and your cross-sector thesis. "
    "Cite any contradictions between sectors and resolve them."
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
    print("CHALLENGE 7 RE-RUN: Cross-Sector Structural Margin Shift Synthesis")
    print(f"Query  : {QUERY[:80]}...")
    print(f"Started: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70 + "\n")

    final_state = app.invoke(INITIAL_STATE)

    report     = final_state.get("final_report") or final_state.get("draft_report", "")
    errors     = final_state.get("errors", [])
    tool_calls = final_state.get("tool_calls", [])

    output_lines = [
        "# Challenge 7: Cross-Sector Structural Margin Shift Synthesis",
        "",
        f"> **Query:** {QUERY}",
        ">",
        "> **Spec requirement (Memory Integration):** Agent must retrieve prior research",
        "> from long-term vector DB memory (tech + banking analyses), synthesise structural",
        "> margin shifts across both sectors, resolve contradictions, and present a",
        "> comparative cross-sector thesis with a margin table.",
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
        f"- **Memory context hits:** {len(final_state.get('memory_context', []))}",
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

    out = PROJECT_ROOT / "results" / "challenge_7.md"
    out.write_text("\n".join(output_lines), encoding="utf-8")

    print(f"\nReport saved -> {out}")
    print(f"   Tool calls  : {len(tool_calls)}")
    print(f"   Errors      : {len(errors)}")
    print(f"   Memory hits : {len(final_state.get('memory_context', []))}")
    print(f"   Report chars: {len(report):,}")
    return out


if __name__ == "__main__":
    main()
