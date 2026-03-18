"""
Portfolio Data Access — Simulated internal portfolio management system.

In production this would connect to DealCloud, Salesforce, or an internal CRM.
For the prototype, it queries a structured JSON file representing a
multi-strategy alternative asset manager's portfolio.
"""

import json
import os

PORTFOLIO_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "portfolio.json")


def load_portfolio() -> list:
    """Load the full portfolio from JSON."""
    with open(PORTFOLIO_PATH, "r") as f:
        return json.load(f)


def get_all_companies() -> list:
    """Return all portfolio companies with full details."""
    return load_portfolio()


def get_company_by_name(name: str) -> dict:
    """Look up a specific company by name (case-insensitive partial match)."""
    portfolio = load_portfolio()
    name_lower = name.lower()
    for company in portfolio:
        if name_lower in company["name"].lower():
            return company
    return None


def filter_by_geography(geography: str) -> list:
    """Filter portfolio companies by geography."""
    portfolio = load_portfolio()
    geo_lower = geography.lower()
    return [c for c in portfolio if geo_lower in c["geography"].lower()]


def filter_by_sector(sector: str) -> list:
    """Filter portfolio companies by sector."""
    portfolio = load_portfolio()
    sector_lower = sector.lower()
    return [c for c in portfolio if sector_lower in c["sector"].lower()]


def filter_by_regulatory_body(body: str) -> list:
    """Filter portfolio companies by regulatory body exposure."""
    portfolio = load_portfolio()
    body_lower = body.lower()
    return [
        c for c in portfolio
        if any(body_lower in rb.lower() for rb in c["regulatory_bodies"])
    ]


def filter_by_strategy(strategy: str) -> list:
    """Filter portfolio companies by investment strategy."""
    portfolio = load_portfolio()
    strategy_lower = strategy.lower()
    return [c for c in portfolio if strategy_lower in c["strategy"].lower()]


def cross_reference(regulatory_body: str = None, sector: str = None, geography: str = None) -> dict:
    """
    Cross-reference portfolio against regulatory event parameters.
    Returns directly and indirectly affected companies.

    Directly affected: matches on regulatory body AND (sector OR geography)
    Indirectly affected: matches on regulatory body OR sector OR geography (but not direct)
    """
    portfolio = load_portfolio()
    direct = []
    indirect = []

    for company in portfolio:
        bodies_lower = [rb.lower() for rb in company["regulatory_bodies"]]
        sector_match = sector and sector.lower() in company["sector"].lower()
        geo_match = geography and geography.lower() in company["geography"].lower()
        body_match = regulatory_body and any(regulatory_body.lower() in b for b in bodies_lower)

        if body_match and (sector_match or geo_match):
            direct.append(company)
        elif body_match or sector_match or geo_match:
            indirect.append(company)

    return {
        "directly_affected": direct,
        "indirectly_affected": indirect,
        "total_affected": len(direct) + len(indirect),
    }
