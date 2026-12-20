from io import BytesIO

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field

from backend.classifier import predict_disease
from backend.llm_service import generate_farmer_advice

app = FastAPI(title="CropGuard AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AdviceRequest(BaseModel):
    disease: str
    confidence: float = Field(default=0.90, ge=0.0, le=1.0)


async def read_image(file: UploadFile) -> Image.Image:
    try:
        contents = await file.read()
        return Image.open(BytesIO(contents))
    except (UnidentifiedImageError, OSError):
        raise HTTPException(status_code=400, detail="Invalid image file")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    image = await read_image(file)
    return predict_disease(image)


@app.post("/advise")
def advise(request: AdviceRequest):
    """Treatment advice (English + Urdu) for an already-known disease."""
    return generate_farmer_advice(request.disease, request.confidence)


@app.post("/diagnose")
async def diagnose(file: UploadFile = File(...)):
    """One call: image -> disease prediction + treatment advice."""
    image = await read_image(file)
    prediction = predict_disease(image)

    advice = await run_in_threadpool(
        generate_farmer_advice,
        prediction["disease"],
        float(prediction["confidence"]),
    )

    return {"prediction": prediction, "advice": advice}