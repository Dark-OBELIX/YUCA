"""API web de Yuca Maison, pour la page « Yuca » de Home Assistant.

Réutilise les modules du bot Discord (lecture du code-barres, OCR, score, base SQLite) :
le bot et la page partagent la même base de produits.

Routes (port YUCA_API_PORT, 8099) — chaque requête porte la session Home Assistant
(en-tête « Authorization: Bearer <jeton HA> »), vérifiée auprès de HA :
  POST /api/scan                 corps = photo         → code-barres lu + produit + score
  GET  /api/produits/<code>                            → produit (base, sinon Open Food Facts) + score
  POST /api/code-barres          corps = photo         → {"code": "..."} (ajout, étape 1)
  POST /api/ocr                  corps = photo         → valeurs nutritionnelles lues (ajout, étape 2)
  POST /api/produits             JSON produit          → enregistré dans la base + score
  GET  /api/produits?q=…                              → produits de la base (recherche par nom)
  GET  /api/sante
"""

from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import threading
import time
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import httpx
from websockets.exceptions import WebSocketException
from websockets.sync.client import connect

from additives import RiskLevel, risk_of
from barcode_reader import read_barcode
from database import ProductRepository
from models import NutritionFacts, Product
from ocr import extract_text, parse_nutrition
from off_client import OFF_PRODUCT_URL, _to_product
from scoring import compute_score

log = logging.getLogger("yuca-api")

PORT = int(os.getenv("YUCA_API_PORT", "8099"))
DB_PATH = os.getenv("DATABASE_PATH", "/data/products.db")
HA_URL = os.getenv("HA_URL", "http://host.docker.internal:8123").rstrip("/")
HA_WS = HA_URL.replace("http://", "ws://", 1).replace("https://", "wss://", 1) + "/api/websocket"
ORIGINS = tuple(o.strip() for o in os.getenv("YUCA_CORS_ORIGINS", "").split(",") if o.strip())
OFF_USER_AGENT = os.getenv("OFF_USER_AGENT", "YucaMaison/0.1")
MAX_IMAGE = 15 * 1024 * 1024
BARCODE_RE = re.compile(r"^\d{6,14}$")
NUTRITION_FIELDS = ("energy_kcal", "sugars_g", "saturated_fat_g", "salt_g", "fibers_g", "proteins_g",
                    "fruits_vegetables_pct")
RISK_LABEL = {RiskLevel.NONE: "sans risque", RiskLevel.LOW: "risque faible",
              RiskLevel.MODERATE: "risque modéré", RiskLevel.HIGH: "risque élevé"}


# ── Session Home Assistant ───────────────────────────────────────────────────

class Users:
    TTL_S = 60

    def __init__(self) -> None:
        self._cache: dict[str, tuple[float, str]] = {}
        self._lock = threading.Lock()

    def valid(self, header: str) -> str | None:
        """Nom de l'utilisateur HA si le jeton est valide, sinon None."""
        if not header.startswith("Bearer "):
            return None
        token = header[7:].strip()
        now = time.monotonic()
        with self._lock:
            hit = self._cache.get(token)
            if hit and hit[0] > now:
                return hit[1]
        try:
            with connect(HA_WS, open_timeout=5, close_timeout=2) as ws:
                json.loads(ws.recv(timeout=5))
                ws.send(json.dumps({"type": "auth", "access_token": token}))
                if json.loads(ws.recv(timeout=5)).get("type") != "auth_ok":
                    return None
                ws.send(json.dumps({"id": 1, "type": "auth/current_user"}))
                name = str((json.loads(ws.recv(timeout=5)).get("result") or {}).get("name") or "?")
        except (OSError, TimeoutError, WebSocketException, ValueError) as exc:
            log.warning("Home Assistant injoignable pour vérifier la session : %s", exc)
            return None
        with self._lock:
            self._cache = {t: v for t, v in self._cache.items() if v[0] > now}
            self._cache[token] = (now + self.TTL_S, name)
        return name


# ── Produits et score ────────────────────────────────────────────────────────

def score_label(total: int) -> str:
    return "Excellent" if total >= 75 else "Bon" if total >= 50 else "Médiocre" if total >= 25 else "Mauvais"


def product_json(p: Product, origin: str) -> dict:
    s = compute_score(p)
    return {
        "code": p.barcode, "nom": p.name, "source": p.source, "origine": origin,
        "nutrition": asdict(p.nutrition), "nutriscore": p.nutriscore_grade, "bio": p.is_organic,
        "additifs": [{"code": a.split(":")[-1].upper(), "risque": RISK_LABEL[risk_of(a)]} for a in p.additives],
        "score": {"total": s.total, "label": score_label(s.total), "nutrition": s.nutrition,
                  "additifs": s.additives, "bio": s.organic, "plafonne": s.capped},
    }


def fetch_off(code: str) -> Product | None:
    try:
        r = httpx.get(OFF_PRODUCT_URL.format(barcode=code), headers={"User-Agent": OFF_USER_AGENT}, timeout=10)
    except httpx.HTTPError as exc:
        log.warning("Open Food Facts injoignable : %s", exc)
        return None
    if r.status_code != 200:
        return None
    data = r.json()
    return _to_product(code, data["product"]) if data.get("status") == 1 else None


def lookup(code: str) -> dict | None:
    repo = ProductRepository(DB_PATH)
    try:
        p = repo.get(code)
    finally:
        repo.close()
    if p:
        return product_json(p, "base")
    p = fetch_off(code)
    return product_json(p, "openfoodfacts") if p else None


