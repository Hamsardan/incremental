import json
from knowledgehub.config.settings import settings

CLAIMS_FILE = settings.structured_data_dir / "claims.json"

def get_claim_details(claim_id):
    with open(CLAIMS_FILE, encoding="utf-8") as f:
        claims = json.load(f)

    for claim in claims:
        if claim["claim_id"] == claim_id:
            return {"ok": True, "claim": claim}

    return {"ok": False, "error_code": "CLAIM_NOT_FOUND", "message": f"No claim found for {claim_id}"}