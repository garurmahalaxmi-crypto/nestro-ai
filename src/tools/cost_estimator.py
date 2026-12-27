from typing import Dict

ESTIMATED_SERVICE_RATES = {
    "refrigerator": {"diy_parts": "$25 - $80", "pro_service": "$180 - $400"},
    "washing_machine": {"diy_parts": "$15 - $60", "pro_service": "$150 - $320"},
    "dryer": {"diy_parts": "$20 - $50", "pro_service": "$130 - $280"},
    "dishwasher": {"diy_parts": "$20 - $70", "pro_service": "$140 - $300"},
    "hvac": {"diy_parts": "$30 - $120", "pro_service": "$250 - $800"},
    "plumbing": {"diy_parts": "$10 - $45", "pro_service": "$150 - $450"},
    "electrical": {"diy_parts": "$15 - $40", "pro_service": "$180 - $400"},
    "default": {"diy_parts": "$20 - $75", "pro_service": "$150 - $350"},
}

def estimate_repair_economics(category: str) -> Dict[str, str]:
    """
    Returns estimated DIY parts cost vs professional technician repair cost.
    """
    cat_key = category.lower().replace(" ", "_")
    for key, val in ESTIMATED_SERVICE_RATES.items():
        if key in cat_key:
            return val
    return ESTIMATED_SERVICE_RATES["default"]
