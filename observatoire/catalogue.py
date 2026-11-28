"""Mission 2 : collecte du catalogue (pages de liste, puis fiches des livres)."""
import json
import logging
import re
from datetime import date, datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from pydantic import ValidationError
from . import config
from .client import ClientWouri
from .modeles import Livre

log = logging.getLogger(__name__)

# Tout ce qui dépend du HTML du site est regroupé ici (question 6 du rapport).
PREMIERE_PAGE = "/catalogue/page-1.html"
SEL = {
    "livre": "article.livre",
    "lien": "h3 a",
    "note": "p.note",
    "suivant": "li.suivant a",
    "jsonld": 'script[type="application/ld+json"]',
    "infos": "table.infos tr",
}


def lire_liste(html: str, url: str) -> tuple[list[dict], str | None]:
    """Une page du catalogue -> (résumés des livres, URL de la page suivante)."""
    soup = BeautifulSoup(html, "lxml")
    livres = []
    for art in soup.select(SEL["livre"]):
        note = re.search(r"(\d+)\s*sur", art.select_one(SEL["note"]).get("aria-label", ""))
        livres.append({
            "id": int(art["data-id"]),
            "url": urljoin(url, art.select_one(SEL["lien"])["href"]),
            "note": int(note.group(1)) if note else None,
        })
    suivant = soup.select_one(SEL["suivant"])
    return livres, (urljoin(url, suivant["href"]) if suivant else None)


def lire_fiche(html: str) -> dict:
    """Une fiche livre -> champs. Le JSON-LD est la source principale."""
    soup = BeautifulSoup(html, "lxml")
    ld = json.loads(soup.select_one(SEL["jsonld"]).string)
    infos = {tr.th.get_text(strip=True): tr.td.get_text(strip=True)
             for tr in soup.select(SEL["infos"]) if tr.th and tr.td}
    offre = ld.get("offers") or {}
    parution = re.search(r"\d{2}/\d{2}/\d{4}", infos.get("Parution", ""))
    return {
        "titre": ld.get("name"),
        "auteur": (ld.get("author") or {}).get("name"),
        "categorie": ld.get("genre"),
        "isbn": ld.get("isbn"),
        "prix": offre.get("price"),
        "en_stock": str(offre.get("availability", "")).endswith("/InStock"),
        "disponibilite": infos.get("Disponibilité"),
        "parution": datetime.strptime(parution.group(), "%d/%m/%Y").date() if parution else None,
    }


def collecter(client: ClientWouri, limite: int | None = None) -> tuple[list[Livre], list[dict]]:
    # 1. Suivre la pagination jusqu'à ce qu'il n'y ait plus de lien « suivant »
    resumes, url = [], PREMIERE_PAGE
    while url:
        rep = client.get(url)
        page, url = lire_liste(rep.text, rep.url)
        resumes += page
    log.info("%d livres listés", len(resumes))

    # 2. Visiter chaque fiche, valider avec Pydantic, garder les rejets
    valides, rejets = [], []
    for r in resumes[:limite]:
        rep = client.get(r["url"])
        try:
            donnees = {**r, **lire_fiche(rep.text), "jeton": client.extraire_jeton(rep),
                       "collecte_le": date.today()}
            valides.append(Livre(**donnees))
        except (ValidationError, AttributeError, TypeError, ValueError) as e:
            motif = (e.errors(include_url=False, include_context=False) if isinstance(e, ValidationError)
                     else [{"msg": f"fiche illisible : {e!r}"}])
            rejets.append({"url": r["url"], "motif": motif})
            log.warning("Rejet %s : %s", r["url"], motif)
    return valides, rejets

# --- Stockage --------------------------------------------------------------
def enregistrer(db, livres: list[Livre], rejets: list[dict]) -> None:
    """JSON Lines (un objet JSON par ligne) + SQLite. Les rejets sont gardés aussi."""
    config.SORTIES.mkdir(exist_ok=True)
    jour = date.today().isoformat()
    with open(config.SORTIES / "livres.jsonl", "w", encoding="utf-8") as f:
        for livre in livres:
            f.write(livre.model_dump_json() + "\n")
    with open(config.SORTIES / "rejets.jsonl", "w", encoding="utf-8") as f:
        for rejet in rejets:
            f.write(json.dumps(rejet, ensure_ascii=False, default=str) + "\n")

    colonnes = ["id", "collecte_le", "isbn", "titre", "auteur", "categorie", "prix", "note",
                "en_stock", "disponibilite", "parution", "url", "jeton"]
    lignes = [tuple(livre.model_dump(mode="json")[c] for c in colonnes) for livre in livres]
    db.executemany(f"INSERT OR REPLACE INTO livres({', '.join(colonnes)})"
                   f" VALUES ({', '.join('?' * len(colonnes))})", lignes)
    db.execute("DELETE FROM rejets WHERE collecte_le = ?", (jour,))
    db.executemany("INSERT INTO rejets(collecte_le, url, motif) VALUES (?, ?, ?)",
                   [(jour, r["url"], json.dumps(r["motif"], ensure_ascii=False, default=str))
                    for r in rejets])
    db.commit()


# --- Statistiques d'une catégorie -------------------------------------------
def statistiques(db, categorie: str, jour: str | None = None) -> dict:
    jour = jour or date.today().isoformat()
    resume = db.execute(
        "SELECT COUNT(*) AS titres, ROUND(AVG(prix)) AS prix_moyen,"
        "       SUM(en_stock = 0) AS ruptures"
        "  FROM livres WHERE categorie = ? AND collecte_le = ?", (categorie, jour)).fetchone()
    top3 = db.execute(
        "SELECT titre, note, prix FROM livres WHERE categorie = ? AND collecte_le = ?"
        " ORDER BY note DESC, prix ASC, titre ASC LIMIT 3", (categorie, jour)).fetchall()
    return {"categorie": categorie, **dict(resume), "top3": [dict(l) for l in top3]}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    client = ClientWouri()
    livres, rejets = collecter(client)
    enregistrer(client.db, livres, rejets)
    print(f"{len(livres)} livres valides, {len(rejets)} rejets, "
          f"{client.nb_requetes} requêtes, {client.nb_429} réponses 429")
    for (cat,) in client.db.execute("SELECT DISTINCT categorie FROM livres ORDER BY 1"):
        print(json.dumps(statistiques(client.db, cat), ensure_ascii=False))