"""Extraction des valeurs du tableau nutritionnel par OCR."""

import io
import re

from PIL import Image
import pytesseract

from models import NutritionFacts

# Motif par champ : (nom du champ, regex sur le texte OCR, en minuscules).
# Les motifs sont volontairement simples, à affiner avec de vraies photos.
FIELD_PATTERNS: dict[str, str] = {
    "energy_kcal": r"[ée]nergie.*?(\d+[.,]?\d*)\s*kcal",
    "sugars_g": r"sucres.*?(\d+[.,]?\d*)\s*g",
    "saturated_fat_g": r"(?:dont\s+)?acides?\s+gras\s+satur[ée]s.*?(\d+[.,]?\d*)\s*g",
    "salt_g": r"sel.*?(\d+[.,]?\d*)\s*g",
    "fibers_g": r"fibres.*?(\d+[.,]?\d*)\s*g",
    "proteins_g": r"prot[ée]ines.*?(\d+[.,]?\d*)\s*g",
}


def extract_text(image_bytes: bytes) -> str:
    image = Image.open(io.BytesIO(image_bytes)).convert("L")
    return pytesseract.image_to_string(image, lang="fra")


def parse_nutrition(text: str) -> NutritionFacts:
    """Transforme le texte OCR en NutritionFacts. Les champs non trouvés restent à None."""
    normalized = text.lower().replace("\n", " ")
    values: dict[str, float | None] = {}
    for field_name, pattern in FIELD_PATTERNS.items():
        match = re.search(pattern, normalized)
        values[field_name] = float(match.group(1).replace(",", ".")) if match else None
    return NutritionFacts(**values)
