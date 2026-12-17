from typing import TypedDict


class ClaimAssessmentState(TypedDict):
    claim_id: str
    role: str

    claim: dict
    policy_result: dict
    retrieved_evidence: list[dict]
    estimate: dict

    policy_findings: dict
    evidence_findings: dict

    preliminary_report: dict
    missing_information: list[str]

    errors: list[dict]
    status: str

    review_request: dict
    reviewer_decision: dict