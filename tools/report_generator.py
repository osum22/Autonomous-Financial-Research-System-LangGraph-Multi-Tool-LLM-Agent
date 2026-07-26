import datetime
from typing import Dict, Any, List
from tools.tool_registry import tool_registry


def report_generator(template: str, sections: Dict[str, str], sources: List[str] = None, **kwargs) -> str:
    """
    Assembles gathered facts and analysis into a highly structured, professionally formatted research report.
    """
    lines = []
    lines.append(f"# FINANCIAL RESEARCH — INVESTMENT BRIEF ({template.upper()})")
    lines.append(f"**Date:** {datetime.date.today().isoformat()} | **Author:** Autonomous Financial Research Agent\n")
    lines.append("---")

    for title, content in sections.items():
        lines.append(f"\n## {title}\n")
        lines.append(content)

    if sources:
        lines.append("\n---\n## Sources & Citations\n")
        for i, src in enumerate(sources):
            lines.append(f"[{i+1}] {src}")

    return "\n".join(lines)


# Register the tool in the central registry
tool_registry.register_tool("report_generator", report_generator)
