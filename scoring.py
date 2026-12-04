"""Calcul du score sur 100.

Pondérations publiées par Yuca : nutrition 60 %, additifs 30 %, bio 10 %.
Si un additif à risque élevé est présent, la note est plafonnée à 49.

PLACEHOLDER : la conversion lettre Nutri-Score -> points et les pénalités
par additif sont des valeurs de départ à calibrer.
"""

from dataclasses import dataclass

from additives import RiskLevel, risk_of
from models import Product

WEIGHT_NUTRITION = 0.60
WEIGHT_ADDITIVES = 0.30
WEIGHT_ORGANIC = 0.10
HIGH_RISK_CAP = 49

NUTRISCORE_POINTS: dict[str, float] = {
    "a": 100.0,
    "b": 75.0,
    "c": 50.0,
    "d": 25.0,
    "e": 0.0,
}  # placeholder, à calibrer

ADDITIVE_PENALTY: dict[RiskLevel, float] = {
    RiskLevel.NONE: 0.0,
    RiskLevel.LOW: 5.0,
    RiskLevel.MODERATE: 15.0,
    RiskLevel.HIGH: 30.0,
}  # placeholder, à calibrer


@dataclass(frozen=True)
class ScoreBreakdown:
    total: int
    nutrition: float
    additives: float
    organic: float
    capped: bool


def compute_score(product: Product) -> ScoreBreakdown:
    nutrition = _nutrition_points(product.nutriscore_grade)
    additives = _additive_points(product.additives)
    organic = 100.0 if product.is_organic else 0.0

    raw = (
        nutrition * WEIGHT_NUTRITION
        + additives * WEIGHT_ADDITIVES
        + organic * WEIGHT_ORGANIC
    )

    capped = any(risk_of(tag) is RiskLevel.HIGH for tag in product.additives)
    total = min(raw, HIGH_RISK_CAP) if capped else raw

    return ScoreBreakdown(
        total=round(total),
        nutrition=nutrition,
        additives=additives,
        organic=organic,
        capped=capped,
    )


def _nutrition_points(grade: str | None) -> float:
    if grade is None:
        return 0.0  # donnée manquante : on pénalise plutôt que d'inventer
    return NUTRISCORE_POINTS.get(grade.lower(), 0.0)


def _additive_points(additives: list[str]) -> float:
    penalty = sum(ADDITIVE_PENALTY[risk_of(tag)] for tag in additives)
    return max(0.0, 100.0 - penalty)
