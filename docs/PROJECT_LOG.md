# 📝 Project Log & Goals Tracker

This log tracks all project milestones, architectural decisions (ADRs), ongoing updates, and active goals for the **Fix It or Call Someone** agentic system.

---

## 🎯 High-Level Project Goals

- [x] **Goal 1**: Establish a modular project folder structure and architecture blueprint for the agentic loop.
- [x] **Goal 2**: Define comprehensive documentation (`README.md`, `ARCHITECTURE.md`, `FEATURES_ROADMAP.md`, `PROJECT_LOG.md`).
- [ ] **Goal 3**: Implement strongly typed state schemas (`src/models/schemas.py`).
- [ ] **Goal 4**: Build specialized agent prototypes:
  - `TriageAgent`: Safety analysis and emergency detection.
  - `DiagnosticAgent`: Interactive atomic troubleshooting generator.
  - `DecisionAgent`: "Fix or Call" evaluation matrix.
  - `EscalationAgent`: Technician handover brief generator.
- [ ] **Goal 5**: Assemble the State Graph (`src/workflows/troubleshooting_graph.py`) to orchestrate the loop.
- [ ] **Goal 6**: Create an interactive CLI demo and unit tests to validate the complete loop end-to-end.
- [ ] **Goal 7**: Build out Web UI / Frontend interface for rich user interaction.

---

## 🏛️ Architectural Decision Records (ADRs)

### ADR-001: Multi-Agent State Machine Pattern
- **Date**: 2026-10-14
- **Decision**: Use a directed cyclic state graph (similar to LangGraph / finite state machine) rather than a single monolithic prompt.
- **Rationale**: 
  - Troubleshooting is fundamentally an iterative loop: propose step -> observe -> evaluate -> decide -> propose next or escalate.
  - Separating safety triage, diagnosis, decision matrix, and escalation into independent agents ensures each agent has a narrow, testable scope and prevents safety instructions from getting lost in verbose conversation.
- **Status**: Accepted

### ADR-002: Structured Pydantic State & Handover Format
- **Date**: 2026-10-14
- **Decision**: All inter-agent data flow will be strictly typed using Pydantic models with clear fields for risk, diagnostic history, tools needed, and technician briefs.
- **Rationale**: Eliminates unpredictable LLM output parsing issues and allows seamless serialization to UI and databases.
- **Status**: Accepted

---

## 📅 Chronological Development Diary

### [2026-10-14] - Project Initialization & Architecture Design
- **Action**: Created project workspace at `C:\Users\aksha\Desktop\Projects\agentichome_troubleshooting`.
- **Created Modules**:
  - `docs/`: Dedicated documentation hub (`README.md`, `ARCHITECTURE.md`, `FEATURES_ROADMAP.md`, `PROJECT_LOG.md`).
  - Core directory scaffolding for `src/agents/`, `src/workflows/`, `src/tools/`, `src/models/`, `src/utils/`, and `tests/`.
  - Project root configuration files: `requirements.txt`, `.env.example`, and comprehensive `README.md`.
- **Focus**: Laying a rock-solid foundation for modular agentic iteration.
