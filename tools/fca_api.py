"""
FCA Financial Services Register API — Direct access to UK regulatory data.

Optional: requires free API key from FCA. Falls back to Tavily if unavailable.
Provides authoritative data on firm authorizations, permissions, and status.
"""

import os
import requests

BASE_URL = "https://register.fca.org.uk/services/V0.1"
HEADERS = {"Accept": "application/json"}


def _get_auth():
    """Get FCA API credentials if available."""
    email = os.getenv("FCA_API_EMAIL")
    key = os.getenv("FCA_API_KEY")
    if email and key:
        return {"X-Auth-Email": email, "X-Auth-Key": key}
    return None


def is_available() -> bool:
    """Check if FCA API credentials are configured."""
    return _get_auth() is not None


def search_firms(name: str, limit: int = 5) -> dict:
    """
    Search for firms on the FCA register by name.
    Returns firm reference numbers, status, and basic details.
    """
    auth = _get_auth()
    if not auth:
        return {"error": "FCA API not configured — set FCA_API_EMAIL and FCA_API_KEY", "available": False, "results": []}

    try:
        headers = {**HEADERS, **auth}
        params = {"q": name, "type": "firms"}
        resp = requests.get(f"{BASE_URL}/Search", params=params, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        results = []
        for item in data.get("Data", [])[:limit]:
            results.append({
                "name": item.get("Name", ""),
                "frn": item.get("FRN", ""),
                "status": item.get("Status", ""),
                "type": item.get("Type", ""),
            })
        return {"query": name, "results": results, "available": True}
    except Exception as e:
        return {"error": str(e), "available": True, "results": []}


def get_firm_details(frn: str) -> dict:
    """
    Get detailed information about a firm by FCA Reference Number.
    Includes permissions, regulated activities, and current status.
    """
    auth = _get_auth()
    if not auth:
        return {"error": "FCA API not configured", "available": False}

    try:
        headers = {**HEADERS, **auth}
        resp = requests.get(f"{BASE_URL}/Firm/{frn}", headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json().get("Data", [{}])[0] if resp.json().get("Data") else {}

        return {
            "frn": frn,
            "name": data.get("Organisation Name", ""),
            "status": data.get("Status", ""),
            "status_effective_date": data.get("Status Effective Date", ""),
            "company_number": data.get("Companies House Number", ""),
            "address": data.get("Business Address", ""),
            "phone": data.get("Phone", ""),
            "website": data.get("Website", ""),
            "available": True,
        }
    except Exception as e:
        return {"error": str(e), "available": True}


def get_firm_permissions(frn: str) -> dict:
    """
    Get the regulated activities / permissions for a firm.
    This shows exactly what a firm is authorized to do.
    """
    auth = _get_auth()
    if not auth:
        return {"error": "FCA API not configured", "available": False}

    try:
        headers = {**HEADERS, **auth}
        resp = requests.get(f"{BASE_URL}/Firm/{frn}/Permissions", headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        permissions = []
        for item in data.get("Data", []):
            permissions.append({
                "activity": item.get("Regulated Activity", ""),
                "investment_type": item.get("Investment Type", ""),
                "status": item.get("Status", ""),
                "effective_date": item.get("Effective Date", ""),
            })
        return {"frn": frn, "permissions": permissions, "available": True}
    except Exception as e:
        return {"error": str(e), "available": True}


def fallback_search(query: str) -> dict:
    """
    When FCA API is not available, return a structured message
    indicating Tavily should be used instead.
    """
    return {
        "available": False,
        "fallback": "tavily",
        "message": f"FCA API not configured. Use Tavily to search for: {query}",
        "query": query,
    }
