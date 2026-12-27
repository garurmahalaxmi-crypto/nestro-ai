from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class RiskLevel(str, Enum):
    SAFE = "SAFE"
    MODERATE = "MODERATE"
    CRITICAL = "CRITICAL"


class DecisionVerdict(str, Enum):
    FIX_IT = "FIX_IT"
    CALL_SOMEONE = "CALL_SOMEONE"
    NEED_MORE_INFO = "NEED_MORE_INFO"


class DiagnosisStep(BaseModel):
    step_number: int = Field(..., description="Sequential index of this diagnostic check")
    title: str = Field(..., description="Short descriptive title of the check")
    instruction: str = Field(..., description="Clear, plain-language instruction for the homeowner")
    tools_needed: List[str] = Field(default_factory=list, description="Tools required (e.g., flashlight, Phillips screwdriver)")
    safety_precautions: List[str] = Field(default_factory=list, description="Vital safety steps (e.g. unplug, turn off breaker)")
    observation_prompt: str = Field(..., description="Question to ask the user to verify the test outcome")
    user_result: Optional[str] = Field(default=None, description="User's feedback/observation after doing the step")
    step_status: str = Field(default="PENDING", description="PENDING, PASSED, FAILED, or SKIPPED")


class TriageAssessment(BaseModel):
    risk_level: RiskLevel = Field(..., description="Hazard severity level")
    is_emergency: bool = Field(default=False, description="True if gas leak, active flood, electrical fire risk")
    category: str = Field(..., description="Category: e.g. Major Appliance, Plumbing, Electrical, HVAC")
    appliance_model: Optional[str] = Field(default=None, description="Appliance brand or model if detected")
    initial_summary: str = Field(..., description="Summarized symptom definition")
    immediate_action: Optional[str] = Field(default=None, description="Emergency actions needed immediately (e.g. cut power)")
    is_out_of_scope: bool = Field(default=False, description="True if query is outside household appliance scope (e.g. phone, car)")
    out_of_scope_message: Optional[str] = Field(default=None, description="Helpful redirection message for out-of-scope devices")


class DecisionEvaluation(BaseModel):
    verdict: DecisionVerdict = Field(..., description="Whether to continue DIY or escalate to a professional")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score in the recommendation")
    rationale: str = Field(..., description="Detailed explanation of why this verdict was chosen")
    complexity_score: int = Field(..., ge=1, le=10, description="Estimated repair complexity from 1 (easy) to 10 (pro only)")
    tools_barrier: bool = Field(default=False, description="Whether specialized tools beyond basic household tools are required")
    estimated_diy_cost: Optional[str] = Field(default=None, description="Estimated cost if fixed via DIY parts")
    estimated_pro_cost: Optional[str] = Field(default=None, description="Estimated technician visit and repair cost")


class TechnicianBrief(BaseModel):
    appliance_type: str
    appliance_brand_model: Optional[str] = "Unknown"
    reported_symptom: str
    tests_completed: List[Dict[str, Any]]
    ruled_out_causes: List[str] = Field(default_factory=list)
    suspected_components: List[str] = Field(default_factory=list)
    safety_notes: List[str] = Field(default_factory=list)
    recommended_trade: str = Field(default="General Appliance Repair Technician")
    formatted_markdown: str = Field(..., description="Ready-to-export markdown briefing document for the technician")


class TroubleshootingState(BaseModel):
    session_id: str
    raw_user_input: str
    triage: Optional[TriageAssessment] = None
    diagnostic_steps: List[DiagnosisStep] = Field(default_factory=list)
    current_step: Optional[DiagnosisStep] = None
    attempt_count: int = 0
    decision: Optional[DecisionEvaluation] = None
    technician_brief: Optional[TechnicianBrief] = None
    is_resolved: bool = False
    is_terminated: bool = False
    status_message: str = "Initialized"
    chat_history: List[dict] = Field(default_factory=list)
