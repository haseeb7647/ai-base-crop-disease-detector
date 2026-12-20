import requests
import streamlit as st

# Backend address. Locally it is this; after deploying to Render, change it.
BACKEND_URL = "http://127.0.0.1:8000"

st.set_page_config(page_title="CropGuard AI", page_icon="🌿")

# ---------- Page title ----------
st.title("🌿 CropGuard AI")
st.write("Upload a crop leaf photo to detect the disease and get treatment advice.")

# ---------- Language toggle ----------
language = st.radio("Language / زبان", ["English", "اردو"], horizontal=True)
lang = "en" if language == "English" else "ur"

# Headings shown on the page, in both languages
LABELS = {
    "en": {
        "disease": "Disease",
        "confidence": "Confidence",
        "symptoms": "Symptoms",
        "actions": "What to do now",
        "prevention": "Prevention",
        "low_conf": "The AI is not very sure. Please consult an agriculture officer.",
    },
    "ur": {
        "disease": "بیماری",
        "confidence": "اعتماد",
        "symptoms": "علامات",
        "actions": "ابھی کیا کریں",
        "prevention": "بچاؤ",
        "low_conf": "اے آئی کو پورا یقین نہیں۔ براہِ کرم زرعی ماہر سے مشورہ کریں۔",
    },
}
text = LABELS[lang]


def show_section(title, items):
    """Show a heading and a bullet list. Urdu is shown right-to-left."""
    st.subheader(title)
    direction = "rtl" if lang == "ur" else "ltr"
    bullets = "".join(f"<li>{item}</li>" for item in items)
    st.markdown(f'<div dir="{direction}"><ul>{bullets}</ul></div>', unsafe_allow_html=True)


def show_text(content):
    direction = "rtl" if lang == "ur" else "ltr"
    st.markdown(f'<div dir="{direction}">{content}</div>', unsafe_allow_html=True)


# ---------- Upload ----------
uploaded = st.file_uploader("Upload leaf image", type=["jpg", "jpeg", "png"])

if uploaded:
    st.image(uploaded, caption="Uploaded image", width=300)

    if st.button("Detect Disease"):
        with st.spinner("Analyzing the leaf..."):
            try:
                files = {"file": (uploaded.name, uploaded.getvalue(), uploaded.type)}
                response = requests.post(f"{BACKEND_URL}/diagnose", files=files, timeout=60)
                response.raise_for_status()
                # Save the result so it stays when the language is switched
                st.session_state["result"] = response.json()
            except requests.RequestException as error:
                st.session_state.pop("result", None)
                st.error(f"Could not reach the backend: {error}")

# ---------- Results ----------
result = st.session_state.get("result")

if result:
    prediction = result["prediction"]
    advice = result["advice"]

    st.divider()
    st.success("Prediction completed!")

    confidence = float(prediction["confidence"])
    st.write(f"**{text['disease']}:** {advice['disease_' + lang]}")
    st.write(f"**{text['confidence']}:** {confidence:.0%}")
    st.progress(min(max(confidence, 0.0), 1.0))

    if advice.get("needs_expert_review") or confidence < 0.75:
        st.warning(text["low_conf"])

    show_text(advice["summary_" + lang])
    show_section(text["symptoms"], advice["symptoms_" + lang])
    show_section(text["actions"], advice["safe_actions_" + lang])
    show_section(text["prevention"], advice["prevention_" + lang])

    st.info(advice["safety_note_" + lang])