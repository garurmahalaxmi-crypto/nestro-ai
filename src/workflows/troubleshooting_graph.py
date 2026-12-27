import uuid
from ..models.schemas import (
    TroubleshootingState,
    DecisionVerdict,
    RiskLevel
)
from ..agents.triage_agent import TriageAgent
from ..agents.diagnostic_agent import DiagnosticAgent
from ..agents.decision_agent import DecisionAgent
from ..agents.escalation_agent import EscalationAgent
from ..utils.logger import get_logger

logger = get_logger("TroubleshootingGraph") 

class TroubleshootingWorkflow:
    """
    Orchestrates the multi-agent cyclic graph:
    Triage -> Diagnostic Loop -> Decision Matrix -> (Loop or Escalate)
    """

    def __init__(self):
        self.triage_agent = TriageAgent()
        self.diagnostic_agent = DiagnosticAgent()
        self.decision_agent = DecisionAgent()
        self.escalation_agent = EscalationAgent()

    def start_session(self, user_complaint: str, previous_assessment=None) -> TroubleshootingState:
        session_id = str(uuid.uuid4())[:8]
        logger.info(f"Initializing troubleshooting session [{session_id}]")

        state = TroubleshootingState(
            session_id=session_id,
            raw_user_input=user_complaint,
            status_message="Triage assessment underway"
        )

        # 1. Triage Assessment
        state.triage = self.triage_agent.evaluate(user_complaint, previous_assessment=previous_assessment)

        # Out-of-Scope Domain short-circuit (Phones, Cars, Computers)
        if state.triage.is_out_of_scope:
            logger.info("Out-of-scope query detected. Bypassing appliance diagnostics.")
            state.status_message = state.triage.out_of_scope_message
            state.is_terminated = True
            return state

        # Emergency short-circuit
        if state.triage.is_emergency or state.triage.risk_level == RiskLevel.CRITICAL:
            logger.warning("EMERGENCY detected. Bypassing DIY diagnostics directly to escalation.")
            state.status_message = "EMERGENCY: Immediate professional and safety shutoff required."
            state.technician_brief = self.escalation_agent.generate_brief(state)
            state.is_terminated = True
            return state

        # 2. First Diagnostic Step
        first_step = self.diagnostic_agent.generate_next_step(state)
        if first_step:
            state.current_step = first_step
            state.status_message = f"Step 1: {first_step.title}"
        else:
            state.technician_brief = self.escalation_agent.generate_brief(state)
            state.is_terminated = True
            state.status_message = "No non-invasive checks available. Calling technician recommended."

        return state

    def process_step_feedback(self, state: TroubleshootingState, feedback: str) -> TroubleshootingState:
        """
        Receives user's observation from the current diagnostic step,
        runs the decision matrix, and either advances the loop or escalates.
        """
        if state.is_terminated:
            logger.info("Session already terminated.")
            return state

        logger.info(f"Processing step feedback: '{feedback}'")
        state.attempt_count += 1

        # Record feedback on current step
        if state.current_step:
            state.current_step.user_result = feedback
            state.diagnostic_steps.append(state.current_step)

        # Run Decision Agent
        decision = self.decision_agent.evaluate(state, feedback)
        state.decision = decision

        # Check resolution (only if user reports it's fixed AND doesn't report a remaining problem like "but its not charging")
        has_negative = any(neg in feedback.lower() for neg in ["not ", "n't", "but ", "still ", "issue", "problem", "broken", "failed"])
        if decision.verdict == DecisionVerdict.FIX_IT and not has_negative and any(w in feedback.lower() for w in ["fixed", "working", "solved", "it worked", "resolved"]):
            state.is_resolved = True
            state.is_terminated = True
            state.status_message = "🎉 Issue resolved successfully via DIY troubleshooting!"
            return state

        # Check escalation to professional
        if decision.verdict == DecisionVerdict.CALL_SOMEONE:
            state.technician_brief = self.escalation_agent.generate_brief(state)
            state.is_terminated = True
            state.status_message = f"Escalated to Technician: {decision.rationale}"
            return state

        # If decision is to continue DIY, fetch next step
        next_step = self.diagnostic_agent.generate_next_step(state)
        if next_step:
            state.current_step = next_step
            state.status_message = f"Next Step #{next_step.step_number}: {next_step.title}"
        else:
            # All steps exhausted, escalate
            state.technician_brief = self.escalation_agent.generate_brief(state)
            state.is_terminated = True
            state.status_message = "All DIY diagnostic checks exhausted. Escalated to technician."

        return state


def run_cli_demo():
    """Interactive command-line runner for the troubleshooting workflow."""
    print("=" * 70)
    print(" 🛠️  FIX IT OR CALL SOMEONE - AGENTIC TROUBLESHOOTING SIMULATOR")
    print("=" * 70)

    workflow = TroubleshootingWorkflow()
    user_input = input("\nDescribe your appliance or home issue:\n> ")
    if not user_input.strip():
        user_input = "My Samsung washing machine is not draining water and makes a humming sound"
        print(f"(Using default: {user_input})")

    state = workflow.start_session(user_input)
    print(f"\n[System]: Category: {state.triage.category} | Risk: {state.triage.risk_level.value}")
    
    if state.triage.is_emergency:
        print(f"\n🚨 [CRITICAL HAZARD]: {state.triage.immediate_action}")
        print("\n" + state.technician_brief.formatted_markdown)
        return

    while not state.is_terminated:
        step = state.current_step
        print("\n" + "-" * 50)
        print(f"🔧 [DIAGNOSTIC STEP {step.step_number}]: {step.title}")
        print(f"Instructions: {step.instruction}")
        if step.tools_needed:
            print(f"Tools Needed: {', '.join(step.tools_needed)}")
        if step.safety_precautions:
            print(f"Safety: {' '.join(step.safety_precautions)}")
        print(f"Question: {step.observation_prompt}")
        print("-" * 50)

        feedback = input("\nYour result/observation (or type 'call someone'):\n> ")
        state = workflow.process_step_feedback(state, feedback)

    print("\n" + "=" * 70)
    print(f"🏁 SESSION COMPLETE: {state.status_message}")
    if state.is_resolved:
        print("Great job fixing the issue safely!")
    elif state.technician_brief:
        print("\n" + state.technician_brief.formatted_markdown)
    print("=" * 70)


if __name__ == "__main__":
    run_cli_demo()
