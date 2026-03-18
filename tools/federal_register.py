"""
Federal Register API — US regulatory actions from Fed, OCC, FDIC, SEC, and others.

Free, no auth required. Returns JSON.
Covers proposed rules, final rules, notices, and presidential documents.
"""

import requests
from datetime import datetime, timedelta

BASE_URL = "https://www.federalregister.gov/api/v1"
HEADERS = {"Accept": "application/json"}

# Federal Register agency slugs for financial regulators
AGENCY_SLUGS = {
    "SEC": "securities-and-exchange-commission",
    "OCC": "comptroller-of-the-currency",
    "FDIC": "federal-deposit-insurance-corporation",
    "FED": "federal-reserve-system",
    "CFPB": "consumer-financial-protection-bureau",
    "TREASURY": "treasury-department",
    "FINRA": "financial-industry-regulatory-authority",
}


def search_documents(query: str, agency: str = None, doc_type: str = None, days: int = 30, max_results: int = 10) -> dict:
    """
    Search Federal Register documents.

    Args:
        query: Search terms
        agency: Agency key from AGENCY_SLUGS (e.g. 'SEC', 'OCC')
        doc_type: 'RULE', 'PRORULE', 'NOTICE', or 'PRESDOCU'
        days: Look back this many days
        max_results: Max results
    """
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days)

    params = {
        "conditions[term]": query,
        "conditions[publication_date][gte]": start_date.strftime("%m/%d/%Y"),
        "conditions[publication_date][lte]": end_date.strftime("%m/%d/%Y"),
        "per_page": max_results,
        "order": "newest",
    }

    if agency and agency.upper() in AGENCY_SLUGS:
        params["conditions[agencies][]"] = AGENCY_SLUGS[agency.upper()]

    if doc_type:
        params["conditions[type][]"] = doc_type

    try:
        resp = requests.get(f"{BASE_URL}/documents.json", params=params, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        results = []
        for doc in data.get("results", [])[:max_results]:
            results.append({
                "title": doc.get("title", ""),
                "type": doc.get("type", ""),
                "document_number": doc.get("document_number", ""),
                "publication_date": doc.get("publication_date", ""),
                "agencies": [a.get("name", "") for a in doc.get("agencies", [])],
                "abstract": doc.get("abstract", "")[:500] if doc.get("abstract") else "",
                "html_url": doc.get("html_url", ""),
                "pdf_url": doc.get("pdf_url", ""),
                "action": doc.get("action", ""),
                "dates": doc.get("dates", ""),
            })
        return {
            "query": query,
            "results": results,
            "total": data.get("count", 0),
        }
    except Exception as e:
        return {"error": str(e), "results": []}


def get_recent_financial_rules(days: int = 30) -> dict:
    """
    Get recent final rules and proposed rules from financial regulators.
    """
    agencies = ["SEC", "OCC", "FDIC", "FED", "CFPB"]
    all_results = []

    for agency in agencies:
        result = search_documents(
            query="",
            agency=agency,
            doc_type="RULE",
            days=days,
            max_results=5,
        )
        for r in result.get("results", []):
            r["source_agency"] = agency
            all_results.append(r)

    all_results.sort(key=lambda x: x.get("publication_date", ""), reverse=True)
    return {"results": all_results[:20], "total": len(all_results)}


def get_enforcement_notices(agency: str = None, days: int = 30) -> dict:
    """
    Get enforcement-related notices from financial regulators.
    """
    return search_documents(
        query="enforcement OR penalty OR settlement OR cease AND desist",
        agency=agency,
        doc_type="NOTICE",
        days=days,
        max_results=10,
    )
