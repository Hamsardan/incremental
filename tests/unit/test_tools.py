import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[2] / "src"))

import pytest
from pydantic import ValidationError
from knowledgehub.schemas.tools import CoverageRequest, EstimateRequest
from knowledgehub.tools.claims import get_claim_details
from knowledgehub.tools.policy import lookup_policy_coverage
from knowledgehub.tools.estimates import calculate_repair_estimate


def test_unknown_claim():
    assert get_claim_details("CLM-9999")["error_code"] == "CLAIM_NOT_FOUND"


def test_active_comprehensive_front_bumper():
    r = lookup_policy_coverage("POLICY-5004", "2026-10-18", "front_bumper")
    assert r["policy_active_on_incident_date"] is True
    assert r["coverage_result"] == "covered"


def test_expired_policy():
    r = lookup_policy_coverage("POLICY-5005", "2026-03-01", "front_bumper")
    assert r["coverage_result"] == "not_covered"


def test_cancelled_policy():
    r = lookup_policy_coverage("POLICY-5007", "2026-09-01", "front_bumper")
    assert r["policy_active_on_incident_date"] is False


def test_third_party_only():
    r = lookup_policy_coverage("POLICY-5002", "2026-05-01", "front_bumper")
    assert r["rule_ids"] == ["R2_THIRD_PARTY_ONLY"]


def test_estimate_is_deterministic():
    a = calculate_repair_estimate("front_bumper", "hatchback", "moderate")
    b = calculate_repair_estimate("front_bumper", "hatchback", "moderate")
    assert a["total"] == b["total"] == 29500


def test_invalid_inputs_rejected():
    with pytest.raises(ValidationError):
        CoverageRequest(policy_number="POLICY-5004", incident_date="18/10/2026", damage_type="front_bumper")
    with pytest.raises(ValidationError):
        EstimateRequest(damage_type="front_bumper", vehicle_type="truck", severity="moderate")