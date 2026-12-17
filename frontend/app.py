import requests
import pandas as pd
import streamlit as st

API_URL = "http://localhost:8000"

st.set_page_config(page_title="KnowledgeHub", layout="wide")

if "user" not in st.session_state:
    st.session_state.user = None


# ---------- API helper ----------

def call(method, path, body=None):
    user = st.session_state.user
    auth = (user["username"], user["password"]) if user else None

    try:
        response = requests.request(method, API_URL + path, json=body, auth=auth, timeout=180)
    except requests.ConnectionError:
        st.error("Cannot reach the API. Is uvicorn running?")
        return None

    if not response.ok:
        try:
            detail = response.json().get("detail")
        except ValueError:
            detail = response.text
        st.error(f"{response.status_code}: {detail}")
        return None

    return response.json()


# ---------- Login / Signup ----------

def login_page():
    st.title("KnowledgeHub – Northstar Claims Assistant")
    login_tab, signup_tab = st.tabs(["Login", "Sign up"])

    with login_tab:
        username = st.text_input("Username", key="login_user")
        password = st.text_input("Password", type="password", key="login_pass")

        if st.button("Login"):
            data = call("POST", "/auth/login", {"username": username, "password": password})
            if data:
                st.session_state.user = {"username": username, "password": password, **data}
                st.rerun()

    with signup_tab:
        username = st.text_input("Username", key="signup_user")
        password = st.text_input("Password", type="password", key="signup_pass")
        role = st.selectbox("Role", ["claims_officer", "claims_reviewer"])

        if st.button("Create account"):
            data = call("POST", "/auth/signup", {"username": username, "password": password, "role": role})
            if data and data.get("ok"):
                st.success("Account created. You can now log in.")
            elif data:
                st.error(data.get("error"))


# ---------- Chat (RAG + memory) ----------

def chat_page():
    st.header("Knowledge Assistant")
    session_id = st.session_state.user["session_id"]

    history = call("GET", f"/sessions/{session_id}/messages")
    for message in (history or {}).get("messages", []):
        if isinstance(message, dict):
            role, content = message["role"], message["content"]
        else:
            role, content = message[0], message[1]

        with st.chat_message(role):
            st.markdown(content)
    question = st.chat_input("Ask about policies, SOPs or past claims")

    if question:
        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
            with st.spinner("Searching documents..."):
                result = call("POST", "/knowledge/query", {"question": question, "session_id": session_id})

            if result:
                st.markdown(result["answer"])
                if result.get("citations"):
                    st.caption("Sources: " + ", ".join(map(str, result["citations"])))


# ---------- Gemini tool agent ----------

def tool_agent_page():
    st.header("Claim Tool Agent")
    question = st.text_area("Question", "Give a preliminary assessment of claim CLM-1004.")

    if st.button("Ask agent"):
        with st.spinner("Calling tools..."):
            result = call("POST", "/claims/review", {"question": question})

        if result:
            st.markdown(result["answer"])


# ---------- LangGraph assessment ----------

def show_assessment(result):
    report = result.get("report") or {}
    estimate = report.get("estimate") or {}

    col1, col2, col3 = st.columns(3)
    col1.metric("Workflow status", result.get("status", "-"))
    col2.metric("Coverage", report.get("coverage_result", "-"))
    col3.metric("Indicative estimate", f"₹{estimate.get('total', '-')}")

    if result.get("review_id"):
        st.session_state.last_review_id = result["review_id"]
        st.info(f"Review ID: {result['review_id']}")

    if result.get("thread_id"):
        st.caption(f"Thread ID: {result['thread_id']}")

    st.subheader("Policy Specialist")
    st.markdown(str(report.get("policy_findings", "-")))

    st.subheader("Evidence Specialist")
    st.markdown(str(report.get("evidence_findings", "-")))

    st.subheader("Missing information")
    for item in report.get("missing_information", []):
        st.write(f"- {item}")

    with st.expander("Full report"):
        st.json(report)

    if result.get("trace"):
        with st.expander("Execution trace"):
            st.dataframe(result["trace"])


def assessment_page():
    st.header("Preliminary Assessment")
    claim_id = st.text_input("Claim ID", "CLM-1004")

    if st.button("Run assessment"):
        with st.spinner("Running LangGraph workflow..."):
            st.session_state.assessment = call("POST", f"/claims/{claim_id}/preliminary-assessment")

    if st.session_state.get("assessment"):
        show_assessment(st.session_state.assessment)

    st.divider()
    st.subheader("Load saved assessment")
    thread_id = st.text_input("Thread ID")

    if st.button("Load") and thread_id:
        saved = call("GET", f"/assessments/{thread_id}")
        if saved:
            show_assessment(saved)


# ---------- Human review (reviewer only) ----------

def review_page():
    st.header("Human Review")

    data = call("GET", "/reviews/pending")
    reviews = data["reviews"] if data else []

    if not reviews:
        st.info("No pending reviews.")
        return

    options = {
        f"{r['claim_id']} | {r['created_at']}": r
        for r in reviews
    }

    selected = st.selectbox("Select pending review", list(options))
    review = options[selected]

    st.write("Claim:", review["claim_id"])

    assessment = call(
        "GET",
        f"/assessments/{review['thread_id']}"
    )

    if assessment:
        show_assessment(assessment)

    decision = st.radio(
        "Decision",
        ["approve", "override", "request_more_information"]
    )

    reason = st.text_area("Reason")

    if st.button("Submit decision"):
        result = call(
            "POST",
            f"/reviews/{review['review_id']}/decision",
            {"decision": decision, "reason": reason}
        )

        if result:
            st.success(f"Review completed: {result['status']}")
            st.rerun()


# ---------- Audit (reviewer only) ----------

def audit_page():
    st.header("Audit Trail")
    claim_id = st.text_input("Claim ID", "CLM-1004")

    if st.button("Load audit"):
        data = call("GET", f"/cases/{claim_id}/audit")

        if data and data["audit"]:
            columns = ["id", "claim_id", "review_id", "reviewer_id", "decision",
                       "reason", "old_status", "new_status", "timestamp"]
            st.dataframe(pd.DataFrame(data["audit"], columns=columns))
        elif data:
            st.info("No audit records for this claim.")


# ---------- Main ----------

if st.session_state.user is None:
    login_page()
else:
    user = st.session_state.user
    st.sidebar.write(f"**{user['username']}**")
    st.sidebar.caption(user["role"])

    pages = {
        "Chat": chat_page,
        "Claim tool agent": tool_agent_page,
    }
    
    if user["role"] == "claims_officer":
        pages["Assessment"] = assessment_page

    if user["role"] == "claims_reviewer":
        pages["Human review"] = review_page
        pages["Audit trail"] = audit_page

    choice = st.sidebar.radio("Go to", list(pages))

    if st.sidebar.button("Logout"):
        st.session_state.clear()
        st.rerun()

    pages[choice]()