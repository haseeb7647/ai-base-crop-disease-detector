"""Convert the crop disease guide into data/diseases.json.

The guide groups diseases by crop. The app needs one record per model class
name (for example "Tomato___Early_blight"). This script matches every class
in models/class_names.json to a guide entry and writes the result.

Run from the project root:   python build_diseases.py
"""
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
LIVE = DATA / "diseases.json"
SOURCE = DATA / "source" / "crop_disease_guide.json"
CLASSES = ROOT / "models" / "class_names.json"

CROPS = ("tomato", "potato", "corn")
IGNORE = {"maize"}


def tokens(text):
    words = re.sub(r"[^a-z0-9]+", " ", text.lower()).split()
    return [w for w in words if w not in IGNORE]


def crop_of(words):
    for w in words:
        if w in CROPS:
            return w
    return None


def load_class_names():
    with CLASSES.open(encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        values = list(data.values())
        data = values if all(isinstance(v, str) for v in values) else list(data.keys())
    return [str(x) for x in data]


def main():
    # 1. Keep the original guide safe in data/source/
    SOURCE.parent.mkdir(parents=True, exist_ok=True)
    if not SOURCE.exists():
        with LIVE.open(encoding="utf-8") as f:
            if "crops" not in json.load(f):
                raise SystemExit("data/diseases.json is not the guide file. Stop.")
        shutil.copy(LIVE, SOURCE)
        print(f"Saved a copy of the guide to {SOURCE.relative_to(ROOT)}")

    with SOURCE.open(encoding="utf-8") as f:
        guide = json.load(f)

    # 2. Flatten the guide
    entries = []
    for crop, items in guide["crops"].items():
        for item in items:
            disease_tokens = [t for t in tokens(item["disease"]) if t != crop]
            entries.append((crop, disease_tokens, item))

    # 3. Match each model class to a guide entry
    result, used = {}, set()
    print("\nMATCHES (please check these look right):")
    for class_name in load_class_names():
        words = tokens(class_name)
        crop = crop_of(words)
        if crop is None or "healthy" in words:
            print(f"  skipped   {class_name}")
            continue
        class_disease = set(w for w in words if w != crop)

        best, best_score = None, 0.0
        for idx, (g_crop, g_tokens, item) in enumerate(entries):
            if g_crop != crop or not g_tokens:
                continue
            overlap = len(class_disease & set(g_tokens))
            score = overlap / min(len(class_disease), len(g_tokens))
            if score > best_score:
                best, best_score = idx, score

        if best is not None and best_score >= 0.6:
            used.add(best)
            result[class_name] = entries[best][2]
            print(f"  OK        {class_name}  ->  {entries[best][2]['crop']} / {entries[best][2]['disease']}")
        else:
            print(f"  NO MATCH  {class_name}")

    print("\nGUIDE ENTRIES NOT USED BY THE MODEL (fine, just not detectable):")
    for idx, (_, _, item) in enumerate(entries):
        if idx not in used:
            print(f"  {item['crop']} / {item['disease']}")

    # 4. Write the file the app reads
    with LIVE.open("w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"\nWrote {len(result)} diseases to {LIVE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()