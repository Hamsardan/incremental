import uuid

import pytest
from langchain_core.documents import Document

import knowledgehub.workflows.nodes as nodes
import knowledgehub.agents.policy_specialist as policy_module
import knowledgehub.agents.evidence_specialist as evidence_module
from knowledgehub.workflows.nodes import (
    load_claim,
    check_policy,
    calculate_estimate,
    prepare_assessment,
)
from knowledgehub.workflows.routing import route_assessment
from knowledgehub.workflows.claim_graph import graph


# ---------- Fakes (no Gemini, no ChromaDB) ----------

class FakeChain:
    def __init__(self):
        self.calls = 0

    def invoke(self, inputs):
        self.calls += 1
        return "fake findings"


class FakeStore:
    def get(self, include=None):
        return {"ids": []}

    def get_by_ids(self, ids):
        return []


FAKE_DOCS = [
    Document(page_content="Own damage clause", metadata={"document_id": "POL-001", "source_type": "policy", "page_label": "1"}),
    Document(page_content="Photo evidence step", metadata={"document_id": "SOP-002", "source_type": "sop", "page_label": "1"}),
]


@pytest.fixture
def fakes(monkeypatch):
    policy_chain = FakeChain()
    evidence_chain = FakeChain()

    monkeypatch.setattr(policy_module, "chain", policy_chain)
    monkeypatch.setattr(evidence_module, "chain", evidence_chain)
    monkeypatch.setattr(nodes, "get_store", lambda: FakeStore())
    monkeypatch.setattr(nodes, "filter_documents", lambda docs, role: docs)
    monkeypatch.setattr(nodes, "hybrid_retrieve", lambda query, docs, k=8: FAKE_DOCS)

    return policy_chain, evidence_chain


def run_graph(claim_id):
    config = {"configurable": {"thread_id": f"test-{uuid.uuid4().hex[:8]}"}}
    result = graph.invoke(
        {"claim_id": claim_id, "role": "claims_officer", "status": "started"},
        config=config,
    )
    return result, config


# ---------- Routing (pure logic) ----------

def test_route_not_found():
    assert route_assessment({"status": "claim_not_found"}) == "not_found"


def test_route_inactive_policy():
    state = {
        "status": "assessment_prepared",
        "policy_result": {"policy_active_on_incident_date": False},
        "missing_information": [],
    }
    assert route_assessment(state) == "needs_review"


def test_route_missing_information():
    state = {
        "status": "assessment_prepared",
        "policy_result": {"policy_active_on_incident_date": True},
        "missing_information": ["police report"],
    }
    assert route_assessment(state) == "needs_information"


def test_route_ready_for_human_review():
    state = {
        "status": "assessment_prepared",
        "policy_result": {"policy_active_on_incident_date": True},
        "missing_information": [],
    }
    assert route_assessment(state) == "ready_for_human_review"


# ---------- Individual nodes ----------

def test_load_claim_known():
    result = load_claim({"claim_id": "CLM-1004"})
    assert result["status"] == "claim_loaded"
    assert result["claim"]["policy_number"] == "POLICY-5004"


def test_load_claim_unknown():
    result = load_claim({"claim_id": "CLM-9999"})
    assert result["status"] == "claim_not_found"
    assert result["errors"][0]["error_code"] == "CLAIM_NOT_FOUND"


def test_estimate_clm_1004():
    state = {"claim_id": "CLM-1004"}
    state.update(load_claim(state))
    result = calculate_estimate(state)
    assert result["estimate"]["total"] == 29500


def test_prepare_assessment_keeps_tool_results():
    state = {"claim_id": "CLM-1004"}
    state.update(load_claim(state))
    state.update(check_policy(state))
    state.update(calculate_estimate(state))
    state["policy_findings"] = "fake"
    state["evidence_findings"] = "fake"

    report = prepare_assessment(state)["preliminary_report"]

    assert report["coverage_result"] == state["policy_result"]["coverage_result"]
    assert report["estimate"] == state["estimate"]
    assert report["recommendation"] == "pending_human_review"


# ---------- Full graph ----------

def test_graph_known_claim_completes(fakes):
    policy_chain, evidence_chain = fakes
    result, _ = run_graph("CLM-1004")

    assert result["preliminary_report"]["claim_id"] == "CLM-1004"
    assert result["status"] in {"needs_review", "needs_information", "ready_for_human_review"}
    assert policy_chain.calls == 1
    assert evidence_chain.calls == 1


def test_graph_unknown_claim_stops_early(fakes):
    policy_chain, evidence_chain = fakes
    result, _ = run_graph("CLM-9999")

    assert result["status"] == "claim_not_found"
    assert "preliminary_report" not in result
    assert policy_chain.calls == 0
    assert evidence_chain.calls == 0


def test_graph_expired_policy_needs_review(fakes):
    result, _ = run_graph("CLM-1005")

    assert result["policy_result"]["policy_active_on_incident_date"] is False
    assert result["status"] == "needs_review"


def test_graph_state_is_checkpointed(fakes):
    result, config = run_graph("CLM-1004")

    saved = graph.get_state(config)

    assert saved.values["status"] == result["status"]
    assert saved.next == ()