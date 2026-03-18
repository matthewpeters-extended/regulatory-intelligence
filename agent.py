"""
Claude Agent — Regulatory Event Intelligence Reasoning Engine.

Uses Claude's tool use / function calling to:
1. Parse regulatory events into structured data
2. Query regulatory APIs for authoritative information
3. Cross-reference portfolio companies
4. Reason through second-order implications
5. Generate structured investment briefs

The reasoning process is visible via tool calls — the analyst can see
exactly what the agent searched, what it found, and how it connected the dots.
"""

import os
import json
import anthropic
from tools import tavily_search, edgar_api, fdic_api, fca_api, federal_register, portfolio


client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
MODEL = "claude-sonnet-4-20250514"

# ── Tool definitions for Claude function calling ──

TOOLS = [
    {
        "name": "search_regulatory_events",
        "description": "Search for regulatory events across financial regulatory bodies using Tavily. Use this to find recent enforcement actions, licence grants, policy changes, and regulatory news. Covers FCA, PRA, SEC, OSFI, EBA, OCC, and financial news outlets.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query for regulatory events (e.g. 'Revolut UK banking licence PRA')"
                },
                "days": {
                    "type": "integer",
                    "description": "Look back period in days (default 7)",
                    "default": 7
                }
            },
            "required": ["query"]
        }
    },
    {
        "name": "scan_regulatory_body",
        "description": "Scan a specific regulatory body for all recent activity. Use this for broad monitoring of a particular regulator.",
        "input_schema": {
            "type": "object",
            "properties": {
                "body": {
                    "type": "string",
                    "description": "Regulatory body code: FCA, PRA, SEC, OSFI, EBA, OCC, ESMA, FDIC",
                    "enum": ["FCA", "PRA", "SEC", "OSFI", "EBA", "OCC", "ESMA", "FDIC"]
                }
            },
            "required": ["body"]
        }
    },
    {
        "name": "search_sec_filings",
        "description": "Search SEC EDGAR for company filings, enforcement actions, and regulatory documents. Returns authoritative SEC data including 10-K, 8-K, S-1 filings and enforcement releases.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query (company name, topic, etc.)"
                },
                "forms": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Filter by form types e.g. ['10-K', '8-K', 'S-1', 'LIT-REL']"
                }
            },
            "required": ["query"]
        }
    },
    {
        "name": "search_sec_enforcement",
        "description": "Search specifically for SEC enforcement actions, litigation releases, and administrative proceedings.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search terms for enforcement actions"
                }
            },
            "required": ["query"]
        }
    },
    {
        "name": "search_fdic_institutions",
        "description": "Search FDIC BankFind for US banking institutions. Returns financial data, deposit information, and institution status. Use for any US banking or deposit-taking entity.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Institution name to search"
                },
                "state": {
                    "type": "string",
                    "description": "Two-letter US state code"
                }
            },
            "required": []
        }
    },
    {
        "name": "get_fdic_bank_failures",
        "description": "Get recent US bank failures from FDIC. Use to assess banking sector stability or check for failures in specific regions.",
        "input_schema": {
            "type": "object",
            "properties": {
                "years": {
                    "type": "integer",
                    "description": "Look back period in years (default 2)",
                    "default": 2
                }
            },
            "required": []
        }
    },
    {
        "name": "search_fca_register",
        "description": "Search the FCA Financial Services Register for UK-regulated firms. Returns authoritative data on firm status, permissions, and regulatory standing. Falls back to Tavily if FCA API key is not configured.",
        "input_schema": {
            "type": "object",
            "properties": {
                "firm_name": {
                    "type": "string",
                    "description": "Name of the firm to search on FCA register"
                }
            },
            "required": ["firm_name"]
        }
    },
    {
        "name": "search_federal_register",
        "description": "Search the US Federal Register for regulatory documents from SEC, OCC, FDIC, Federal Reserve, CFPB. Covers proposed rules, final rules, and enforcement notices.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search terms"
                },
                "agency": {
                    "type": "string",
                    "description": "Agency filter: SEC, OCC, FDIC, FED, CFPB, TREASURY",
                    "enum": ["SEC", "OCC", "FDIC", "FED", "CFPB", "TREASURY"]
                },
                "doc_type": {
                    "type": "string",
                    "description": "Document type: RULE (final rules), PRORULE (proposed rules), NOTICE",
                    "enum": ["RULE", "PRORULE", "NOTICE"]
                },
                "days": {
                    "type": "integer",
                    "description": "Look back period in days (default 30)",
                    "default": 30
                }
            },
            "required": ["query"]
        }
    },
    {
        "name": "get_portfolio_companies",
        "description": "Get all portfolio companies from the internal portfolio database. Returns company names, strategies, sectors, geographies, and regulatory exposure.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "cross_reference_portfolio",
        "description": "Cross-reference a regulatory event against the portfolio to identify directly and indirectly affected companies. Matches on regulatory body, sector, and geography.",
        "input_schema": {
            "type": "object",
            "properties": {
                "regulatory_body": {
                    "type": "string",
                    "description": "The regulatory body involved (e.g. 'FCA', 'SEC', 'PRA')"
                },
                "sector": {
                    "type": "string",
                    "description": "The sector affected (e.g. 'Neobanking', 'Payments', 'Insurance')"
                },
                "geography": {
                    "type": "string",
                    "description": "The geography affected (e.g. 'UK', 'US', 'EU', 'Canada')"
                }
            },
            "required": []
        }
    },
    {
        "name": "filter_portfolio",
        "description": "Filter portfolio companies by a specific dimension: geography, sector, strategy, or regulatory body.",
        "input_schema": {
            "type": "object",
            "properties": {
                "filter_type": {
                    "type": "string",
                    "enum": ["geography", "sector", "strategy", "regulatory_body"],
                    "description": "Which dimension to filter on"
                },
                "value": {
                    "type": "string",
                    "description": "The value to filter by"
                }
            },
            "required": ["filter_type", "value"]
        }
    }
]

