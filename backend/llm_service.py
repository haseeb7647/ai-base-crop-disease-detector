import json
import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from groq import Groq
from pydantic import BaseModel, Field

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY nahi mili! .env file check karo aur save karo.")

client = Groq(api_key=GROQ_API_KEY)

DEFAULT_MODEL = "llama-3.3-70b-versatile"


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


def load_disease_context(disease_key: str, json_path: str = "diseases.json") -> dict:
    path = Path(json_path)
    if not path.exists():
        raise FileNotFoundError(f"Knowledge base not found at {json_path}")
    with path.open("r", encoding="utf-8") as f:
        db = json.load(f)
    return db.get(disease_key, {})


def generate_farmer_advice(
    disease_key: str,
    confidence: float = 0.90,
    model: str = DEFAULT_MODEL,
) -> dict:
    context = load_disease_context(disease_key)

    if not context or confidence < 0.75:
        return {
            "disease_en": disease_key.replace("_", " "),
            "disease_ur": "تصدیق درکار ہے",
            "summary_en": "The system is not confident enough to give a definite diagnosis.",
            "summary_ur": "سسٹم اس بیماری کی یقینی تصدیق نہیں کر سکا۔",
            "symptoms_en": ["Unable to verify symptoms automatically."],
            "symptoms_ur": ["علامات کی خودکار تصدیق ممکن نہیں۔"],
            "safe_actions_en": ["Isolate affected leaves if possible and consult a local agriculture officer."],
            "safe_actions_ur": ["ممکن ہو تو متاثرہ پتے الگ کریں اور مقامی زرعی ماہر سے رابطہ کریں۔"],
            "prevention_en": ["Avoid overwatering and monitor nearby plants closely."],
            "prevention_ur": ["زیادہ پانی دینے سے پرہیز کریں اور قریبی پودوں کا معائنہ کرتے رہیں۔"],
            "safety_note_en": "Do not apply any chemical pesticide without expert verification.",
            "safety_note_ur": "ماہر کی تصدیق کے بغیر کوئی کیمیائی دوا استعمال نہ کریں۔",
            "needs_expert_review": True,
        }

    user_prompt = f"""
Disease key: {disease_key}
Model confidence: {confidence:.2f}

Verified Disease Context (use ONLY this):
{json.dumps(context, ensure_ascii=False, indent=2)}

Generate the strict English and Urdu JSON response now.
"""

    response = client.chat.completions.create(
        model=model,
        temperature=0.2,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    )

    raw_text = response.choices[0].message.content
    parsed = json.loads(raw_text)
    validated = FarmerAdviceResponse(**parsed)
    return validated.model_dump()


if __name__ == "__main__":
    result = generate_farmer_advice("Tomato_Early_Blight", confidence=0.92)
    print(json.dumps(result, ensure_ascii=False, indent=2))