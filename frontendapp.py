from datetime import datetime
from typing import Dict, Any, List

import streamlit as st

from components import (
    call_advise_api,
    call_predict_api,
    check_backend_health,
    format_label,
    get_backend_url,
    get_mock_advisory,
    get_mock_prediction,
    inject_custom_css,
    render_advisory,
    render_disclaimer,
    render_gradcam,
    validate_image_file,
)

# ---------------------------------------------------------------------------
# Page Setup & Styling
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="CropGuard AI",
    page_icon="🌿",
    layout="centered",
    initial_sidebar_state="auto",
)
inject_custom_css()

# ---------------------------------------------------------------------------
# Initialize Session State (Session-only scan history)
# ---------------------------------------------------------------------------
if "scan_history" not in st.session_state:
    st.session_state.scan_history: List[Dict[str, Any]] = []
if "last_prediction" not in st.session_state:
    st.session_state.last_prediction = None
if "last_advisory" not in st.session_state:
    st.session_state.last_advisory = None
if "hitl_choice" not in st.session_state:
    st.session_state.hitl_choice = None

# ---------------------------------------------------------------------------
# Sidebar: Backend Mode & Controls
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("⚙️ Settings")

    backend_url = get_backend_url()
    demo_mode = st.toggle(
        "Demo / Mock Mode",
        value=True,
        help="Test all UI states using clearly labeled Demo Examples without running the FastAPI backend.",
    )

    mock_scenario = "high_confidence"
    if demo_mode:
        st.info("Running in **Demo / Mock Mode**. All outputs are labeled *Demo Example*.")
        mock_choice = st.radio(
            "Mock Test Case",
            options=["High Confidence (Tomato Early Blight)", "Low Confidence / Uncertain"],
            index=0,
        )
        mock_scenario = (
            "high_confidence"
            if "High Confidence" in mock_choice
            else "low_confidence"
        )
    else:
        st.caption(f"Backend URL: `{backend_url or 'Not set in secrets'}`")
        if st.button("Check Backend Health", use_container_width=True):
            health = check_backend_health(backend_url)
            if health["ok"]:
                st.success(f"Backend healthy: {health['data']}")
            else:
                st.error(health["detail"])

    st.divider()
    if st.button("Clear Session History", use_container_width=True):
        st.session_state.scan_history = []
        st.session_state.last_prediction = None
        st.session_state.last_advisory = None
        st.session_state.hitl_choice = None
        st.rerun()

# ---------------------------------------------------------------------------
# Main Header & Language Toggle
# ---------------------------------------------------------------------------
st.title("🌿 CropGuard AI")
st.caption("AI-Based Crop Disease Screening & Farmer Advisory System")

language = st.radio(
    "Language / زبان",
    options=["English", "Urdu"],
    horizontal=True,
)

render_disclaimer(language)

# ---------------------------------------------------------------------------
# Step 1: Mobile-Friendly Leaf Image Input (Upload OR Camera)
# ---------------------------------------------------------------------------
st.subheader("1. Submit Leaf Photo" if language == "English" else "1. پتے کی تصویر اپ لوڈ کریں")

input_tab_upload, input_tab_camera = st.tabs(["📁 Upload Image", "📷 Use Camera"])

uploaded_file = None
with input_tab_upload:
    file_from_upload = st.file_uploader(
        "Upload a clear leaf photo (JPG, JPEG, PNG — max 5 MB)",
        type=["jpg", "jpeg", "png"],
        accept_multiple_files=False,
    )
    if file_from_upload is not None:
        uploaded_file = file_from_upload

with input_tab_camera:
    file_from_camera = st.camera_input("Take a clear close-up photo of one leaf")
    if file_from_camera is not None:
        uploaded_file = file_from_camera

# Preview & Validation
valid_image = False
preview_image = None
if uploaded_file is not None:
    valid_image, preview_image, validation_msg = validate_image_file(uploaded_file)
    if valid_image and preview_image is not None:
        st.image(preview_image, caption="Selected leaf image preview", use_container_width=True)
        st.success(validation_msg)
    else:
        st.error(validation_msg)

# ---------------------------------------------------------------------------
# Step 2: Run Analysis
# ---------------------------------------------------------------------------
analyze_disabled = (not valid_image) and (not demo_mode)
analyze_btn = st.button(
    "🔍 Analyze Leaf" if language == "English" else "🔍 پتے کا تجزیہ کریں",
    type="primary",
    use_container_width=True,
    disabled=analyze_disabled,
)

if analyze_btn:
    st.session_state.hitl_choice = None
    st.session_state.last_advisory = None

    with st.spinner("Analyzing leaf image..."):
        if demo_mode:
            pred = get_mock_prediction(mock_scenario)
            st.session_state.last_prediction = pred
            if not pred.get("needs_user_review") and pred.get("disease_label"):
                st.session_state.last_advisory = get_mock_advisory(pred["disease_label"])
        else:
            if not backend_url:
                st.error("BACKEND_URL is missing in Streamlit Secrets. Enable Demo Mode or configure secrets.")
                st.stop()
            try:
                pred = call_predict_api(
                    backend_url,
                    getattr(uploaded_file, "name", "leaf.jpg"),
                    uploaded_file.getvalue(),
                )
                st.session_state.last_prediction = pred
                if not pred.get("needs_user_review") and pred.get("disease_label"):
                    st.session_state.last_advisory = call_advise_api(
                        backend_url,
                        pred.get("crop", ""),
                        pred["disease_label"],
                        language,
                    )
            except Exception as exc:
                st.error(f"Prediction request failed: {exc}")
                st.stop()

    # Add to current-session-only scan history
    if st.session_state.last_prediction:
        p = st.session_state.last_prediction
        st.session_state.scan_history.insert(
            0,
            {
                "time": datetime.now().strftime("%H:%M:%S"),
                "crop": p.get("crop", "Unknown"),
                "disease": p.get("predicted_disease", "Unable to identify reliably"),
                "confidence": p.get("confidence_score", 0.0),
                "mode": "Demo Example" if p.get("is_demo") else "Live API",
            },
        )

