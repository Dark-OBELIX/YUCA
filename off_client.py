"""Client minimal de l'API Open Food Facts (lecture)."""

import httpx

from models import NutritionFacts, Product

OFF_PRODUCT_URL = "https://world.openfoodfacts.org/api/v2/product/{barcode}.json"


class OpenFoodFactsClient:
    def __init__(self, user_agent: str) -> None:
        # Open Food Facts demande un User-Agent identifiant l'application.
        self._http = httpx.AsyncClient(
            headers={"User-Agent": user_agent}, timeout=10.0
        )

    async def fetch_product(self, barcode: str) -> Product | None:
        response = await self._http.get(OFF_PRODUCT_URL.format(barcode=barcode))
        if response.status_code != 200:
            return None
        payload = response.json()
        if payload.get("status") != 1:
            return None
        return _to_product(barcode, payload["product"])

    async def close(self) -> None:
        await self._http.aclose()


def _to_product(barcode: str, data: dict) -> Product:
    nutriments = data.get("nutriments", {})
    nutrition = NutritionFacts(
        energy_kcal=nutriments.get("energy-kcal_100g"),
        sugars_g=nutriments.get("sugars_100g"),
        saturated_fat_g=nutriments.get("saturated-fat_100g"),
        salt_g=nutriments.get("salt_100g"),
        fibers_g=nutriments.get("fiber_100g"),
        proteins_g=nutriments.get("proteins_100g"),
        fruits_vegetables_pct=nutriments.get("fruits-vegetables-nuts-estimate-from-ingredients_100g"),
    )
    labels = data.get("labels_tags", [])
    return Product(
        barcode=barcode,
        name=data.get("product_name") or "Nom inconnu",
        nutrition=nutrition,
        nutriscore_grade=data.get("nutriscore_grade"),
        additives=data.get("additives_tags", []),
        is_organic="en:organic" in labels,
        source="off",
    )
