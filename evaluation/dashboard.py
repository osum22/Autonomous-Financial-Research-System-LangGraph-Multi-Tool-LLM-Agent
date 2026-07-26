"""
evaluation/dashboard.py

Autonomous Financial Research System Evaluation Framework — Premium HTML Dashboard Generator
=============================================================
Reads evaluation JSON results from evaluation/results/ and generates
an interactive, self-contained HTML dashboard at:
    evaluation/results/dashboard.html

The dashboard features:
  • Dark mode glassmorphism design
  • Radar chart for per-challenge category scores
  • Horizontal bar chart for overall scores
  • Expandable per-metric score cards
  • Responsive grid layout

Usage:
    python -m evaluation.dashboard            # generate + open in browser
    from evaluation.dashboard import build_and_open
    build_and_open()
"""

from __future__ import annotations

import json
import webbrowser
from pathlib import Path
from typing import Any

RESULTS_DIR = Path("evaluation/results")
DASHBOARD_PATH = RESULTS_DIR / "dashboard.html"


# ---------------------------------------------------------------------------
# Data Loading
# ---------------------------------------------------------------------------

def _load_summary() -> list[dict]:
    p = RESULTS_DIR / "evaluation_summary.json"
    if not p.exists():
        return []
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return []


def _load_challenge_detail(challenge_id: int) -> dict | None:
    p = RESULTS_DIR / f"challenge_{challenge_id:02d}_eval.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


# ---------------------------------------------------------------------------
# HTML Template
# ---------------------------------------------------------------------------

