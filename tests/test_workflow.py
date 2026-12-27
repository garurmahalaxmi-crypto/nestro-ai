from src.workflows.troubleshooting_graph import TroubleshootingWorkflow
from src.models.schemas import RiskLevel, DecisionVerdict

def test_emergency_triage_hazard_cutoff():
    """Verify that gas smells trigger immediate emergency termination."""
    workflow = TroubleshootingWorkflow()
    state = workflow.start_session("I smell rotten eggs and gas near my water heater")
    
    assert state.triage.risk_level == RiskLevel.CRITICAL
    assert state.triage.is_emergency is True
    assert state.is_terminated is True
    assert state.technician_brief is not None
    assert "Evacuate" in state.technician_brief.formatted_markdown

def test_safe_flow_step_progression():
    """Verify that safe complaints start with Step 1 and progress through checks."""
    workflow = TroubleshootingWorkflow()
    state = workflow.start_session("My Samsung washing machine is not draining")

    assert state.triage.risk_level == RiskLevel.SAFE
    assert state.triage.is_emergency is False
    assert state.is_terminated is False
    assert state.current_step is not None
    assert state.current_step.step_number == 1
    assert "Debris Filter" in state.current_step.title

    # Simulate Step 1 feedback (debris filter was cleaned, but still not draining)
    state = workflow.process_step_feedback(state, "I cleaned the filter, but the water still won't drain")
    assert state.is_terminated is False
    assert state.current_step.step_number == 2
    assert "Drain Hose" in state.current_step.title

def test_successful_diy_resolution():
    """Verify that when a user reports resolution, the loop terminates successfully."""
    workflow = TroubleshootingWorkflow()
    state = workflow.start_session("My washing machine stopped spinning")
    
    # User resolves at step 1
    state = workflow.process_step_feedback(state, "I reset the breaker and now it is working completely fine! Fixed!")
    assert state.is_resolved is True
    assert state.is_terminated is True
    assert "resolved successfully" in state.status_message.lower()

def test_user_opt_out_escalation():
    """Verify that when user requests a technician, escalation brief is generated immediately."""
    workflow = TroubleshootingWorkflow()
    state = workflow.start_session("My dishwasher makes a grinding noise")
    
    state = workflow.process_step_feedback(state, "I don't have tools for this, please just call a technician for me")
    assert state.is_terminated is True
    assert state.decision.verdict == DecisionVerdict.CALL_SOMEONE
    assert state.technician_brief is not None
    assert "Homeowner Diagnostic Brief" in state.technician_brief.formatted_markdown

def test_out_of_scope_guardrails():
    """Verify that non-appliance items (phones, cars, computers) are caught by triage guardrails."""
    workflow = TroubleshootingWorkflow()
    
    # Phone check
    state_phone = workflow.start_session("My iPhone screen is black and phone is not turning on")
    assert state_phone.triage.is_out_of_scope is True
    assert state_phone.is_terminated is True
    assert "Mobile Phone / Tablet" in state_phone.triage.category

    # Car check
    state_car = workflow.start_session("My car won't start in the morning")
    assert state_car.triage.is_out_of_scope is True
    assert state_car.is_terminated is True
    assert "Automotive / Vehicle" in state_car.triage.category

def test_multi_turn_context_retention():
    """Verify that follow-up questions retain the out-of-scope domain context."""
    workflow = TroubleshootingWorkflow()
    s1 = workflow.start_session("car is not working")
    assert s1.triage.is_out_of_scope is True
    assert s1.triage.category == "Automotive / Vehicle"

    # User follows up with vague 'how can i fix this in home'
    s2 = workflow.start_session("how can i fix this in home", previous_assessment=s1.triage)
    assert s2.triage.is_out_of_scope is True
    assert s2.triage.category == "Automotive / Vehicle"
    assert "motor vehicle" in s2.triage.out_of_scope_message.lower() or "automotive" in s2.triage.out_of_scope_message.lower()
