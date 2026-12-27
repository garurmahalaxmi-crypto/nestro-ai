import os
import sys
import re
import json
import uuid
import datetime
import streamlit as st
from PIL import Image
from dotenv import load_dotenv

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(CURRENT_DIR, ".env"))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

from src.workflows.troubleshooting_graph import TroubleshootingWorkflow
from src.models.schemas import RiskLevel, DecisionVerdict
from src.tools.rag_retriever import MANUAL_PATH, retrieve_manual_context

DATA_DIR = os.path.join(CURRENT_DIR, "data")
HISTORY_FILE = os.path.join(DATA_DIR, "chat_history.json")
APPLIANCES_FILE = os.path.join(DATA_DIR, "appliances.json")
MAINTENANCE_FILE = os.path.join(DATA_DIR, "maintenance.json")
IMAGES_DIR = os.path.join(DATA_DIR, "uploaded_images")

# -----------------------------------------------------------------------------
# 1. PAGE SETUP & FUTURISTIC GLASSMORPHISM THEME
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="HomeCare AI — Personal AI Technician",
    page_icon="🛠️",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .stApp {
        background: radial-gradient(circle at top right, #1e1b4b 0%, #0b1120 45%, #090d16 100%);
        color: #f1f5f9;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    }
    [data-testid="stSidebar"] {
        background: rgba(15, 23, 42, 0.88);
        backdrop-filter: blur(14px);
        border-right: 1px solid rgba(56, 189, 248, 0.18);
    }
    .glass-card {
        background: rgba(30, 41, 59, 0.55);
        backdrop-filter: blur(12px);
        border: 1px solid rgba(56, 189, 248, 0.22);
        border-radius: 16px;
        padding: 1.25rem 1.4rem;
        margin-bottom: 1rem;
        box-shadow: 0 8px 30px rgba(0, 0, 0, 0.35);
        transition: transform 0.2s ease, border-color 0.2s ease;
    }
    .glass-card:hover {
        border-color: rgba(34, 211, 238, 0.55);
    }
    .hero-title {
        font-size: 2.3rem;
        font-weight: 800;
        background: linear-gradient(90deg, #38bdf8, #22d3ee, #a78bfa);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.3rem;
    }
    .hero-sub {
        font-size: 1.05rem;
        color: #94a3b8;
        margin-bottom: 1.5rem;
    }
    .status-pill {
        display: inline-block;
        padding: 0.25rem 0.75rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 700;
        background: rgba(34, 211, 238, 0.15);
        color: #22d3ee;
        border: 1px solid rgba(34, 211, 238, 0.35);
    }
    .hazard-card {
        background: rgba(127, 29, 29, 0.45);
        border: 1px solid #f43f5e;
        border-radius: 16px;
        padding: 1.25rem 1.4rem;
        margin-bottom: 1rem;
    }
    .success-card {
        background: rgba(6, 78, 59, 0.45);
        border: 1px solid #10b981;
        border-radius: 16px;
        padding: 1.25rem 1.4rem;
        margin-bottom: 1rem;
    }
    .rag-box {
        background: rgba(139, 92, 246, 0.12);
        border-left: 3px solid #a78bfa;
        padding: 0.75rem 1rem;
        border-radius: 0 10px 10px 0;
        margin-top: 0.75rem;
        font-size: 0.88rem;
        color: #ddd6fe;
    }
</style>
""", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# 2. PERSISTENT JSON STORAGE HELPERS
# -----------------------------------------------------------------------------
def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default


def save_json(path, data):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass


if "workflow" not in st.session_state:
    st.session_state.workflow = TroubleshootingWorkflow()

if "chat_history" not in st.session_state:
    raw_hist = load_json(HISTORY_FILE, {})
    for cid in raw_hist:
        raw_hist[cid]["state"] = None
    st.session_state.chat_history = raw_hist

if "appliances" not in st.session_state:
    st.session_state.appliances = load_json(APPLIANCES_FILE, [])

if "maintenance" not in st.session_state:
    st.session_state.maintenance = load_json(MAINTENANCE_FILE, [
        {"id": "m1", "appliance": "Washing Machine", "task": "Clean drain pump filter", "interval": "Monthly", "last_done": "2026-11-15"},
        {"id": "m2", "appliance": "Air Conditioner", "task": "Wash indoor air filters", "interval": "Monthly", "last_done": "2026-11-20"},
        {"id": "m3", "appliance": "Refrigerator", "task": "Vacuum condenser coils", "interval": "Every 6 months", "last_done": "2026-09-01"},
    ])

if "active_chat_id" not in st.session_state or st.session_state.active_chat_id not in st.session_state.chat_history:
    new_id = str(uuid.uuid4())[:8]
    st.session_state.active_chat_id = new_id
    st.session_state.chat_history[new_id] = {
        "title": "New Diagnosis",
        "appliance": "General",
        "date": datetime.date.today().isoformat(),
        "status": "Active",
        "messages": [],
        "state": None,
    }

if "nav_page" not in st.session_state:
    st.session_state.nav_page = "Dashboard"


def persist_chats():
    serializable = {
        cid: {
            "title": c.get("title", "Diagnosis"),
            "appliance": c.get("appliance", "General"),
            "date": c.get("date", datetime.date.today().isoformat()),
            "status": c.get("status", "Active"),
            "messages": c.get("messages", []),
        }
        for cid, c in st.session_state.chat_history.items()
        if c.get("messages")
    }
    save_json(HISTORY_FILE, serializable)


def start_new_diagnosis(prefill: str = ""):
    new_id = str(uuid.uuid4())[:8]
    st.session_state.active_chat_id = new_id
    st.session_state.chat_history[new_id] = {
        "title": "New Diagnosis",
        "appliance": "General",
        "date": datetime.date.today().isoformat(),
        "status": "Active",
        "messages": [],
        "state": None,
    }
    if prefill:
        st.session_state.quick_prompt = prefill
    st.session_state.nav_page = "New Diagnosis"
    st.rerun()


# -----------------------------------------------------------------------------
# 3. MODERN SIDEBAR NAVIGATION
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### 🛠️ HomeCare AI")
    has_gemini = bool(os.environ.get("GEMINI_API_KEY", "").strip() or os.environ.get("GOOGLE_API_KEY", "").strip())
    st.markdown(
        f'<span class="status-pill">{"✨ Gemini 3.5 Flash Lite Active" if has_gemini else "⚡ Offline Rule Engine"}</span>',
        unsafe_allow_html=True,
    )
    st.markdown("<br>", unsafe_allow_html=True)

    nav_items = [
        ("🏠 Dashboard", "Dashboard"),
        ("🔧 New Diagnosis", "New Diagnosis"),
        ("📱 My Appliances", "My Appliances"),
        ("📜 Diagnosis History", "Diagnosis History"),
        ("🗓️ Maintenance", "Maintenance"),
        ("⚙️ Settings", "Settings"),
    ]
    for label, page_key in nav_items:
        is_curr = st.session_state.nav_page == page_key
        if st.button(label, key=f"nav_{page_key}", use_container_width=True, type="primary" if is_curr else "secondary"):
            if page_key == "New Diagnosis":
                start_new_diagnosis()
            else:
                st.session_state.nav_page = page_key
                st.rerun()

    with st.expander("More", expanded=False):
        st.link_button("🛒 Find My Spare Parts", "https://www.amazon.in/s?k=home+appliance+spare+parts", use_container_width=True)
        st.link_button("📖 View iFixit Guide", "https://www.ifixit.com/Guide", use_container_width=True)

# -----------------------------------------------------------------------------
# 4. PAGE: DASHBOARD
# -----------------------------------------------------------------------------
if st.session_state.nav_page == "Dashboard":
    st.markdown('<div class="hero-title">Your Home\'s Personal AI Technician.</div>', unsafe_allow_html=True)
    st.markdown('<div class="hero-sub">Diagnose smarter. Troubleshoot faster. Keep your home running.</div>', unsafe_allow_html=True)

    if st.button("🚀 Start Diagnosis", type="primary"):
        start_new_diagnosis()

    st.markdown("#### Select an Appliance")
    appliances_grid = [
        ("🧺 Washing Machine", "My washing machine is not draining water"),
        ("❄️ Refrigerator", "My refrigerator is warm inside and not cooling"),
        ("🌬️ Air Conditioner", "My air conditioner is blowing warm air"),
        ("🍲 Microwave", "My microwave turns on but does not heat food"),
        ("📺 Television", "My smart TV has sound but black screen"),
        ("🍽️ Dishwasher", "My dishwasher is making a grinding noise"),
    ]
    cols = st.columns(3)
    for idx, (label, prompt_text) in enumerate(appliances_grid):
        with cols[idx % 3]:
            if st.button(label, key=f"dash_app_{idx}", use_container_width=True):
                start_new_diagnosis(prompt_text)

    st.markdown("---")
    st.markdown("#### 🗓️ Maintenance Reminders")
    for m in st.session_state.maintenance[:3]:
        st.markdown(f"""
        <div class="glass-card">
            <strong>{m['appliance']}:</strong> {m['task']}<br>
            <span style="color:#22d3ee; font-size:0.85rem;">{m['interval']} • Last: {m['last_done']}</span>
        </div>
        """, unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# 5. PAGE: NEW DIAGNOSIS (CONVERSATIONAL AI + IMAGE + VOICE + RAG)
# -----------------------------------------------------------------------------
elif st.session_state.nav_page == "New Diagnosis":
    current_chat = st.session_state.chat_history[st.session_state.active_chat_id]
    messages = current_chat["messages"]

    st.markdown("### 🔧 AI Diagnostic Session")
    c_app, c_lang = st.columns([2, 1])
    with c_app:
        if st.session_state.appliances:
            app_names = ["None (Describe manually)"] + [f"{a['category']} — {a['brand']} {a['model']}" for a in st.session_state.appliances]
            chosen_app = st.selectbox("Use a registered appliance (optional):", app_names)
        else:
            chosen_app = "None (Describe manually)"
    with c_lang:
        voice_lang = st.selectbox("🔊 Read Aloud Language:", ["English (en-US)", "Hindi (hi-IN)", "Kannada (kn-IN)"])
        lang_code = "hi-IN" if "Hindi" in voice_lang else ("kn-IN" if "Kannada" in voice_lang else "en-US")

    for idx_m, msg in enumerate(messages):
        with st.chat_message(msg["role"], avatar="👤" if msg["role"] == "user" else "🛠️"):
            st.markdown(msg["content"], unsafe_allow_html=True)
            if msg["role"] == "assistant":
                clean_speech = re.sub(r'<[^>]+>', ' ', msg["content"])
                clean_speech = re.sub(r'\s+', ' ', clean_speech).strip().replace('"', "'")[:500]
                st.components.v1.html(f"""
                <button id="ra_{idx_m}" onclick="
                    if (window.speechSynthesis.speaking) {{
                        window.speechSynthesis.cancel();
                        this.innerText = '🔊 Read Aloud';
                    }} else {{
                        window.speechSynthesis.cancel();
                        const u = new SpeechSynthesisUtterance('{clean_speech}');
                        u.lang = '{lang_code}';
                        u.pitch = 1.15;
                        u.rate = 0.95;
                        u.onend = () => {{ document.getElementById('ra_{idx_m}').innerText = '🔊 Read Aloud'; }};
                        window.speechSynthesis.speak(u);
                        this.innerText = '⏹️ Stop Reading';
                    }}
                " style="background:#1e293b; color:#38bdf8; border:1px solid #38bdf8; border-radius:8px; padding:5px 12px; cursor:pointer; font-size:13px; font-weight:600;">
                    🔊 Read Aloud
                </button>
                """, height=38)

    col_plus, col_box, col_mic, col_send = st.columns([0.07, 0.78, 0.08, 0.07])
    with col_plus:
        with st.popover("➕", help="Upload photo or take a picture"):
            uploaded_img = st.file_uploader("🖼️ Upload Photo", type=["png", "jpg", "jpeg"], key=f"img_{st.session_state.active_chat_id}")
            camera_img = st.camera_input("📷 Take Photo", key=f"cam_{st.session_state.active_chat_id}")
    with col_box:
        typed_input = st.text_input(
            "Ask",
            placeholder="Describe your appliance problem...",
            label_visibility="collapsed",
            key=f"txt_{st.session_state.active_chat_id}_{len(messages)}"
        )
    with col_mic:
        with st.popover("🎤", help="Record voice"):
            voice_audio = st.audio_input("Speak your problem", key=f"mic_{st.session_state.active_chat_id}")
    with col_send:
        send_clicked = st.button("➤", type="primary", use_container_width=True)

    if voice_audio is not None:
        audio_bytes = voice_audio.getvalue()
        audio_sig = f"{st.session_state.active_chat_id}_{hash(audio_bytes)}"
        if st.session_state.get("last_audio_sig") != audio_sig:
            st.session_state.last_audio_sig = audio_sig
            if st.session_state.workflow.diagnostic_agent.model:
                with st.spinner("🎤 Transcribing your voice..."):
                    try:
                        resp = st.session_state.workflow.diagnostic_agent.model.generate_content([
                            "Transcribe this audio into a clear appliance troubleshooting question.",
                            {"mime_type": "audio/wav", "data": audio_bytes}
                        ])
                        st.session_state.quick_prompt = resp.text.strip()
                        st.rerun()
                    except Exception:
                        st.warning("Could not transcribe audio. Please type your issue below.")

    quick_input = st.session_state.get("quick_prompt", None)
    if quick_input:
        user_input = quick_input
        st.session_state.quick_prompt = None
    elif (send_clicked or typed_input.strip()) and typed_input.strip():
        user_input = typed_input.strip()
    else:
        user_input = None

    if user_input:
        display_input = user_input
        if "Kannada" in voice_lang:
            user_input = f"[Please reply in simple Kannada script] {user_input}"
        elif "Hindi" in voice_lang:
            user_input = f"[Please reply in simple Hindi script] {user_input}"
        if chosen_app != "None (Describe manually)":
            user_input = f"[Registered Appliance: {chosen_app}] {user_input}"

        img_source = camera_img or uploaded_img
        if img_source is not None:
            try:
                img = Image.open(img_source)
                st.image(img, width=240, caption="Uploaded Appliance Photo")
                if st.session_state.workflow.diagnostic_agent.model:
                    with st.spinner("📷 Examining photo with Gemini Vision..."):
                        v_resp = st.session_state.workflow.diagnostic_agent.model.generate_content([
                            "Identify visible appliance type, any visible error code, or visible external signs. Do not claim internal mechanical faults from the photo alone.",
                            img
                        ])
                        user_input = f"{user_input} [Photo Observation: {v_resp.text.strip()}]"
            except Exception:
                pass

        messages.append({"role": "user", "content": display_input})
        if current_chat["title"] == "New Diagnosis":
            current_chat["title"] = " ".join(display_input.split()[:5]).title()

        workflow = st.session_state.workflow
        rag_ref = retrieve_manual_context(user_input, top_k=1)

        if current_chat["state"] is None or current_chat["state"].is_terminated or current_chat["state"].is_resolved:
            with st.spinner("🤖 Triage & Diagnostic Agents analyzing..."):
                state = workflow.start_session(user_input)
                current_chat["state"] = state
                current_chat["appliance"] = state.triage.category if state.triage else "General"
        else:
            state = current_chat["state"]
            state.chat_history = messages
            with st.spinner("🤖 Evaluating observation..."):
                state = workflow.process_step_feedback(state, user_input)
                current_chat["state"] = state

        if state.triage and (state.triage.is_emergency or state.triage.risk_level == RiskLevel.CRITICAL):
            current_chat["status"] = "Emergency Halted"
            reply = f"""
            <div class="hazard-card">
                <strong>🚨 SAFETY HAZARD DETECTED ({state.triage.category})</strong><br>
                {state.triage.immediate_action}<br>
                <em>DIY troubleshooting has been halted. Please contact a licensed professional immediately.</em>
            </div>
            """
        elif state.is_resolved:
            current_chat["status"] = "Resolved (DIY)"
            st.balloons()
            reply = f"""
            <div class="success-card">
                <strong>🎉 Problem Resolved via DIY!</strong><br>
                {state.status_message}
            </div>
            """
        elif state.decision and state.decision.verdict == DecisionVerdict.CALL_SOMEONE:
            current_chat["status"] = "Escalated to Pro"
            reply = f"""
            <div class="hazard-card" style="border-color:#f59e0b; background:rgba(120,53,15,0.45);">
                <strong>📋 Professional Service Recommended</strong><br>
                {state.decision.rationale}<br>
                <strong>Estimated Cost:</strong> DIY {state.decision.estimated_diy_cost} | Pro {state.decision.estimated_pro_cost}
            </div>
            """
            if state.technician_brief:
                reply += f"\n\n{state.technician_brief.formatted_markdown}"
        elif state.current_step:
            step = state.current_step
            import urllib.parse
            q_enc = urllib.parse.quote(f"how to fix {state.triage.category if state.triage else ''} {step.title}")
            part_enc = urllib.parse.quote(f"{state.triage.category if state.triage else ''} {step.title} replacement part price")
            yt_url = f"https://www.youtube.com/results?search_query={q_enc}"
            ifixit_url = f"https://www.ifixit.com/Search?query={q_enc}"
            parts_url = f"https://www.amazon.in/s?k={part_enc}"
            rag_html = (
                f'<div class="rag-box"><strong>📚 Supporting Manual Reference (appliance_manuals.txt):</strong><br>{rag_ref[:320]}...</div>'
                if rag_ref
                else '<div class="rag-box">ℹ️ No exact manual section matched; using general AI diagnostic guidance.</div>'
            )
            attempts = getattr(state, "attempt_count", 0)
            health_score = max(25, 88 - (attempts * 15))
            severity = "Low" if attempts == 0 else ("Moderate" if attempts == 1 else "High")
            lifespan = "4–6 Years" if health_score >= 70 else ("2–3 Years" if health_score >= 50 else "< 1 Year (Service Needed)")
            metrics_html = f'<div style="margin-top:0.75rem; padding:0.65rem 0.9rem; background:rgba(15,23,42,0.7); border:1px solid rgba(56,189,248,0.28); border-radius:10px; display:flex; flex-wrap:wrap; gap:1rem; font-size:0.84rem;"><span>❤️ <strong>Health Score:</strong> {health_score}/100</span><span>⚠️ <strong>Damage Severity:</strong> {severity}</span><span>⏳ <strong>Est. Remaining Lifespan:</strong> {lifespan}</span></div>'
            reply = f'<div class="glass-card"><strong style="color:#38bdf8;">🔧 {step.title}</strong><br><br>{step.instruction}{metrics_html}<div style="margin-top:0.85rem; display:flex; flex-wrap:wrap; gap:0.6rem;"><a href="{yt_url}" target="_blank" style="background:rgba(239,68,68,0.18); color:#fca5a5; border:1px solid #ef4444; padding:0.35rem 0.75rem; border-radius:8px; text-decoration:none; font-size:0.82rem; font-weight:700;">▶️ Watch YouTube Repair Video</a><a href="{ifixit_url}" target="_blank" style="background:rgba(56,189,248,0.15); color:#38bdf8; border:1px solid #38bdf8; padding:0.35rem 0.75rem; border-radius:8px; text-decoration:none; font-size:0.82rem; font-weight:700;">📖 View iFixit Guide</a><a href="{parts_url}" target="_blank" style="background:rgba(16,185,129,0.15); color:#34d399; border:1px solid #10b981; padding:0.35rem 0.75rem; border-radius:8px; text-decoration:none; font-size:0.82rem; font-weight:700;">🛒 Find Spare Parts</a></div></div>'
        else:
            reply = "Please describe what happened after checking the step above."

        messages.append({"role": "assistant", "content": reply})
        persist_chats()
        st.rerun()

# -----------------------------------------------------------------------------
# 6. PAGE: MY APPLIANCES
# -----------------------------------------------------------------------------
elif st.session_state.nav_page == "My Appliances":
    st.markdown("### 📱 My Registered Appliances")
    with st.form("add_appliance_form"):
        c1, c2, c3 = st.columns(3)
        cat = c1.selectbox("Category", ["Washing Machine", "Refrigerator", "Air Conditioner", "Microwave", "Television", "Dishwasher", "Other"])
        brand = c2.text_input("Brand (e.g., Samsung, LG)")
        model = c3.text_input("Model Number (optional)")
        c4, c5 = st.columns(2)
        p_date = c4.text_input("Purchase Date (optional)")
        warranty = c5.text_input("Warranty Info (optional)")
        if st.form_submit_button("➕ Register Appliance", type="primary"):
            if brand.strip():
                st.session_state.appliances.append({
                    "category": cat, "brand": brand.strip(), "model": model.strip(),
                    "purchase_date": p_date.strip(), "warranty": warranty.strip()
                })
                save_json(APPLIANCES_FILE, st.session_state.appliances)
                st.success("Appliance registered!")
                st.rerun()
            else:
                st.error("Please enter a brand name.")

    if not st.session_state.appliances:
        st.info("No appliances registered yet.")
    else:
        for i, app in enumerate(st.session_state.appliances):
            st.markdown(f"""
            <div class="glass-card">
                <strong>{app['category']} — {app['brand']} {app['model']}</strong><br>
                <span style="color:#94a3b8; font-size:0.85rem;">Purchased: {app['purchase_date'] or 'N/A'} • Warranty: {app['warranty'] or 'N/A'}</span>
            </div>
            """, unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# 7. PAGE: DIAGNOSIS HISTORY
# -----------------------------------------------------------------------------
elif st.session_state.nav_page == "Diagnosis History":
    st.markdown("### 📜 Diagnosis History")
    saved = [c for c in reversed(list(st.session_state.chat_history.items())) if c[1].get("messages")]
    if not saved:
        st.info("No completed diagnoses yet.")
    else:
        for cid, cdata in saved:
            with st.container():
                st.markdown(f"""
                <div class="glass-card">
                    <strong>{cdata.get('title')}</strong> ({cdata.get('appliance', 'General')})<br>
                    <span style="color:#94a3b8; font-size:0.85rem;">Date: {cdata.get('date')} • Status: {cdata.get('status')} • Messages: {len(cdata.get('messages', []))}</span>
                </div>
                """, unsafe_allow_html=True)
                if st.button("Reopen Session", key=f"reopen_{cid}"):
                    st.session_state.active_chat_id = cid
                    st.session_state.nav_page = "New Diagnosis"
                    st.rerun()

# -----------------------------------------------------------------------------
# 8. PAGE: MAINTENANCE
# -----------------------------------------------------------------------------
elif st.session_state.nav_page == "Maintenance":
    st.markdown("### 🗓️ Smart Maintenance Assistant")
    for idx, m in enumerate(st.session_state.maintenance):
        c1, c2 = st.columns([4, 1])
        with c1:
            st.markdown(f"""
            <div class="glass-card">
                <strong>{m['appliance']}</strong> — {m['task']}<br>
                <span style="color:#22d3ee; font-size:0.85rem;">Schedule: {m['interval']} • Last Service: {m['last_done']}</span>
            </div>
            """, unsafe_allow_html=True)
        with c2:
            if st.button("✅ Mark Done", key=f"done_{idx}"):
                st.session_state.maintenance[idx]["last_done"] = datetime.date.today().isoformat()
                save_json(MAINTENANCE_FILE, st.session_state.maintenance)
                st.rerun()

# -----------------------------------------------------------------------------
# 9. PAGE: MANUALS LIBRARY
# -----------------------------------------------------------------------------
elif st.session_state.nav_page == "Manuals Library":
    st.markdown("### 📚 Appliance Manuals Library (RAG)")
    search_m = st.text_input("Search manuals (e.g., 5E, cylinder, condenser coils):")
    if search_m:
        res = retrieve_manual_context(search_m, top_k=3)
        st.text_area("Top Retrieved Manual Sections", res or "No matching manual section found.", height=280)
    elif os.path.exists(MANUAL_PATH):
        with open(MANUAL_PATH, "r", encoding="utf-8") as f:
            st.text_area("All Indexed Manuals (38+)", f.read()[:5000] + "\n\n... (indexed in ChromaDB)", height=340)

# -----------------------------------------------------------------------------
# 10. PAGE: SETTINGS (ADMIN / DEVELOPER)
# -----------------------------------------------------------------------------
elif st.session_state.nav_page == "Settings":
    st.markdown("### ⚙️ Admin & Developer Settings")
    current_key = os.environ.get("GEMINI_API_KEY", "") or os.environ.get("GOOGLE_API_KEY", "")
    st.info(f"Gemini API Key Status: {'✅ Configured in .env' if current_key else '⚠️ Not configured (Offline mode)'}")
    new_key = st.text_input("Update Gemini API Key", type="password", placeholder="Paste new key...")
    if st.button("Save Key") and new_key.strip():
        os.environ["GEMINI_API_KEY"] = new_key.strip()
        os.environ["GOOGLE_API_KEY"] = new_key.strip()
        with open(os.path.join(CURRENT_DIR, ".env"), "w", encoding="utf-8") as f:
            f.write(f"GEMINI_API_KEY={new_key.strip()}\nGOOGLE_API_KEY={new_key.strip()}\n")
        st.session_state.workflow = TroubleshootingWorkflow()
        st.success("API key updated!")
