PERMISSIONS = {
    "claims_officer": {
        "access_levels": ["shared", "claims_officer"],
        "actions": ["query", "use_tools", "run_assessment", "submit_for_review"]
    },
    "claims_reviewer": {
        "access_levels": ["shared", "claims_officer", "claims_reviewer"],
        "actions": ["query", "use_tools", "run_assessment", "submit_for_review",
                    "decide_review", "view_audit"]
    }
}


def is_valid_role(role):
    return role in PERMISSIONS


def can(role, action):
    return action in PERMISSIONS.get(role, {}).get("actions", [])


def allowed_levels(role):
    return PERMISSIONS.get(role, {}).get("access_levels", [])