from typing import List, Dict, Any, Optional

def format_technician_brief(
    appliance_type: str,
    brand_model: Optional[str],
    symptom: str,
    steps_conducted: List[Dict[str, Any]],
    ruled_out: List[str],
    suspected_parts: List[str],
    safety_notes: List[str],
    trade: str
) -> str:
    """
    Renders a formatted Markdown briefing document ready to hand to a technician.
    """
    steps_md = ""
    for idx, step in enumerate(steps_conducted, 1):
        status = step.get("status", "COMPLETED")
        res = step.get("result", "Not specified")
        title = step.get("title", f"Check {idx}")
        steps_md += f"- **Step {idx}: {title}**\n  - Result: *{res}* (Status: {status})\n"
    
    if not steps_md:
        steps_md = "- None (Escalated immediately due to safety/complexity).\n"

    ruled_out_md = "\n".join([f"- {r}" for r in ruled_out]) if ruled_out else "- Needs primary on-site diagnosis."
    suspected_md = "\n".join([f"- {s}" for s in suspected_parts]) if suspected_parts else "- To be determined by multimeter / pressure gauge test."
    safety_md = "\n".join([f"- ⚠️ {n}" for n in safety_notes]) if safety_notes else "- Standard residential precautions."

    return f"""# 📋 Homeowner Diagnostic Brief for Service Technician

**Target Trade**: {trade}  
**Appliance / System**: {appliance_type}  
**Brand / Model**: {brand_model or "Not specified by homeowner"}  

---

### 1. Reported Issue / Primary Symptom
> {symptom}

---

### 2. Pre-Diagnostic Steps Conducted by Homeowner
The homeowner has already verified and ruled out basic issues to save diagnosis time:
{steps_md}

---

### 3. Excluded Causes (Already Ruled Out)
{ruled_out_md}

---

### 4. Suspected Faulty Components / Next Checks
{suspected_md}

---

### 5. Safety & Site Conditions
{safety_md}

*Note for Technician: This brief was generated via the Agentic Home Troubleshooting Assistant to streamline your arrival and reduce repetitive testing.*
"""
