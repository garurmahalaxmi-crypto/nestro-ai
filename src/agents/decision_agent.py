from ..models.schemas import (
    DecisionEvaluation,
    DecisionVerdict,
    RiskLevel,
    TroubleshootingState,
)
from ..tools.cost_estimator import estimate_repair_economics
from ..utils.logger import get_logger

logger = get_logger("DecisionAgent")

class DecisionAgent:
    """
    Evaluates whether the user should continue DIY troubleshooting
    or if it's time to call a professional technician.
    """

    def evaluate(self, state: TroubleshootingState, latest_user_response: str) -> DecisionEvaluation:
        text_lower = latest_user_response.lower()
        logger.info(f"Evaluating decision matrix. Attempt count: {state.attempt_count}")

        # 1. Check if user already solved it (ignore if they also mention a remaining problem like "but its not charging")
        has_negative = any(neg in text_lower for neg in ["not ", "n't", "but ", "still ", "issue", "problem", "broken", "failed"])
        if not has_negative and any(w in text_lower for w in ["fixed", "working now", "solved", "it worked", "turned on", "resolved"]):
            return DecisionEvaluation(
                verdict=DecisionVerdict.FIX_IT,
                confidence=0.99,
                rationale="The user reported that the issue has been resolved successfully through DIY steps.",
                complexity_score=1,
                tools_barrier=False,
                estimated_diy_cost="$0 - $10",
                estimated_pro_cost="$0"
            )

        # 2. Check if user explicitly asks for professional help or expresses fear
        if any(w in text_lower for w in ["call someone", "call a pro", "too hard", "scared", "uncomfortable", "technician"]):
            category = state.triage.category if state.triage else "Default"
            economics = estimate_repair_economics(category)
            return DecisionEvaluation(
                verdict=DecisionVerdict.CALL_SOMEONE,
                confidence=0.95,
                rationale="The homeowner has requested professional assistance or indicated discomfort with DIY disassembly.",
                complexity_score=7,
                tools_barrier=True,
                estimated_diy_cost=economics["diy_parts"],
                estimated_pro_cost=economics["pro_service"]
            )

        # 3. Check safety risk
        if state.triage and state.triage.risk_level == RiskLevel.CRITICAL:
            return DecisionEvaluation(
                verdict=DecisionVerdict.CALL_SOMEONE,
                confidence=1.0,
                rationale="Critical hazard / emergency risk identified. Immediate licensed professional intervention required.",
                complexity_score=10,
                tools_barrier=True,
                estimated_diy_cost="N/A",
                estimated_pro_cost="Emergency Dispatch"
            )

        # 4. Check attempt count (diminishing returns rule)
        category = state.triage.category if state.triage else "Default"
        economics = estimate_repair_economics(category)

        if state.attempt_count >= 10:
            return DecisionEvaluation(
                verdict=DecisionVerdict.CALL_SOMEONE,
                confidence=0.88,
                rationale=(
                    f"All non-invasive diagnostic steps ({state.attempt_count} attempts) have failed to resolve the issue. "
                    "Remaining failure modes likely involve internal motor winding, electronic control board, or sealed system failure."
                ),
                complexity_score=8,
                tools_barrier=True,
                estimated_diy_cost=economics["diy_parts"],
                estimated_pro_cost=economics["pro_service"]
            )

        # 5. Default: Safe to continue another DIY step
        return DecisionEvaluation(
            verdict=DecisionVerdict.FIX_IT,
            confidence=0.75,
            rationale="Low risk, basic external checks remaining before invasive disassembly is required.",
            complexity_score=3,
            tools_barrier=False,
            estimated_diy_cost=economics["diy_parts"],
            estimated_pro_cost=economics["pro_service"]
        )
