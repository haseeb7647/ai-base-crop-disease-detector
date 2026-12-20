import requests
import streamlit as st

try:
    from components import (
        get_backend_url,
        inject_custom_css,
        render_advisory,
        render_disclaimer,
        render_gradcam,
        render_header,
        validate_image_file,
    )
except ImportError:
    from frontend.components import (
        get_backend_url,
        inject_custom_css,
        render_advisory,
        render_disclaimer,
        render_gradcam,
        render_header,
        validate_image_file,
    )

st.set_page_config(page_title="CropGuard AI", page_icon="🌿", layout="centered")
inject_custom_css()

# Backend URL: reads from Streamlit Secrets first, falls back to local FastAPI
BACKEND_URL = get_backend_url() or "http://127.0.0.1:8000"

# ---------- Language Toggle & Hero Header ----------
language_choice = st.radio(
    "Language / زبان",
    ["English", "اردو"],
    horizontal=True,
)
lang = "English" if language_choice == "English" else "Urdu"
lang_code = "en" if lang == "English" else "ur"

render_header(lang)

LABELS = {
    "en": {
        "upload_card": "📸 1. Upload or Capture Leaf Photo",
        "tab_upload": "Upload Photo",
        "tab_camera": "Use Camera",
        "uploader": "Choose a crop leaf image (JPG, JPEG, PNG)",
        "camera": "Take a photo of the leaf",
        "detect_btn": "🔍 Detect Disease",
        "analyzing": "Analyzing the leaf...",
        "results_card": "🩺 2. Screening Result",
        "disease": "Detected Disease",
        "confidence": "Confidence",
        "symptoms": "Observed Symptoms",
        "low_conf": "The AI is not very sure. Please consult a local agriculture officer.",
        "status_ok": "✅ Screening Complete",
        "status_warn": "⚠️ Low Confidence — Expert Review Recommended",
    },
    "ur": {
        "upload_card": "📸 1. پتے کی تصویر اپلوڈ کریں یا کیمرے سے لیں",
        "tab_upload": "تصویر اپلوڈ کریں",
        "tab_camera": "کیمرہ استعمال کریں",
        "uploader": "فصل کے پتے کی تصویر منتخب کریں (JPG, JPEG, PNG)",
        "camera": "پتے کی تصویر کھینچیں",
        "detect_btn": "🔍 بیماری چیک کریں",
        "analyzing": "پتے کا تجزیہ کیا جا رہا ہے...",
        "results_card": "🩺 2. ابتدائی تشخیص کا نتیجہ",
        "disease": "شناخت شدہ بیماری",
        "confidence": "اعتماد (Confidence)",
        "symptoms": "ظاہری علامات",
        "low_conf": "اے آئی کو پورا یقین نہیں۔ براہِ کرم زرعی ماہر سے مشورہ کریں۔",
        "status_ok": "✅ جائزہ مکمل",
        "status_warn": "⚠️ کم اعتماد — زرعی ماہر سے مشورہ ضروری ہے",
    },
}
text = LABELS[lang_code]

# ---------- 1. Upload / Camera Card ----------
st.markdown(f'<div class="cg-card"><div class="cg-card-title">{text["upload_card"]}</div>', unsafe_allow_html=True)
tab_upload, tab_camera = st.tabs([text["tab_upload"], text["tab_camera"]])

with tab_upload:
    uploaded_file = st.file_uploader(text["uploader"], type=["jpg", "jpeg", "png"])

with tab_camera:
    camera_file = st.camera_input(text["camera"])

active_file = camera_file if camera_file is not None else uploaded_file
valid_image = None

if active_file is not None:
    is_valid, valid_image, val_msg = validate_image_file(active_file)
    if is_valid and valid_image is not None:
        st.image(valid_image, caption=val_msg, use_container_width=True)
    else:
        st.error(val_msg)

if st.button(text["detect_btn"], type="primary", disabled=(valid_image is None)):
    with st.spinner(text["analyzing"]):
        try:
            file_name = getattr(active_file, "name", "leaf_capture.jpg")
            file_mime = getattr(active_file, "type", "image/jpeg") or "image/jpeg"
            files = {"file": (file_name, active_file.getvalue(), file_mime)}
            response = requests.post(f"{BACKEND_URL}/diagnose", files=files, timeout=60)
            response.raise_for_status()
            st.session_state["result"] = response.json()
        except requests.RequestException as error:
            st.session_state.pop("result", None)
            st.error(f"Could not reach the backend: {error}")

st.markdown("</div>", unsafe_allow_html=True)

# ---------- 2. Results & Advisory ----------
result = st.session_state.get("result")

if result:
    prediction = result["prediction"]
    advice = result["advice"]
    confidence = float(prediction["confidence"])
    is_uncertain = bool(advice.get("needs_expert_review") or confidence < 0.75)

    badge_html = (
        f'<span class="cg-status-badge-warn">{text["status_warn"]}</span>'
        if is_uncertain
        else f'<span class="cg-status-badge-ok">{text["status_ok"]}</span>'
    )

    st.markdown(
        f"""
        <div class="cg-card">
            <div class="cg-card-title">{text["results_card"]}</div>
            <div class="cg-badge-row">{badge_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns(2)
    with col1:
        st.metric(text["disease"], advice.get(f"disease_{lang_code}", "Unknown"))
    with col2:
        st.metric(text["confidence"], f"{confidence:.0%}")

    st.progress(min(max(confidence, 0.0), 1.0))

    if is_uncertain:
        st.markdown(
            f'<div class="cg-uncertain-box"><strong>⚠️ {text["low_conf"]}</strong></div>',
            unsafe_allow_html=True,
        )

    # Render symptoms cleanly with RTL support for Urdu
    symptoms_list = advice.get(f"symptoms_{lang_code}", [])
    if symptoms_list:
        bullets = "".join(f"<li>{item}</li>" for item in symptoms_list)
        rtl_class = "urdu-rtl" if lang == "Urdu" else ""
        st.markdown(
            f"""
            <div class="cg-subcard {rtl_class}">
                <p><strong>{text["symptoms"]}:</strong></p>
                <ul>{bullets}</ul>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Format backend advice for components.render_advisory()
    prevention_raw = advice.get(f"prevention_{lang_code}", "")
    prevention_text = (
        " • ".join(prevention_raw)
        if isinstance(prevention_raw, list)
        else str(prevention_raw)
    )

    advisory_payload = {
        "is_demo": False,
        "source_title": "CropGuard AI Backend",
        "en": {
            "summary": advice.get("summary_en", ""),
            "cultural_steps": advice.get("safe_actions_en", []),
            "prevention": (
                " • ".join(advice.get("prevention_en", []))
                if isinstance(advice.get("prevention_en"), list)
                else str(advice.get("prevention_en", ""))
            ),
            "chemical_note": advice.get("safety_note_en", ""),
        },
        "ur": {
            "summary": advice.get("summary_ur", ""),
            "cultural_steps": advice.get("safe_actions_ur", []),
            "prevention": (
                " • ".join(advice.get("prevention_ur", []))
                if isinstance(advice.get("prevention_ur"), list)
                else str(advice.get("prevention_ur", ""))
            ),
            "chemical_note": advice.get("safety_note_ur", ""),
        },
    }

    render_advisory(advisory_payload, lang)
    render_gradcam(prediction.get("gradcam_base64"))
    render_disclaimer(lang)
