def route_assessment(state):
    if state["status"] == "claim_not_found":
        return "not_found"

    if not state["policy_result"]["policy_active_on_incident_date"]:
        return "needs_review"

    if state["missing_information"]:
        return "needs_information"

    return "ready_for_human_review" 