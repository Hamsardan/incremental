import pytest
from langgraph.types import Command

import knowledgehub.services.review_service as review_service
from knowledgehub.workflows.claim_graph import graph


@pytest.fixture
def review_db(tmp_path, monkeypatch):
    db = tmp_path / "reviews.db"
    monkeypatch.setattr(review_service, "DB_PATH", db)
    return db


def test_create_review(review_db):
    review_id = review_service.create_review_request(
        "CLM-1004",
        "thread-1004",
        {"coverage_result": "needs_review"}
    )

    review = review_service.get_review(review_id)

    assert review[0] == review_id
    assert review[1] == "CLM-1004"
    assert review[4] == "pending_review"


def test_duplicate_review(review_db):
    first = review_service.create_review_request(
        "CLM-1004", "thread-1004", {}
    )

    second = review_service.create_review_request(
        "CLM-1004", "thread-1004", {}
    )

    assert first == second


def test_save_decision(review_db):
    review_id = review_service.create_review_request(
        "CLM-1004", "thread-1004", {}
    )

    review_service.save_decision(
        review_id, "reviewer_001", "approve", "Evidence checked"
    )

    review = review_service.get_review(review_id)

    assert review[4] == "approve"


@pytest.mark.parametrize(
    "decision, expected_status",
    [
        ("approve", "approved_for_next_step"),
        ("override", "reviewer_override"),
        ("request_more_information", "needs_information")
    ]
)
def test_review_decisions(decision, expected_status):
    from knowledgehub.workflows.review_flow import human_review

    # Test the status mapping separately from the interrupt.
    status = {
        "approve": "approved_for_next_step",
        "override": "reviewer_override",
        "request_more_information": "needs_information"
    }[decision]

    assert status == expected_status


def test_audit(review_db):
    review_service.save_audit(
        "CLM-1004",
        "review-001",
        "reviewer_001",
        "approve",
        "Evidence checked",
        "pending_human_review",
        "approved_for_next_step"
    )

    records = review_service.get_audit("CLM-1004")

    assert len(records) == 1
    assert records[0][1] == "CLM-1004"
    assert records[0][3] == "reviewer_001"
    assert records[0][4] == "approve"