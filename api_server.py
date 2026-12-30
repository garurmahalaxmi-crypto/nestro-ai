import os
import sys
from typing import Dict, Any, Optional
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(CURRENT_DIR, ".env"))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

from src.workflows.troubleshooting_graph import TroubleshootingWorkflow
from src.tools.rag_retriever import retrieve_manual_context

app = FastAPI(title="HomeCare AI — Backend API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

workflow = TroubleshootingWorkflow()
SESSIONS: Dict[str, Any] = {}


class StartRequest(BaseModel):
    problem: str
    appliance: Optional[str] = None


class FeedbackRequest(BaseModel):
    session_id: str
    feedback: str


@app.get("/api/health")
def health():
    has_gemini = bool(os.environ.get("GEMINI_API_KEY", "").strip() or os.environ.get("GOOGLE_API_KEY", "").strip())
    return {"status": "ok", "gemini_active": has_gemini}


@app.get("/api/history")
def get_history():
    import json
    hist_path = os.path.join(CURRENT_DIR, "data", "chat_history.json")
    if os.path.exists(hist_path):
        try:
            with open(hist_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return {"history": list(reversed(list(data.values())))}
        except Exception:
            pass
    return {"history": []}


FRONTEND_DIR = os.path.join(CURRENT_DIR, "frontend")
if os.path.exists(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "Nestro AI"}


@app.get("/api/analytics")
def get_analytics():
    cats = {}
    emergencies = 0
    for s in SESSIONS.values():
        cat = s.triage.category if s.triage else "General"
        cats[cat] = cats.get(cat, 0) + 1
        if s.triage and s.triage.is_emergency:
            emergencies += 1
    return {
        "total_sessions": len(SESSIONS),
        "emergencies": emergencies,
        "categories": cats
    }


@app.post("/api/scan-sticker")
async def scan_sticker(request: Request):
    """Extracts Brand, Model, Serial Number, and Appliance Type from an appliance sticker photo."""
    import base64, json
    import google.generativeai as genai
    body = await request.json()
    image_data = body.get("image_base64", "")
    if not image_data:
        return {"error": "No image provided."}
    if "," in image_data:
        header, b64_str = image_data.split(",", 1)
        mime_type = header.split(";")[0].replace("data:", "") or "image/jpeg"
    else:
        b64_str, mime_type = image_data, "image/jpeg"
    img_bytes = base64.b64decode(b64_str)
    prompt = (
        "Read this appliance model/rating sticker. Return ONLY valid JSON with keys: "
        '"appliance_type" (e.g. "Washing Machine"), "brand", "model", "serial". '
        "Use 'Unknown' if a field is unreadable."
    )
    try:
        model = genai.GenerativeModel("gemini-3.5-flash-lite")
        resp = model.generate_content([prompt, {"mime_type": mime_type, "data": img_bytes}])
        raw = resp.text.strip().strip("`")
        if raw.startswith("json"):
            raw = raw[4:].strip()
        return json.loads(raw)
    except Exception as e:
        return {"appliance_type": "Home Appliance", "brand": "Unknown", "model": "Unknown", "serial": "Unknown", "error": str(e)}


@app.post("/api/analyze-audio")
async def analyze_audio(request: Request):
    """Analyzes a 5-second recorded appliance sound using Gemini multimodal audio."""
    import base64, json
    import google.generativeai as genai
    body = await request.json()
    audio_data = body.get("audio_base64", "")
    appliance = body.get("appliance", "Home Appliance").strip() or "Home Appliance"
    if not audio_data:
        return {"error": "No audio provided."}
    if "," in audio_data:
        header, b64_str = audio_data.split(",", 1)
        mime_type = header.split(";")[0].replace("data:", "") or "audio/webm"
    else:
        b64_str, mime_type = audio_data, "audio/webm"
    audio_bytes = base64.b64decode(b64_str)
    prompt = (
        f"You are Nestro, an expert appliance repair technician. "
        f"The user's appliance is: {appliance}. "
        f"Listen carefully to this recorded sound from their {appliance} and diagnose the most likely fault "
        f"(e.g., bearing wear, loose blades, capacitor hum, clogged filter, belt slip, etc.) and give safe step-by-step checks. "
        f'Return ONLY valid JSON with keys: "category" (use "{appliance}"), "title", "instruction".'
    )
    try:
        model = genai.GenerativeModel("gemini-3.5-flash-lite")
        resp = model.generate_content([prompt, {"mime_type": mime_type, "data": audio_bytes}])
        raw = resp.text.strip().strip("`")
        if raw.startswith("json"):
            raw = raw[4:].strip()
        parsed = json.loads(raw)
        return {
            "category": parsed.get("category", "Home Appliance"),
            "current_step": {
                "title": parsed.get("title", "Audio Fault Diagnosis"),
                "instruction": parsed.get("instruction", resp.text)
            }
        }
    except Exception as e:
        return {
            "category": "Home Appliance",
            "current_step": {
                "title": "Audio Analysis",
                "instruction": f"Could not analyze audio ({e}). Please describe the sound in text."
            }
        }


@app.get("/")
def serve_index():
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


@app.post("/api/start")
async def start_session(request: Request):
    try:
        body = await request.json()
        problem = body.get("problem", "").strip()
        if not problem:
            return {"error": "Please describe your problem."}
        state = workflow.start_session(problem)
        SESSIONS[state.session_id] = state
        return {
            "session_id": state.session_id,
            "category": state.triage.category if state.triage else "Home Appliance",
            "is_emergency": bool(state.triage and state.triage.is_emergency),
            "immediate_action": (getattr(state.triage, "immediate_action", "") or getattr(state.triage, "safety_notes", "")) if state.triage else "",
            "current_step": {
                "title": state.current_step.title,
                "instruction": state.current_step.instruction
            } if state.current_step else None
        }
    except Exception as e:
        return {
            "category": "Home Appliance",
            "is_emergency": False,
            "current_step": {
                "title": "Temporary Service Issue",
                "instruction": f"Please try again in a moment. ({e})"
            }
        }


@app.post("/api/feedback")
async def submit_feedback(request: Request):
    try:
        body = await request.json()
        session_id = body.get("session_id")
        feedback = body.get("feedback", "").strip()
        if not session_id or session_id not in SESSIONS:
            return {"error": "Session not found."}
        prev = SESSIONS[session_id]
        import re as _re
        fb_lower = feedback.strip().lower()
        is_followup = any(k in fb_lower for k in ("cost", "price", "how much", "charge", "safe", "still not", "fixed", "next step", "why", "repair it", "replace")) or fb_lower in ("yes", "no", "ok", "okay")
        if not is_followup and len(fb_lower.split()) >= 2:
            prev.raw_user_input = feedback
        elif _re.match(r"^(hi+|he+l+o+|he+y+)\b", _re.sub(r"[^\w\s]", "", (prev.raw_user_input or "").strip().lower())):
            prev.raw_user_input = feedback
        state = workflow.process_step_feedback(prev, feedback)
        SESSIONS[session_id] = state
        return {
            "session_id": state.session_id,
            "category": state.triage.category if state.triage else "Home Appliance",
            "is_emergency": bool(state.triage and state.triage.is_emergency),
            "immediate_action": (getattr(state.triage, "immediate_action", "") or getattr(state.triage, "safety_notes", "")) if state.triage else "",
            "current_step": {
                "title": state.current_step.title,
                "instruction": state.current_step.instruction
            } if state.current_step else None
        }
    except Exception as e:
        return {
            "category": "Home Appliance",
            "is_emergency": False,
            "current_step": {
                "title": "Temporary Service Issue",
                "instruction": f"Please try again in a moment. ({e})"
            }
        }


@app.post("/api/diagnose-image")
async def diagnose_image(request: Request):
    """Multimodal Vision endpoint: analyzes an uploaded/captured appliance photo or error code."""
    import base64
    import json
    import google.generativeai as genai

    body = await request.json()
    image_data = body.get("image_base64", "")
    user_prompt = body.get("prompt", "").strip() or "Identify the appliance, any visible error code or issue, and give safe step-by-step troubleshooting."
    if not image_data:
        return {"error": "No image provided."}

    if "," in image_data:
        header, b64_str = image_data.split(",", 1)
        mime_type = header.split(";")[0].replace("data:", "") or "image/jpeg"
    else:
        b64_str = image_data
        mime_type = "image/jpeg"

    img_bytes = base64.b64decode(b64_str)
    vision_prompt = (
        f"You are Nestro, an expert home appliance troubleshooting assistant. "
        f"Analyze this image carefully (look for appliance type, brand, blinking lights, or error codes like OE, E4, F21). "
        f"User note: {user_prompt}\n"
        f"Return ONLY valid JSON with keys: "
        f'"category" (e.g. "Washing Machine", "AC", "Refrigerator", "Home Appliance"), '
        f'"title" (short 3-6 word diagnosis title), '
        f'"instruction" (clear, safe step-by-step fix).'
    )
    try:
        model = genai.GenerativeModel("gemini-3.5-flash-lite")
        resp = model.generate_content([
            vision_prompt,
            {"mime_type": mime_type, "data": img_bytes}
        ])
        raw = resp.text.strip().strip("`")
        if raw.startswith("json"):
            raw = raw[4:].strip()
        parsed = json.loads(raw)
        return {
            "category": parsed.get("category", "Home Appliance"),
            "current_step": {
                "title": parsed.get("title", "Visual Diagnosis"),
                "instruction": parsed.get("instruction", resp.text)
            }
        }
    except Exception as e:
        return {
            "category": "Home Appliance",
            "current_step": {
                "title": "Visual Inspection",
                "instruction": f"Could not parse structured vision response ({e}). Please describe the error code or symptom in text."
            }
        }
