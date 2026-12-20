import base64
from io import BytesIO
from typing import Any, Dict, Optional, Tuple

import requests
import streamlit as st
from PIL import Image, UnidentifiedImageError

# ---------------------------------------------------------------------------
# Configuration Constants (Aligned with PRD)
# ---------------------------------------------------------------------------
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}
MAX_FILE_SIZE_MB = 5
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
MIN_IMAGE_DIM = 128  # Minimum width/height in pixels

DISCLAIMER_EN = (
    "<strong>Decision-Support Only:</strong> This is an AI-assisted screening result, "
    "not a confirmed diagnosis. Always consult a local agriculture officer or "
    "qualified plant pathologist before applying any chemical treatment."
)

DISCLAIMER_UR = (
    "<strong>صرف رہنمائی کے لیے (Decision-Support Only):</strong> یہ مصنوعی ذہانت (AI) کی "
    "مدد سے کیا گیا ابتدائی جائزہ ہے، حتمی تشخیص نہیں۔ کسی بھی کیمیائی اسپرے یا دوا کے "
    "استعمال سے پہلے اپنے علاقے کے زراعت افسر یا ماہر سے ضرور مشورہ کریں۔"
)


def _flat(html: str) -> str:
    """Remove leading spaces and blank lines so Streamlit shows HTML, not a code block."""
    return "\n".join(line.strip() for line in html.splitlines() if line.strip())


