"""Accès à la base SQLite des produits."""

import json
import sqlite3
from dataclasses import asdict

from models import NutritionFacts, Product

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    barcode              TEXT PRIMARY KEY,
    name                 TEXT NOT NULL,
    energy_kcal          REAL,
    sugars_g             REAL,
    saturated_fat_g      REAL,
    salt_g               REAL,
    fibers_g             REAL,
    proteins_g           REAL,
    fruits_vegetables_pct REAL,
    nutriscore_grade     TEXT,
    additives            TEXT NOT NULL DEFAULT '[]',
    is_organic           INTEGER NOT NULL DEFAULT 0,
    source               TEXT NOT NULL DEFAULT 'manual'
);
"""


class ProductRepository:
    def __init__(self, database_path: str) -> None:
        self._connection = sqlite3.connect(database_path)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute(SCHEMA)
        self._connection.commit()

    def get(self, barcode: str) -> Product | None:
        row = self._connection.execute(
            "SELECT * FROM products WHERE barcode = ?", (barcode,)
        ).fetchone()
        if row is None:
            return None
        return Product(
            barcode=row["barcode"],
            name=row["name"],
            nutrition=NutritionFacts(
                energy_kcal=row["energy_kcal"],
                sugars_g=row["sugars_g"],
                saturated_fat_g=row["saturated_fat_g"],
                salt_g=row["salt_g"],
                fibers_g=row["fibers_g"],
                proteins_g=row["proteins_g"],
                fruits_vegetables_pct=row["fruits_vegetables_pct"],
            ),
            nutriscore_grade=row["nutriscore_grade"],
            additives=json.loads(row["additives"]),
            is_organic=bool(row["is_organic"]),
            source=row["source"],
        )

    def save(self, product: Product) -> None:
        """Insère ou met à jour un produit."""
        values = {
            **asdict(product.nutrition),
            "barcode": product.barcode,
            "name": product.name,
            "nutriscore_grade": product.nutriscore_grade,
            "additives": json.dumps(product.additives),
            "is_organic": int(product.is_organic),
            "source": product.source,
        }
        columns = ", ".join(values)
        placeholders = ", ".join(f":{key}" for key in values)
        updates = ", ".join(f"{key} = excluded.{key}" for key in values if key != "barcode")
        self._connection.execute(
            f"INSERT INTO products ({columns}) VALUES ({placeholders}) "
            f"ON CONFLICT(barcode) DO UPDATE SET {updates}",
            values,
        )
        self._connection.commit()

    def close(self) -> None:
        self._connection.close()
