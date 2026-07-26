from typing import Dict, Any, List, Optional
import datetime


class ConflictResolver:
    """
    Programmatic conflict resolver that weights financial facts based on the
    ARA-1 Source Reliability Hierarchy and temporal differences.
    
    Tiers:
      Tier 1: SEC Filings (Weight: 1.0)
      Tier 2: Financial Data APIs (Weight: 0.8)
      Tier 3: Earnings call transcripts (Weight: 0.6)
      Tier 4: Major news outlets (Weight: 0.4)
      Tier 5: Social media / Forums (Weight: 0.1)
    """

    TIERS = {
        "sec": 1.0,
        "api": 0.8,
        "transcript": 0.6,
        "news": 0.4,
        "social": 0.1
    }

    def get_source_tier(self, source: str) -> str:
        """Determines the trust tier of a source based on its name/path."""
        src_lower = source.lower()
        if "sec" in src_lower or "10-k" in src_lower or "10-q" in src_lower or "edgar" in src_lower:
            return "sec"
        elif "yfinance" in src_lower or "financial_data" in src_lower or "api" in src_lower:
            return "api"
        elif "transcript" in src_lower or "earnings_call" in src_lower:
            return "transcript"
        elif "twitter" in src_lower or "reddit" in src_lower or "social" in src_lower or "forum" in src_lower:
            return "social"
        else:
            return "news"  # default to news/web search

    def get_source_weight(self, source: str) -> float:
        """Returns the numeric weight of a source."""
        tier = self.get_source_tier(source)
        return self.TIERS.get(tier, 0.4)

    def resolve_numerical_conflict(
        self,
        metric_name: str,
        data_points: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Resolves a set of contradictory data points for a single metric.
        Each data point in data_points should look like:
          {
             "value": float,
             "source": str,
             "date": str (YYYY-MM-DD or similar),
             "period": str (e.g. "Q2 2026", "2025")
          }
        """
        if not data_points:
            return {}

        # 1. Check for temporal differences (periods/dates)
        # Group by period. If periods differ, it's not a conflict but a trend.
        by_period = {}
        for dp in data_points:
            period = dp.get("period", "unknown")
            by_period.setdefault(period, []).append(dp)

        resolved_by_period = {}
        conflicts = []

        for period, points in by_period.items():
            if len(points) == 1:
                resolved_by_period[period] = {
                    "value": points[0]["value"],
                    "source": points[0]["source"],
                    "confidence": self.get_source_weight(points[0]["source"]),
                    "status": "single_source"
                }
                continue

            # We have a conflict inside this period!
            # Sort by weight (highest reliability tier first)
            points_sorted = sorted(
                points,
                key=lambda x: self.get_source_weight(x.get("source", "")),
                reverse=True
            )

            highest_weight = self.get_source_weight(points_sorted[0]["source"])
            second_weight = self.get_source_weight(points_sorted[1]["source"])

            if highest_weight > second_weight:
                # Clear winner based on reliability hierarchy
                winner = points_sorted[0]
                resolved_by_period[period] = {
                    "value": winner["value"],
                    "source": winner["source"],
                    "confidence": highest_weight,
                    "status": f"resolved_by_tier (Tier {self.get_source_tier(winner['source'])} > Tier {self.get_source_tier(points_sorted[1]['source'])})"
                }
                conflicts.append({
                    "metric": metric_name,
                    "period": period,
                    "resolved_value": winner["value"],
                    "rejected_value": points_sorted[1]["value"],
                    "reason": f"Sourced from higher tier: {winner['source']} over {points_sorted[1]['source']}"
                })
            else:
                # Tiers are equal! Sort by date (newest first)
                points_by_date = sorted(
                    points_sorted,
                    key=lambda x: x.get("date", ""),
                    reverse=True
                )
                winner = points_by_date[0]
                resolved_by_period[period] = {
                    "value": winner["value"],
                    "source": winner["source"],
                    "confidence": highest_weight,
                    "status": "resolved_by_date (newer info)"
                }
                conflicts.append({
                    "metric": metric_name,
                    "period": period,
                    "resolved_value": winner["value"],
                    "rejected_value": points_by_date[1]["value"],
                    "reason": "Newer reporting date chosen for equal source tiers."
                })

        return {
            "metric": metric_name,
            "resolved_periods": resolved_by_period,
            "conflicts_detected": conflicts
        }
