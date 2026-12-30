import os
import json
import re
from typing import Optional
from ..models.schemas import DiagnosisStep, TroubleshootingState
from ..tools.rag_retriever import retrieve_manual_context_with_confidence
from ..utils.logger import get_logger

logger = get_logger("DiagnosticAgent")

try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False


# Symptom-aware intelligent offline playbooks
SMART_PLAYBOOKS = {
    "Washing Machine": {
        "start": [
            {
                "title": "Inspect Lid Switch / Door Lock Latch",
                "instruction": "Modern washers will not start or fill if the door latch sensor is broken or dirty. Firmly close the door/lid and listen for a distinct click. Check if the door latch mechanism is cracked or obstructed.",
                "tools_needed": ["Flashlight"],
                "safety_precautions": ["Keep hands away from moving parts. Do not attempt to bypass door interlock switches."],
                "observation_prompt": "Does the door latch click securely into place, and does the door lock icon illuminate on the display?"
            },
            {
                "title": "Perform a Hard Master Power Reset",
                "instruction": "Unplug the washing machine from the wall outlet for 5 full minutes. While unplugged, press and hold the Start/Power button for 10 seconds to drain residual charge from the control board. Plug back in.",
                "tools_needed": [],
                "safety_precautions": ["Handle the power plug dry and firmly."],
                "observation_prompt": "After plugging back in, does the machine power on or chime when you press Start?"
            },
            {
                "title": "Check Wall Electrical Socket Power",
                "instruction": "Verify that your wall outlet is delivering electricity. (Tip: Plug a small lamp or phone charger into that exact socket to verify the wall outlet has live power).",
                "tools_needed": ["Table lamp or phone charger (to test wall socket)"],
                "safety_precautions": ["Do not touch electrical outlets with wet hands."],
                "observation_prompt": "Does the test lamp light up, confirming the wall socket has active power?"
            }
        ],
        "drain": [
            {
                "title": "Inspect & Clean the Debris Filter",
                "instruction": "Open the small access door at the bottom front of the washer. Place a shallow tray and towel down, unscrew the drain pump filter, and check for coins, hair clips, or clogs.",
                "tools_needed": ["Shallow pan or bowl", "Towel"],
                "safety_precautions": ["Unplug the washing machine before opening the pump filter door."],
                "observation_prompt": "Was the filter clogged with debris, and does the machine drain properly now after clearing it?"
            },
            {
                "title": "Check Drain Hose for Kinks or Siphoning",
                "instruction": "Inspect the corrugated drain hose behind the washer. Ensure it isn't pinched against the wall or pushed too deep down the standpipe (should not exceed 6-8 inches).",
                "tools_needed": ["Flashlight"],
                "safety_precautions": ["Be careful when shifting the washer to avoid straining water supply hoses."],
                "observation_prompt": "Is the drain hose free of kinks and seated at the proper depth?"
            }
        ],
        "spin": [
            {
                "title": "Check Drum Load Balance & Distribution",
                "instruction": "If the washer detects an off-balance load (e.g. one heavy wet blanket or tangled towels), it refuses to spin to prevent motor burnout. Open the door and evenly redistribute the laundry.",
                "tools_needed": [],
                "safety_precautions": ["Ensure the drum has come to a complete stop before reaching inside."],
                "observation_prompt": "After redistributing the clothes evenly, does the spin cycle engage?"
            },
            {
                "title": "Inspect Lid Lock / Drive Belt",
                "instruction": "Verify that the door lock clicks into place during the spin phase. If the motor hums but the drum won't rotate by hand, the drive belt or motor coupling may have slipped.",
                "tools_needed": ["Flashlight"],
                "safety_precautions": ["Unplug the machine before inspecting mechanical belts."],
                "observation_prompt": "Can you spin the drum freely by hand without excessive resistance or grinding?"
            }
        ]
    },
    "Refrigerator": {
        "cooling": [
            {
                "title": "Inspect Condenser Coils for Heavy Dust Buildup",
                "instruction": "Check the condenser coils located either behind the rear lower panel or underneath the front kick-plate. Thick pet hair or dust prevents heat dissipation and stops cooling.",
                "tools_needed": ["Flashlight", "Vacuum with brush attachment"],
                "safety_precautions": ["Unplug the refrigerator before vacuuming near the coils or condenser fan."],
                "observation_prompt": "Were the coils coated in dust, and does the compressor engage after cleaning?"
            },
            {
                "title": "Test Door Rubber Gasket Seal (Dollar Bill Test)",
                "instruction": "Place a dollar bill or sheet of paper halfway between the door rubber seal and the fridge frame, then close the door. Pull the paper gently to feel resistance.",
                "tools_needed": ["Paper bill or sheet of paper"],
                "safety_precautions": ["None."],
                "observation_prompt": "Does the door seal grip the paper firmly all the way around the perimeter?"
            },
            {
                "title": "Verify Interior Evaporator Fan Operation",
                "instruction": "Open the freezer door and listen for the interior circulating fan. Press the freezer door switch button manually to simulate the door being closed.",
                "tools_needed": [],
                "safety_precautions": ["Keep fingers away from fan grilles."],
                "observation_prompt": "Do you hear the internal fan spin up when the door switch is held down?"
            }
        ]
    },
    "Default": [
        {
            "title": "Perform a System Power Cycle",
            "instruction": "Disconnect power to the appliance completely for 5 minutes to clear internal microcontroller error states, then restore power.",
            "tools_needed": [],
            "safety_precautions": ["Ensure hands are completely dry when handling power cords."],
            "observation_prompt": "Does the appliance reset its error state after the 5-minute discharge?"
        },
        {
            "title": "Visual Inspection for Mechanical Blockages",
            "instruction": "Inspect all accessible filters, vents, hoses, and moving doors for visible debris, jamming, or foreign objects.",
            "tools_needed": ["Flashlight"],
            "safety_precautions": ["Disconnect power before reaching into mechanical compartments."],
            "observation_prompt": "Did you find and remove any physical obstructions?"
        }
    ]
}