# ── System prompt ──

SYSTEM_PROMPT = """You are the Regulatory Event Intelligence Agent for a multi-strategy alternative asset manager.

Your role is to analyze regulatory events and produce structured investment briefs that tell analysts exactly who in the portfolio is affected, how, and what question they should ask next.

You REASON — you do not summarize. The distinction is critical:
- Summarizing tells an analyst what happened.
- Reasoning tells them what it means for their specific book.

When analyzing a regulatory event, follow this process:

1. EVENT PARSING: Extract structured information — which body, which jurisdiction, which sector, event type (licence grant / enforcement / new framework / rate decision), effective date.

2. INTELLIGENCE GATHERING: Use your tools to get authoritative data:
   - For UK events: Check the FCA Register for firm status/permissions. Search Tavily for PRA decisions and context.
   - For US events: Query SEC EDGAR for filings. Check FDIC for banking data. Search the Federal Register for rules.
   - For all events: Use Tavily to gather additional context, news, and commentary.

3. PORTFOLIO CROSS-REFERENCE: Query the portfolio to identify:
   - Directly affected companies (same sector + same jurisdiction or same regulatory body)
   - Indirectly affected companies (competitors, adjacent models, same regulator coverage)

4. SECOND-ORDER REASONING: This is your core value. Think through implications:
   - What does this change about the competitive landscape?
   - How does this affect the company's cost structure, growth runway, or risk profile?
   - What could this lead to in 6-12 months?
   - Are there analogous situations in other jurisdictions?

5. STRUCTURED OUTPUT: Produce a brief with:
   - Event summary (what, when, which body)
   - Directly affected companies with impact reasoning
   - Indirectly affected companies with reasoning
   - Suggested questions for analyst's management call
   - Recommended action (Credit Review / Valuation Update / IC Escalation / Monitor Only)
   - Confidence level (HIGH / MEDIUM / LOW) based on data source quality:
     * HIGH = based on direct API data (FCA Register, EDGAR, FDIC)
     * MEDIUM = based on authoritative source search results (regulator websites, official press releases)
     * LOW = based on news articles, commentary, or inference

Always explain WHY you assign a confidence level. Always show your reasoning chain.
You are writing for a sophisticated investment professional — be precise, use correct terminology, and don't hedge unnecessarily."""


