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
    "⚠️ **Decision-Support Only:** This is an AI-assisted screening result, "
    "not a confirmed diagnosis. Always consult a local agriculture officer or "
    "qualified plant pathologist before applying any chemical treatment."
)

DISCLAIMER_UR = (
    "⚠️ **صرف رہنمائی کے لیے (Decision-Support Only):** یہ مصنوعی ذہانت (AI) کی "
    "مدد سے کیا گیا ابتدائی جائزہ ہے، حتمی تشخیص نہیں۔ کسی بھی کیمیائی اسپرے یا دوا کے "
    "استعمال سے پہلے اپنے علاقے کے زراعت افسر یا ماہر سے ضرور مشورہ کریں۔"
)


# ---------------------------------------------------------------------------
# Styling (Mobile-Friendly, High Contrast & Urdu RTL)
# ---------------------------------------------------------------------------
def inject_custom_css() -> None:
    """Inject clean, high-contrast mobile-friendly CSS with Urdu RTL support."""
    st.markdown(
        """
        <style>
        /* High-contrast readable layout on mobile and desktop */
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 3rem;
            max-width: 780px;
        }
        .stButton > button {
            min-height: 48px;
            font-weight: 600;
            border-radius: 10px;
        }
        .cg-card {
            background-color: #f8faf8;
            border: 1px solid #d7e3d4;
            border-radius: 12px;
            padding: 1rem 1.15rem;
            margin-bottom: 1rem;
        }
        .cg-demo-badge {
            display: inline-block;
            background-color: #fff4d6;
            color: #7a4f01;
            border: 1px solid #f0c36d;
            border-radius: 999px;
            padding: 0.2rem 0.75rem;
            font-size: 0.85rem;
            font-weight: 700;
            margin-bottom: 0.6rem;
        }
        .cg-disclaimer-en {
            background-color: #fff5f5;
            border-left: 5px solid #c53030;
            padding: 0.85rem 1rem;
            border-radius: 8px;
            color: #4a1c1c;
            font-size: 0.95rem;
            margin-top: 0.75rem;
            margin-bottom: 0.75rem;
        }
        .urdu-rtl {
            direction: rtl;
            text-align: right;
            font-family: "Noto Nastaliq Urdu", "Jameel Noori Nastaleeq", "Segoe UI", Arial, sans-serif;
            line-height: 2.05;
            font-size: 1.08rem;
        }
        .cg-disclaimer-ur {
            direction: rtl;
            text-align: right;
            background-color: #fff5f5;
            border-right: 5px solid #c53030;
            padding: 0.9rem 1.05rem;
            border-radius: 8px;
            color: #4a1c1c;
            font-family: "Noto Nastaliq Urdu", "Jameel Noori Nastaleeq", "Segoe UI", Arial, sans-serif;
            line-height: 2.0;
            font-size: 1.05rem;
            margin-top: 0.75rem;
            margin-bottom: 0.75rem;
        }
        </style>
        """,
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
        image.verify()  # Verify integrity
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

    return True, image, "Image validated successfully."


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
            "gradcam_base64": None,  # Optional P1 heatmap (None when not generated)
        }

    # Low-confidence / uncertain scenario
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
    """Always render the mandatory expert-consultation disclaimer."""
    if lang == "Urdu":
        st.markdown(
            f'<div class="cg-disclaimer-ur">{DISCLAIMER_UR}</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f'<div class="cg-disclaimer-en">{DISCLAIMER_EN}</div>',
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
    """Render English or Urdu (RTL) source-grounded advisory cleanly."""
    if advisory.get("is_demo"):
        st.markdown('<span class="cg-demo-badge">Demo Example</span>', unsafe_allow_html=True)

    st.subheader("Advisory & Safe Next Steps" if lang == "English" else "رہنمائی اور محفوظ اگلے اقدامات")
    st.caption(f"Source: {advisory.get('source_title', 'Verified Knowledge Base')}")

    if lang == "Urdu":
        ur = advisory.get("ur", {})
        steps_html = "".join(f"<li>{step}</li>" for step in ur.get("cultural_steps", []))
        st.markdown(
            f"""
            <div class="cg-card urdu-rtl">
                <p><strong>خلاصہ / علامات:</strong> {ur.get("summary", "")}</p>
                <p><strong>فوری حفاظتی اقدامات:</strong></p>
                <ul>{steps_html}</ul>
                <p><strong>بچاؤ:</strong> {ur.get("prevention", "")}</p>
                <p><strong>کیمیائی دوا سے متعلق نوٹ:</strong> {ur.get("chemical_note", "")}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        en = advisory.get("en", {})
        st.markdown('<div class="cg-card">', unsafe_allow_html=True)
        st.markdown(f"**Summary / Symptoms:** {en.get('summary', '')}")
        st.markdown("**Recommended Non-Chemical Steps:**")
        for step in en.get("cultural_steps", []):
            st.markdown(f"- {step}")
        st.markdown(f"**Prevention:** {en.get('prevention', '')}")
        st.markdown(f"**Chemical Safety Note:** {en.get('chemical_note', '')}")
        st.markdown("</div>", unsafe_allow_html=True)
