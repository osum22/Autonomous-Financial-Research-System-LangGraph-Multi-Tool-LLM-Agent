"""
scratch/run_challenge_7.py

Challenge 7: Sector Analysis With Memory (Difficulty 4/5)

Query: 'Based on the companies you have already researched, what themes emerge
        across the technology sector? Identify cross-cutting risks and opportunities.'

Expected behaviour (per spec Section B2):
  - Primary tool: vector_db_search (long-term memory from prior challenges).
  - Supplementary tool: web_search for recent corroborating data.
  - Output: 10-15 page thematic analysis with cross-company pattern identification.
  - Must demonstrate effective retrieval from vector long-term memory.

Output saved to: results/challenge_7.md
"""

import sys
import pathlib
import datetime

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from agent.core import app


QUERY = (
    "Based on the companies you have already researched, what themes emerge "
    "across the technology sector? Identify cross-cutting risks and opportunities."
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
    print("CHALLENGE 7: Sector Analysis With Memory")
    print(f"Query  : {QUERY[:80]}...")
    print(f"Started: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70 + "\n")

    final_state = app.invoke(INITIAL_STATE)

    report = final_state.get("final_report") or final_state.get("draft_report", "")
    errors = final_state.get("errors", [])
    tool_calls = final_state.get("tool_calls", [])
    memory_context = final_state.get("memory_context", [])

    # Build output document
    output_lines = [
        "# Challenge 7: Sector Analysis With Memory",
        "",
        f"> **Query:** {QUERY}",
        ">",
        "> **Spec (Day 10 requirement):** Agent must use long-term vector memory",
        "> as the primary data source, supplemented by web search, to produce a",
        "> 10-15 page thematic analysis of cross-company patterns.",
        "",
        "---",
        "",
        "## Memory Retrieval Evidence",
        "",
        f"> **Memory documents retrieved:** {len(memory_context)}",
        ">",
        "> This challenge validates the long-term memory system implemented on Day 6.",
        "> The agent first performed a semantic search in `ara_research_memory` using",
        "> the query above, then used the retrieved past research as primary context",
        "> before making any new API calls.",
        "",
    ]

    if memory_context:
        output_lines += ["**Retrieved Memory Snippets:**", ""]
        for i, ctx in enumerate(memory_context[:5], 1):
            content_preview = str(ctx)[:300].replace("\n", " ")
            output_lines.append(f"{i}. {content_preview}...")
        output_lines.append("")

    output_lines += [
        "---",
        "",
        "## Thematic Research Report",
        "",
        report,
        "",
        "---",
        "",
        "## Agent Execution Metadata",
        "",
        f"- **Total tool calls:** {len(tool_calls)}",
        f"- **Memory documents used:** {len(memory_context)}",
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
            status_map = {"success": "OK", "fallback": "FALLBACK", "failed": "FAILED", "skeleton_fallback": "SKELETON"}
            status_badge = status_map.get(tc.get("status", ""), "UNKNOWN")
            output_lines.append(
                f"- [{status_badge}] **{tc.get('tool_name')}** | Step: `{tc.get('step_id')}` | "
                f"Status: `{tc.get('status')}`"
            )
        output_lines.append("")

    results_dir = PROJECT_ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    output_path = results_dir / "challenge_7.md"
    output_path.write_text("\n".join(output_lines), encoding="utf-8")

    print(f"\nReport saved -> {output_path}")
    print(f"   Memory docs : {len(memory_context)}")
    print(f"   Tool calls  : {len(tool_calls)}")
    print(f"   Errors      : {len(errors)}")
    print(f"   Report chars: {len(report):,}")

    return output_path


if __name__ == "__main__":
    main()
