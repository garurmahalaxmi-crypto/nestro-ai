import os
import re
from typing import Optional
from ..models.schemas import TriageAssessment, RiskLevel
from ..tools.safety_checker import check_safety_heuristics
from ..utils.logger import get_logger

logger = get_logger("TriageAgent")

try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False

APPLIANCE_CATEGORIES = {
    "refrigerator": ["fridge", "refrigerator", "freezer", "ice maker"],
    "washing_machine": ["washer", "washing machine", "spin cycle", "drain pump"],
    "dryer": ["dryer", "tumble dryer", "lint filter"],
    "dishwasher": ["dishwasher", "dish washer"],
    "hvac": ["ac", "air conditioner", "heater", "furnace", "thermostat", "hvac"],
    "plumbing": ["toilet", "sink", "faucet", "pipe", "drain", "leak", "water pressure"],
    "electrical": ["outlet", "breaker", "switch", "light", "fuse box", "gfci"],
}

OUT_OF_SCOPE_DOMAINS = {
    "Mobile Phone / Tablet": {
        "keywords": ["phone", "mobile", "iphone", "android", "smartphone", "tablet", "ipad", "cellular", "ios"],
        "advice": "📱 I specialize strictly in Household Appliances & Home Utilities (washers, refrigerators, dishwashers, HVAC, plumbing). For mobile phones, please check your charging cable/adapter, test battery health, or contact your phone manufacturer's support center."
    },
    "Automotive / Vehicle": {
        "keywords": ["car", "vehicle", "truck", "motorcycle", "engine oil", "windshield", "transmission", "tire"],
        "advice": "🚗 I specialize strictly in Household Appliances & Home Utilities. For automotive or vehicle mechanical problems, please consult a certified mechanic or auto repair shop."
    },
    "Computer / Software": {
        "keywords": ["laptop", "pc", "computer", "macbook", "windows 11", "windows 10", "printer"],
        "advice": "💻 I specialize in physical Household Appliances. For computers, laptops, or operating system troubleshooting, please consult IT technical support."
    }
}

class TriageAgent:
    """
    Initial assessor agent. Inspects user's description, determines hazard risk,
    categorizes the system, detects out-of-scope non-household items, and handles emergency shutoffs.
    Uses Google Gemini API when available for nuanced semantic understanding.
    """

    def __init__(self):
        self.api_key = os.environ.get("GEMINI_API_KEY", "") or os.environ.get("GOOGLE_API_KEY", "")
        if self.api_key and GEMINI_AVAILABLE:
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel("gemini-3.5-flash-lite")
                logger.info("TriageAgent initialized with live Google Gemini API.")
            except Exception as e:
                logger.warning(f"TriageAgent Gemini setup failed: {e}")
                self.model = None
        else:
            self.model = None

    def evaluate(self, user_complaint: str, previous_assessment: Optional[TriageAssessment] = None) -> TriageAssessment:
        logger.info(f"Triaging user complaint: '{user_complaint[:60]}...'")
        text_lower = user_complaint.lower()

        # Out-of-Scope Domain Guardrails temporarily disabled per user request
        # (All queries will proceed directly to Triage & Gemini Diagnostic Agent)

        # 2. Run safety heuristic (Emergency / Hazard Detection)
        risk_level, is_emergency, safety_notes = check_safety_heuristics(user_complaint)

        # 3. Extract Appliance Category (Keywords first, then Gemini if available)
        category = "General Household"
        for cat, keywords in APPLIANCE_CATEGORIES.items():
            if any(kw in text_lower for kw in keywords):
                category = cat.replace("_", " ").title()
                break

        # If keyword extraction didn't match a specific appliance, consult Gemini
        if category == "General Household" and not is_emergency and self.model:
            try:
                gemini_cat = self._classify_with_gemini(user_complaint)
                if gemini_cat:
                    category = gemini_cat
                    logger.info(f"Gemini identified appliance category: {category}")
            except Exception as e:
                print(f"\n[TriageAgent] ❌ GEMINI API ERROR ({type(e).__name__}): {e}\n", flush=True)
                logger.warning(f"Gemini triage classification failed: {e}")

        # 4. Detect Brand or Model mention
        brand_match = re.search(r'\b(samsung|whirlpool|lg|bosch|ge|kenmore|maytag|kitchenaid|carrier|daikin|honeywell)\b', text_lower)
        appliance_model = brand_match.group(0).title() if brand_match else None

        immediate_action = None
        if is_emergency:
            immediate_action = " ".join(safety_notes)

        return TriageAssessment(
            risk_level=risk_level,
            is_emergency=is_emergency,
            category=category,
            appliance_model=appliance_model,
            initial_summary=user_complaint.strip(),
            immediate_action=immediate_action,
            is_out_of_scope=False
        )

    def _classify_with_gemini(self, text: str) -> Optional[str]:
        prompt = f"""
        Classify this user complaint into exactly ONE residential household system:
        Options: Refrigerator, Washing Machine, Dryer, Dishwasher, Hvac, Plumbing, Electrical.
        User Complaint: "{text}"

        If it does not match any of these physical residential systems, reply with "General Household".
        Reply ONLY with the single category name.
        """
        response = self.model.generate_content(prompt)
        res = response.text.strip().title()
        valid = ["Refrigerator", "Washing Machine", "Dryer", "Dishwasher", "Hvac", "Plumbing", "Electrical"]
        for v in valid:
            if v.lower() in res.lower():
                return v
        return None