def num(v) -> float | None:
    if v in (None, ""):
        return None
    try:
        return float(str(v).replace(",", "."))
    except ValueError:
        return None


def save_product(body: dict) -> dict:
    code = str(body.get("code") or "").strip()
    if not BARCODE_RE.match(code):
        raise ValueError("code-barres invalide (6 à 14 chiffres)")
    name = str(body.get("nom") or "").strip()[:120] or "Sans nom"
    nutrition = NutritionFacts(**{f: num((body.get("nutrition") or {}).get(f)) for f in NUTRITION_FIELDS})
    grade = str(body.get("nutriscore") or "").strip().lower() or None
    if grade and grade not in "abcde":
        raise ValueError("Nutri-Score : a à e")
    additives = [f"en:{a.strip().lower()}" for a in re.split(r"[,\s]+", str(body.get("additifs") or "")) if a.strip()]
    product = Product(barcode=code, name=name, nutrition=nutrition, nutriscore_grade=grade,
                      additives=additives, is_organic=bool(body.get("bio")), source=str(body.get("source") or "manual"))
    repo = ProductRepository(DB_PATH)
    try:
        if repo.get(code) and not body.get("remplacer"):
            raise ValueError("ce produit est déjà dans la base")
        repo.save(product)
    finally:
        repo.close()
    return product_json(product, "base")


def list_products(q: str) -> list[dict]:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute("SELECT barcode, name FROM products WHERE name LIKE ? ORDER BY rowid DESC LIMIT 50",
                           (f"%{q}%",)).fetchall()
    finally:
        con.close()
    repo = ProductRepository(DB_PATH)
    try:
        return [{"code": r["barcode"], "nom": r["name"], "score": compute_score(repo.get(r["barcode"])).total} for r in rows]
    finally:
        repo.close()


# ── HTTP ─────────────────────────────────────────────────────────────────────

def make_handler(users: Users):
    class Handler(BaseHTTPRequestHandler):
        server_version = "yuca"

        def log_message(self, *args) -> None:
            pass

        def _cors(self) -> None:
            origin = self.headers.get("Origin", "")
            if origin and origin in ORIGINS:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")

        def _json(self, code: int, payload) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self._cors()
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self._cors()
            self.send_header("Access-Control-Allow-Methods", "GET, POST")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Max-Age", "3600")
            self.end_headers()

        def _body(self) -> bytes:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > MAX_IMAGE:
                raise ValueError("photo absente ou trop lourde (15 Mo au plus)")
            return self.rfile.read(length)

        def _auth(self) -> str | None:
            who = users.valid(self.headers.get("Authorization", ""))
            if not who:
                self._json(401, {"erreur": "connexion à Home Assistant requise"})
            return who

        def do_GET(self) -> None:
            try:
                self._get()
            except Exception:                       # photo corrompue, réponse inattendue d'Open Food Facts…
                log.exception("Erreur sur GET %s", urlparse(self.path).path)
                self._json(500, {"erreur": "erreur interne, réessaie"})

        def do_POST(self) -> None:
            try:
                self._post()
            except Exception:
                log.exception("Erreur sur POST %s", urlparse(self.path).path)
                self._json(500, {"erreur": "erreur interne (photo illisible ?), réessaie"})

        def _get(self) -> None:
            url = urlparse(self.path)
            if url.path == "/api/sante":
                return self._json(200, {"ok": True})
            if not self._auth():
                return
            m = re.match(r"^/api/produits/(\d{6,14})$", url.path)
            if m:
                p = lookup(m[1])
                return self._json(200, p) if p else self._json(404, {"erreur": "produit inconnu", "code": m[1]})
            if url.path == "/api/produits":
                q = (parse_qs(url.query).get("q") or [""])[0][:60]
                return self._json(200, {"produits": list_products(q)})
            self._json(404, {"erreur": "introuvable"})

        def _post(self) -> None:
            path = urlparse(self.path).path
            who = self._auth()
            if not who:
                return
            try:
                if path == "/api/scan":
                    code = read_barcode(self._body())
                    if not code:
                        return self._json(422, {"erreur": "code-barres illisible sur la photo"})
                    p = lookup(code)
                    return self._json(200, p) if p else self._json(404, {"erreur": "produit inconnu", "code": code})
                if path == "/api/code-barres":
                    code = read_barcode(self._body())
                    return self._json(200, {"code": code}) if code else self._json(422, {"erreur": "code-barres illisible sur la photo"})
                if path == "/api/ocr":
                    text = extract_text(self._body())
                    return self._json(200, {"nutrition": asdict(parse_nutrition(text)), "texte": text[:3000]})
                if path == "/api/produits":
                    length = int(self.headers.get("Content-Length") or 0)
                    if not 0 < length < 20_000:
                        return self._json(400, {"erreur": "requête invalide"})
                    body = json.loads(self.rfile.read(length))
                    result = save_product(body)
                    log.info("%s : produit %s enregistré", who, result["code"])
                    return self._json(201, result)
                self._json(404, {"erreur": "introuvable"})
            except ValueError as exc:
                self._json(400, {"erreur": str(exc)})

    return Handler


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    ProductRepository(DB_PATH).close()          # crée la table si besoin
    server = ThreadingHTTPServer(("0.0.0.0", PORT), make_handler(Users()))
    server.daemon_threads = True
    log.info("API Yuca sur le port %d, base %s, origines : %s", PORT, DB_PATH, ", ".join(ORIGINS) or "aucune")
    server.serve_forever()


if __name__ == "__main__":
    main()
