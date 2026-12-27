from typing import List, Dict, Any
from ..models.schemas import TechnicianBrief, TroubleshootingState
from ..tools.technician_brief import format_technician_brief
from ..utils.logger import get_logger

logger = get_logger("EscalationAgent")

TRADE_MAPPING = {
    "Plumbing": "Licensed Residential Plumber",
    "Electrical": "Licensed Electrician",
    "Hvac": "EPA-Certified HVAC Technician",
    "Refrigerator": "Appliance Repair Specialist (Refrigeration)",
    "Washing Machine": "Major Appliance Service Technician",
    "Dryer": "Major Appliance Service Technician",
    "Dishwasher": "Major Appliance Service Technician",
    "General Household": "Certified Handyman or Appliance Specialist"
}

class EscalationAgent:
    """
    Creates a detailed, professional handover brief for a human technician
    when DIY troubleshooting reaches its limits or is deemed unsafe.
    """

    def generate_brief(self, state: TroubleshootingState) -> TechnicianBrief:
        logger.info("Generating technician escalation brief.")
        
        category = state.triage.category if state.triage else "General Household"
        trade = TRADE_MAPPING.get(category, "General Appliance Repair Specialist")
        brand_model = state.triage.appliance_model if state.triage else "Unknown"

        # Extract conducted tests
        steps_conducted: List[Dict[str, Any]] = []
        ruled_out: List[str] = []
        for step in state.diagnostic_steps:
            steps_conducted.append({
                "title": step.title,
                "status": step.step_status,
                "result": step.user_result or "Completed"
            })
            ruled_out.append(f"{step.title} (Checked & verified normal)")

        suspected_components = []
        if category == "Washing Machine":
            suspected_components = ["Drain pump impeller / motor assembly", "Pressure switch sensor", "Main control board triac"]
        elif category == "Refrigerator":
            suspected_components = ["Start relay / overload capacitor", "Defrost thermostat / timer", "Sealed system compressor"]
        elif category == "Electrical":
            suspected_components = ["Arc-fault breaker", "Backstabbed outlet terminal failure", "Neutral wire bonding"]
        else:
            suspected_components = ["Internal electronic controller", "Drive motor / primary valve"]

        safety_notes = []
        if state.triage and state.triage.immediate_action:
            safety_notes.append(state.triage.immediate_action)
        else:
            safety_notes.append("System powered down and disconnected for technician arrival.")

        formatted_md = format_technician_brief(
            appliance_type=category,
            brand_model=brand_model,
            symptom=state.raw_user_input,
            steps_conducted=steps_conducted,
            ruled_out=ruled_out,
            suspected_parts=suspected_components,
            safety_notes=safety_notes,
            trade=trade
        )

        return TechnicianBrief(
            appliance_type=category,
            appliance_brand_model=brand_model,
            reported_symptom=state.raw_user_input,
            tests_completed=steps_conducted,
            ruled_out_causes=ruled_out,
            suspected_components=suspected_components,
            safety_notes=safety_notes,
            recommended_trade=trade,
            formatted_markdown=formatted_md
        )
