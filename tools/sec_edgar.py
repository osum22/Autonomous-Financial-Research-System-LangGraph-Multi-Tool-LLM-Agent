import requests
from typing import Dict, Any, Optional
from tools.tool_registry import tool_registry

# Global CIK Cache to avoid redundant network lookup
_CIK_CACHE = {}


def get_cik_by_ticker(ticker: str) -> Optional[int]:
    """Retrieves the CIK number for a ticker from SEC company tickers directory."""
    ticker_upper = ticker.upper()
    if ticker_upper in _CIK_CACHE:
        return _CIK_CACHE[ticker_upper]

    headers = {"User-Agent": "Autonomous-Financial-Research-System/1.0 research@autonomousfinancial.dev"}
    try:
        url = "https://www.sec.gov/files/company_tickers.json"
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        data = response.json()
        for item in data.values():
            if item["ticker"] == ticker_upper:
                cik = item["cik_str"]
                _CIK_CACHE[ticker_upper] = cik
                return cik
    except Exception as e:
        print(f"Error fetching CIK mapping: {e}")
    return None


def sec_filing_search(ticker: Any, filing_type: str = "10-K", year: Optional[int] = None, **kwargs) -> Dict[str, Any]:
    """
    Retrieves filing metadata and a URL link for SEC filings (10-K, 10-Q, 8-K, DEF 14A) for a company or list of companies.
    """
    from typing import Any
    if isinstance(ticker, list):
        results = {}
        for tk in ticker:
            if not isinstance(tk, str):
                continue
            try:
                res = sec_filing_search(ticker=tk, filing_type=filing_type, year=year, **kwargs)
                results[tk] = res
            except Exception as e:
                results[tk] = {"error": str(e)}
        return {
            "ticker": ticker,
            "filings": results
        }

    ticker_str = str(ticker)
    cik = get_cik_by_ticker(ticker_str)
    if not cik:
        return {"error": f"CIK not found for ticker '{ticker_str}'"}

    cik_padded = str(cik).zfill(10)
    headers = {"User-Agent": "Autonomous-Financial-Research-System/1.0 research@autonomousfinancial.dev"}
    url = f"https://data.sec.gov/submissions/CIK{cik_padded}.json"

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        data = response.json()

        recent_filings = data.get("filings", {}).get("recent", {})
        if not recent_filings:
            return {"error": f"No filings found in submissions data for CIK {cik_padded}"}

        # Parse filings list
        filings_count = len(recent_filings.get("accessionNumber", []))
        for i in range(filings_count):
            form = recent_filings["form"][i]
            filing_date = recent_filings["filingDate"][i]

            # Check if this matches filing_type and optional year
            match_type = form.upper() == filing_type.upper()
            match_year = True
            if year:
                match_year = filing_date.startswith(str(year))

            if match_type and match_year:
                acc_num = recent_filings["accessionNumber"][i]
                acc_num_no_hyphens = acc_num.replace("-", "")
                primary_doc = recent_filings["primaryDocument"][i]

                filing_url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc_num_no_hyphens}/{primary_doc}"

                # Fetch a tiny snippet of the filing for verification context
                snippet = ""
                try:
                    # Use Range header to read only the first 4000 bytes (token-efficient)
                    sec_headers = {"User-Agent": "Autonomous-Financial-Research-System/1.0 research@autonomousfinancial.dev", "Range": "bytes=0-4000"}
                    sec_res = requests.get(filing_url, headers=sec_headers, timeout=5)
                    if sec_res.status_code in (200, 206):
                        snippet = sec_res.text[:3000]
                except Exception:
                    pass

                return {
                    "ticker": ticker,
                    "filing_type": form,
                    "filing_date": filing_date,
                    "accession_number": acc_num,
                    "url": filing_url,
                    "text_snippet": snippet or "[Filing snippet download skipped or timed out]"
                }

        return {"error": f"Filing of type '{filing_type}' not found for year '{year or 'recent'}'"}
    except Exception as e:
        return {"error": f"Failed to retrieve SEC submissions: {e}"}


# Register the tool in the central registry
tool_registry.register_tool("sec_filing_search", sec_filing_search)
