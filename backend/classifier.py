"""Model loading and inference."""
from pathlib import Path
import json
import numpy as np
import tensorflow as tf
from PIL import Image, ImageOps

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_PATH = BASE_DIR / "models" / "mobilenetv2_model.keras"
LABELS_PATH = BASE_DIR / "models" / "class_names.json"

model = tf.keras.models.load_model(
    MODEL_PATH,
    compile=False
)

with open(LABELS_PATH, "r", encoding="utf-8") as f:
    class_names = json.load(f)

if len(class_names) != model.output_shape[-1]:
    raise ValueError("Model and class labels do not match.")


def predict_disease(image):
    image = ImageOps.exif_transpose(image)
    image = image.convert("RGB")
    image = image.resize(
        (224, 224),
        Image.Resampling.BILINEAR
    )

    image_array = np.asarray(image, dtype=np.float32)
    image_array = np.expand_dims(image_array, axis=0)

    predictions = model.predict(image_array, verbose=0)[0]

    index = int(np.argmax(predictions))
    confidence = float(predictions[index])

    return {
        "class_index": index,
        "disease": class_names[index],
        "confidence": confidence
    }