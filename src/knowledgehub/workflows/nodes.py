from knowledgehub.tools.claims import get_claim_details
from knowledgehub.tools.policy import lookup_policy_coverage
from knowledgehub.tools.estimates import calculate_repair_estimate

from knowledgehub.retrieval.fusion import hybrid_retrieve
from knowledgehub.ingestion.indexer import get_store
from knowledgehub.retrieval.filters import filter_documents
from knowledgehub.services.review_service import create_review_request



def load_claim(state):
    result = get_claim_details(state["claim_id"])

    if not result["ok"]:
        return {
            "status": "claim_not_found",
            "errors": [result]
        }

    return {
        "claim": result["claim"],
        "status": "claim_loaded"
    }


def check_policy(state):
    claim = state["claim"]

    result = lookup_policy_coverage(
        claim["policy_number"],
        claim["incident_date"],
        claim["damage_type"]
    )

    return {
        "policy_result": result,
        "status": "policy_checked"
    }

def retrieve_evidence(state):
    claim = state["claim"]

    query = (
        f"{claim['damage_type']} insurance coverage exclusions "
        f"claim evidence requirements surveyor inspection"
    )

    store = get_store()
    documents = store.get_by_ids(store.get(include=[])["ids"])

    # Filter retrieval
    allowed = filter_documents(documents, state["role"])

    results = hybrid_retrieve(query, allowed, k=8)

    # Filter final results as well because dense retrieval is unrestricted
    results = filter_documents(results, state["role"])

    return {
        "retrieved_evidence": [
            {
                "document_id": doc.metadata["document_id"],
                "source_type": doc.metadata["source_type"],
                "page": doc.metadata.get("page_label"),
                "content": doc.page_content
            }
            for doc in results
        ],
        "status": "evidence_retrieved"
    }

def calculate_estimate(state):
    claim = state["claim"]

    result = calculate_repair_estimate(
        claim["damage_type"],
        claim["vehicle_type"],
        claim["severity"]
    )

    return {
        "estimate": result,
        "status": "estimate_calculated"
    }

def prepare_assessment(state):
    claim = state["claim"]
    policy = state["policy_result"]
    estimate = state["estimate"]

    report = {
        "claim_id": state["claim_id"],
        "claim_status": claim["claim_status"],
        "policy_status": policy["policy_active_on_incident_date"],
        "coverage_result": policy["coverage_result"],
        "rule_ids": policy["rule_ids"],
        "policy_findings": state["policy_findings"],
        "evidence_findings": state["evidence_findings"],
        "missing_information": claim.get("evidence_missing", []),
        "estimate": estimate,
        "recommendation": "pending_human_review"
    }

    return {
        "preliminary_report": report,
        "missing_information": report["missing_information"],
        "status": "assessment_prepared"
    }

def create_review(state, config):
    thread_id = config["configurable"]["thread_id"]

    review_id = create_review_request(
        state["claim_id"],
        thread_id,
        state["preliminary_report"]
    )

    return {
        "review_request": {
            "review_id": review_id,
            "thread_id": thread_id
        },
        "status": "pending_human_review"
    }