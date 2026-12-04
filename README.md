# Yuca Maison

Bot Discord qui alimente une base locale de produits (SQLite) et calcule un score sur 100 inspiré de Yuca.

## Salons

- **Salon d'ajout** : photo du code-barres + photo du tableau nutritionnel. Le bot lit le code-barres, extrait les valeurs par OCR, demande confirmation (✅ / ❌), puis enregistre.
- **Salon de scan** : photo du code-barres. Le bot renvoie le score calculé à partir de la base.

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
