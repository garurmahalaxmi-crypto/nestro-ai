# 🏛️ System Architecture: Fix It or Call Someone

This document details the multi-agent design, state machine, control loop, and data contracts that power the **Fix It or Call Someone** troubleshooting assistant.

---

## 1. System Philosophy

Home issues exist on a spectrum:
- **Trivial** (e.g., GFCI outlet tripped, filter full of lint, battery drained in thermostat) -> DIY Fix in 2 minutes.
- **Moderate** (e.g., washing machine drain pump clogged, dishwasher heating element calcified) -> Requires tools, testing, and skill evaluation.
- **Dangerous / Complex** (e.g., burnt wire smell in electrical panel, gas water heater pilot flame malfunction, Freon leak in HVAC compressor) -> Immediate professional technician required.

Traditional chatbots often fail because they either give generic DIY tutorials for dangerous tasks or immediately redirect to a phone number. 
**Our Agentic Loop** uses continuous state monitoring, safety boundaries, and iterative feedback to provide tailored, risk-scored troubleshooting.

---

## 2. Multi-Agent Topology

The system is organized into four specialized agents working in a cyclic state graph:

```mermaid
graph TD
    subgraph Input Phase
        A[User Input / Symptom Description] --> B[Triage Agent]
    end

    subgraph Evaluation & Diagnosis Loop
        B -->|Hazardous / Emergency| E[Escalation Agent]
        B -->|Safe to Explore| C[Diagnostic Agent]
        C --> D{User Tests Step & Reports Back}
        D -->|Resolved| Success[🎉 Resolution State]
        D -->|Failed / Unsure| M[Decision Matrix Agent]
        M -->|Recommend Continue DIY| C
        M -->|Recommend Calling Pro| E
    end

    subgraph Escalation Phase
        E --> F[Generate Technician Handover Brief]
        F --> G[Cost & Parts Estimation]
        G --> H[Technician Dispatch / Contact Prep]
    end
```

---

## 3. Agent Roles & Specifications

### 3.1 Triage & Safety Agent (`TriageAgent`)
- **Primary Goal**: Assess incoming complaints for urgent safety hazards and classify the domain.
- **Safety Heuristics**:
  - Electrical: Smells of burning, sparking, charred outlets, wet panel boxes.
  - Gas: Rotten egg (mercaptan) odor, hissing near supply lines.
  - Water: Major pressurized line burst causing active flooding.
  - Structural/Mechanical: High-tension springs (garage doors), pressurized boilers.
- **Output**:
  - `RiskScore` (0 to 10)
  - `IsEmergency` (boolean)
  - `Category` (Electrical, Plumbing, HVAC, Major Appliance, Small Appliance, etc.)

### 3.2 Diagnostic Reasoning Agent (`DiagnosticAgent`)
- **Primary Goal**: Generate the **next atomic, non-destructive diagnostic check**.
- **Key Principles**:
  - Atomic steps: One check at a time so the user does not get overwhelmed.
  - Minimum tools first: Visual inspect -> simple reset -> manual button check -> tool-assisted check.
  - Safety instructions included with every prompt (e.g., *"Unplug the machine before opening the rear access door"*).
- **Output**:
  - `DiagnosisStep`: Title, instructions, required tools, difficulty rating, expected observation.

### 3.3 Decision Matrix Agent (`DecisionAgent`)
- **Primary Goal**: Answer the core question: **Fix It or Call Someone?**
- **Decision Factors ($D$)**:
  $$\text{Verdict} = f(\text{Risk}, \text{ToolCost}, \text{UserSkill}, \text{AttemptCount}, \text{PartComplexity})$$
  - If `AttemptCount` exceeds threshold (e.g. 3 failed diagnostic steps), system recognizes diminishing returns and pivots to calling a technician.
  - If required tool is specialized (e.g. manifold gauge for refrigerant), automatically prompts professional service.
  - If user explicitly feels uncomfortable, the agent immediately honors user preference without resistance.
- **Output**:
  - `Verdict`: `FIX_IT` or `CALL_SOMEONE`
  - `ConfidenceScore`: 0.0 to 1.0
  - `Rationale`: Clear explanation of why this verdict was reached.

### 3.4 Technician Escalation Agent (`EscalationAgent`)
- **Primary Goal**: Synthesize all conversation history and attempted diagnostic steps into a concise **Technician Brief**.
- **Value Proposition**: Saves the user money on diagnosis time. When the repairperson arrives, they receive an exact breakdown of symptoms, model numbers, error codes, and tests that have already been conducted.
- **Output**:
  - Appliance make/model and approximate age.
  - Chronological test log and user findings.
  - Suspected faulty components (e.g. thermal fuse, capacitor, solenoid valve).
  - Estimated cost ranges (parts vs labor).

---

## 4. State Management Contract (`TroubleshootingState`)

The workflow persists a central state object across every transition:

```python
class TroubleshootingState(TypedDict):
    session_id: str
    user_issue: str
    appliance_category: str
    appliance_model: Optional[str]
    risk_level: str  # "SAFE", "MODERATE", "CRITICAL"
    is_emergency: bool
    diagnostic_history: List[DiagnosisStep]
    current_step: Optional[DiagnosisStep]
    attempt_count: int
    user_feedback: Optional[str]
    verdict: Optional[str]  # "FIX_IT" or "CALL_SOMEONE"
    verdict_rationale: Optional[str]
    technician_brief: Optional[str]
    is_resolved: bool
```

---

## 5. Termination Criteria & Safety Guarantees
1. **Safety Cut-off**: If `is_emergency == True`, the loop halts all DIY suggestions immediately and displays emergency protocols (shut off main breaker/gas valve) and contacts.
2. **Step Limit**: Maximum of 3 to 4 DIY diagnostic cycles before mandatory decision review.
3. **User Opt-out**: If at any step the user types "I'd rather call someone" or "too complicated", the state machine immediately transitions to the `EscalationAgent`.
