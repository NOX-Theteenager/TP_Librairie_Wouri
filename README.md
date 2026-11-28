# Observatoire du SI de la Librairie Wouri

TP de scraping, Master 1 KEYCE 2026-2027, volet approfondi : cybersécurité.

L'observatoire collecte chaque matin, uniquement par HTTP, le catalogue, les factures, l'inventaire et les journaux du site Wouri, ainsi que des sources publiques (NVD, CERT-FR, endoflife.date), puis produit un rapport quotidien.

## Installation

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    playwright install chromium
    cp .env.exemple .env      # puis remplir matricule, mot de passe, courriel
    chmod 600 .env

Le site doit tourner à part : `python serveur.py` dans son dossier. Il a ses propres dépendances (`pip install aiohttp reportlab`), à installer dans le même environnement ; sans `reportlab`, les factures PDF renvoient une erreur 500.

## Organisation

| Chemin | Rôle |
|---|---|
| `observatoire/config.py` | Lecture du `.env`, User-Agent |
| `observatoire/client.py` | Client HTTP poli : robots.txt, délai, 429, jetons |
| `observatoire/stockage.py` | Base SQLite (`sorties/observatoire.db`) |
| `observatoire/modeles.py` | Modèles Pydantic (livre, facture, composant) |
| `observatoire/catalogue.py` | Mission 2 : `python -m observatoire.catalogue` |
| `observatoire/espace_client.py` | Mission 3 : `python -m observatoire.espace_client` |
| `observatoire/rapprochement.py` | Mission 4 : `python -m observatoire.rapprochement` |
| `docs/` | Cadrage, carnet de bord, déclaration IA, rapport |
| `sorties/` | Base SQLite, JSON Lines, rapports |
