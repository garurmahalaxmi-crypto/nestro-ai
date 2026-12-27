# 🛠️ Fix It or Call Someone (Agentic Home Troubleshooting)

An intelligent **Agentic AI Workflow** that acts as your smart household diagnostic partner. When an appliance, gadget, or household system breaks down, this agent loop steps in to answer the ultimate question: 

> **"Can I safely diagnose and fix this myself, or is it time to call in a professional technician?"**

---

## 🌟 Vision & The Problem It Solves

Every homeowner, tenant, and hobbyist encounters sudden household breakdowns: a leaking washing machine, a rattling air conditioner, a refrigerator that won't cool, or a tripped circuit breaker. In these moments, people face typical dilemmas:
1. **The Fear of Being Overcharged**: Calling a technician immediately often results in hefty visit fees for simple issues (like a clogged drain filter or a flipped switch).
2. **The Danger of Reckless DIY**: Attempting complex repairs without safety evaluation risks electrical shocks, gas leaks, water damage, or voiding warranties.
3. **The Information Overload**: Endless generic forum threads and 20-minute YouTube videos that don't match your specific symptom or model.
4. **Poor Handover to Technicians**: When a pro is finally called, people struggle to describe the symptoms, history, model numbers, or tests already performed.

**"Fix It or Call Someone"** solves this with a **closed-loop Agentic AI architecture**:
- **Triage & Safety Filter**: Instantly detects hazards (gas, high voltage, structural leaks).
- **Interactive DIY Diagnostic Loop**: Guides you through low-risk, step-by-step diagnostic checks.
- **Dynamic Decision Engine**: Analyzes your skill level, tools available, DIY risk, repair complexity, and cost to recommend whether to proceed or stop.
- **Seamless Technician Escalation**: If DIY fails or is deemed unsafe/complex, the agent automatically compiles a structured **Technician Handover Brief** with symptoms, logs, potential component failures, and estimated repair costs.

---

## 🔄 Agentic Architecture & Loop

```mermaid
flowchart TD
    User([👤 User reports issue]) --> Triage[🚨 Triage & Safety Agent]
    
    Triage -->|Critical Hazard Detected| EscalateNow[📞 Immediate Pro Escalation]
    Triage -->|Safe to Proceed| Diag[🔍 Diagnostic Agent]
    
    Diag --> DIYStep[🛠️ Propose Safe Diagnostic Step]
    DIYStep --> Feedback{User Feedback: Did it work?}
    
    Feedback -->|Resolved!| Done([🎉 Issue Solved!])
    Feedback -->|Unresolved / Needs Deeper Test| Decision[⚖️ Decision Matrix Agent]
    
    Decision -->|Low Risk & User Has Tools| Diag
    Decision -->|High Complexity / Diminishing Returns / Risk| Escalate[📋 Technician Escalation Agent]
    
    Escalate --> ProBrief([📑 Generate Pro Handover Brief & Quote Estimate])
    EscalateNow --> ProBrief
```

---

## 📂 Repository Directory Layout

```text
agentichome_troubleshooting/
├── docs/                               # 📚 Complete Project Documentation & Logs
│   ├── README.md                       # Documentation index & guide
│   ├── ARCHITECTURE.md                 # Deep-dive into Agent state graph & loop
│   ├── FEATURES_ROADMAP.md             # Feature breakdowns, implementations & roadmap
│   └── PROJECT_LOG.md                  # Development diary, goals tracking & decisions
├── src/                                # 💻 Core Application Source Code
│   ├── agents/                         # Autonomous Specialized Agents
│   │   ├── triage_agent.py             # Hazard assessment & initial categorization
│   │   ├── diagnostic_agent.py         # Step-by-step diagnostic reasoning
│   │   ├── decision_agent.py           # "Fix It vs. Call Pro" matrix engine
│   │   └── escalation_agent.py         # Technician brief & dispatch packager
│   ├── workflows/                      # Orchestration & State Graphs
│   │   └── troubleshooting_graph.py    # LangGraph state machine & feedback loops
│   ├── tools/                          # Actionable Tools & Integrations
│   │   ├── safety_checker.py           # Risk heuristic & hazard rules
│   │   ├── cost_estimator.py           # DIY part cost vs. pro service quote estimator
│   │   └── technician_brief.py         # Structured handover document formatter
│   ├── models/                         # Data Schemas & State Models
│   │   └── schemas.py                  # Pydantic schemas for states, steps, & reports
│   └── utils/                          # Helper functions & Logging
│       └── logger.py                   # Structured console & file logger
├── tests/                              # 🧪 Test Suite
│   └── test_workflow.py                # Workflow graph & agent test cases
├── .env.example                        # API keys and environment template
├── requirements.txt                    # Python project dependencies
└── README.md                           # Main Project Readme (this file)
```

---

## 🚀 Key Modules & How They Work

| Component | Responsibility | Key Input / Output |
| :--- | :--- | :--- |
| **Triage Agent** | Detects emergencies, safety threats, and extracts appliance/system metadata. | Inputs: User initial message<br>Outputs: `RiskLevel` (Safe, Moderate, Hazard), `Category` |
| **Diagnostic Agent** | Generates atomic, sequential DIY checks (checking power, clearing lint, resetting switches). | Inputs: Current issue status, prior attempts<br>Outputs: Structured `DiagnosisStep` with instructions & safety checks |
| **Decision Agent** | Evaluates whether continuing DIY makes sense based on effort, tools, cost, and user confidence. | Inputs: Diagnostic step results, tool requirements<br>Outputs: `DecisionVerdict` (FIX_IT or CALL_SOMEONE) with rationale |
| **Escalation Agent** | Prepares a comprehensive technician brief so technicians don't charge diagnostic fees for known facts. | Inputs: Diagnostic history, appliance model, fault clues<br>Outputs: Formatted `TechnicianBrief` ready to send or print |

---

## 🧭 Getting Started

### 1. Prerequisites
- Python 3.10+
- Virtual environment (recommended)

### 2. Setup
```bash
# Clone or navigate to the directory
cd C:\Users\aksha\Desktop\Projects\agentichome_troubleshooting

# Create virtual environment
python -m venv .venv

# Activate virtual environment
# Windows:
.venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment variables
copy .env.example .env
```

### 3. Run the Troubleshooting Graph
```bash
python -m src.workflows.troubleshooting_graph
```

---

## 📖 Further Documentation
- Read the **[Architecture & Loop Guide](file:///C:/Users/aksha/Desktop/Projects/agentichome_troubleshooting/docs/ARCHITECTURE.md)** for detailed state machine flow.
- Read the **[Features & Implementation](file:///C:/Users/aksha/Desktop/Projects/agentichome_troubleshooting/docs/FEATURES_ROADMAP.md)** for milestone plans.
- Track progress & decisions in the **[Project Log](file:///C:/Users/aksha/Desktop/Projects/agentichome_troubleshooting/docs/PROJECT_LOG.md)**.
