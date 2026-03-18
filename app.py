"""
Regulatory Event Intelligence System — Sagard Investment Team
Streamlit Frontend

A working AI agent that monitors live regulatory activity, interprets what each
event means for specific portfolio companies, and delivers structured investment
briefs telling an analyst exactly who is affected, how, and what to ask next.
"""

import streamlit as st
import json
import os
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

from tools import portfolio
from agent import analyze_event, scan_recent_events

# ── Page Config ──
st.set_page_config(
    page_title="Regulatory Event Intelligence",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ──
st.markdown("""
<style>
    .main-header {
        font-size: 1.8rem;
        font-weight: 700;
        color: #1a1a2e;
        margin-bottom: 0.2rem;
    }
    .sub-header {
        font-size: 0.95rem;
        color: #6b7280;
        margin-bottom: 1.5rem;
    }
    .strategy-badge {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 12px;
        font-size: 0.75rem;
        font-weight: 600;
        margin-right: 4px;
    }
    .badge-vc { background: #dbeafe; color: #1e40af; }
    .badge-pe { background: #fce7f3; color: #9d174d; }
    .badge-pc { background: #d1fae5; color: #065f46; }
    .badge-re { background: #fef3c7; color: #92400e; }
    .badge-pw { background: #ede9fe; color: #5b21b6; }
    .impact-direct {
        border-left: 4px solid #ef4444;
        padding-left: 12px;
        margin: 8px 0;
    }
    .impact-indirect {
        border-left: 4px solid #f59e0b;
        padding-left: 12px;
        margin: 8px 0;
    }
    .confidence-high { color: #059669; font-weight: 600; }
    .confidence-medium { color: #d97706; font-weight: 600; }
    .confidence-low { color: #dc2626; font-weight: 600; }
    .tool-call-box {
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 6px;
        padding: 8px 12px;
        margin: 4px 0;
        font-size: 0.85rem;
    }
    .action-log {
        background: #f0fdf4;
        border: 1px solid #86efac;
        border-radius: 6px;
        padding: 10px;
        margin-top: 8px;
    }
</style>
""", unsafe_allow_html=True)

# ── Session State ──
if "analysis_result" not in st.session_state:
    st.session_state.analysis_result = None
if "steps" not in st.session_state:
    st.session_state.steps = []
if "action_log" not in st.session_state:
    st.session_state.action_log = []
if "is_running" not in st.session_state:
    st.session_state.is_running = False


def get_strategy_badge(strategy: str) -> str:
    badges = {
        "Venture Capital": ("VC", "badge-vc"),
        "Private Equity": ("PE", "badge-pe"),
        "Private Credit": ("PC", "badge-pc"),
        "Real Estate": ("RE", "badge-re"),
        "Private Wealth": ("PW", "badge-pw"),
    }
    label, css = badges.get(strategy, (strategy[:2], "badge-vc"))
    return f'<span class="strategy-badge {css}">{label}</span>'


# ── Sidebar ──
with st.sidebar:
    st.markdown("### Portfolio Companies")
    companies = portfolio.get_all_companies()
    for company in companies:
        badge = get_strategy_badge(company["strategy"])
        st.markdown(
            f'{badge} **{company["name"]}** — {company["sector"]}, {company["geography"]}',
            unsafe_allow_html=True,
        )
        with st.expander(f"Details", expanded=False):
            st.caption(company["business_model"])
            st.caption(f"**Regulatory bodies:** {', '.join(company['regulatory_bodies'])}")
            st.caption(f"**Key risks:** {', '.join(company['key_regulatory_risks'][:2])}")

    st.divider()

    st.markdown("### Regulatory Body Filter")
    selected_bodies = []
    col1, col2 = st.columns(2)
    with col1:
        if st.checkbox("FCA", value=True):
            selected_bodies.append("FCA")
        if st.checkbox("PRA", value=True):
            selected_bodies.append("PRA")
        if st.checkbox("SEC", value=True):
            selected_bodies.append("SEC")
        if st.checkbox("OSFI", value=True):
            selected_bodies.append("OSFI")
    with col2:
        if st.checkbox("EBA", value=True):
            selected_bodies.append("EBA")
        if st.checkbox("OCC", value=True):
            selected_bodies.append("OCC")
        if st.checkbox("ESMA"):
            selected_bodies.append("ESMA")
        if st.checkbox("FDIC"):
            selected_bodies.append("FDIC")

    st.divider()

    # API status indicators
    st.markdown("### Data Sources")
    anthropic_ok = bool(os.getenv("ANTHROPIC_API_KEY"))
    tavily_ok = bool(os.getenv("TAVILY_API_KEY"))
    fca_ok = bool(os.getenv("FCA_API_KEY"))

    st.markdown(f"{'✅' if anthropic_ok else '❌'} Claude API")
    st.markdown(f"{'✅' if tavily_ok else '❌'} Tavily Search")
    st.markdown(f"{'✅' if fca_ok else '⚠️'} FCA Register {'(active)' if fca_ok else '(using Tavily fallback)'}")
    st.markdown("✅ SEC EDGAR (no auth)")
    st.markdown("✅ FDIC BankFind (no auth)")
    st.markdown("✅ Federal Register (no auth)")


# ── Main Panel ──
st.markdown('<div class="main-header">Regulatory Event Intelligence System</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">Sagard Investment Team — Multi-Strategy Portfolio Monitor</div>', unsafe_allow_html=True)

# ── Section 1: Event Input ──
st.markdown("---")
st.markdown("#### 1 — Event Input & Parsing")

input_col, scan_col = st.columns([3, 1])

with input_col:
    event_text = st.text_area(
        "Enter a regulatory event",
        placeholder='e.g. "Revolut has been granted a full UK banking licence by the PRA and FCA, ending a three-year authorisation process."',
        height=100,
        key="event_input",
    )

with scan_col:
    st.markdown("<br>", unsafe_allow_html=True)
    scan_button = st.button("🔍 Scan for Recent Events", use_container_width=True, type="secondary")
    analyze_button = st.button("⚡ Analyze Event", use_container_width=True, type="primary", disabled=not event_text)

# ── Run Analysis ──
if analyze_button and event_text:
    st.session_state.is_running = True
    st.session_state.steps = []
    st.session_state.analysis_result = None

    step_container = st.container()
    with step_container:
        st.markdown("---")
        st.markdown("#### 2 — Agent Reasoning Process")
        status_placeholder = st.empty()
        steps_placeholder = st.empty()

    steps_display = []

    def ui_callback(step_type, data):
        if step_type == "tool_call":
            tool_name = data["tool"]
            tool_input = json.dumps(data["input"], indent=2)[:200]
            steps_display.append(f"🔧 **Calling:** `{tool_name}`\n```json\n{tool_input}\n```")
            status_placeholder.info(f"🔧 Querying: {tool_name}...")
        elif step_type == "tool_result":
            tool_name = data["tool"]
            steps_display.append(f"✅ **Result from** `{tool_name}` received")
        elif step_type == "thinking":
            text_preview = data[:200] + "..." if len(data) > 200 else data
            steps_display.append(f"💭 **Reasoning:** {text_preview}")
        elif step_type == "brief":
            status_placeholder.success("✅ Analysis complete — brief generated")

        # Update the steps display
        steps_placeholder.markdown("\n\n".join(steps_display[-10:]))  # Show last 10 steps

    try:
        result = analyze_event(event_text, callback=ui_callback)
        st.session_state.analysis_result = result
        st.session_state.steps = result["steps"]
    except Exception as e:
        st.error(f"Analysis failed: {str(e)}")
    finally:
        st.session_state.is_running = False

if scan_button:
    st.session_state.is_running = True
    st.session_state.steps = []
    st.session_state.analysis_result = None

    step_container = st.container()
    with step_container:
        st.markdown("---")
        st.markdown("#### 2 — Proactive Regulatory Scan")
        status_placeholder = st.empty()
        steps_placeholder = st.empty()

    steps_display = []

    def scan_callback(step_type, data):
        if step_type == "tool_call":
            steps_display.append(f"🔧 **Scanning:** `{data['tool']}`")
            status_placeholder.info(f"🔍 Scanning: {data['tool']}...")
        elif step_type == "tool_result":
            steps_display.append(f"✅ **Data received from** `{data['tool']}`")
        elif step_type == "thinking":
            text_preview = data[:200] + "..." if len(data) > 200 else data
            steps_display.append(f"💭 {text_preview}")
        elif step_type == "brief":
            status_placeholder.success("✅ Scan complete")
        steps_placeholder.markdown("\n\n".join(steps_display[-10:]))

    try:
        result = scan_recent_events(bodies=selected_bodies, callback=scan_callback)
        st.session_state.analysis_result = result
        st.session_state.steps = result["steps"]
    except Exception as e:
        st.error(f"Scan failed: {str(e)}")
    finally:
        st.session_state.is_running = False

# ── Section 3: Structured Brief & Actions ──
if st.session_state.analysis_result:
    st.markdown("---")
    st.markdown("#### 3 — Structured Brief & Action Panel")

    result = st.session_state.analysis_result

    # Display the brief
    st.markdown(result["brief"])

    # Tool call summary
    with st.expander(f"📊 Reasoning Trace ({result['total_tool_calls']} tool calls)", expanded=False):
        for step in result["steps"]:
            if step["type"] == "tool_call":
                st.markdown(f'<div class="tool-call-box">🔧 <code>{step["tool"]}</code> — {json.dumps(step["input"])[:150]}</div>', unsafe_allow_html=True)
            elif step["type"] == "tool_result":
                st.caption(f"  ↳ Result from {step['tool']}: {step['result'][:200]}...")

    # ── Human Decision Point ──
    st.markdown("---")
    st.markdown("#### Human Decision Point")
    st.caption("The system identified and interpreted. You decide what is material and what to do.")

    action_cols = st.columns(4)
    with action_cols[0]:
        if st.button("🔴 Flag for Credit Review", use_container_width=True):
            entry = {
                "action": "Flag for Credit Review",
                "timestamp": datetime.now().isoformat(),
                "event": event_text[:100] if event_text else "Proactive scan",
            }
            st.session_state.action_log.append(entry)
            st.success("Flagged for Credit Review")

    with action_cols[1]:
        if st.button("📊 Update Valuation Model", use_container_width=True):
            entry = {
                "action": "Update Valuation Model",
                "timestamp": datetime.now().isoformat(),
                "event": event_text[:100] if event_text else "Proactive scan",
            }
            st.session_state.action_log.append(entry)
            st.success("Flagged for Valuation Update")

    with action_cols[2]:
        if st.button("⚠️ Escalate to IC", use_container_width=True):
            entry = {
                "action": "Escalate to Investment Committee",
                "timestamp": datetime.now().isoformat(),
                "event": event_text[:100] if event_text else "Proactive scan",
            }
            st.session_state.action_log.append(entry)
            st.warning("Escalated to Investment Committee")

    with action_cols[3]:
        if st.button("✅ Monitor — No Action", use_container_width=True):
            entry = {
                "action": "Monitor — No Action Required",
                "timestamp": datetime.now().isoformat(),
                "event": event_text[:100] if event_text else "Proactive scan",
            }
            st.session_state.action_log.append(entry)
            st.info("Logged: Monitor Only")

    # Action Log
    if st.session_state.action_log:
        with st.expander("📋 Decision Log", expanded=False):
            for entry in reversed(st.session_state.action_log):
                st.markdown(
                    f'<div class="action-log">**{entry["action"]}** — {entry["timestamp"]}<br>'
                    f'<small>{entry["event"]}</small></div>',
                    unsafe_allow_html=True,
                )
