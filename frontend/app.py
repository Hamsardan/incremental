import html
import re
import pandas as pd
import requests
import streamlit as st

API_URL = "http://localhost:8000"

KNOWN_CLAIMS = [
    "CLM-1001 (Windscreen - Minor)",
    "CLM-1002 (Front Bumper - Third-Party Only)",
    "CLM-1003 (Rear Door - Pending Docs)",
    "CLM-1004 (Front Bumper - Moderate)",
    "CLM-1005 (Side Mirror - Expired Policy)",
    "CLM-1006 (Rear Bumper - Third-Party Only)",
    "CLM-1007 (Front Fender - Cancelled Policy)",
    "CLM-1008 (Theft - Major)",
    "CLM-1009 (Engine Failure - Closed)",
    "CLM-1010 (Fire Damage - Major)",
]

SAMPLE_QUESTIONS = [
    "What documents are required when registering a new motor claim?",
    "Does third-party-only cover damage to the policyholder's own vehicle?",
    "What are the standard deductible and plastic-parts depreciation values?",
    "What documents are needed for a theft claim?",
]

st.set_page_config(
    page_title="KnowledgeHub — Northstar Claims",
    page_icon="🛡️",
    layout="wide",
)

st.markdown(
    """
    <style>
    .kh-kpi-card {
        min-height: 98px;
        padding: 16px 18px;
        border-radius: 10px;
        border: 1px solid rgba(128, 128, 128, 0.25);
        border-left: 4px solid rgba(128, 128, 128, 0.45);
        background: rgba(128, 128, 128, 0.06);
        display: flex;
        flex-direction: column;
        justify-content: center;
        gap: 6px;
        box-sizing: border-box;
        margin-bottom: 8px;
    }
    .kh-kpi-card.tone-success { border-left-color: #22c55e; background: rgba(34, 197, 94, 0.08); }
    .kh-kpi-card.tone-warning { border-left-color: #f59e0b; background: rgba(245, 158, 11, 0.08); }
    .kh-kpi-card.tone-danger  { border-left-color: #ef4444; background: rgba(239, 68, 68, 0.08); }
    .kh-kpi-card.tone-info    { border-left-color: #3b82f6; background: rgba(59, 130, 246, 0.08); }
    .kh-kpi-label {
        font-size: 0.80rem;
        font-weight: 500;
        opacity: 0.78;
        line-height: 1.25;
        letter-spacing: 0.01em;
    }
    .kh-kpi-value {
        font-size: 1.15rem;
        font-weight: 650;
        line-height: 1.35;
        word-break: break-word;
    }
    .kh-meta-bar {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin: 8px 0 16px 0;
    }
    .kh-meta-pill {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 5px 10px;
        border-radius: 6px;
        font-size: 0.82rem;
        border: 1px solid rgba(128, 128, 128, 0.24);
        background: rgba(128, 128, 128, 0.08);
    }
    .kh-meta-pill code {
        font-size: 0.80rem;
        padding: 1px 5px;
        border-radius: 4px;
        background: rgba(34, 197, 94, 0.14);
        color: #4ade80;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if "user" not in st.session_state:
    st.session_state.user = None
if "recent_assessments" not in st.session_state:
    st.session_state.recent_assessments = []
if "tool_agent_history" not in st.session_state:
    st.session_state.tool_agent_history = []


# ---------- API helper ----------

def call(method, path, body=None):
    user = st.session_state.user
    auth = (user["username"], user["password"]) if user else None

    try:
        response = requests.request(
            method, API_URL + path, json=body, auth=auth, timeout=180
        )
    except requests.ConnectionError:
        st.error("Cannot reach the API at http://localhost:8000. Is uvicorn running?")
        return None
    except requests.Timeout:
        st.error("The API request timed out. Please try again.")
        return None

    if not response.ok:
        try:
            detail = response.json().get("detail")
        except ValueError:
            detail = response.text
        st.error(f"API Error ({response.status_code}): {detail}")
        return None

    return response.json()


def _dedupe(items):
    return list(dict.fromkeys(str(item) for item in items if item is not None))


def _format_label(value):
    if value is None or value == "":
        return "-"
    return str(value).replace("_", " ").title()


def _format_currency(amount, currency="INR"):
    if amount is None or amount == "-":
        return "-"
    try:
        symbol = "₹" if currency == "INR" else f"{currency} "
        return f"{symbol}{float(amount):,.2f}"
    except (TypeError, ValueError):
        return str(amount)


def _render_kpi_card(container, label, value, tone="neutral"):
    """Render a padded, uniform-height KPI card without ellipsis truncation."""
    safe_label = html.escape(str(label))
    safe_value = html.escape(str(value))
    tone_class = f"tone-{tone}" if tone in {"success", "warning", "danger", "info"} else ""
    container.markdown(
        f"<div class='kh-kpi-card {tone_class}'>"
        f"  <div class='kh-kpi-label'>{safe_label}</div>"
        f"  <div class='kh-kpi-value'>{safe_value}</div>"
        f"</div>",
        unsafe_allow_html=True,
    )


def _status_tone(value):
    val = str(value or "").lower()
    if val in {"active", "covered", "approve", "approved_for_next_step"}:
        return "success"
    if val in {"not_covered", "failed", "inactive"}:
        return "danger"
    if val in {"needs_review", "pending_human_review", "needs_information", "override", "reviewer_override", "request_more_information"}:
        return "warning"
    return "info"


def _claim_id_picker(key_prefix, default_claim="CLM-1004"):
    options = [*KNOWN_CLAIMS, "Custom Claim ID..."]
    default_idx = next(
        (i for i, opt in enumerate(options) if opt.startswith(default_claim)),
        0,
    )
    selected = st.selectbox(
        "Select Claim",
        options,
        index=default_idx,
        key=f"{key_prefix}_select",
    )
    if selected == "Custom Claim ID...":
        return st.text_input(
            "Enter Claim ID",
            default_claim,
            key=f"{key_prefix}_custom",
        ).strip()
    return selected.split(" ", 1)[0]


# ---------- Login / Signup ----------

def login_page():
    st.title("KnowledgeHub — Claims Assistant")

    col_left, _ = st.columns([1.2, 1])
    with col_left:
        login_tab, signup_tab = st.tabs(["Login", "Sign up"])

        with login_tab:
            username = st.text_input("Username", key="login_user")
            password = st.text_input("Password", type="password", key="login_pass")

            if st.button("Login", type="primary", use_container_width=True):
                if not username.strip() or not password:
                    st.warning("Please enter both username and password.")
                else:
                    data = call(
                        "POST",
                        "/auth/login",
                        {"username": username.strip(), "password": password},
                    )
                    if data:
                        st.session_state.user = {
                            "username": username.strip(),
                            "password": password,
                            **data,
                        }
                        st.rerun()

        with signup_tab:
            username = st.text_input("Username", key="signup_user")
            password = st.text_input("Password", type="password", key="signup_pass")
            role = st.selectbox("Role", ["claims_officer", "claims_reviewer"])

            if st.button("Create account", use_container_width=True):
                if not username.strip() or not password:
                    st.warning("Please enter both username and password.")
                else:
                    data = call(
                        "POST",
                        "/auth/signup",
                        {
                            "username": username.strip(),
                            "password": password,
                            "role": role,
                        },
                    )
                    if data and data.get("ok"):
                        st.success("Account created. You can now log in.")
                    elif data:
                        st.error(data.get("error", "Could not create account."))


# ---------- Chat (RAG + memory) ----------

def _render_assistant_rag_response(result):
    answer = result.get("answer", "")
    abstained = result.get("abstained", False) or "INSUFFICIENT_INFORMATION" in answer

    if abstained:
        st.warning(
            "I could not find enough information in the indexed documents you have "
            "access to in order to answer that question."
        )
        cleaned = answer.replace("INSUFFICIENT_INFORMATION", "").strip()
        if cleaned:
            st.markdown(cleaned)
    else:
        st.markdown(answer)

    citations = _dedupe(result.get("citations") or [])
    if citations:
        st.caption("Sources: " + " · ".join(f"`{c}`" for c in citations))

    rewritten = result.get("rewritten_query")
    filters = result.get("applied_filters")
    if rewritten or filters:
        with st.expander("Retrieval details", expanded=False):
            if rewritten:
                st.markdown(f"**Rewritten query:** {rewritten}")
            if filters:
                st.markdown(f"**Applied access filter:** `{filters.get('role', '-')}`")


def _send_chat_question(session_id, question):
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Searching policies, SOPs, and historical claims..."):
            result = call(
                "POST",
                "/knowledge/query",
                {"question": question, "session_id": session_id},
            )
        if result:
            _render_assistant_rag_response(result)


def chat_page():
    st.header("Knowledge Assistant")
    st.caption(
        "Ask questions about Northstar motor policies, SOPs, and historical claims. "
        "Responses are grounded in retrieved documents matching your role permissions."
    )

    session_id = st.session_state.user["session_id"]

    with st.expander("Sample questions", expanded=False):
        cols = st.columns(2)
        for idx, sample in enumerate(SAMPLE_QUESTIONS):
            if cols[idx % 2].button(sample, key=f"sample_q_{idx}", use_container_width=True):
                st.session_state.pending_chat_question = sample

    history = call("GET", f"/sessions/{session_id}/messages")
    for message in (history or {}).get("messages", []):
        if isinstance(message, dict):
            role, content = message["role"], message["content"]
        else:
            role, content = message[0], message[1]

        with st.chat_message(role):
            if role == "assistant" and "INSUFFICIENT_INFORMATION" in content:
                st.warning(
                    "Insufficient information in accessible documents to answer this question."
                )
                cleaned = content.replace("INSUFFICIENT_INFORMATION", "").strip()
                if cleaned:
                    st.markdown(cleaned)
            else:
                st.markdown(content)

    queued = st.session_state.pop("pending_chat_question", None)
    typed = st.chat_input("Ask about policies, SOPs, or past claims...")
    question = typed or queued

    if question:
        _send_chat_question(session_id, question)


# ---------- Gemini tool agent ----------

def tool_agent_page():
    st.header("Claim Tool Agent")
    st.caption(
        "Interactive assistant backed by deterministic claim lookup, policy coverage rules, "
        "and repair rate-card tools. All outputs are preliminary."
    )

    col1, col2 = st.columns([2, 1])
    with col1:
        claim_id = _claim_id_picker("tool_agent")
    with col2:
        preset_action = st.selectbox(
            "Prompt template",
            [
                "Full preliminary assessment",
                "Check policy coverage only",
                "Estimate repair cost",
                "Custom question",
            ],
        )

    templates = {
        "Full preliminary assessment": f"Give a preliminary assessment of claim {claim_id}.",
        "Check policy coverage only": f"Check policy coverage and applicable rules for claim {claim_id}.",
        "Estimate repair cost": f"Fetch claim {claim_id} and calculate the indicative repair estimate.",
        "Custom question": "",
    }

    default_text = templates[preset_action]
    question = st.text_area(
        "Question",
        value=default_text,
        height=90,
        placeholder="Ask the tool agent about a claim (e.g. CLM-1004)...",
    )

    btn_col1, btn_col2 = st.columns([1, 5])
    ask_clicked = btn_col1.button("Ask agent", type="primary", use_container_width=True)
    if btn_col2.button("Clear log"):
        st.session_state.tool_agent_history = []
        st.rerun()

    if ask_clicked:
        if not question.strip():
            st.warning("Please enter a question.")
        else:
            with st.spinner("Calling claim, policy, and rate-card tools..."):
                result = call(
                    "POST",
                    "/claims/review",
                    {"question": question.strip(), "claim_id": claim_id},
                )
            if result:
                st.session_state.tool_agent_history.insert(
                    0,
                    {
                        "claim_id": claim_id,
                        "question": question.strip(),
                        "answer": result.get("answer", ""),
                    },
                )

    for idx, entry in enumerate(st.session_state.tool_agent_history):
        with st.container(border=True):
            claim_prefix = f"`{entry['claim_id']}` · " if entry.get("claim_id") else ""
            st.markdown(f"{claim_prefix}**Q:** {entry['question']}")
            st.divider()
            st.markdown(entry["answer"] or "_No response returned._")


# ---------- LangGraph assessment ----------

def _render_specialist_text(text):
    """Break long specialist markdown blocks into cleaner visual sections if headers exist."""
    if not text or str(text).strip() in ("", "-", "None"):
        st.info("No findings recorded.")
        return

    raw = str(text).strip()
    sections = re.split(r"\n(?=#{1,4}\s|\*\*[A-Z][^*\n]{2,50}:\*\*|\*\*[A-Z][^*\n]{2,50}\*\*)", raw)
    if len(sections) <= 1:
        with st.container(border=True):
            st.markdown(raw)
        return

    for section in sections:
        cleaned = section.strip()
        if not cleaned:
            continue
        with st.container(border=True):
            st.markdown(cleaned)


def _render_estimate_tab(estimate):
    if not estimate:
        st.info("No repair estimate was generated for this claim.")
        return

    if estimate.get("ok") is False:
        st.warning(
            f"**{estimate.get('error_code', 'ESTIMATE_UNAVAILABLE')}**: "
            f"{estimate.get('message', 'Repair estimate is not applicable.')}"
        )
        return

    currency = estimate.get("currency", "INR")
    m1, m2, m3, m4 = st.columns(4)
    _render_kpi_card(m1, "Parts", _format_currency(estimate.get("parts"), currency), "neutral")
    _render_kpi_card(m2, "Labour", _format_currency(estimate.get("labour"), currency), "neutral")
    _render_kpi_card(m3, "Tax", _format_currency(estimate.get("tax"), currency), "neutral")
    _render_kpi_card(m4, "Total Estimate", _format_currency(estimate.get("total"), currency), "info")

    line_items = estimate.get("line_items") or []
    if line_items:
        st.markdown("**Parts Breakdown**")
        df = pd.DataFrame(line_items)
        if "item" in df.columns:
            df["item"] = df["item"].map(_format_label)
        if "amount" in df.columns:
            df["amount"] = df["amount"].map(lambda v: _format_currency(v, currency))
        df.columns = [_format_label(c) for c in df.columns]
        st.dataframe(df, use_container_width=True, hide_index=True)

    assumptions = estimate.get("assumptions") or []
    if assumptions:
        st.markdown("**Assumptions & Notes**")
        for note in assumptions:
            st.markdown(f"- {note}")


def show_assessment(result):
    report = result.get("report") or {}
    estimate = report.get("estimate") or {}
    status = result.get("status", "-")
    coverage = report.get("coverage_result", "-")
    policy_active = report.get("policy_status")

    # Top status banner
    if status == "failed":
        st.error("Assessment workflow failed.")
    elif status == "pending_human_review":
        st.info("Preliminary assessment complete — awaiting human reviewer decision.")
    elif status == "approved_for_next_step":
        st.success("Assessment approved for next step.")
    elif status == "reviewer_override":
        st.warning("Assessment completed with reviewer override.")
    elif status == "needs_information":
        st.warning("Assessment paused — additional information requested.")

    # KPI Summary Row
    col1, col2, col3, col4 = st.columns(4)
    _render_kpi_card(col1, "Workflow Status", _format_label(status), _status_tone(status))
    _render_kpi_card(col2, "Coverage Result", _format_label(coverage), _status_tone(coverage))

    if policy_active is True:
        _render_kpi_card(col3, "Policy on Incident Date", "Active", "success")
    elif policy_active is False:
        _render_kpi_card(col3, "Policy on Incident Date", "Inactive / Outside Period", "danger")
    else:
        _render_kpi_card(col3, "Policy on Incident Date", "-", "neutral")

    if estimate.get("ok") is False:
        _render_kpi_card(col4, "Indicative Estimate", "Not Applicable", "warning")
    else:
        _render_kpi_card(
            col4,
            "Indicative Estimate",
            _format_currency(estimate.get("total"), estimate.get("currency", "INR")),
            "info",
        )

    # Metadata pill bar
    pills = []
    if report.get("claim_id"):
        claim_status_txt = html.escape(_format_label(report.get("claim_status")))
        pills.append(
            f"<span class='kh-meta-pill'><strong>Claim:</strong> "
            f"<code>{html.escape(str(report['claim_id']))}</code> ({claim_status_txt})</span>"
        )
    if report.get("rule_ids"):
        rules_html = " ".join(f"<code>{html.escape(str(r))}</code>" for r in report["rule_ids"])
        pills.append(f"<span class='kh-meta-pill'><strong>Matched Rules:</strong> {rules_html}</span>")
    if result.get("review_id"):
        st.session_state.last_review_id = result["review_id"]
        pills.append(
            f"<span class='kh-meta-pill'><strong>Review ID:</strong> "
            f"<code>{html.escape(str(result['review_id']))}</code></span>"
        )
    if result.get("thread_id"):
        pills.append(
            f"<span class='kh-meta-pill'><strong>Thread ID:</strong> "
            f"<code>{html.escape(str(result['thread_id']))}</code></span>"
        )

    if pills:
        st.markdown(f"<div class='kh-meta-bar'>{''.join(pills)}</div>", unsafe_allow_html=True)

    # Structured Tabbed Report (replaces single giant text block)
    tab_overview, tab_policy, tab_evidence, tab_estimate, tab_raw = st.tabs(
        [
            "Overview & Missing Info",
            "Policy Specialist",
            "Evidence Specialist",
            "Repair Estimate",
            "Raw JSON & Trace",
        ]
    )

    with tab_overview:
        c_left, c_right = st.columns(2)
        with c_left:
            with st.container(border=True):
                st.subheader("Claim & Recommendation")
                st.markdown(f"- **Claim ID:** `{report.get('claim_id', '-')}`")
                st.markdown(f"- **Claim Status:** `{report.get('claim_status', '-')}`")
                st.markdown(f"- **Coverage Result:** `{coverage}`")
                st.markdown(f"- **Recommendation:** `{report.get('recommendation', '-')}`")
                if report.get("rule_ids"):
                    st.markdown(
                        "- **Rule IDs:** " + ", ".join(f"`{r}`" for r in report["rule_ids"])
                    )
        with c_right:
            with st.container(border=True):
                st.subheader("Missing Information")
                missing = report.get("missing_information") or []
                if missing:
                    for item in missing:
                        st.warning(f"Missing: `{_format_label(item)}` ({item})")
                else:
                    st.success("No missing information flagged on this claim.")

    with tab_policy:
        st.subheader("Policy Specialist Findings")
        _render_specialist_text(report.get("policy_findings"))

    with tab_evidence:
        st.subheader("Evidence Specialist Findings")
        _render_specialist_text(report.get("evidence_findings"))

    with tab_estimate:
        st.subheader("Indicative Repair Estimate")
        _render_estimate_tab(estimate)

    with tab_raw:
        st.subheader("Preliminary Report JSON")
        st.json(report)
        if result.get("trace"):
            st.subheader("Execution Trace")
            st.dataframe(pd.DataFrame(result["trace"]), use_container_width=True, hide_index=True)
        if result.get("errors"):
            st.subheader("Errors")
            st.json(result["errors"])


def assessment_page():
    st.header("Preliminary Assessment")
    st.caption("Run the multi-agent LangGraph claim assessment workflow or inspect a saved thread.")

    col_pick, col_btn = st.columns([3, 1])
    with col_pick:
        claim_id = _claim_id_picker("assessment")
    with col_btn:
        st.write("")
        st.write("")
        run_clicked = st.button("Run assessment", type="primary", use_container_width=True)

    if run_clicked:
        if not claim_id:
            st.warning("Please enter a Claim ID.")
        else:
            with st.spinner(f"Running LangGraph workflow for {claim_id}..."):
                res = call("POST", f"/claims/{claim_id}/preliminary-assessment")
            if res:
                st.session_state.assessment = res
                if res.get("thread_id"):
                    entry = {
                        "label": f"{claim_id} — {res['thread_id']} ({res.get('status')})",
                        "thread_id": res["thread_id"],
                    }
                    st.session_state.recent_assessments = [
                        entry,
                        *[
                            item
                            for item in st.session_state.recent_assessments
                            if item["thread_id"] != res["thread_id"]
                        ],
                    ][:10]

    if st.session_state.get("assessment"):
        show_assessment(st.session_state.assessment)

    st.divider()
    with st.expander("Load saved assessment by Thread ID", expanded=False):
        recent = st.session_state.recent_assessments
        if recent:
            selected_recent = st.selectbox(
                "Recent assessments in this session",
                ["-- Select recent --", *[r["label"] for r in recent]],
            )
            default_thread = (
                next((r["thread_id"] for r in recent if r["label"] == selected_recent), "")
                if selected_recent != "-- Select recent --"
                else ""
            )
        else:
            default_thread = ""

        thread_id = st.text_input("Thread ID", value=default_thread, key="load_thread_id")

        if st.button("Load saved assessment") and thread_id.strip():
            saved = call("GET", f"/assessments/{thread_id.strip()}")
            if saved:
                show_assessment(saved)


# ---------- Human review (reviewer only) ----------

def review_page():
    col_head, col_ref = st.columns([4, 1])
    col_head.header("Human Review")
    if col_ref.button("Refresh", use_container_width=True):
        st.rerun()

    data = call("GET", "/reviews/pending")
    reviews = data["reviews"] if data else []

    if not reviews:
        st.info("No pending reviews.")
        return

    st.caption(f"{len(reviews)} pending review(s) awaiting decision.")

    options = {
        f"{r['claim_id']} | {r['created_at'][:19].replace('T', ' ')} | {r['review_id'][:8]}": r
        for r in reviews
    }

    selected = st.selectbox("Select pending review", list(options))
    review = options[selected]

    assessment = call("GET", f"/assessments/{review['thread_id']}")
    if assessment:
        show_assessment(assessment)

    st.divider()
    with st.container(border=True):
        st.subheader("Submit Reviewer Decision")
        decision = st.radio(
            "Decision",
            ["approve", "override", "request_more_information"],
            format_func=lambda d: {
                "approve": "Approve — proceed to next workflow step",
                "override": "Override — override preliminary recommendation (reason required)",
                "request_more_information": "Request More Information — hold for missing evidence",
            }[d],
        )

        reason = st.text_area(
            "Reviewer Reason / Notes",
            placeholder="Provide justification for your decision (mandatory for override)...",
        )

        if st.button("Submit decision", type="primary"):
            if decision == "override" and not reason.strip():
                st.warning("A reason is required when overriding the preliminary recommendation.")
            else:
                result = call(
                    "POST",
                    f"/reviews/{review['review_id']}/decision",
                    {"decision": decision, "reason": reason.strip()},
                )
                if result:
                    st.success(f"Review completed: {_format_label(result['status'])}")
                    st.rerun()


# ---------- Audit (reviewer only) ----------

def audit_page():
    st.header("Audit Trail")
    st.caption("Inspect historical reviewer decisions and status transitions for a claim.")

    col_pick, col_btn = st.columns([3, 1])
    with col_pick:
        claim_id = _claim_id_picker("audit")
    with col_btn:
        st.write("")
        st.write("")
        load_clicked = st.button("Load audit", type="primary", use_container_width=True)

    if load_clicked and claim_id:
        data = call("GET", f"/cases/{claim_id}/audit")

        if data and data["audit"]:
            columns = [
                "ID",
                "Claim ID",
                "Review ID",
                "Reviewer ID",
                "Decision",
                "Reason",
                "Old Status",
                "New Status",
                "Timestamp",
            ]
            df = pd.DataFrame(data["audit"], columns=columns)

            m1, m2, m3 = st.columns(3)
            _render_kpi_card(m1, "Total Audit Events", len(df), "info")
            _render_kpi_card(m2, "Latest Decision", _format_label(df.iloc[-1]["Decision"]), _status_tone(df.iloc[-1]["Decision"]))
            _render_kpi_card(m3, "Current Status", _format_label(df.iloc[-1]["New Status"]), _status_tone(df.iloc[-1]["New Status"]))

            st.dataframe(df, use_container_width=True, hide_index=True)
        elif data:
            st.info(f"No audit records found for {claim_id}.")


# ---------- Main ----------

if st.session_state.user is None:
    login_page()
else:
    user = st.session_state.user
    st.sidebar.title("KnowledgeHub")
    st.sidebar.markdown(f"**User:** {user['username']}")
    st.sidebar.caption(f"Role: `{user['role']}`")
    st.sidebar.caption(f"Session: `{user['session_id'][:8]}...`")
    st.sidebar.divider()

    pages = {
        "Knowledge Chat": chat_page,
        "Claim Tool Agent": tool_agent_page,
    }

    if user["role"] == "claims_officer":
        pages["Preliminary Assessment"] = assessment_page

    if user["role"] == "claims_reviewer":
        pages["Human Review"] = review_page
        pages["Audit Trail"] = audit_page

    choice = st.sidebar.radio("Navigation", list(pages))

    st.sidebar.divider()
    if st.sidebar.button("Logout", use_container_width=True):
        st.session_state.clear()
        st.rerun()

    pages[choice]()
