from typing import Dict, Any, List
import yfinance as yf
import pandas as pd
from tools.tool_registry import tool_registry


def financial_data_api(ticker: Any, statement_type: str, period: str, years: int = 3, **kwargs) -> Dict[str, Any]:
    """
    Retrieves structured financial statements (income, balance, cashflow) for a company or list of companies.
    Uses yfinance to extract clean statements.
    """
    from typing import Any
    if isinstance(ticker, list):
        results = {}
        for tk in ticker:
            if not isinstance(tk, str):
                continue
            try:
                res = financial_data_api(ticker=tk, statement_type=statement_type, period=period, years=years, **kwargs)
                if "error" not in res:
                    results[tk] = res.get("data", {})
                else:
                    results[tk] = {"error": res["error"]}
            except Exception as e:
                results[tk] = {"error": str(e)}
        return {
            "ticker": ticker,
            "statement_type": statement_type,
            "period": period,
            "data": results
        }

    stock = yf.Ticker(str(ticker))

    s_type = statement_type.lower()
    if "income" in s_type or "revenue" in s_type or "profit" in s_type:
        normalized_type = "income"
    elif "balance" in s_type:
        normalized_type = "balance"
    elif "cash" in s_type:
        normalized_type = "cashflow"
    else:
        normalized_type = s_type

    if normalized_type == "income":
        df = stock.quarterly_financials if period.lower() == "quarterly" else stock.financials
    elif normalized_type == "balance":
        df = stock.quarterly_balance_sheet if period.lower() == "quarterly" else stock.balance_sheet
    elif normalized_type == "cashflow":
        df = stock.quarterly_cashflow if period.lower() == "quarterly" else stock.cashflow
    else:
        raise ValueError(f"Unknown statement type '{statement_type}' (normalized as '{normalized_type}'). Must be income, balance, or cashflow.")

    if df is None or df.empty:
        return {
            "ticker": ticker,
            "statement_type": statement_type,
            "data": {},
            "error": "No financial statements returned from data provider."
        }

    # Limit to requested number of columns (years/quarters)
    df = df.iloc[:, :years]

    # Convert DataFrame to dictionary with string dates as keys
    data_dict = {}
    for col in df.columns:
        date_str = str(col.date()) if hasattr(col, "date") else str(col)
        # Replace NaN values with 0.0 and convert everything to native float types
        cleaned_col = df[col].fillna(0.0).to_dict()
        data_dict[date_str] = {
            str(k): float(v) if isinstance(v, (int, float)) else v for k, v in cleaned_col.items()
        }

    return {
        "ticker": ticker,
        "statement_type": statement_type,
        "period": period,
        "data": data_dict
    }


# Register the tool in the central registry
tool_registry.register_tool("financial_data_api", financial_data_api)
