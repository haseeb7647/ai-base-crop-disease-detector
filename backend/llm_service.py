import json
import os
import re
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")

# data/diseases.json, relative to the project root (works from any folder)
DISEASES_PATH = Path(__file__).resolve().parent.parent / "data" / "diseases.json"

_client = None


def get_client():
    """Create the Gemini client only when first needed, so the backend
    still starts even if the key is missing."""
    global _client
    if _client is None:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY nahi mili! .env file check karo aur save karo."
            )
        _client = genai.Client(api_key=api_key)
    return _client


class FarmerAdviceResponse(BaseModel):
    disease_en: str
    disease_ur: str
    summary_en: str
    summary_ur: str
    symptoms_en: List[str]
    symptoms_ur: List[str]
    safe_actions_en: List[str]
    safe_actions_ur: List[str]
    prevention_en: List[str]
    prevention_ur: List[str]
    safety_note_en: str
    safety_note_ur: str
    needs_expert_review: bool = Field(default=False)


SYSTEM_PROMPT = """
You are a helpful, safety-first agricultural assistant for farmers in Pakistan.
Your job is to convert verified plant disease data into simple, clear, farmer-friendly advice in BOTH English and Urdu.

STRICT RULES:
1. USE ONLY THE PROVIDED CONTEXT. Do not invent symptoms, causes, or cures.
2. NO UNSAFE OR UNSUPPORTED PESTICIDES: Never recommend banned chemicals, exact pesticide mixing ratios, homemade toxic sprays, or specific chemical brand names unless explicitly verified in the provided context.
3. If the farmer asks for chemical sprays or if the confidence is low, advise consulting a local agriculture extension officer / agronomist.
4. Keep language very simple, respectful, and easy to read for farmers (no heavy academic jargon).
5. Return ONLY a valid JSON object matching this exact schema:
{
  "disease_en": "string",
  "disease_ur": "string (natural Urdu)",
  "summary_en": "1-2 simple sentences",
  "summary_ur": "1-2 simple Urdu sentences",
  "symptoms_en": ["point 1", "point 2"],
  "symptoms_ur": ["پوائنٹ 1", "پوائنٹ 2"],
  "safe_actions_en": ["action 1", "action 2"],
  "safe_actions_ur": ["عمل 1", "عمل 2"],
  "prevention_en": ["tip 1", "tip 2"],
  "prevention_ur": ["مشورہ 1", "مشورہ 2"],
  "safety_note_en": "Short safety disclaimer recommending consulting a local expert before any chemical use.",
  "safety_note_ur": "مختصر حفاظتی ہدایت کہ کسی بھی کیمیائی اسپرے سے پہلے مقامی زرعی ماہر سے مشورہ کریں۔",
  "needs_expert_review": false
}
"""


def normalize_key(text: str) -> str:
    """'Tomato___Early_blight' and 'Tomato_Early_Blight' both become
    'tomato_early_blight', so the model's class name always matches."""
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def load_disease_context(disease_key: str, json_path: Path = DISEASES_PATH) -> dict:
    path = Path(json_path)
    if not path.exists():
        raise FileNotFoundError(f"Knowledge base not found at {json_path}")
    with path.open("r", encoding="utf-8") as f:
        db = json.load(f)

    if not isinstance(db, dict):
        return {}

    if disease_key in db:
        return db[disease_key]

    wanted = normalize_key(disease_key)
    for key, value in db.items():
        if normalize_key(key) == wanted:
            return value
    return {}


def fallback_advice(disease_key: str) -> dict:
    """Safe answer used when confidence is low, the disease is missing
    from the knowledge base, or the AI call fails."""
    return {
        "disease_en": disease_key.replace("_", " ").strip(),
        "disease_ur": "تصدیق درکار ہے",
        "summary_en": "The system is not confident enough to give a definite diagnosis.",
        "summary_ur": "سسٹم اس بیماری کی یقینی تصدیق نہیں کر سکا۔",
        "symptoms_en": ["Unable to verify symptoms automatically."],
        "symptoms_ur": ["علامات کی خودکار تصدیق ممکن نہیں۔"],
        "safe_actions_en": [
            "Isolate affected leaves if possible and consult a local agriculture officer."
        ],
        "safe_actions_ur": [
            "ممکن ہو تو متاثرہ پتے الگ کریں اور مقامی زرعی ماہر سے رابطہ کریں۔"
        ],
        "prevention_en": ["Avoid overwatering and monitor nearby plants closely."],
        "prevention_ur": [
            "زیادہ پانی دینے سے پرہیز کریں اور قریبی پودوں کا معائنہ کرتے رہیں۔"
        ],
        "safety_note_en": "Do not apply any chemical pesticide without expert verification.",
        "safety_note_ur": "ماہر کی تصدیق کے بغیر کوئی کیمیائی دوا استعمال نہ کریں۔",
        "needs_expert_review": True,
    }


def _clean_json(text: str) -> str:
    """Remove ```json fences if the model adds them."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def generate_farmer_advice(
    disease_key: str,
    confidence: float = 0.90,
    model: str = DEFAULT_MODEL,
) -> dict:
    context = load_disease_context(disease_key)

    if not context or confidence < 0.75:
        return fallback_advice(disease_key)

    user_prompt = f"""
Disease key: {disease_key}
Model confidence: {confidence:.2f}

Verified Disease Context (use ONLY this):
{json.dumps(context, ensure_ascii=False, indent=2)}

Generate the strict English and Urdu JSON response now.
"""

    try:
        response = get_client().models.generate_content(
            model=model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.2,
                response_mime_type="application/json",
            ),
        )
        parsed = json.loads(_clean_json(response.text))
        validated = FarmerAdviceResponse(**parsed)
        return validated.model_dump()
    except Exception as exc:  # network, rate limit, bad JSON, schema mismatch
        print(f"[llm_service] Gemini call failed: {exc}")
        return fallback_advice(disease_key)


if __name__ == "__main__":
    result = generate_farmer_advice("Tomato___Early_blight", confidence=0.92)
    print(json.dumps(result, ensure_ascii=False, indent=2))