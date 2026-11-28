"""Configuration : lue dans .env (jamais dans le code, jamais dans fiche.env du site)."""
import os
from pathlib import Path

from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parent.parent
load_dotenv(RACINE / ".env")


def _obligatoire(nom: str) -> str:
    valeur = os.getenv(nom)
    if not valeur:
        raise SystemExit(f"Variable {nom} absente du fichier .env")
    return valeur


URL = os.getenv("WOURI_URL", "http://127.0.0.1:8000").rstrip("/")
MATRICULE = _obligatoire("WOURI_MATRICULE")
MOT_DE_PASSE = _obligatoire("WOURI_MOT_DE_PASSE")
COURRIEL = _obligatoire("WOURI_COURRIEL")
NVD_API_KEY = os.getenv("NVD_API_KEY") or None

# User-Agent imposé par le sujet (section 4), uniquement pour le site Wouri
USER_AGENT = f"ObservatoireWouri/1.0 (+{MATRICULE}; {COURRIEL})"
# Sources publiques : on s'identifie sans donnée personnelle
USER_AGENT_PUBLIC = "ObservatoireWouri/1.0 (TP scraping KEYCE)"

SORTIES = RACINE / "sorties"
BASE = SORTIES / "observatoire.db"
