"""
FDIC BankFind Suite API — Direct access to US banking institution data.

Free, no auth required. Returns JSON or CSV.
Covers FDIC-insured institutions, financials, failures, and deposits.
"""

import requests

BASE_URL = "https://banks.data.fdic.gov/api"
HEADERS = {"Accept": "application/json"}


def search_institutions(name: str = None, state: str = None, active: bool = True, limit: int = 10) -> dict:
    """
    Search FDIC-insured institutions by name, state, or status.
    """
    filters = []
    if name:
        filters.append(f'INSTNAME:"{name}"')
    if state:
        filters.append(f'STALP:"{state}"')
    if active:
        filters.append('ACTIVE:1')

    params = {
        "filters": " AND ".join(filters) if filters else None,
        "limit": limit,
        "fields": "INSTNAME,CERT,CITY,STALP,ASSET,DEP,NETINC,ROA,ROE,ACTIVE,ENDEFYMD,INSTCAT,SPECGRP",
        "sort_by": "ASSET",
        "sort_order": "DESC",
    }
    params = {k: v for k, v in params.items() if v is not None}

    try:
        resp = requests.get(f"{BASE_URL}/financials", params=params, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        results = []
        for item in data.get("data", []):
            info = item.get("data", {})
            results.append({
                "name": info.get("INSTNAME", ""),
                "cert": info.get("CERT", ""),
                "city": info.get("CITY", ""),
                "state": info.get("STALP", ""),
                "total_assets": info.get("ASSET", ""),
                "total_deposits": info.get("DEP", ""),
                "net_income": info.get("NETINC", ""),
                "roa": info.get("ROA", ""),
                "roe": info.get("ROE", ""),
                "active": info.get("ACTIVE", ""),
                "category": info.get("INSTCAT", ""),
            })
        return {"results": results, "total": data.get("totals", {}).get("count", 0)}
    except Exception as e:
        return {"error": str(e), "results": []}


def get_bank_failures(years: int = 2, limit: int = 20) -> dict:
    """
    Get recent bank failures from FDIC.
    """
    try:
        params = {
            "limit": limit,
            "sort_by": "FAILDATE",
            "sort_order": "DESC",
            "fields": "INSTNAME,CERT,CITY,STALP,FAILDATE,COST,RESTYPE,RESTYPE1,PSTALP",
        }
        resp = requests.get(f"{BASE_URL}/failures", params=params, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        failures = []
        for item in data.get("data", []):
            info = item.get("data", {})
            failures.append({
                "name": info.get("INSTNAME", ""),
                "cert": info.get("CERT", ""),
                "city": info.get("CITY", ""),
                "state": info.get("STALP", ""),
                "fail_date": info.get("FAILDATE", ""),
                "estimated_cost": info.get("COST", ""),
                "resolution_type": info.get("RESTYPE", ""),
            })
        return {"failures": failures, "total": data.get("totals", {}).get("count", 0)}
    except Exception as e:
        return {"error": str(e), "failures": []}


def get_institution_financials(cert: str) -> dict:
    """
    Get financial details for a specific institution by FDIC certificate number.
    """
    try:
        params = {
            "filters": f"CERT:{cert}",
            "limit": 4,
            "sort_by": "REPDTE",
            "sort_order": "DESC",
            "fields": "INSTNAME,CERT,REPDTE,ASSET,DEP,NETINC,ROA,ROE,EQTOT,LNLSNET,INTINC,NONII",
        }
        resp = requests.get(f"{BASE_URL}/financials", params=params, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        quarters = []
        for item in data.get("data", []):
            info = item.get("data", {})
            quarters.append({
                "report_date": info.get("REPDTE", ""),
                "total_assets": info.get("ASSET", ""),
                "total_deposits": info.get("DEP", ""),
                "net_income": info.get("NETINC", ""),
                "roa": info.get("ROA", ""),
                "roe": info.get("ROE", ""),
                "equity": info.get("EQTOT", ""),
                "net_loans": info.get("LNLSNET", ""),
            })
        return {"cert": cert, "financials": quarters}
    except Exception as e:
        return {"error": str(e), "financials": []}
