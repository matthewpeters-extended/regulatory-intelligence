"""
SEC EDGAR API Integration — Direct access to SEC filings and enforcement.

Free, no auth required. Rate limit: 10 requests/second.
Must include User-Agent header per SEC policy.
"""

import requests
import time

BASE_URL = "https://efts.sec.gov/LATEST"
DATA_URL = "https://data.sec.gov"
HEADERS = {
    "User-Agent": "RegulatoryIntelligence research@example.com",
    "Accept": "application/json",
}


def search_filings(query: str, date_range: str = None, forms: list = None, max_results: int = 10) -> dict:
    """
    Full-text search across EDGAR filings.

    Args:
        query: Search terms (company name, topic, etc.)
        date_range: e.g. '2024-01-01,2024-12-31'
        forms: List of form types e.g. ['10-K', '8-K', 'S-1']
        max_results: Max results to return
    """
    params = {
        "q": query,
        "dateRange": "custom" if date_range else None,
        "startdt": date_range.split(",")[0] if date_range else None,
        "enddt": date_range.split(",")[1] if date_range else None,
        "forms": ",".join(forms) if forms else None,
    }
    params = {k: v for k, v in params.items() if v is not None}

    try:
        resp = requests.get(f"{BASE_URL}/search-index", params=params, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        hits = data.get("hits", {}).get("hits", [])[:max_results]
        results = []
        for hit in hits:
            source = hit.get("_source", {})
            results.append({
                "entity_name": source.get("entity_name", ""),
                "file_date": source.get("file_date", ""),
                "form_type": source.get("form_type", ""),
                "file_description": source.get("file_description", ""),
                "file_url": f"https://www.sec.gov/Archives/edgar/data/{source.get('file_num', '')}" if source.get("file_num") else "",
                "period_of_report": source.get("period_of_report", ""),
            })
        return {"query": query, "results": results, "total": data.get("hits", {}).get("total", {}).get("value", 0)}
    except Exception as e:
        return {"error": str(e), "results": []}


def get_company_filings(cik: str, max_results: int = 10) -> dict:
    """
    Get recent filings for a specific company by CIK number.
    """
    cik_padded = cik.zfill(10)
    try:
        resp = requests.get(f"{DATA_URL}/submissions/CIK{cik_padded}.json", headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        recent = data.get("filings", {}).get("recent", {})
        filings = []
        for i in range(min(max_results, len(recent.get("form", [])))):
            filings.append({
                "form": recent["form"][i],
                "filing_date": recent["filingDate"][i],
                "description": recent.get("primaryDocDescription", [""])[i] if i < len(recent.get("primaryDocDescription", [])) else "",
                "accession_number": recent["accessionNumber"][i],
            })

        return {
            "company": data.get("name", ""),
            "cik": cik,
            "sic": data.get("sic", ""),
            "sic_description": data.get("sicDescription", ""),
            "filings": filings,
        }
    except Exception as e:
        return {"error": str(e), "filings": []}


def search_enforcement_actions(query: str = "enforcement", max_results: int = 10) -> dict:
    """
    Search for SEC enforcement actions, litigation releases, and admin proceedings.
    """
    return search_filings(
        query=query,
        forms=["LIT-REL", "AAER", "ADM"],
        max_results=max_results,
    )


def lookup_company_cik(company_name: str) -> dict:
    """
    Look up a company's CIK number by name using the company tickers file.
    """
    try:
        resp = requests.get("https://www.sec.gov/files/company_tickers.json", headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        matches = []
        name_lower = company_name.lower()
        for entry in data.values():
            if name_lower in entry.get("title", "").lower():
                matches.append({
                    "cik": str(entry["cik_str"]),
                    "ticker": entry.get("ticker", ""),
                    "name": entry.get("title", ""),
                })
        return {"query": company_name, "matches": matches[:5]}
    except Exception as e:
        return {"error": str(e), "matches": []}
