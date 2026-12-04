"""Structures de données partagées entre les modules."""

from dataclasses import dataclass, field


@dataclass
class NutritionFacts:
    """Valeurs nutritionnelles pour 100 g ou 100 ml."""

    energy_kcal: float | None = None
    sugars_g: float | None = None
    saturated_fat_g: float | None = None
    salt_g: float | None = None
    fibers_g: float | None = None
    proteins_g: float | None = None
    fruits_vegetables_pct: float | None = None


@dataclass
class Product:
    barcode: str
    name: str
    nutrition: NutritionFacts
    nutriscore_grade: str | None = None  # "a" à "e", fourni par Open Food Facts
    additives: list[str] = field(default_factory=list)  # codes E, ex: "E951"
    is_organic: bool = False
    source: str = "manual"  # "off", "ocr" ou "manual"
