"""
Tavily Search Integration — Wide-net regulatory intelligence gathering.

Covers regulatory bodies without direct APIs (PRA, OSFI, OCC, EBA)
and supplements direct API data with news and commentary.
"""

import os
from tavily import TavilyClient


def get_client():
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        return None
    return TavilyClient(api_key=api_key)


def search_regulatory_events(query: str, days: int = 7, max_results: int = 8) -> dict:
    """
    Search for regulatory events across all sources.
    Returns structured results with source URLs and content snippets.
    """
    client = get_client()
    if not client:
        return {"error": "TAVILY_API_KEY not set", "results": []}

    try:
        response = client.search(
            query=query,
            search_depth="advanced",
            max_results=max_results,
            include_domains=[
                "fca.org.uk",
                "bankofengland.co.uk",
                "sec.gov",
                "osfi-bsif.gc.ca",
                "eba.europa.eu",
                "esma.europa.eu",
                "occ.gov",
                "fdic.gov",
                "federalregister.gov",
                "reuters.com",
                "ft.com",
                "bloomberg.com",
            ],
            topic="news",
        )
        results = []
        for r in response.get("results", []):
            results.append({
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "content": r.get("content", ""),
                "score": r.get("score", 0),
                "published_date": r.get("published_date", ""),
            })
        return {"query": query, "results": results, "count": len(results)}
    except Exception as e:
        return {"error": str(e), "results": []}


def scan_regulatory_body(body: str, days: int = 7) -> dict:
    """
    Scan a specific regulatory body for recent activity.
    """
    body_queries = {
        "FCA": "FCA Financial Conduct Authority enforcement action OR licence OR authorization OR consultation",
        "PRA": "PRA Prudential Regulation Authority bank licence OR capital requirements OR enforcement",
        "SEC": "SEC Securities Exchange Commission enforcement OR filing OR rule proposal",
        "OSFI": "OSFI Canada financial institution regulation OR guideline OR enforcement",
        "EBA": "European Banking Authority regulation OR guideline OR consultation",
        "OCC": "OCC Office Comptroller Currency enforcement OR charter OR regulation",
        "ESMA": "ESMA European Securities Markets Authority regulation OR MiCA OR crypto",
        "FDIC": "FDIC enforcement OR bank failure OR regulation",
    }

    query = body_queries.get(body.upper(), f"{body} financial regulation enforcement")
    return search_regulatory_events(query, days=days)


def scan_all_bodies(days: int = 7) -> list:
    """
    Scan all monitored regulatory bodies. Returns list of results per body.
    """
    bodies = ["FCA", "PRA", "SEC", "OSFI", "EBA", "OCC"]
    all_results = []
    for body in bodies:
        result = scan_regulatory_body(body, days=days)
        result["regulatory_body"] = body
        all_results.append(result)
    return all_results
