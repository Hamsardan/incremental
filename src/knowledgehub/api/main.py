from fastapi import FastAPI, HTTPException, Depends
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel
from typing import Literal

from langgraph.types import Command

from knowledgehub.services.auth_services import signup, login
from knowledgehub.services.knowledge_service import answer_question
from knowledgehub.memory.conversation import (
    create_session,
    check_session,
    get_history
)
from knowledgehub.agents.gemini_tool_agent import review_claim
from knowledgehub.workflows.claim_graph import graph, run_assessment
from knowledgehub.services.review_service import (
    get_review,
    save_decision,
    save_audit,
    get_audit,
    list_pending_reviews
)

app = FastAPI()
security = HTTPBasic()


# ---------- Request Models ----------

class QueryRequest(BaseModel):
    question: str
    session_id: str


class ClaimReviewRequest(BaseModel):
    question: str
    claim_id: str | None = None


class ReviewDecision(BaseModel):
    decision: Literal["approve", "override", "request_more_information"]
    reason: str = ""


class SignupRequest(BaseModel):
    username: str
    password: str
    role: Literal["claims_officer", "claims_reviewer"]


class LoginRequest(BaseModel):
    username: str
    password: str


# ---------- User Validation ----------

def get_current_user(credentials: HTTPBasicCredentials = Depends(security)):
    user = login(credentials.username, credentials.password)

    if not user["ok"]:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    return user

def require_officer(user=Depends(get_current_user)):
    if user["role"] != "claims_officer":
        raise HTTPException(status_code=403, detail="Officer access required")

    return user

def require_reviewer(user=Depends(get_current_user)):
    if user["role"] != "claims_reviewer":
        raise HTTPException(status_code=403, detail="Reviewer access required")

    return user


# ---------- Authentication ----------

@app.post("/auth/signup")
def register(request: SignupRequest):
    return signup(
        request.username,
        request.password,
        request.role
    )


@app.post("/auth/login")
def user_login(request: LoginRequest):
    result = login(request.username, request.password)

    if not result["ok"]:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    session_id = create_session(result["user_id"])

    return {
        "user_id": result["user_id"],
        "role": result["role"],
        "session_id": session_id
    }


# ---------- Sessions ----------

@app.post("/sessions")
def new_session(user=Depends(get_current_user)):
    session_id = create_session(user["user_id"])

    return {"session_id": session_id}


@app.get("/sessions/{session_id}/messages")
def session_messages(session_id: str, user=Depends(get_current_user)):

    if not check_session(user["user_id"], session_id):
        raise HTTPException(status_code=403, detail="Access denied")

    return {"messages": get_history(session_id)}

# ---------- Knowledge RAG ----------

@app.post("/knowledge/query")
def knowledge_query(request: QueryRequest, user=Depends(get_current_user)):

    if not check_session(user["user_id"], request.session_id):
        raise HTTPException(status_code=403, detail="Invalid session")

    return answer_question(
        request.question,
        request.session_id,
        user["role"],
        user["user_id"]
    )

# ---------- Gemini Tool Agent ----------

@app.post("/claims/review")
def claims_review(request: ClaimReviewRequest, user=Depends(get_current_user)):

    return review_claim(request.question, claim_id=request.claim_id)

# ---------- LangGraph Assessment ----------

@app.post("/claims/{claim_id}/preliminary-assessment")
def preliminary_assessment(claim_id: str, user=Depends(require_officer)):

    result = run_assessment(claim_id, user["role"])

    if result["status"] == "claim_not_found":
        raise HTTPException(
            status_code=404,
            detail=f"Claim {claim_id} not found"
        )

    return result


@app.get("/assessments/{thread_id}")
def get_assessment(thread_id: str, user=Depends(get_current_user)):

    saved = graph.get_state({
        "configurable": {"thread_id": thread_id}
    })

    if not saved.values:
        raise HTTPException(status_code=404, detail="Assessment not found")

    return {
        "thread_id": thread_id,
        "status": saved.values["status"],
        "report": saved.values.get("preliminary_report")
    }


# ---------- Human Review ----------

@app.post("/reviews/{review_id}/decision")
def submit_review(
    review_id: str,
    request: ReviewDecision,
    user=Depends(require_reviewer)
):

    if request.decision == "override" and not request.reason.strip():
        raise HTTPException(status_code=400, detail="Override reason required")

    review = get_review(review_id)

    if review is None:
        raise HTTPException(status_code=404, detail="Review not found")

    thread_id = review[2]

    config = {
        "configurable": {"thread_id": thread_id}
    }

    saved = graph.get_state(config)

    if "human_review" not in saved.next:
        raise HTTPException(
            status_code=409,
            detail="Review is not awaiting a decision"
        )

    decision = {
        "reviewer_id": user["user_id"],
        "decision": request.decision,
        "reason": request.reason
    }

    old_status = saved.values["status"]

    result = graph.invoke(
        Command(resume=decision),
        config=config
    )

    save_decision(
        review_id,
        user["user_id"],
        request.decision,
        request.reason
    )

    save_audit(
        claim_id=review[1],
        review_id=review_id,
        reviewer_id=user["user_id"],
        decision=request.decision,
        reason=request.reason,
        old_status=old_status,
        new_status=result["status"]
    )

    return {
        "review_id": review_id,
        "status": result["status"],
        "reviewer_decision": result["reviewer_decision"]
    }

@app.get("/reviews/pending")
def pending_reviews(user=Depends(require_reviewer)):
    return {"reviews": list_pending_reviews()}



# ---------- Audit ----------

@app.get("/cases/{case_id}/audit")
def case_audit(case_id: str, user=Depends(require_reviewer)):

    return {"audit": get_audit(case_id)}