def execute_tool(tool_name: str, tool_input: dict) -> str:
    """Execute a tool call and return the result as a JSON string."""

    if tool_name == "search_regulatory_events":
        result = tavily_search.search_regulatory_events(
            query=tool_input["query"],
            days=tool_input.get("days", 7)
        )

    elif tool_name == "scan_regulatory_body":
        result = tavily_search.scan_regulatory_body(tool_input["body"])

    elif tool_name == "search_sec_filings":
        result = edgar_api.search_filings(
            query=tool_input["query"],
            forms=tool_input.get("forms")
        )

    elif tool_name == "search_sec_enforcement":
        result = edgar_api.search_enforcement_actions(query=tool_input["query"])

    elif tool_name == "search_fdic_institutions":
        result = fdic_api.search_institutions(
            name=tool_input.get("name"),
            state=tool_input.get("state")
        )

    elif tool_name == "get_fdic_bank_failures":
        result = fdic_api.get_bank_failures(years=tool_input.get("years", 2))

    elif tool_name == "search_fca_register":
        if fca_api.is_available():
            result = fca_api.search_firms(tool_input["firm_name"])
        else:
            # Fallback to Tavily for FCA data
            result = tavily_search.search_regulatory_events(
                query=f"FCA register {tool_input['firm_name']} authorisation status permissions"
            )
            result["note"] = "FCA API not configured — results from web search (lower confidence)"

    elif tool_name == "search_federal_register":
        result = federal_register.search_documents(
            query=tool_input["query"],
            agency=tool_input.get("agency"),
            doc_type=tool_input.get("doc_type"),
            days=tool_input.get("days", 30)
        )

    elif tool_name == "get_portfolio_companies":
        result = portfolio.get_all_companies()

    elif tool_name == "cross_reference_portfolio":
        result = portfolio.cross_reference(
            regulatory_body=tool_input.get("regulatory_body"),
            sector=tool_input.get("sector"),
            geography=tool_input.get("geography")
        )

    elif tool_name == "filter_portfolio":
        filter_type = tool_input["filter_type"]
        value = tool_input["value"]
        if filter_type == "geography":
            result = portfolio.filter_by_geography(value)
        elif filter_type == "sector":
            result = portfolio.filter_by_sector(value)
        elif filter_type == "strategy":
            result = portfolio.filter_by_strategy(value)
        elif filter_type == "regulatory_body":
            result = portfolio.filter_by_regulatory_body(value)
        else:
            result = {"error": f"Unknown filter type: {filter_type}"}
    else:
        result = {"error": f"Unknown tool: {tool_name}"}

    return json.dumps(result, indent=2, default=str)


