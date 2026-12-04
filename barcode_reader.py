"""Lecture des codes-barres sur une image."""

import io

from PIL import Image
from pyzbar import pyzbar


def read_barcode(image_bytes: bytes) -> str | None:
    """Retourne le premier code-barres trouvé dans l'image, ou None."""
    image = Image.open(io.BytesIO(image_bytes)).convert("L")
    for symbol in pyzbar.decode(image):
        return symbol.data.decode("utf-8")
    return None
