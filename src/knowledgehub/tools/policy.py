import json
from datetime import date
from knowledgehub.config.settings import settings

DATA = settings.structured_data_dir

ACCIDENTAL_BODY_DAMAGE = ["front_bumper", "rear_bumper", "windscreen", "rear_door", "side_mirror", "front_fender"]
EXCLUSIONS_CHECKED = ["wear_and_tear", "mechanical_breakdown_without_accident", "intentional_damage"]

# Policy wordings that support each rule
RULE_CLAUSES = {
    "PERIOD-001": ["POL-006"],
    "CANCEL-001": ["POL-006"],
    "TP-OWN-001": ["POL-002"],
    "OD-ACC-001": ["POL-001", "POL-003", "POL-005"],
    "WEAR-001": ["POL-001"],
    "THEFT-001": ["POL-001", "POL-004"],
    "FIRE-001": ["POL-001", "POL-004"],
}


def load(name):
    with open(DATA / name, encoding="utf-8") as f:
        return json.load(f)


def pick_rule(policy, incident, damage_type):
    start = date.fromisoformat(policy["effective_date"])
    end = date.fromisoformat(policy["expiry_date"])
    cancelled = policy["cancelled_effective_date"]

    if incident < start or incident > end:
        return "PERIOD-001"
    if cancelled and date.fromisoformat(cancelled) <= incident:
        return "CANCEL-001"
    if policy["policy_type"] == "third_party_only":
        return "TP-OWN-001"
    if damage_type == "engine_failure":
        return "WEAR-001"
    if damage_type == "theft":
        return "THEFT-001"
    if damage_type == "fire_damage":
        return "FIRE-001"
    if damage_type in ACCIDENTAL_BODY_DAMAGE:
        return "OD-ACC-001"
    return None


def lookup_policy_coverage(policy_number, incident_date, damage_type):
    policy = next((p for p in load("policies.json") if p["policy_number"] == policy_number), None)
    if policy is None:
        return {"ok": False, "error_code": "POLICY_NOT_FOUND", "message": f"No policy found for {policy_number}"}

    incident = date.fromisoformat(str(incident_date))
    rule_id = pick_rule(policy, incident, damage_type)
    rules = {r["rule_id"]: r for r in load("coverage_rules.json")["rules"]}

    if rule_id:
        result, reason = rules[rule_id]["result"], rules[rule_id]["reason"]
    else:
        result, reason = "needs_review", "No rule matched; manual review required."

    return {
        "ok": True,
        "policy_number": policy_number,
        "policy_type": policy["policy_type"],
        "policy_active_on_incident_date": rule_id not in ["PERIOD-001", "CANCEL-001"],
        "coverage_result": result,
        "applicable_clauses": RULE_CLAUSES.get(rule_id, []),
        "exclusions_checked": EXCLUSIONS_CHECKED,
        "rule_ids": [rule_id] if rule_id else [],
        "deductible_inr": policy["deductible_inr"],
        "insured_declared_value": policy["insured_declared_value"],
        "reason": reason
    }