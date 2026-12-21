from langgraph.graph import StateGraph, START, END

from knowledgehub.workflows.state import ClaimAssessmentState
from knowledgehub.workflows.nodes import (
    load_claim,
    check_policy,
    retrieve_evidence,
    calculate_estimate,
    prepare_assessment,
    create_review 
)
from knowledgehub.agents.policy_specialist import policy_specialist
from knowledgehub.agents.evidence_specialist import evidence_specialist
from knowledgehub.workflows.review_flow import human_review
from knowledgehub.workflows.routing import route_assessment

import sqlite3
from langgraph.checkpoint.sqlite import SqliteSaver
from knowledgehub.config.settings import settings

import time
import uuid
import logging

logger = logging.getLogger("workflow")


def route_after_load(state):
    if state["status"] == "claim_not_found":
        return "not_found"
    return "continue"


def final_route(state):
    return {"status": route_assessment(state)}


builder = StateGraph(ClaimAssessmentState)

builder.add_node("load_claim", load_claim)
builder.add_node("check_policy", check_policy)
builder.add_node("retrieve_evidence", retrieve_evidence)
builder.add_node("policy_specialist", policy_specialist)
builder.add_node("evidence_specialist", evidence_specialist)
builder.add_node("calculate_estimate", calculate_estimate)
builder.add_node("prepare_assessment", prepare_assessment)
builder.add_node("create_review", create_review)
builder.add_node("human_review", human_review)
builder.add_node("final_route", final_route)

builder.add_edge(START, "load_claim")

builder.add_conditional_edges(
    "load_claim",
    route_after_load,
    {
        "not_found": END,
        "continue": "check_policy"
    }
)

builder.add_edge("check_policy", "retrieve_evidence")
builder.add_edge("retrieve_evidence", "policy_specialist")
builder.add_edge("policy_specialist", "evidence_specialist")
builder.add_edge("evidence_specialist", "calculate_estimate")
builder.add_edge("calculate_estimate", "prepare_assessment")
builder.add_edge("prepare_assessment", "final_route")
builder.add_edge("final_route", "create_review")
builder.add_edge("create_review", "human_review")
builder.add_edge("human_review", END)
conn = sqlite3.connect(
    settings.checkpoint_db,
    check_same_thread=False
)

checkpointer = SqliteSaver(conn)

graph = builder.compile(checkpointer=checkpointer)

def run_assessment(claim_id: str, role: str):
    thread_id = f"assessment-{claim_id}-{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 20}

    initial_state = {"claim_id": claim_id, "role": role, "status": "started"}

    trace = []
    start = time.perf_counter()

    try:
        for update in graph.stream(initial_state, config=config, stream_mode="updates"):
            if "__interrupt__" in update:
                break
            for node_name, node_output in update.items():
                duration = round(time.perf_counter() - start, 3)

                trace.append({
                    "node": node_name,
                    "status": "success",
                    "duration": duration,
                    "updated": list((node_output or {}).keys())
                })

                logger.info("node=%s status=success duration=%.3fs", node_name, duration)
                start = time.perf_counter()

    except Exception as error:
        failed_node = graph.get_state(config).next
        trace.append({"node": failed_node, "status": "failed", "error": str(error)})
        logger.error("node=%s status=failed error=%s", failed_node, error)

        return {"thread_id": thread_id, "status": "failed", "trace": trace}

    final_state = graph.get_state(config).values
    saved = graph.get_state(config)

    if saved.next:
        return {
            "thread_id": thread_id,
            "status": "pending_human_review",
            "review_id": saved.values["review_request"]["review_id"],
            "report": saved.values["preliminary_report"]
        }

    return {
        "thread_id": thread_id,
        "status": final_state["status"],
        "report": final_state.get("preliminary_report"),
        "errors": final_state.get("errors", []),
        "trace": trace
    }