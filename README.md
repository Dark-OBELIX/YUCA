# Yuca Maison

Bot Discord qui alimente une base locale de produits (SQLite) et calcule un score sur 100 inspiré de Yuca.

## Salons

- **Salon d'ajout** : photo du code-barres + photo du tableau nutritionnel. Le bot lit le code-barres, extrait les valeurs par OCR, demande confirmation (✅ / ❌), puis enregistre.
- **Salon de scan** : photo du code-barres. Le bot renvoie le score calculé à partir de la base.

## Installation (Docker, serveur du homelab)

Le bot tourne sur `serveurhome` (Debian 13) dans la stack `/opt/stacks/yuca`, visible et pilotable
dans Dockge. L'image contient Python 3.13, Tesseract (français) et ZBar : rien à installer sur l'hôte.

```bash
git clone https://github.com/Dark-OBELIX/YUCA.git /opt/stacks/yuca && cd /opt/stacks/yuca
cp .env.example .env && chmod 600 .env && nano .env     # jeton et identifiants des salons
mkdir -p data && chown 1000:1000 data                   # base SQLite (data/products.db)
docker compose up -d --build
docker compose logs -f yuca                             # « Connecté en tant que … » = bot connecté
```

- **Mettre à jour** : `git pull && docker compose up -d --build`.
- **Données** : la base est dans `data/products.db`, hors de l'image : elle survit aux mises à jour
  et doit être incluse dans les sauvegardes du serveur.
- **Secrets** : `.env` n'est jamais versionné (`.gitignore`) ni copié dans l'image (`.dockerignore`).

## Page « Yuca » dans Home Assistant (API web)

Le service `yuca-api` (même image et **même base** que le bot) expose une API utilisée par la page
« Yuca » 🥕 de Home Assistant : scanner un produit (photo du code-barres → score), ajouter un produit
(photo du code-barres + photo du tableau nutritionnel lu par OCR, puis vérification), parcourir la base.
Code : [`api.py`](api.py), qui réutilise `barcode_reader`, `ocr`, `scoring`, `database` et `off_client`.

| Route | Rôle |
|---|---|
| `POST /api/scan` (photo) | code-barres lu, produit (base, sinon Open Food Facts) et score |
| `GET /api/produits/<code>` | produit et score |
| `POST /api/code-barres` (photo) | code-barres lu (ajout) |
| `POST /api/ocr` (photo) | valeurs nutritionnelles lues (ajout) |
| `POST /api/produits` (JSON) | enregistre un produit (`remplacer: true` pour écraser) |
| `GET /api/produits?q=` | produits de la base |

- **Accès** : chaque requête porte la session Home Assistant (`Authorization: Bearer <jeton HA>`),
  vérifiée auprès de HA (WebSocket) ; CORS limité à `YUCA_CORS_ORIGINS` (`.env`).
- Port `8099` (réseau local) ; en HTTPS via `tailscale serve --bg --https=8448 http://127.0.0.1:8099`.
- La page elle-même (carte `yuca-card.js`) est dans le repo du homelab.

## Installation (Windows)

1. Python 3.13 installé, puis :
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. Installer les dépendances système :
   - **Tesseract OCR** (pour pytesseract) : installer le binaire Windows et l'ajouter au PATH.
   - **ZBar** (pour pyzbar) : installer les DLL ZBar, ou utiliser WSL / Linux.
3. Copier `.env.example` en `.env` et renseigner les valeurs.
4. Dans le portail Discord, activer le **Message Content Intent** pour le bot.
5. Lancer : `python main.py`

## Avertissement

Le score est une approximation : les coefficients (60 / 30 / 10) viennent de la méthode publique de Yuca, mais les tables de conversion du Nutri-Score et la classification des additifs sont des placeholders à calibrer.