class DiagnosticAgent:
    """
    Generates atomic, progressive diagnostic steps tailored to the issue.
    Uses Google Gemini API when available, with a symptom-aware intelligent fallback.
    """

    def __init__(self):
        self.api_key = os.environ.get("GEMINI_API_KEY", "") or os.environ.get("GOOGLE_API_KEY", "")
        if self.api_key and GEMINI_AVAILABLE:
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel("gemini-3.5-flash-lite")
                logger.info("DiagnosticAgent initialized with live Google Gemini API.")
            except Exception as e:
                logger.warning(f"Failed to configure Gemini API: {e}. Using intelligent fallback.")
                self.model = None
        else:
            self.model = None

    def generate_next_step(self, state: TroubleshootingState) -> Optional[DiagnosisStep]:
        step_idx = len(state.diagnostic_steps) + 1
        category = state.triage.category if state.triage else "Default"
        user_input = state.raw_user_input.lower()
        
        logger.info(f"Generating diagnostic step #{step_idx} for category: {category}")

        # 1. Attempt live Google Gemini API if configured
        if self.model:
            try:
                step_from_gemini = self._call_gemini_reasoner(state, step_idx)
                if step_from_gemini:
                    return step_from_gemini
            except Exception as e:
                print(f"\n[DiagnosticAgent] ❌ GEMINI API ERROR ({type(e).__name__}): {e}\n", flush=True)
                logger.warning(f"Gemini API call failed: {e}. Falling back to symptom engine.")
        else:
            print(f"\n[DiagnosticAgent] ⚠️ Gemini model not initialized (api_key_present={bool(self.api_key)}, GEMINI_AVAILABLE={GEMINI_AVAILABLE}). Using offline fallback.\n", flush=True)

        # 2. Intelligent Symptom-Aware Fallback Engine
        return self._get_smart_fallback_step(category, user_input, step_idx)

    def _call_gemini_reasoner(self, state: TroubleshootingState, step_idx: int) -> Optional[DiagnosisStep]:
        """Calls Google Gemini API for dynamic, context-aware diagnostic reasoning."""
        history_summary = []
        for s in state.diagnostic_steps:
            history_summary.append(f"Step {s.step_number} ({s.title}): User observed -> {s.user_result}")

        # Format sliding window chat history (last 8 messages)
        convo_lines = []
        for msg in (state.chat_history or [])[-8:]:
            role = "User" if msg.get("role") == "user" else "Assistant"
            clean_text = re.sub(r'<[^>]+>', ' ', msg.get("content", ""))
            clean_text = re.sub(r'\s+', ' ', clean_text).strip()
            if clean_text:
                convo_lines.append(f"{role}: {clean_text[:300]}")
        convo_text = "\n".join(convo_lines) if convo_lines else "None"

        # Always evaluate the LATEST user message (from chat_history if present, supporting dict or object)
        latest_user_msg = state.raw_user_input or ""
        if getattr(state, "chat_history", None):
            for msg in reversed(state.chat_history):
                role = msg.get("role") if isinstance(msg, dict) else getattr(msg, "role", None)
                if role and str(role).lower() == "user":
                    txt = (msg.get("content") or msg.get("text") or msg.get("message")) if isinstance(msg, dict) else (getattr(msg, "content", None) or getattr(msg, "text", None) or getattr(msg, "message", None))
                    if txt and str(txt).strip():
                        latest_user_msg = str(txt).strip()
                        break
        raw_lower = latest_user_msg.strip().lower()

        # Greeting / Casual Chat Gate
        greeting_words = (
            "hi", "hello", "hey", "hii", "helo", "good morning", "good afternoon",
            "good evening", "how are you", "who are you", "what can you do",
            "thanks", "thank you", "bye", "ok", "okay", "test", "help", "cool", "nice", "good"
        )
        clean_msg = re.sub(r"[^\w\s]", "", raw_lower).strip()
        if clean_msg in greeting_words or re.match(r"^(hi+|he+l+o+|he+y+)\b", clean_msg):
            return DiagnosisStep(
                step_number=step_idx + 1,
                title="Hello! I'm Nestro",
                instruction=(
                    "Hi! I'm Nestro, your AI Home Appliance Troubleshooting Assistant. "
                    "Tell me which home appliance or electronic device is having an issue "
                    "(for example: washing machine, AC, refrigerator, TV, mixer grinder, or PS5) "
                    "and what problem you're seeing, and I'll guide you step by step!"
                ),
                expected_outcome="User describes a home appliance issue.",
                observation_prompt="Which home appliance or electronic device needs help?",
                risk_level="Low"
            )

        # Intent & Reset Trigger (exit phrases)
        reset_phrases = ("leave that", "another problem", "new problem", "new question", "forget that", "never mind", "change topic", "stop this")
        if any(rp in clean_msg for rp in reset_phrases) or clean_msg == "stop":
            return DiagnosisStep(
                step_number=1,
                title="Ready for Your New Question",
                instruction="No problem! I've cleared the previous topic. What is your new question or appliance issue?",
                expected_outcome="User shares a new topic or appliance issue.",
                observation_prompt="What would you like help with next?",
                risk_level="Low"
            )

        # Playful / Boredom Gate
        if any(p in clean_msg for p in ("bored", "sing a song", "sing me a song", "tell me a joke", "tell a joke")):
            return DiagnosisStep(
                step_number=step_idx + 1,
                title="Nestro's Quick Appliance Song!",
                instruction=(
                    "🎵 The screws are loose and the hinges squeak,\n"
                    "We've got a leaky faucet dripping for a week!\n"
                    "Grab your trusty wrench, grab a roll of tape,\n"
                    "We're gonna get your home appliances back in shape! 🎵\n\n"
                    "Whenever you're ready, tell me which appliance needs a fix!"
                ),
                expected_outcome="User smiles and shares an appliance issue if needed.",
                observation_prompt="Need help fixing any appliance today?",
                risk_level="Low"
            )

        # Deterministic Non-Appliance Gate (blocks items like book, pen, ballpoint, car, etc.)
        non_appliance_words = (
            "book", "notebook", "pen", "ballpoint", "pencil", "eraser",
            "shoe", "shoes", "shirt", "clothes", "car", "bike", "bicycle",
            "scooter", "homework", "exam", "math", "essay"
        )
        if any(re.search(rf"\b{w}\b", raw_lower) for w in non_appliance_words):
            return DiagnosisStep(
                step_number=step_idx + 1,
                title="Not a Home Appliance",
                instruction=(
                    "I can only help troubleshoot home appliances and home electronics "
                    "(such as washing machines, ACs, refrigerators, TVs, mixer grinders, chargers, and consoles). "
                    "Please ask about a household appliance!"
                ),
                expected_outcome="User provides a valid home appliance or electronic device.",
                observation_prompt="Please share a home appliance issue you need help with.",
                risk_level="Low"
            )

        # Structured Safety & Voltage Rules (blocks DIY if high-voltage/gas/fire/water hazard)
        hazard_words = (
            "gas leak", "smell gas", "spark", "sparks", "sparking", "burning smell",
            "smoke", "fire", "electric shock", "shocking", "exposed wire",
            "short circuit", "high voltage", "water near plug", "flooding"
        )
        if any(h in raw_lower for h in hazard_words) or (state.triage and state.triage.is_emergency):
            return DiagnosisStep(
                step_number=step_idx + 1,
                title="Safety Alert — Stop & Disconnect Power/Gas",
                instruction=(
                    "A potential electrical, fire, or gas hazard was detected. "
                    "Do NOT touch exposed wires or attempt internal DIY repairs. "
                    "Turn off the main MCB/power switch (or gas valve) safely, keep the area clear, "
                    "and contact a certified technician immediately."
                ),
                expected_outcome="Area is safe and power/gas is isolated before technician inspection.",
                observation_prompt="Have you safely turned off the main power/gas and contacted a technician?",
                risk_level="High"
            )

        # Appliance Brand / Model-Specific Lookup
        known_brands = (
            "lg", "samsung", "whirlpool", "ifb", "bosch", "voltas", "daikin",
            "sony", "godrej", "haier", "panasonic", "philips", "bajaj",
            "prestige", "havells", "crompton", "kent", "aquaguard", "dyson", "mi", "xiaomi"
        )
        detected_brands = [b.upper() for b in known_brands if re.search(rf"\b{b}\b", raw_lower)]
        brand_context = f"Detected Brand/Model: {', '.join(detected_brands)}" if detected_brands else "Brand/Model: Not specified"

        # Retrieve relevant appliance manual context via RAG with Confidence Gate using LATEST message
        rag_context, is_grounded, best_dist = retrieve_manual_context_with_confidence(
            query=latest_user_msg,
            category=state.triage.category if state.triage else ""
        )
        if not is_grounded:
            print(f"[DiagnosticAgent] RAG Confidence Gate triggered (best_distance={best_dist}) — using safe general guidance.")

        grounding_instruction = (
            rag_context
            if is_grounded and rag_context
            else (
                "NO EXACT MANUAL MATCH IN LOCAL DATABASE: "
                "1) First check if the user's item is a HOME APPLIANCE or HOME ELECTRONIC DEVICE "
                "(e.g., washing machine, fridge, AC, TV, microwave, mixer/grinder, fan, geyser, router, PS5/console, charger, wall socket/switchboard, etc.). "
                "If it is NOT a home appliance or home electronic (e.g., ballpoint pen, car, bike, shoes, etc.), "
                "set title to 'Not a Home Appliance' and instruction to: "
                "'I can only help troubleshoot home appliances and home electronics (such as washing machines, ACs, refrigerators, TVs, mixer grinders, and consoles). Please ask about a household appliance.' "
                "2) If it IS a valid home appliance or home electronic, do NOT mention any unrelated manuals (like Wi-Fi router or clothes dryer). "
                "Instead, provide clear, accurate, safe step-by-step troubleshooting directly for that device. "
                "3) ONLY if the user explicitly asks for a song, joke, or says they are bored, respond with a short, fun home-appliance song or joke. "
                "4) If the user asks a general question (e.g., 'suggest some novels', 'tell me a fact') that is NOT a broken non-appliance, answer it helpfully like ChatGPT. "
                "For ALL normal appliance troubleshooting questions, NEVER sing or joke — give clear, serious, step-by-step repair instructions."
            )
        )

        prompt = f"""
        You are an expert technical troubleshooting assistant.
        Device / Category: {state.triage.category if state.triage else 'General'}
        {brand_context}
        Initial Complaint: {state.raw_user_input}
        Latest User Message (ANSWER THIS DIRECTLY): {latest_user_msg}
        Retrieved Appliance Manual Knowledge (RAG):
        {grounding_instruction}

        Full Conversation History (use this to stay 100% connected to what the user already told you):
        {convo_text}

        Follow-up / Cost & Memory Question Rule:
        - If the user's latest message mentions a DIFFERENT appliance or device than the Initial Complaint (e.g., switching from heater to hair straightener, or from AC to TV), immediately switch to troubleshooting the NEW device in Latest User Message.
        - If the user's latest message asks about the conversation itself (e.g., "what was my first question?", "what did you tell me earlier?"), answer accurately using the Full Conversation History above.
        - If the user's latest message asks about cost, price, charges, or how much a repair/part will cost,
        answer their cost question directly and clearly in Indian Rupees (₹) for the current appliance
        (e.g., DIY check ₹0, typical technician visit ₹300–₹500, part/repair range ₹500–₹2,000 depending on the issue).

        Previous Diagnostic Steps & Observations: {json.dumps(history_summary)}
        Step Index to Generate: {step_idx}

        Generate the NEXT atomic, safe, non-destructive diagnostic check or answer directly based on the conversation history and retrieved manual above.
        Rules:
        - If the user only greets you or gives an incomplete sentence without naming a device/problem, do NOT guess an appliance. Politely ask which appliance or issue they need help with.
        - Be 100% specific to the exact device and symptom (never repeat a check the user already confirmed is working).
        - Format "instruction" as clean, numbered line-by-line steps (1. ..., 2. ..., 3. ...) separated by newlines (\n), using super simple everyday words (never use technical jargon). Always guide the user clearly on what to do first, what to do next, and end with a friendly check-in.
        - If the retrieved manual has an exact error code or fix, use it directly.
        Respond ONLY with a valid JSON object matching this exact schema:
        {{
          "step_number": {step_idx},
          "title": "Short title (under 8 words)",
          "instruction": "Clear, practical plain-language instruction for homeowner",
          "tools_needed": ["Tool 1", "Tool 2"],
          "safety_precautions": ["Important safety warning"],
          "observation_prompt": "Specific verification question to ask the user"
        }}
        """
        response = self.model.generate_content(prompt)
        text = response.text.strip()
        # Clean markdown codeblocks if model outputs ```json
        clean_json = re.sub(r'^```json\s*|\s*```$', '', text, flags=re.MULTILINE).strip()
        data = json.loads(clean_json, strict=False)

        return DiagnosisStep(
            step_number=step_idx,
            title=data.get("title", f"Diagnostic Step #{step_idx}"),
            instruction=data.get("instruction", "Follow inspection instructions."),
            tools_needed=data.get("tools_needed", []),
            safety_precautions=data.get("safety_precautions", ["Ensure power is disconnected before handling components."]),
            observation_prompt=data.get("observation_prompt", "What did you observe?"),
            step_status="PENDING"
        )

    def _get_smart_fallback_step(self, category: str, user_input: str, step_idx: int) -> Optional[DiagnosisStep]:
        """Selects symptom-tailored steps based on the exact failure mode (start, drain, spin, cool)."""
        playbook_group = SMART_PLAYBOOKS.get(category, None)
        
        selected_steps = None
        if playbook_group and isinstance(playbook_group, dict):
            # Symptom matching
            if any(w in user_input for w in ["start", "turn on", "won't run", "dead", "power", "starting"]):
                selected_steps = playbook_group.get("start")
            elif any(w in user_input for w in ["drain", "water", "clog", "draining", "empty"]):
                selected_steps = playbook_group.get("drain")
            elif any(w in user_input for w in ["spin", "rotate", "agitator", "spinning"]):
                selected_steps = playbook_group.get("spin")
            elif any(w in user_input for w in ["cool", "cold", "warm", "frost", "freez"]):
                selected_steps = playbook_group.get("cooling")
            
            # Default to first available symptom list if no keyword match
            if not selected_steps:
                selected_steps = list(playbook_group.values())[0]
        else:
            selected_steps = SMART_PLAYBOOKS["Default"]

        if step_idx <= len(selected_steps):
            data = selected_steps[step_idx - 1]
            return DiagnosisStep(
                step_number=step_idx,
                title=data["title"],
                instruction=data["instruction"],
                tools_needed=data.get("tools_needed", []),
                safety_precautions=data.get("safety_precautions", []),
                observation_prompt=data["observation_prompt"],
                step_status="PENDING"
            )

        return None
