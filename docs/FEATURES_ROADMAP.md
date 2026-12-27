# 🚀 Features Breakdown & Technical Roadmap

This document outlines the core capabilities of **Fix It or Call Someone**, how each feature is engineered, and the forward-looking roadmap.

---

## 📋 Core Feature Matrix

| # | Feature | Status | Implementation Details |
|---|---|---|---|
| **F-01** | **Hazard & Emergency Triage** | 🟢 MVP Built | Heuristic & LLM safety filter examining risk words (gas, spark, water flood, high-voltage) |
| **F-02** | **Guided Diagnostic Steps** | 🟢 MVP Built | Generates atomic, sequential DIY tests with clear safety precautions and tool requirements |
| **F-03** | **Dynamic "Fix or Call" Decision Engine** | 🟢 MVP Built | Evaluates cumulative attempts, risk score, tool complexity, and cost before advising next steps |
| **F-04** | **Technician Handover Brief** | 🟢 MVP Built | Auto-generates structured summary for service technicians to eliminate redundant diagnostic fees |
| **F-05** | **Cost & Part Estimator Tool** | 🟡 Planned (v0.2) | Compares estimated DIY replacement part prices against average technician labor rates |
| **F-06** | **Multimodal Vision (Photo / OCR)** | ⚪ Planned (v0.3) | Upload photo of serial/model tag, error codes, or physical leak points for zero-typing diagnosis |
| **F-07** | **Acoustic Noise Diagnostics** | ⚪ Planned (v0.4) | Analyze audio clips of rattling, squealing, or grinding motors to identify worn bearings vs belt slips |
| **F-08** | **Local Technician Integration** | ⚪ Planned (v0.5) | One-click handover to local certified service pros with pre-populated dispatch notes |

---

## 🛠️ Feature Deep-Dives & Implementation Strategy

### 1. Hazard & Emergency Triage (F-01)
- **Goal**: Prevent dangerous situations before suggesting any troubleshooting.
- **Implementation**: 
  - Defined in [`src/agents/triage_agent.py`](file:///C:/Users/aksha/Desktop/Projects/agentichome_troubleshooting/src/agents/triage_agent.py) and [`src/tools/safety_checker.py`](file:///C:/Users/aksha/Desktop/Projects/agentichome_troubleshooting/src/tools/safety_checker.py).
  - Uses a deterministic keyword/pattern pre-filter combined with LLM semantic risk evaluation.
  - Returns `RiskLevel` (`SAFE`, `MODERATE`, `CRITICAL`).
  - If `CRITICAL`, immediately triggers shutoff advice (e.g., "Turn off main water valve") and routes directly to escalation.

### 2. Guided Diagnostic Steps (F-02)
- **Goal**: Prevent user overwhelm by providing single, atomic, easily verifiable checks.
- **Implementation**:
  - Defined in [`src/agents/diagnostic_agent.py`](file:///C:/Users/aksha/Desktop/Projects/agentichome_troubleshooting/src/agents/diagnostic_agent.py).
  - Every step specifies:
    1. *Action to take*
    2. *Required tools* (if any)
    3. *Safety caveat* (e.g. "Unplug appliance first")
    4. *What to observe* (e.g. "Is the LED flashing twice or three times?")
  - Avoids multi-paragraph instructions; checks one hypothesis at a time.

### 3. Dynamic "Fix or Call" Decision Engine (F-03)
- **Goal**: Pragmatic evaluation of whether to keep trying or throw in the towel.
- **Implementation**:
  - Defined in [`src/agents/decision_agent.py`](file:///C:/Users/aksha/Desktop/Projects/agentichome_troubleshooting/src/agents/decision_agent.py).
  - Keeps score of:
    - `attempt_count`: If user has tested 3+ steps without improvement, likelihood of complex internal component failure rises.
    - `tool_barrier`: Does the step require a multimeter, soldering iron, or specialized puller?
    - `user_sentiment`: If user expresses hesitation ("I'm afraid of breaking it"), immediately tilts decision toward calling a pro.

### 4. Technician Handover Brief (F-04)
- **Goal**: Maximize communication efficiency when handing over to human professionals.
- **Implementation**:
  - Defined in [`src/agents/escalation_agent.py`](file:///C:/Users/aksha/Desktop/Projects/agentichome_troubleshooting/src/agents/escalation_agent.py) and [`src/tools/technician_brief.py`](file:///C:/Users/aksha/Desktop/Projects/agentichome_troubleshooting/src/tools/technician_brief.py).
  - Generates markdown/text output containing:
    - Appliance category and model (if provided).
    - Initial symptom description.
    - Tests performed by the homeowner and the results.
    - Excluded root causes (what we know is *not* the problem).
    - Potential suspect parts.

---

## 🗺️ Release Phases

### Phase 1: MVP Core Logic (Current)
- Complete state machine and agent loop in Python.
- CLI interactive simulator for full test runs.
- Pydantic models for strict state validation.

### Phase 2: Web & Chat Interface
- Modern, clean web interface (FastAPI backend + responsive frontend).
- Step-by-step interactive card UI with "It worked", "Didn't work", or "I need a pro" buttons.

### Phase 3: Knowledge Base & Multimodal
- Appliance manual vector search (RAG) for error codes across Samsung, Whirlpool, LG, Bosch, GE, etc.
- Camera upload for error code reading and model plate identification.