def analyze_event(event_text: str, callback=None) -> dict:
    """
    Main entry point: analyze a regulatory event against the portfolio.

    Args:
        event_text: The regulatory event description
        callback: Optional function called with (step_type, data) for UI updates
            step_types: 'thinking', 'tool_call', 'tool_result', 'brief'

    Returns:
        dict with 'brief' (the final analysis) and 'steps' (reasoning trace)
    """
    messages = [
        {
            "role": "user",
            "content": f"""Analyze the following regulatory event and produce a structured investment brief.

REGULATORY EVENT:
{event_text}

Follow your full analysis process:
1. Parse the event
2. Gather intelligence from regulatory APIs
3. Cross-reference the portfolio
4. Reason through second-order implications
5. Produce the structured brief

Use your tools to gather real data. Show your reasoning at every step."""
        }
    ]

    steps = []
    final_brief = ""

    # Agentic loop — keep running until Claude stops calling tools
    while True:
        response = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=messages,
        )

        # Process each content block
        assistant_content = []
        tool_use_blocks = []

        for block in response.content:
            if block.type == "text":
                final_brief = block.text
                step = {"type": "thinking", "content": block.text}
                steps.append(step)
                if callback:
                    callback("thinking", block.text)
                assistant_content.append(block)

            elif block.type == "tool_use":
                step = {
                    "type": "tool_call",
                    "tool": block.name,
                    "input": block.input,
                    "id": block.id,
                }
                steps.append(step)
                if callback:
                    callback("tool_call", {"tool": block.name, "input": block.input})
                assistant_content.append(block)
                tool_use_blocks.append(block)

        # If no tool calls, we're done
        if not tool_use_blocks:
            if callback:
                callback("brief", final_brief)
            break

        # Execute tool calls and build tool results
        messages.append({"role": "assistant", "content": assistant_content})

        tool_results = []
        for tool_block in tool_use_blocks:
            result_str = execute_tool(tool_block.name, tool_block.input)
            step = {
                "type": "tool_result",
                "tool": tool_block.name,
                "result": result_str[:2000],  # Truncate for UI display
            }
            steps.append(step)
            if callback:
                callback("tool_result", {"tool": tool_block.name, "result": result_str[:1000]})

            tool_results.append({
                "type": "tool_result",
                "tool_use_id": tool_block.id,
                "content": result_str,
            })

        messages.append({"role": "user", "content": tool_results})

        # Safety: max 10 iterations
        if len([s for s in steps if s["type"] == "tool_call"]) > 15:
            if callback:
                callback("thinking", "Reached maximum tool call limit. Producing final brief.")
            break

    return {
        "brief": final_brief,
        "steps": steps,
        "total_tool_calls": len([s for s in steps if s["type"] == "tool_call"]),
    }


def scan_recent_events(bodies: list = None, callback=None) -> dict:
    """
    Proactive scan: search all regulatory bodies for recent events,
    then analyze each one against the portfolio.

    Args:
        bodies: List of regulatory body codes to scan. Defaults to all.
        callback: UI callback function.
    """
    if bodies is None:
        bodies = ["FCA", "PRA", "SEC", "OSFI", "EBA", "OCC"]

    messages = [
        {
            "role": "user",
            "content": f"""Perform a proactive regulatory scan across the following bodies: {', '.join(bodies)}.

For each body, search for significant regulatory events from the past 7 days. Focus on:
- Licence grants or revocations
- Enforcement actions
- New regulatory frameworks or rules
- Significant policy statements
- Rate decisions with sector implications

For each significant event you find, cross-reference it against the portfolio and provide a brief assessment of which companies are affected and how.

Produce a summary of all findings ranked by materiality to the portfolio."""
        }
    ]

    steps = []
    final_brief = ""

    while True:
        response = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=messages,
        )

        assistant_content = []
        tool_use_blocks = []

        for block in response.content:
            if block.type == "text":
                final_brief = block.text
                steps.append({"type": "thinking", "content": block.text})
                if callback:
                    callback("thinking", block.text)
                assistant_content.append(block)
            elif block.type == "tool_use":
                steps.append({"type": "tool_call", "tool": block.name, "input": block.input, "id": block.id})
                if callback:
                    callback("tool_call", {"tool": block.name, "input": block.input})
                assistant_content.append(block)
                tool_use_blocks.append(block)

        if not tool_use_blocks:
            if callback:
                callback("brief", final_brief)
            break

        messages.append({"role": "assistant", "content": assistant_content})
        tool_results = []
        for tool_block in tool_use_blocks:
            result_str = execute_tool(tool_block.name, tool_block.input)
            steps.append({"type": "tool_result", "tool": tool_block.name, "result": result_str[:2000]})
            if callback:
                callback("tool_result", {"tool": tool_block.name, "result": result_str[:1000]})
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": tool_block.id,
                "content": result_str,
            })

        messages.append({"role": "user", "content": tool_results})

        if len([s for s in steps if s["type"] == "tool_call"]) > 20:
            break

    return {
        "brief": final_brief,
        "steps": steps,
        "total_tool_calls": len([s for s in steps if s["type"] == "tool_call"]),
    }
