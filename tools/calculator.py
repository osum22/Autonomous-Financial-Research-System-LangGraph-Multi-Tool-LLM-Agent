from typing import Dict, Any, List
from tools.tool_registry import tool_registry


def calculation_engine(calculation_type: str, inputs: Dict[str, Any], **kwargs) -> Dict[str, Any]:
    """
    Performs standard financial analysis models (DCF, growth rates, margins, or ratio calculations).
    """
    calc_type = calculation_type.lower()
    try:
        if calc_type == "dcf":
            # 1. Discounted Cash Flow valuation
            fcf = float(inputs.get("free_cash_flow", inputs.get("fcf", 100.0)))
            wacc = float(inputs.get("discount_rate", inputs.get("wacc", 0.08)))
            growth = float(inputs.get("growth_rate", 0.05))
            terminal_growth = float(inputs.get("terminal_growth_rate", 0.02))
            shares = float(inputs.get("shares_outstanding", 1.0))
            net_debt = float(inputs.get("net_debt", 0.0))

            # Project cash flows for next 5 years
            projected_fcfs = []
            pv_fcfs = []
            current_fcf = fcf
            for year in range(1, 6):
                current_fcf = current_fcf * (1 + growth)
                projected_fcfs.append(current_fcf)
                pv = current_fcf / ((1 + wacc) ** year)
                pv_fcfs.append(pv)

            # Gordon Growth Model for Terminal Value
            terminal_value = (projected_fcfs[-1] * (1 + terminal_growth)) / (wacc - terminal_growth)
            pv_terminal_value = terminal_value / ((1 + wacc) ** 5)

            enterprise_value = sum(pv_fcfs) + pv_terminal_value
            equity_value = enterprise_value - net_debt
            per_share_value = equity_value / shares if shares > 0 else equity_value

            return {
                "calculation_type": "dcf",
                "inputs": inputs,
                "projected_fcfs": projected_fcfs,
                "pv_fcfs": pv_fcfs,
                "terminal_value": terminal_value,
                "pv_terminal_value": pv_terminal_value,
                "enterprise_value": enterprise_value,
                "equity_value": equity_value,
                "estimated_per_share_value": per_share_value
            }

        elif calc_type == "ratios":
            # 2. Key Financial Ratios
            rev = float(inputs.get("revenue", 1.0))
            net_inc = float(inputs.get("net_income", 0.0))
            op_inc = float(inputs.get("operating_income", 0.0))
            assets = float(inputs.get("total_assets", 1.0))
            liab = float(inputs.get("total_liabilities", 0.0))
            equity = float(inputs.get("equity", assets - liab or 1.0))
            cur_assets = float(inputs.get("current_assets", 1.0))
            cur_liab = float(inputs.get("current_liabilities", 1.0))

            ratios = {
                "operating_margin": op_inc / rev if rev > 0 else 0.0,
                "net_margin": net_inc / rev if rev > 0 else 0.0,
                "return_on_equity_roe": net_inc / equity if equity > 0 else 0.0,
                "return_on_assets_roa": net_inc / assets if assets > 0 else 0.0,
                "current_ratio": cur_assets / cur_liab if cur_liab > 0 else 0.0,
                "debt_to_equity": liab / equity if equity > 0 else 0.0
            }
            return {
                "calculation_type": "ratios",
                "inputs": inputs,
                "ratios": ratios
            }

        elif calc_type == "growth_rate":
            # 3. Growth rate & CAGR
            values = inputs.get("historical_values", [])
            # Convert values to float list
            values = [float(v) for v in values if v is not None]

            if len(values) < 2:
                return {
                    "error": "At least 2 historical values are required to compute growth rate."
                }

            # YoY growth list
            yoy_growth = []
            for i in range(1, len(values)):
                prev = values[i-1]
                curr = values[i]
                growth = (curr - prev) / prev if prev != 0 else 0.0
                yoy_growth.append(growth)

            # CAGR calculation
            cagr = (values[-1] / values[0]) ** (1 / (len(values) - 1)) - 1 if values[0] > 0 and values[-1] > 0 else 0.0

            return {
                "calculation_type": "growth_rate",
                "inputs": inputs,
                "yoy_growth_rates": yoy_growth,
                "cagr": cagr
            }

        else:
            return {
                "error": f"Unsupported calculation type '{calculation_type}'. Use 'dcf', 'ratios', or 'growth_rate'."
            }

    except Exception as e:
        return {
            "error": f"Calculation failed: {e}"
        }


# Register the tool in the central registry
tool_registry.register_tool("calculation_engine", calculation_engine)
