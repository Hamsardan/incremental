from langgraph.types import interrupt


def human_review(state):
    decision = interrupt({
        "review_id": state["review_request"]["review_id"],
        "claim_id": state["claim_id"],
        "report": state["preliminary_report"]
    })

    if decision["decision"] == "approve":
        status = "approved_for_next_step"

    elif decision["decision"] == "override":
        status = "reviewer_override"

    else:
        status = "needs_information"

    return {
        "reviewer_decision": decision,
        "status": status
    }