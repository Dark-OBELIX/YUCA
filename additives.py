"""Classification des additifs par niveau de risque.

PLACEHOLDER : les niveaux ci-dessous sont des exemples. Il faut les remplacer
par une classification documentée et sourcée avant tout usage sérieux.
"""

from enum import Enum


class RiskLevel(Enum):
    NONE = 0
    LOW = 1
    MODERATE = 2
    HIGH = 3


# Codes E (format Open Food Facts : "en:e951").
ADDITIVE_RISK: dict[str, RiskLevel] = {
    "en:e951": RiskLevel.HIGH,      # aspartame, exemple
    "en:e150d": RiskLevel.HIGH,     # caramel ammoniacal, exemple
    "en:e300": RiskLevel.LOW,       # acide ascorbique, exemple
}

DEFAULT_RISK = RiskLevel.MODERATE  # additif inconnu de la table


def risk_of(additive_tag: str) -> RiskLevel:
    return ADDITIVE_RISK.get(additive_tag.lower(), DEFAULT_RISK)
