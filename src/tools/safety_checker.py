from typing import Tuple, List
from ..models.schemas import RiskLevel

EMERGENCY_KEYWORDS = [
    "gas smell", "rotten egg", "sparks", "sparking", "flame", "smoke", 
    "burning smell", "electric shock", "shocked me", "electrocuted", 
    "burst pipe", "flooding", "ceiling caving"
]

HIGH_VOLTAGE_OR_PRESSURE = [
    "garage door spring", "capacitor", "main panel", "breaker panel", 
    "freon", "refrigerant", "boiler pressure", "gas line"
]

def check_safety_heuristics(user_complaint: str) -> Tuple[RiskLevel, bool, List[str]]:
    """
    Evaluates input text against known residential hazard patterns.
    Returns:
        (RiskLevel, is_emergency, safety_instructions)
    """
    text = user_complaint.lower()
    instructions = []
    
    # 1. Critical emergencies
    for kw in EMERGENCY_KEYWORDS:
        if kw in text:
            if "gas" in kw or "rotten egg" in kw:
                instructions.append("EMERGENCY: Evacuate the area immediately. Do NOT turn on/off light switches. Call your gas utility emergency number.")
            elif "spark" in kw or "shock" in kw or "burning" in kw:
                instructions.append("SAFETY HAZARD: Turn off the main electrical breaker for this circuit immediately if safe to reach. Do not touch exposed metal.")
            elif "flood" in kw or "burst" in kw:
                instructions.append("WATER EMERGENCY: Turn off the main water shutoff valve immediately to prevent structural damage.")
            return RiskLevel.CRITICAL, True, instructions

    # 2. Moderate to high hazard appliances/components
    for kw in HIGH_VOLTAGE_OR_PRESSURE:
        if kw in text:
            instructions.append("CAUTION: This system involves high stored energy, pressurized gas, or high voltage. DIY repair carries serious personal injury risk.")
            return RiskLevel.MODERATE, False, instructions

    return RiskLevel.SAFE, False, ["Standard safety: Ensure appliance is powered off before handling internal components."]