# ---------------------------------------------------------------------------
# Modern Agri-Tech Theme, Mobile-Friendly CSS & Urdu RTL Support
# ---------------------------------------------------------------------------
def inject_custom_css() -> None:
    """Inject clean, high-contrast Agri-Tech CSS with Urdu RTL support."""
    st.markdown(
        """
        <style>
        /* Import clean fonts (Urdu Nastaliq + Modern UI Sans) */
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Noto+Nastaliq+Urdu:wght@400;600;700&display=swap');

        /* App Background & Typography */
        .stApp {
            background: linear-gradient(180deg, #F2F7F3 0%, #F7FAF7 45%, #EEF4EF 100%);
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            color: #1A2E1E;
        }

        .block-container {
            padding-top: 1.25rem;
            padding-bottom: 3rem;
            max-width: 780px;
        }

        /* Sidebar Subtle Green Tint */
        section[data-testid="stSidebar"] {
            background-color: #FFFFFF;
            border-right: 1px solid #DCE7DD;
        }

        /* Top Hero Banner */
        .cg-hero {
            background: linear-gradient(135deg, #1B5E20 0%, #2E7D32 65%, #388E3C 100%);
            color: #FFFFFF;
            border-radius: 18px;
            padding: 1.5rem 1.6rem;
            margin-bottom: 1.1rem;
            box-shadow: 0 10px 26px rgba(27, 94, 32, 0.18);
            position: relative;
            overflow: hidden;
        }
        .cg-hero-top {
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.5rem;
            margin-bottom: 0.45rem;
        }
        .cg-hero-badge {
            display: inline-block;
            background: rgba(255, 255, 255, 0.18);
            color: #FFFFFF;
            border: 1px solid rgba(255, 255, 255, 0.35);
            border-radius: 999px;
            padding: 0.2rem 0.75rem;
            font-size: 0.78rem;
            font-weight: 600;
            letter-spacing: 0.03em;
            text-transform: uppercase;
        }
        .cg-hero h1 {
            margin: 0;
            font-size: 1.9rem;
            font-weight: 800;
            color: #FFFFFF !important;
            line-height: 1.2;
            letter-spacing: -0.02em;
        }
        .cg-hero p {
            margin: 0.45rem 0 0 0;
            font-size: 0.98rem;
            color: #E8F5E9;
            line-height: 1.5;
        }

        /* Crisp White Cards */
        .cg-card {
            background-color: #FFFFFF;
            border: 1px solid #D9E5DA;
            border-radius: 16px;
            padding: 1.25rem 1.35rem;
            margin-bottom: 1rem;
            box-shadow: 0 4px 14px rgba(27, 94, 32, 0.06);
        }
        .cg-card-title {
            font-size: 1.12rem;
            font-weight: 700;
            color: #1B5E20;
            margin: 0 0 0.75rem 0;
            display: flex;
            align-items: center;
            gap: 0.45rem;
        }
        .cg-subcard {
            background-color: #F6FAF6;
            border: 1px solid #DCE7DD;
            border-radius: 12px;
            padding: 0.9rem 1.05rem;
            margin-top: 0.75rem;
        }

        /* Large, Mobile-Friendly Primary & Secondary Buttons */
        .stButton > button {
            width: 100%;
            min-height: 52px;
            font-size: 1rem;
            font-weight: 700;
            border-radius: 12px;
            transition: all 0.2s ease;
            box-shadow: 0 3px 10px rgba(27, 94, 32, 0.12);
        }
        .stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #1B5E20 0%, #2E7D32 100%);
            border: none;
            color: #FFFFFF;
        }
        .stButton > button[kind="primary"]:hover {
            background: linear-gradient(135deg, #154A19 0%, #256628 100%);
            box-shadow: 0 6px 16px rgba(27, 94, 32, 0.24);
            transform: translateY(-1px);
        }
        .stButton > button[kind="secondary"] {
            background-color: #FFFFFF;
            color: #1B5E20;
            border: 1.5px solid #2E7D32;
        }
        .stButton > button[kind="secondary"]:hover {
            background-color: #E8F5E9;
        }
        .stButton > button:disabled {
            background: #CFD8D0 !important;
            color: #5C6B5E !important;
            box-shadow: none !important;
        }

        /* Tabs Styling */
        .stTabs [data-baseweb="tab-list"] {
            gap: 0.5rem;
            background-color: #EDF3EE;
            padding: 0.35rem;
            border-radius: 12px;
        }
        .stTabs [data-baseweb="tab"] {
            flex: 1;
            justify-content: center;
            border-radius: 9px;
            font-weight: 600;
            color: #2E4A31;
            padding: 0.55rem 0.75rem;
        }
        .stTabs [aria-selected="true"] {
            background-color: #FFFFFF !important;
            color: #1B5E20 !important;
            box-shadow: 0 2px 6px rgba(27, 94, 32, 0.1);
        }

        /* Metrics Cards */
        div[data-testid="stMetric"] {
            background-color: #F4F9F4;
            border: 1px solid #D4E4D5;
            border-radius: 12px;
            padding: 0.85rem 1rem;
        }
        div[data-testid="stMetricLabel"] {
            color: #3E5A41 !important;
            font-weight: 600 !important;
            font-size: 0.85rem !important;
        }
        div[data-testid="stMetricValue"] {
            color: #1B5E20 !important;
            font-weight: 800 !important;
            font-size: 1.35rem !important;
        }

        /* Progress Bars (Top-3 Candidates) */
        .stProgress > div > div > div > div {
            background-color: #2E7D32 !important;
            border-radius: 999px;
        }

        /* Distinct Status & Safety Badges */
        .cg-badge-row {
            display: flex;
            flex-wrap: wrap;
            gap: 0.5rem;
            margin-bottom: 0.75rem;
        }
        .cg-demo-badge {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            background-color: #FFF8E1;
            color: #7A4F01;
            border: 1.5px solid #F0B429;
            border-radius: 999px;
            padding: 0.28rem 0.85rem;
            font-size: 0.82rem;
            font-weight: 700;
        }
        .cg-status-badge-ok {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            background-color: #E8F5E9;
            color: #1B5E20;
            border: 1.5px solid #4CAF50;
            border-radius: 999px;
            padding: 0.28rem 0.85rem;
            font-size: 0.82rem;
            font-weight: 700;
        }
        .cg-status-badge-warn {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            background-color: #FFF3E0;
            color: #9A3412;
            border: 1.5px solid #F97316;
            border-radius: 999px;
            padding: 0.28rem 0.85rem;
            font-size: 0.82rem;
            font-weight: 700;
        }

        /* High-Contrast Disclaimer & Uncertainty Boxes */
        .cg-disclaimer-en {
            background-color: #FEF2F2;
            border: 1px solid #FECACA;
            border-left: 6px solid #B91C1C;
            padding: 0.95rem 1.1rem;
            border-radius: 12px;
            color: #5C1414;
            font-size: 0.95rem;
            line-height: 1.55;
            margin: 0.85rem 0;
            box-shadow: 0 2px 8px rgba(185, 28, 28, 0.06);
        }
        .cg-disclaimer-ur {
            direction: rtl;
            text-align: right;
            background-color: #FEF2F2;
            border: 1px solid #FECACA;
            border-right: 6px solid #B91C1C;
            padding: 1rem 1.2rem;
            border-radius: 12px;
            color: #5C1414;
            font-family: 'Noto Nastaliq Urdu', 'Jameel Noori Nastaleeq', sans-serif;
            line-height: 1.95;
            font-size: 1.05rem;
            margin: 0.85rem 0;
            box-shadow: 0 2px 8px rgba(185, 28, 28, 0.06);
        }
        .cg-uncertain-box {
            background-color: #FFF7ED;
            border: 1.5px solid #FDBA74;
            border-left: 6px solid #EA580C;
            border-radius: 12px;
            padding: 1rem 1.15rem;
            color: #7C2D12;
            margin-bottom: 0.85rem;
        }
        .cg-uncertain-box strong {
            font-size: 1.03rem;
            color: #9A3412;
        }

        /* Proper Urdu RTL Advisory Container */
        .urdu-rtl {
            direction: rtl;
            text-align: right;
            font-family: 'Noto Nastaliq Urdu', 'Jameel Noori Nastaleeq', sans-serif;
            line-height: 1.95;
            font-size: 1.08rem;
            color: #1A2E1E;
        }
        .urdu-rtl ul {
            padding-right: 1.4rem;
            padding-left: 0;
            margin: 0.5rem 0 0.85rem 0;
        }
        .urdu-rtl li {
            margin-bottom: 0.45rem;
        }
        .cg-source-pill {
            display: inline-block;
            background-color: #EDF3EE;
            color: #2E4A31;
            border: 1px solid #C8DACB;
            border-radius: 8px;
            padding: 0.25rem 0.65rem;
            font-size: 0.82rem;
            font-weight: 500;
            margin-bottom: 0.75rem;
        }

        /* Radio Group Touch Spacing */
        div[data-testid="stRadio"] label {
            font-size: 0.96rem;
            font-weight: 500;
            color: #1A2E1E;
        }

        /* Mobile Tweaks */
        @media (max-width: 640px) {
            .block-container {
                padding-left: 0.85rem;
                padding-right: 0.85rem;
                padding-top: 0.75rem;
            }
            .cg-hero {
                padding: 1.2rem 1.15rem;
                border-radius: 14px;
            }
            .cg-hero h1 {
                font-size: 1.55rem;
            }
            .cg-card {
                padding: 1rem 1rem;
                border-radius: 14px;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_header(lang: str) -> None:
    """Render modern Agri-Tech top banner."""
    if lang == "Urdu":
        subtitle = "AI کی مدد سے فصل کی بیماری کی ابتدائی شناخت اور کسان رہنمائی نظام"
        badge = "🌾 ایگری ٹیک ڈیسک ٹاپ و موبائل"
    else:
        subtitle = "AI-Assisted Crop Disease Screening & Source-Grounded Farmer Advisory"
        badge = "🌾 Agri-Tech Decision Support"

    st.markdown(
        _flat(f"""
        <div class="cg-hero">
            <div class="cg-hero-top">
                <span class="cg-hero-badge">{badge}</span>
            </div>
            <h1>🌿 CropGuard AI</h1>
            <p>{subtitle}</p>
        </div>
        """),
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Image Validation
# ---------------------------------------------------------------------------
def validate_image_file(uploaded_file) -> Tuple[bool, Optional[Image.Image], str]:
    """Validate uploaded/captured image type, size, readability, and dimensions."""
    if uploaded_file is None:
        return False, None, "No image provided."

    file_name = getattr(uploaded_file, "name", "camera_capture.jpg")
    ext = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""
    if ext not in ALLOWED_EXTENSIONS:
        return (
            False,
            None,
            f"Unsupported file type `.{ext}`. Please upload a **JPG, JPEG, or PNG** leaf image.",
        )

    file_bytes = uploaded_file.getvalue()
    if len(file_bytes) == 0:
        return False, None, "The uploaded file is empty. Please choose another image."

    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        size_mb = len(file_bytes) / (1024 * 1024)
        return (
            False,
            None,
            f"File size ({size_mb:.2f} MB) exceeds the {MAX_FILE_SIZE_MB} MB limit. "
            "Please compress or resize the image and try again.",
        )

    try:
        image = Image.open(BytesIO(file_bytes))
        image.verify()
        image = Image.open(BytesIO(file_bytes)).convert("RGB")
    except (UnidentifiedImageError, OSError, SyntaxError):
        return (
            False,
            None,
            "Could not read this image (it may be corrupted or not a valid image file).",
        )

    width, height = image.size
    if width < MIN_IMAGE_DIM or height < MIN_IMAGE_DIM:
        return (
            False,
            None,
            f"Image resolution ({width}×{height}px) is too small. "
            f"Please upload a clearer photo of at least {MIN_IMAGE_DIM}×{MIN_IMAGE_DIM}px.",
        )

    return True, image, f"Image ready for analysis ({width}×{height}px)."


# ---------------------------------------------------------------------------
# Backend API Client (No LLM / No GROQ_API_KEY in Frontend)
# ---------------------------------------------------------------------------
def get_backend_url() -> str:
    """Safely read BACKEND_URL from Streamlit secrets without raising."""
    try:
        url = st.secrets.get("BACKEND_URL", "")
        return str(url).strip().rstrip("/") if url else ""
    except Exception:
        return ""


def check_backend_health(backend_url: str) -> Dict[str, Any]:
    """Call GET {BACKEND_URL}/health."""
    if not backend_url:
        return {"ok": False, "detail": "BACKEND_URL is not configured in st.secrets."}
    try:
        resp = requests.get(f"{backend_url}/health", timeout=8)
        if resp.status_code == 200:
            return {"ok": True, "data": resp.json()}
        return {"ok": False, "detail": f"Backend returned HTTP {resp.status_code}."}
    except requests.RequestException as exc:
        return {"ok": False, "detail": f"Could not reach backend: {exc}"}


def call_predict_api(backend_url: str, file_name: str, file_bytes: bytes) -> Dict[str, Any]:
    """Call POST {BACKEND_URL}/predict with the uploaded leaf image."""
    files = {"file": (file_name, file_bytes, "image/jpeg")}
    resp = requests.post(f"{backend_url}/predict", files=files, timeout=30)
    resp.raise_for_status()
    return resp.json()


def call_advise_api(
    backend_url: str, crop: str, disease_label: str, language: str
) -> Dict[str, Any]:
    """Call POST {BACKEND_URL}/advise for source-grounded bilingual guidance."""
    payload = {
        "crop": crop,
        "disease_label": disease_label,
        "language": language,
    }
    resp = requests.post(f"{backend_url}/advise", json=payload, timeout=30)
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Demo / Mock Mode Fixtures (Clearly labeled "Demo Example")
# ---------------------------------------------------------------------------
def get_mock_prediction(scenario: str) -> Dict[str, Any]:
    """Return clearly labeled mock responses aligned with the PRD API contract."""
    if scenario == "high_confidence":
        return {
            "is_demo": True,
            "status": "prediction",
            "crop": "Tomato",
            "predicted_disease": "Early Blight",
            "disease_label": "Tomato___Early_Blight",
            "confidence_score": 0.92,
            "confidence_is_calibrated": False,
            "top_predictions": [
                {"label": "Tomato___Early_Blight", "score": 0.92},
                {"label": "Tomato___Healthy", "score": 0.05},
                {"label": "Tomato___Late_Blight", "score": 0.03},
            ],
            "needs_user_review": False,
            "warnings": [],
            "gradcam_base64": None,
        }

    return {
        "is_demo": True,
        "status": "uncertain",
        "crop": "Unknown / Unclear",
        "predicted_disease": "Unable to identify reliably",
        "disease_label": None,
        "confidence_score": 0.34,
        "confidence_is_calibrated": False,
        "top_predictions": [
            {"label": "Tomato___Early_Blight", "score": 0.34},
            {"label": "Potato___Early_Blight", "score": 0.28},
            {"label": "Tomato___Septoria_Leaf_Spot", "score": 0.19},
        ],
        "needs_user_review": True,
        "warnings": [
            "Model confidence is low. The leaf may be blurry, poorly lit, or outside supported crops.",
            "Please take a sharper close-up photo in natural daylight or confirm the crop below.",
        ],
        "gradcam_base64": None,
    }


def get_mock_advisory(disease_label: str) -> Dict[str, Any]:
    """Return source-grounded mock English and Urdu advisory text (no dosages invented)."""
    if disease_label == "Tomato___Early_Blight":
        return {
            "is_demo": True,
            "disease_name": "Tomato — Early Blight",
            "source_title": "Demo Curated Record (PlantVillage / Extension Guide Example)",
            "en": {
                "summary": "Dark brown spots with concentric rings (target-like pattern) usually start on older lower leaves.",
                "cultural_steps": [
                    "Remove and safely destroy heavily affected lower leaves to slow spread.",
                    "Water at the soil base instead of wetting the leaves.",
                    "Maintain proper spacing between plants for good airflow.",
                ],
                "prevention": "Rotate tomato crops next season and keep field debris cleared after harvest.",
                "chemical_note": "No dosage is prescribed by this app. Consult a local agriculture officer for approved fungicides and follow the product label.",
            },
            "ur": {
                "summary": "ٹماٹر کے نچلے اور پرانے پتوں پر گہرے بھورے رنگ کے گول دھبے نظر آتے ہیں جن کے اندر حلقے بنے ہوتے ہیں۔",
                "cultural_steps": [
                    "بیماری کے پھیلاؤ کو روکنے کے لیے زیادہ متاثرہ نچلے پتوں کو احتیاط سے کاٹ کر تلف کر دیں۔",
                    "پودوں کے پتوں کو گیلا کرنے کے بجائے پانی براہِ راست جڑوں کے قریب زمین پر دیں۔",
                    "ہوا کی بہتر آمدورفت کے لیے پودوں کے درمیان مناسب فاصلہ رکھیں۔",
                ],
                "prevention": "اگلے سیزن میں فصلوں کا ہیر پھیر (Crop Rotation) کریں اور کٹائی کے بعد بچا ہوا ملبہ صاف کر دیں۔",
                "chemical_note": "یہ ایپ کسی دوا کی مقدار (dosage) تجویز نہیں کرتی۔ کسی بھی فنگسائڈ کے استعمال سے پہلے مقامی زراعت افسر سے مشورہ کریں اور ڈبے پر لکھی ہدایات پر عمل کریں۔",
            },
        }

    return {
        "is_demo": True,
        "disease_name": disease_label.replace("___", " — ").replace("_", " "),
        "source_title": "Demo Curated Record (Placeholder)",
        "en": {
            "summary": "Verified disease-specific guidance for this candidate is limited in Demo Mode.",
            "cultural_steps": [
                "Inspect multiple leaves and capture a clearer daylight close-up.",
                "Avoid applying chemical sprays until the problem is confirmed.",
            ],
            "prevention": "Monitor the crop regularly and keep tools clean.",
            "chemical_note": "No verified chemical recommendation available. Please consult an agriculture expert.",
        },
        "ur": {
            "summary": "ڈیمو موڈ میں اس بیماری کے بارے میں تصدیق شدہ تفصیلی معلومات محدود ہیں۔",
            "cultural_steps": [
                "مزید پتوں کا معائنہ کریں اور دن کی روشنی میں صاف اور قریبی تصویر لیں۔",
                "بیماری کی تصدیق ہونے سے پہلے کسی کیمیائی اسپرے سے گریز کریں۔",
            ],
            "prevention": "فصل کی باقاعدہ نگرانی کریں اور زرعی اوزار صاف رکھیں۔",
            "chemical_note": "کوئی تصدیق شدہ کیمیائی سفارش دستیاب نہیں ہے۔ براہِ کرم ماہرِ زراعت سے مشورہ کریں۔",
        },
    }


# ---------------------------------------------------------------------------
# UI Rendering Helpers
# ---------------------------------------------------------------------------
def format_label(raw_label: str) -> str:
    """Turn 'Tomato___Early_Blight' into 'Tomato — Early Blight'."""
    return raw_label.replace("___", " — ").replace("_", " ")


def render_disclaimer(lang: str) -> None:
    """Always render the mandatory high-contrast expert-consultation disclaimer."""
    if lang == "Urdu":
        st.markdown(
            f'<div class="cg-disclaimer-ur">⚠️ {DISCLAIMER_UR}</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f'<div class="cg-disclaimer-en">⚠️ {DISCLAIMER_EN}</div>',
            unsafe_allow_html=True,
        )


def render_gradcam(gradcam_base64: Optional[str]) -> None:
    """Optional P1 feature: render Grad-CAM only when returned by backend."""
    if not gradcam_base64:
        return
    with st.expander("🔍 Grad-CAM Attention Map (Optional Explanation)"):
        try:
            img_bytes = base64.b64decode(gradcam_base64)
            st.image(
                img_bytes,
                caption="Attention explanation, not proof of diagnosis.",
                use_container_width=True,
            )
            st.caption(
                "Note: Highlighted areas show where the model focused, not guaranteed disease evidence."
            )
        except Exception:
            st.warning("Grad-CAM image could not be decoded.")


def render_advisory(advisory: Dict[str, Any], lang: str) -> None:
    """Render English or Urdu (RTL) source-grounded advisory inside a polished card."""
    title = (
        "📋 3. Advisory & Safe Next Steps"
        if lang == "English"
        else "📋 3. رہنمائی اور محفوظ اگلے اقدامات"
    )
    source = advisory.get("source_title", "Verified Knowledge Base")
    demo_html = (
        '<div class="cg-badge-row"><span class="cg-demo-badge">🧪 Demo Example</span></div>'
        if advisory.get("is_demo")
        else ""
    )

    if lang == "Urdu":
        ur = advisory.get("ur", {})
        steps_html = "".join(f"<li>{step}</li>" for step in ur.get("cultural_steps", []))
        st.markdown(
            _flat(f"""
            <div class="cg-card">
                <div class="cg-card-title">{title}</div>
                {demo_html}
                <div class="cg-source-pill">📚 Source: {source}</div>
                <div class="cg-subcard urdu-rtl">
                    <p><strong>خلاصہ / علامات:</strong> {ur.get("summary", "")}</p>
                    <p><strong>تجویز کردہ غیر کیمیائی اقدامات:</strong></p>
                    <ul>{steps_html}</ul>
                    <p><strong>بچاؤ کی تدابیر:</strong> {ur.get("prevention", "")}</p>
                    <p><strong>کیمیائی دوا سے متعلق نوٹ:</strong> {ur.get("chemical_note", "")}</p>
                </div>
            </div>
            """),
            unsafe_allow_html=True,
        )
    else:
        en = advisory.get("en", {})
        steps_html = "".join(f"<li>{step}</li>" for step in en.get("cultural_steps", []))
        st.markdown(
            _flat(f"""
            <div class="cg-card">
                <div class="cg-card-title">{title}</div>
                {demo_html}
                <div class="cg-source-pill">📚 Source: {source}</div>
                <div class="cg-subcard">
                    <p><strong>Summary / Symptoms:</strong> {en.get("summary", "")}</p>
                    <p><strong>Recommended Non-Chemical Steps:</strong></p>
                    <ul style="margin-top:0.25rem; margin-bottom:0.75rem; padding-left:1.25rem;">
                        {steps_html}
                    </ul>
                    <p><strong>Prevention:</strong> {en.get("prevention", "")}</p>
                    <p style="margin-bottom:0;"><strong>Chemical Safety Note:</strong> {en.get("chemical_note", "")}</p>
                </div>
            </div>
            """),
            unsafe_allow_html=True,
        )