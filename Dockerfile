# Image du bot Yuca Maison : Python + Tesseract (français) + ZBar
FROM python:3.13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-fra libzbar0t64 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py ./

# Utilisateur sans droits ; la base SQLite est dans /data (volume)
RUN useradd --system --uid 1000 yuca && mkdir /data && chown yuca /data
USER yuca

ENV PYTHONUNBUFFERED=1 \
    DATABASE_PATH=/data/products.db

CMD ["python", "main.py"]