def _build_html(summary: list[dict], details: list[dict]) -> str:
    """Generates the full self-contained HTML page."""

    # ── Embedded data ──────────────────────────────────────────────────────
    summary_json   = json.dumps(summary, indent=2)
    details_json   = json.dumps(details, indent=2)

    challenge_labels = json.dumps([f"C{r['challenge_id']}: {r['challenge_name'][:28]}..." 
                                    if len(r['challenge_name']) > 28 
                                    else f"C{r['challenge_id']}: {r['challenge_name']}"
                                    for r in summary])
    overall_scores = json.dumps([r["overall_quality_score"] for r in summary])

    category_keys = [
        "intent_alignment_avg",
        "retrieval_evidence_avg",
        "content_rigor_avg",
        "structure_presentation_avg",
        "edge_cases_avg",
        "performance_avg",
    ]
    category_labels = json.dumps([
        "Intent Alignment",
        "Retrieval & Evidence",
        "Content Rigor",
        "Structure",
        "Edge Cases",
        "Performance",
    ])

    # Build per-challenge category datasets for bar chart
    radar_datasets = []
    colors = [
        "rgba(99, 179, 237, 0.8)",   # blue
        "rgba(104, 211, 145, 0.8)",  # green
        "rgba(252, 176, 64, 0.8)",   # amber
        "rgba(245, 101, 101, 0.8)",  # red
        "rgba(183, 148, 246, 0.8)",  # purple
        "rgba(237, 137, 54, 0.8)",   # orange
    ]
    for i, row in enumerate(summary):
        cat_avgs = row.get("category_averages", {})
        radar_datasets.append({
            "label":           row["challenge_name"][:20],
            "data":            [round(cat_avgs.get(k, 0), 3) for k in category_keys],
            "backgroundColor": colors[i % len(colors)].replace("0.8", "0.15"),
            "borderColor":     colors[i % len(colors)],
            "pointBackgroundColor": colors[i % len(colors)],
            "borderWidth":     2,
            "pointRadius":     4,
        })

    radar_datasets_json = json.dumps(radar_datasets)
    avg_score = round(sum(r["overall_quality_score"] for r in summary) / len(summary), 3) if summary else 0

    # ── Detail Cards HTML ──────────────────────────────────────────────────
    def _metric_badge(score: float) -> str:
        if score >= 0.80:
            clr = "#68D391"
        elif score >= 0.65:
            clr = "#F6E05E"
        else:
            clr = "#FC8181"
        pct = int(score * 100)
        return f'<span class="metric-badge" style="background:linear-gradient(90deg,{clr}44 {pct}%,#ffffff0a {pct}%);color:{clr}">{score:.3f}</span>'

    detail_cards_html = ""
    for row in summary:
        cid    = row["challenge_id"]
        detail = next((d for d in details if d.get("challenge_id") == cid), None)
        if not detail:
            continue

        ev        = detail.get("evaluation", {})
        all_sc    = ev.get("all_scores", {})
        llm_sc    = ev.get("llm_scores", {})
        perf      = ev.get("performance", {})
        agg       = ev.get("aggregated", {})
        overall   = agg.get("overall_quality_score", 0)
        grade     = agg.get("letter_grade", "?")

        # Grade colour
        grade_clr = "#68D391" if overall >= 0.80 else "#F6E05E" if overall >= 0.65 else "#FC8181"

        # All 22 metric rows
        heuristic_groups = {
            "Structure & Presentation": ["markdown_validation", "required_sections", "tabular_presentation"],
            "Retrieval (heuristic)":    ["source_attribution_count", "citation_format"],
            "Edge Cases":               ["query_disambiguation", "assumption_listing", "graceful_degradation"],
            "Performance":              ["generation_time", "retrieval_latency", "token_efficiency", "plan_quality"],
        }
        llm_groups = {
            "Intent Alignment (LLM)":     ["intent_classification", "entity_extraction", "sub_task_decomposition"],
            "Retrieval (LLM)":            ["financial_data_coverage", "missing_evidence_flag"],
            "Content & Analytical Rigor": ["financial_reasoning", "numerical_correctness",
                                           "conflicting_source_synthesis", "hallucination_score",
                                           "depth_analysis", "synthesis_quality"],
        }

        def _rows(groups: dict, scores: dict, with_feedback: bool = False) -> str:
            html = ""
            for grp, keys in groups.items():
                html += f'<tr><td colspan="3" class="group-header">{grp}</td></tr>'
                for k in keys:
                    score = scores.get(k, 0)
                    if isinstance(score, dict):
                        score = score.get("score", 0)
                    fb = ""
                    if with_feedback and k in llm_sc:
                        fb = f'<div class="feedback-text">{llm_sc[k].get("feedback","")}</div>'
                    html += f'<tr><td class="metric-name">{k.replace("_"," ").title()}</td><td>{_metric_badge(float(score))}</td><td>{fb}</td></tr>'
            return html

        metric_rows = _rows(heuristic_groups, all_sc) + _rows(llm_groups, all_sc, with_feedback=True)

        detail_cards_html += f"""
        <div class="challenge-card" id="card-{cid}">
          <div class="card-header" onclick="toggleCard({cid})">
            <div class="card-title-row">
              <span class="card-id">C{cid:02d}</span>
              <span class="card-name">{row['challenge_name']}</span>
              <span class="card-grade" style="color:{grade_clr}">{grade}</span>
              <span class="card-score" style="color:{grade_clr}">{overall:.3f}</span>
            </div>
            <div class="card-category-pills">
              {"".join(f'<span class="pill">{k.replace("_avg","").replace("_"," ").title()}: {v:.2f}</span>' for k,v in agg.items() if k.endswith("_avg"))}
            </div>
            <div class="toggle-icon" id="icon-{cid}">▼</div>
          </div>
          <div class="card-body" id="body-{cid}" style="display:none">
            <div class="query-block">
              <strong>Query:</strong> {detail.get('query','N/A')}
            </div>
            <div class="perf-grid">
              <div class="perf-item"><div class="perf-val">{perf.get('word_count',0):,}</div><div class="perf-label">Words</div></div>
              <div class="perf-item"><div class="perf-val">{perf.get('token_estimate',0):,}</div><div class="perf-label">~Tokens</div></div>
              <div class="perf-item"><div class="perf-val">{perf.get('generation_time_sec',0):.1f}s</div><div class="perf-label">Gen Time</div></div>
              <div class="perf-item"><div class="perf-val">{perf.get('retrieval_latency_sec',0):.1f}s</div><div class="perf-label">Retrieval</div></div>
              <div class="perf-item"><div class="perf-val">{perf.get('tool_call_count',0)}</div><div class="perf-label">Tool Calls</div></div>
              <div class="perf-item"><div class="perf-val">{ev.get('eval_latency_sec',0):.1f}s</div><div class="perf-label">Eval Time</div></div>
            </div>
            <table class="metric-table">
              <thead><tr><th>Metric</th><th>Score</th><th>Feedback</th></tr></thead>
              <tbody>{metric_rows}</tbody>
            </table>
          </div>
        </div>
        """

    # ── Full HTML ──────────────────────────────────────────────────────────
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>Autonomous Financial Research System Evaluation Dashboard — Autonomous Financial Research System</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js"></script>
<link rel="preconnect" href="https://fonts.googleapis.com"/>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet"/>
<style>
  :root {{
    --bg-0:        #0d1117;
    --bg-1:        #161b22;
    --bg-2:        #21262d;
    --bg-3:        #2d333b;
    --accent-blue: #58a6ff;
    --accent-green:#3fb950;
    --accent-amber:#e3b341;
    --accent-red:  #f85149;
    --text-primary:#e6edf3;
    --text-muted:  #8b949e;
    --border:      rgba(240,246,252,0.1);
    --radius:      12px;
    --glass-bg:    rgba(22,27,34,0.85);
    --glass-border:rgba(255,255,255,0.06);
    --shadow:      0 8px 32px rgba(0,0,0,0.5);
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: var(--bg-0);
    color: var(--text-primary);
    font-family: 'Inter', sans-serif;
    min-height: 100vh;
    background-image: radial-gradient(ellipse at 20% 0%, rgba(88,166,255,0.07) 0%, transparent 60%),
                      radial-gradient(ellipse at 80% 100%, rgba(63,185,80,0.06) 0%, transparent 50%);
  }}

  /* ── Header ── */
  .header {{
    background: var(--glass-bg);
    backdrop-filter: blur(20px);
    border-bottom: 1px solid var(--glass-border);
    padding: 20px 40px;
    position: sticky;
    top: 0;
    z-index: 100;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }}
  .header-title {{ font-size: 1.25rem; font-weight: 700; letter-spacing: -0.02em; }}
  .header-title span {{ color: var(--accent-blue); }}
  .header-meta {{ font-size: 0.8rem; color: var(--text-muted); font-family: 'JetBrains Mono', monospace; }}

  /* ── Main layout ── */
  .main {{ max-width: 1400px; margin: 0 auto; padding: 32px 24px; }}

  /* ── Hero Metrics ── */
  .hero-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
    gap: 16px;
    margin-bottom: 32px;
  }}
  .hero-card {{
    background: var(--glass-bg);
    border: 1px solid var(--glass-border);
    border-radius: var(--radius);
    padding: 20px;
    text-align: center;
    backdrop-filter: blur(12px);
    box-shadow: var(--shadow);
    transition: transform 0.2s, border-color 0.2s;
  }}
  .hero-card:hover {{ transform: translateY(-3px); border-color: var(--accent-blue); }}
  .hero-val {{ font-size: 2rem; font-weight: 700; font-family: 'JetBrains Mono', monospace; }}
  .hero-label {{ font-size: 0.75rem; color: var(--text-muted); margin-top: 4px; text-transform: uppercase; letter-spacing: 0.05em; }}

  /* ── Charts ── */
  .charts-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 20px;
    margin-bottom: 32px;
  }}
  @media (max-width: 900px) {{ .charts-grid {{ grid-template-columns: 1fr; }} }}
  .chart-card {{
    background: var(--glass-bg);
    border: 1px solid var(--glass-border);
    border-radius: var(--radius);
    padding: 24px;
    backdrop-filter: blur(12px);
    box-shadow: var(--shadow);
  }}
  .chart-title {{ font-size: 0.9rem; font-weight: 600; color: var(--text-muted); margin-bottom: 16px; text-transform: uppercase; letter-spacing: 0.06em; }}
  .chart-canvas {{ position: relative; height: 300px; }}

  /* ── Section heading ── */
  .section-title {{
    font-size: 1rem;
    font-weight: 600;
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-bottom: 16px;
    display: flex;
    align-items: center;
    gap: 10px;
  }}
  .section-title::after {{
    content: '';
    flex: 1;
    height: 1px;
    background: var(--border);
  }}

  /* ── Challenge Cards ── */
  .challenge-card {{
    background: var(--glass-bg);
    border: 1px solid var(--glass-border);
    border-radius: var(--radius);
    margin-bottom: 12px;
    backdrop-filter: blur(12px);
    box-shadow: var(--shadow);
    overflow: hidden;
    transition: border-color 0.2s;
  }}
  .challenge-card:hover {{ border-color: rgba(88,166,255,0.3); }}
  .card-header {{
    padding: 18px 24px;
    cursor: pointer;
    user-select: none;
    position: relative;
    transition: background 0.15s;
  }}
  .card-header:hover {{ background: rgba(255,255,255,0.03); }}
  .card-title-row {{
    display: flex;
    align-items: center;
    gap: 14px;
    margin-bottom: 8px;
  }}
  .card-id {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.75rem;
    background: var(--bg-3);
    padding: 3px 8px;
    border-radius: 6px;
    color: var(--accent-blue);
    font-weight: 500;
  }}
  .card-name {{ font-weight: 600; font-size: 0.95rem; flex: 1; }}
  .card-grade {{ font-family: 'JetBrains Mono', monospace; font-size: 1.1rem; font-weight: 700; }}
  .card-score {{ font-family: 'JetBrains Mono', monospace; font-size: 0.9rem; font-weight: 500; }}
  .card-category-pills {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .pill {{
    font-size: 0.7rem;
    background: var(--bg-3);
    border-radius: 20px;
    padding: 3px 10px;
    color: var(--text-muted);
    font-family: 'JetBrains Mono', monospace;
  }}
  .toggle-icon {{ position: absolute; right: 20px; top: 20px; color: var(--text-muted); transition: transform 0.3s; }}

  /* ── Card Body ── */
  .card-body {{ padding: 0 24px 24px; border-top: 1px solid var(--border); }}
  .query-block {{
    margin: 16px 0;
    padding: 12px 16px;
    background: var(--bg-2);
    border-left: 3px solid var(--accent-blue);
    border-radius: 0 8px 8px 0;
    font-size: 0.85rem;
    color: var(--text-muted);
    line-height: 1.5;
  }}
  .perf-grid {{
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 8px;
    margin-bottom: 20px;
  }}
  @media (max-width: 700px) {{ .perf-grid {{ grid-template-columns: repeat(3, 1fr); }} }}
  .perf-item {{
    background: var(--bg-2);
    border-radius: 8px;
    padding: 10px;
    text-align: center;
  }}
  .perf-val {{ font-family: 'JetBrains Mono', monospace; font-size: 0.9rem; font-weight: 600; color: var(--accent-blue); }}
  .perf-label {{ font-size: 0.65rem; color: var(--text-muted); text-transform: uppercase; margin-top: 2px; }}

  /* ── Metric Table ── */
  .metric-table {{ width: 100%; border-collapse: collapse; font-size: 0.82rem; }}
  .metric-table th {{ padding: 8px 12px; background: var(--bg-2); color: var(--text-muted); text-align: left; font-weight: 500; text-transform: uppercase; font-size: 0.7rem; letter-spacing: 0.05em; }}
  .metric-table td {{ padding: 7px 12px; border-bottom: 1px solid var(--border); vertical-align: top; }}
  .group-header {{ background: var(--bg-3); color: var(--accent-blue); font-weight: 600; font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.06em; padding: 6px 12px; }}
  .metric-name {{ color: var(--text-primary); font-weight: 500; white-space: nowrap; }}
  .metric-badge {{
    display: inline-block;
    padding: 2px 10px;
    border-radius: 20px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.78rem;
    font-weight: 600;
  }}
  .feedback-text {{ font-size: 0.75rem; color: var(--text-muted); line-height: 1.4; }}

  /* ── Footer ── */
  .footer {{
    text-align: center;
    padding: 32px;
    color: var(--text-muted);
    font-size: 0.75rem;
    border-top: 1px solid var(--border);
    margin-top: 48px;
  }}
  .footer span {{ color: var(--accent-blue); }}
</style>
</head>
<body>

<!-- Header -->
<div class="header">
  <div class="header-title">Autonomous Financial Research System <span>Evaluation Dashboard</span></div>
  <div class="header-meta">Autonomous Financial Research System · Autonomous Financial Research Agent · Day 11</div>
</div>

<div class="main">

  <!-- Hero Metrics -->
  <div class="hero-grid">
    <div class="hero-card">
      <div class="hero-val" style="color:var(--accent-blue)">{len(summary)}</div>
      <div class="hero-label">Challenges Scored</div>
    </div>
    <div class="hero-card">
      <div class="hero-val" id="avg-score" style="color:var(--accent-green)">{avg_score:.3f}</div>
      <div class="hero-label">Avg Quality Score</div>
    </div>
    <div class="hero-card">
      <div class="hero-val" style="color:var(--accent-amber)">22</div>
      <div class="hero-label">Quality Metrics</div>
    </div>
    <div class="hero-card">
      <div class="hero-val" style="color:var(--accent-blue)">6</div>
      <div class="hero-label">Metric Categories</div>
    </div>
    <div class="hero-card">
      <div class="hero-val" style="color:var(--accent-green)">{max((r['overall_quality_score'] for r in summary), default=0):.3f}</div>
      <div class="hero-label">Best Score</div>
    </div>
    <div class="hero-card">
      <div class="hero-val" style="color:var(--accent-red)">{min((r['overall_quality_score'] for r in summary), default=0):.3f}</div>
      <div class="hero-label">Lowest Score</div>
    </div>
  </div>

  <!-- Charts -->
  <div class="charts-grid">
    <div class="chart-card">
      <div class="chart-title">Overall Quality Scores — All Challenges</div>
      <div class="chart-canvas"><canvas id="barChart"></canvas></div>
    </div>
    <div class="chart-card">
      <div class="chart-title">Category Radar — All Challenges</div>
      <div class="chart-canvas"><canvas id="radarChart"></canvas></div>
    </div>
  </div>

  <!-- Per-Challenge Cards -->
  <div class="section-title">Challenge Evaluations</div>
  <div id="challenge-list">
    {detail_cards_html if detail_cards_html else '<p style="color:var(--text-muted);padding:20px">No evaluations found. Run <code>python -m evaluation.run_eval --all</code> first.</p>'}
  </div>

</div>

<!-- Footer -->
<div class="footer">
  Generated by <span>Autonomous Financial Research System Evaluation Framework</span> · Day 11 · Autonomous Financial Research System
</div>

<script>
// ─── Embedded data ───────────────────────────────────────────────────────────
const summary        = {summary_json};
const challengeLabels = {challenge_labels};
const overallScores  = {overall_scores};
const categoryLabels = {category_labels};
const radarDatasets  = {radar_datasets_json};

// ─── Colour helper ───────────────────────────────────────────────────────────
function scoreColor(v) {{
  if (v >= 0.80) return '#3fb950';
  if (v >= 0.65) return '#e3b341';
  return '#f85149';
}}

// ─── Bar Chart ───────────────────────────────────────────────────────────────
const barCtx = document.getElementById('barChart').getContext('2d');
new Chart(barCtx, {{
  type: 'bar',
  data: {{
    labels: challengeLabels,
    datasets: [{{
      label: 'Overall Quality Score',
      data: overallScores,
      backgroundColor: overallScores.map(v => scoreColor(v) + '99'),
      borderColor:     overallScores.map(v => scoreColor(v)),
      borderWidth: 2,
      borderRadius: 6,
    }}]
  }},
  options: {{
    responsive: true,
    maintainAspectRatio: false,
    indexAxis: 'y',
    plugins: {{
      legend: {{ display: false }},
      tooltip: {{
        callbacks: {{
          label: ctx => ' Score: ' + ctx.raw.toFixed(3)
        }}
      }}
    }},
    scales: {{
      x: {{
        min: 0, max: 1,
        grid: {{ color: 'rgba(255,255,255,0.05)' }},
        ticks: {{ color: '#8b949e', callback: v => v.toFixed(1) }}
      }},
      y: {{
        grid: {{ display: false }},
        ticks: {{ color: '#e6edf3', font: {{ size: 11 }} }}
      }}
    }}
  }}
}});

// ─── Radar Chart ─────────────────────────────────────────────────────────────
const radarCtx = document.getElementById('radarChart').getContext('2d');
new Chart(radarCtx, {{
  type: 'radar',
  data: {{
    labels: categoryLabels,
    datasets: radarDatasets,
  }},
  options: {{
    responsive: true,
    maintainAspectRatio: false,
    plugins: {{
      legend: {{
        position: 'bottom',
        labels: {{ color: '#8b949e', font: {{ size: 10 }}, boxWidth: 12 }}
      }}
    }},
    scales: {{
      r: {{
        min: 0, max: 1,
        ticks: {{ stepSize: 0.2, color: '#8b949e', font: {{ size: 9 }}, backdropColor: 'transparent' }},
        grid:  {{ color: 'rgba(255,255,255,0.07)' }},
        angleLines: {{ color: 'rgba(255,255,255,0.07)' }},
        pointLabels: {{ color: '#e6edf3', font: {{ size: 10 }} }}
      }}
    }}
  }}
}});

// ─── Accordion Toggle ────────────────────────────────────────────────────────
function toggleCard(cid) {{
  const body = document.getElementById('body-' + cid);
  const icon = document.getElementById('icon-' + cid);
  if (body.style.display === 'none') {{
    body.style.display = 'block';
    icon.style.transform = 'rotate(180deg)';
  }} else {{
    body.style.display = 'none';
    icon.style.transform = 'rotate(0deg)';
  }}
}}
</script>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Build & Open
# ---------------------------------------------------------------------------

def build_and_open(open_browser: bool = True) -> Path:
    """
    Loads evaluation results, generates the HTML dashboard, and (optionally)
    opens it in the system default browser.
    Returns the path to the generated dashboard.
    """
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    summary = _load_summary()
    if not summary:
        print("[Dashboard] No evaluation_summary.json found. "
              "Run 'python -m evaluation.run_eval --all' first.")
        return DASHBOARD_PATH

    details = []
    for row in summary:
        cid = row["challenge_id"]
        d   = _load_challenge_detail(cid)
        if d:
            details.append(d)

    html = _build_html(summary, details)
    DASHBOARD_PATH.write_text(html, encoding="utf-8")
    print(f"[Dashboard] Generated: {DASHBOARD_PATH.resolve()}")

    if open_browser:
        webbrowser.open(DASHBOARD_PATH.resolve().as_uri())
        print("[Dashboard] Opened in default browser.")

    return DASHBOARD_PATH


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    build_and_open()