# ---------------------------------------------------------------------------
# Step 3: Results, Uncertainty & Farmer Validation (HITL)
# ---------------------------------------------------------------------------
prediction = st.session_state.last_prediction
if prediction is not None:
    st.divider()
    st.subheader("2. Screening Result" if language == "English" else "2. ابتدائی نتیجہ")

    if prediction.get("is_demo"):
        st.markdown('<span class="cg-demo-badge">Demo Example</span>', unsafe_allow_html=True)

    status = prediction.get("status", "uncertain")
    confidence = float(prediction.get("confidence_score", 0.0))
    needs_review = bool(prediction.get("needs_user_review", False))
    top_preds = prediction.get("top_predictions", [])

    if status in ("uncertain", "rejected") or needs_review:
        st.warning(
            "**Unable to identify reliably.** Please take a sharper, well-lit close-up photo "
            "or ask an agriculture expert to inspect the crop."
        )
        for warning in prediction.get("warnings", []):
            st.caption(f"• {warning}")

        col1, col2 = st.columns(2)
        col1.metric("Crop", prediction.get("crop", "Unclear"))
        col2.metric("Model Confidence", f"{confidence * 100:.1f}%")
    else:
        col1, col2, col3 = st.columns(3)
        col1.metric("Crop", prediction.get("crop", "Unknown"))
        col2.metric("Predicted Disease", prediction.get("predicted_disease", "Unknown"))
        col3.metric("Model Confidence", f"{confidence * 100:.1f}%")

        if not prediction.get("confidence_is_calibrated", False):
            st.caption(
                "Note: Score is **Model Confidence** (uncalibrated raw score), not guaranteed certainty."
            )

    # Top-3 Candidate Classes
    if top_preds:
        st.markdown("**Top-3 Candidate Classes (Model Confidence):**")
        for item in top_preds[:3]:
            label_pretty = format_label(item.get("label", "Unknown"))
            score = float(item.get("score", 0.0))
            st.progress(min(max(score, 0.0), 1.0), text=f"{label_pretty} — {score * 100:.1f}%")

    # Farmer Validation / HITL when needs_user_review is True
    if needs_review and top_preds:
        st.markdown("---")
        st.markdown("### Farmer Confirmation (Optional)")
        st.write(
            "The model is uncertain. You can confirm a matching candidate below, "
            "or select **None of these / Not sure**."
        )
        candidate_options = [format_label(item["label"]) for item in top_preds[:3]]
        candidate_options.append("None of these / Not sure")

        selected = st.radio(
            "Which option best matches what you see on the plant?",
            options=candidate_options,
            index=len(candidate_options) - 1,  # Default safely to "None of these / Not sure"
        )
        if st.button("Confirm Selection", use_container_width=True):
            st.session_state.hitl_choice = selected
            if selected == "None of these / Not sure":
                st.session_state.last_advisory = None
                st.info(
                    "Thank you for confirming. No disease-specific chemical advice will be shown. "
                    "Please consult a local agriculture officer."
                )
            else:
                matched_label = next(
                    (
                        item["label"]
                        for item in top_preds
                        if format_label(item["label"]) == selected
                    ),
                    None,
                )
                if matched_label:
                    if demo_mode:
                        st.session_state.last_advisory = get_mock_advisory(matched_label)
                    else:
                        try:
                            st.session_state.last_advisory = call_advise_api(
                                backend_url,
                                matched_label.split("___")[0],
                                matched_label,
                                language,
                            )
                        except Exception as exc:
                            st.error(f"Could not fetch advisory: {exc}")

    # Optional Grad-CAM Heatmap (P1)
    render_gradcam(prediction.get("gradcam_base64"))

# ---------------------------------------------------------------------------
# Step 4: Advisory Section (English / Urdu)
# ---------------------------------------------------------------------------
if st.session_state.last_advisory is not None:
    st.divider()
    render_advisory(st.session_state.last_advisory, language)
    render_disclaimer(language)

# ---------------------------------------------------------------------------
# Session-Only Scan History (P1)
# ---------------------------------------------------------------------------
if st.session_state.scan_history:
    st.divider()
    with st.expander(f"🕒 Current Session Scan History ({len(st.session_state.scan_history)})"):
        st.caption("History is stored only in this browser session and cleared on refresh.")
        for entry in st.session_state.scan_history:
            st.markdown(
                f"- `{entry['time']}` · **{entry['crop']}** — {entry['disease']} "
                f"(Model Confidence: `{entry['confidence'] * 100:.1f}%`) · *{entry['mode']}*"
            )
