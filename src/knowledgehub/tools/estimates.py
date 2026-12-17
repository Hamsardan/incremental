import json
from knowledgehub.config.settings import settings

RATE_CARD_FILE = settings.structured_data_dir / "rate_card.json"


def calculate_repair_estimate(damage_type, vehicle_type, severity):
    with open(RATE_CARD_FILE, encoding="utf-8") as f:
        card = json.load(f)

    damage = card["damage_types"][damage_type]
    if not damage["parts"] and damage["labour_hours"] == 0:
        return {"ok": False, "error_code": "ESTIMATE_NOT_APPLICABLE",
                "message": f"The rate card has no repair items for {damage_type}; loss valuation requires review."}
    
    multiplier = card["severity_multiplier"][severity]

    line_items = [
        {"item": name, "amount": round(price * multiplier, 2)}
        for name, price in damage["parts"].items()
    ]
    parts = sum(item["amount"] for item in line_items)
    labour = round(damage["labour_hours"] * card["labour_rate_per_hour"][vehicle_type] * multiplier, 2)
    tax = round((parts + labour) * card["tax_rate"], 2)

    return {
        "ok": True,
        "currency": card["currency"],
        "line_items": line_items,
        "parts": parts,
        "labour": labour,
        "tax": tax,
        "total": round(parts + labour + tax, 2),
        "assumptions": [
            f"Rate card {card['rate_card_id']} v{card['version']}",
            f"Severity multiplier {multiplier} applied to parts and labour",
            f"Tax at {card['tax_rate'] * 100:.0f}%",
            card["calculation_note"]
        ]
    }
