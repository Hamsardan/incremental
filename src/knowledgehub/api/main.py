from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from knowledgehub.services.knowledge_service import answer_question
from knowledgehub.memory.conversation import (
    create_session,
    check_session,
    get_history
)
from knowledgehub.agents.gemini_tool_agent import review_claim
from knowledgehub.workflows.claim_graph import graph, run_assessment

from typing import Literal
from langgraph.types import Command
from knowledgehub.services.review_service import get_review, save_decision,save_audit, get_audit

app = FastAPI()

ALLOWED_ROLES = {"claims_officer", "claims_reviewer"}


class QueryRequest(BaseModel):
    question: str
    session_id: str

class ClaimReviewRequest(BaseModel):
    question: str

class ReviewDecision(BaseModel):
    decision: Literal["approve", "override", "request_more_information"]
    reason: str = ""

@app.post("/sessions")
def new_session(x_user_id: str = Header()):
    session_id = create_session(x_user_id)
    return {"session_id": session_id}


@app.get("/sessions/{session_id}/messages")
def session_messages(session_id: str, x_user_id: str = Header()):
    if not check_session(x_user_id, session_id):
        raise HTTPException(status_code=403, detail="Access denied")

    return {"messages": get_history(session_id)}


@app.post("/knowledge/query")
def knowledge_query(
    request: QueryRequest,
    x_user_id: str = Header(),
    x_user_role: str | None = Header(None)
):
    return answer_question(
        request.question,
        request.session_id,
        x_user_role,
        x_user_id
    )

@app.post("/claims/review")
def claims_review(request: ClaimReviewRequest, x_user_role: str | None = Header(None)):
    if x_user_role not in ALLOWED_ROLES:
        raise HTTPException(status_code=403, detail="Access denied.")

    return review_claim(request.question)


@app.post("/claims/{claim_id}/preliminary-assessment")
def preliminary_assessment(claim_id: str, x_user_role: str | None = Header(None)):
    if x_user_role not in ALLOWED_ROLES:
        raise HTTPException(status_code=403, detail="Access denied.")

    result = run_assessment(claim_id, x_user_role)

    if result["status"] == "claim_not_found":
        raise HTTPException(status_code=404, detail=f"Claim {claim_id} not found.")

    return result


@app.get("/assessments/{thread_id}")
def get_assessment(thread_id: str, x_user_role: str | None = Header(None)):
    if x_user_role not in ALLOWED_ROLES:
        raise HTTPException(status_code=403, detail="Access denied.")

    saved = graph.get_state({"configurable": {"thread_id": thread_id}})

    if not saved.values:
        raise HTTPException(status_code=404, detail="Assessment not found.")

    return {
        "thread_id": thread_id,
        "status": saved.values["status"],
        "report": saved.values.get("preliminary_report")
    }

@app.post("/reviews/{review_id}/decision")
def submit_review(
    review_id: str,
    request: ReviewDecision,
    x_user_id: str = Header(),
    x_user_role: str | None = Header(None)
):
    if x_user_role != "claims_reviewer":
        raise HTTPException(status_code=403, detail="Reviewer access required")

    if request.decision == "override" and not request.reason.strip():
        raise HTTPException(status_code=400, detail="Override reason required")

    review = get_review(review_id)

    if review is None:
        raise HTTPException(status_code=404, detail="Review not found")

    thread_id = review[2]

    config = {"configurable": {"thread_id": thread_id}}

    saved = graph.get_state(config)
    
    if "human_review" not in saved.next:
        raise HTTPException(status_code=409, detail="Review is not awaiting a decision")

    decision = {
        "reviewer_id": x_user_id,
        "decision": request.decision,
        "reason": request.reason
    }

    result = graph.invoke(Command(resume=decision), config=config)

    old_status = saved.values["status"]

    save_decision(review_id, x_user_id, request.decision, request.reason)

    save_audit(
        claim_id=review[1],
        review_id=review_id,
        reviewer_id=x_user_id,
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

@app.get("/cases/{case_id}/audit")
def case_audit(case_id: str, x_user_role: str | None = Header(None)):
    if x_user_role != "claims_reviewer":
        raise HTTPException(status_code=403, detail="Reviewer access required")

    return {"audit": get_audit(case_id)}