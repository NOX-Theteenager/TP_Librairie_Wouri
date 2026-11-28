"""Mission 3 : espace client (connexion Playwright, factures PDF), inventaire, journaux.

Déroulé :
1. Playwright se connecte comme un humain et ouvre la page d'inventaire. En
   observant le trafic du navigateur, on découvre l'API JSON qui la remplit.
2. Le cookie de session est transmis au client HTTP poli (ClientWouri).
3. Tout le reste (compte, PDF, API, journaux) passe par ce client : délai,
   Retry-After, jetons et comptage des requêtes restent garantis.
"""
import io
import json
import logging
import re
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

import pdfplumber
from bs4 import BeautifulSoup
from playwright.sync_api import Error as ErreurPlaywright
from playwright.sync_api import sync_playwright
from pydantic import ValidationError

from . import config
from .client import ClientWouri
from .modeles import Composant, Facture

log = logging.getLogger(__name__)

# --- Tout ce qui dépend de la structure du site (question 6 du rapport) -----
CHEMINS = {
    "connexion": "/connexion",
    "compte": "/compte",
    "inventaire": "/dsi/inventaire",      # page vide, remplie par JavaScript
    "journaux": "/dsi/journaux/",
}
SEL = {
    "matricule": "#matricule",
    "mot_de_passe": "#mot_de_passe",
    "valider": "#form-connexion button[type=submit]",
    "categorie": ".categorie-suivie",
    "factures": "table.factures tr",
    "journaux": "ul.journaux a",
}
COLONNES_COMPTE = {"numero": "Facture", "date": "Date", "total": "Total"}
CLE_COMPOSANTS = "composants"             # liste des logiciels dans la réponse de l'API
RE_ISBN = re.compile(r"97[89][\d-]{10,14}")
RE_TOTAL_PDF = re.compile(r"Total\s+TTC\s*:\s*([\d\s  ]+)FCFA", re.I)
RE_JETON_PDF = re.compile(r"Contr[ôo]le\s*:\s*([0-9a-fA-F]+)")

BRUT = config.SORTIES / "brut"            # fichiers téléchargés tels quels (hors Git)


def montant(texte: str | None) -> int | None:
    """« 18 000 FCFA » -> 18000 (supprime tout ce qui n'est pas un chiffre)."""
    chiffres = re.sub(r"\D", "", texte or "")
    return int(chiffres) if chiffres else None


# --- 1. Connexion avec Playwright et découverte de l'API ---------------------
def lancer_navigateur(p):
    """Chromium de Playwright s'il est installé, sinon le Google Chrome du système."""
    try:
        return p.chromium.launch()
    except ErreurPlaywright:
        log.info("Chromium de Playwright absent : utilisation de Google Chrome")
        return p.chromium.launch(channel="chrome")


def connexion_et_decouverte(client: ClientWouri) -> str:
    """Connexion par le formulaire, transfert du cookie de session au client
    HTTP, et renvoi du chemin de l'API JSON appelée par la page d'inventaire."""
    appels_json: list[str] = []

    def observer(rep):
        """Appelée pour chaque réponse reçue par le navigateur."""
        chemin = urlparse(rep.url).path
        client.noter_requete(rep.request.method, chemin, rep.status)
        if (rep.request.resource_type in ("fetch", "xhr")
                and "json" in rep.headers.get("content-type", "")):
            appels_json.append(chemin)

    with sync_playwright() as p:
        navigateur = lancer_navigateur(p)
        contexte = navigateur.new_context(user_agent=config.USER_AGENT)
        # Styles, images et polices sont inutiles à la collecte : non téléchargés.
        contexte.route(re.compile(r"\.(css|png|jpe?g|gif|svg|ico|woff2?)(\?.*)?$"),
                       lambda route: route.abort())
        page = contexte.new_page()
        page.on("response", observer)
        attente_ms = client.delai * 1000

        page.goto(client.base_url + CHEMINS["connexion"])
        page.fill(SEL["matricule"], config.MATRICULE)
        page.fill(SEL["mot_de_passe"], config.MOT_DE_PASSE)
        page.wait_for_timeout(attente_ms)
        page.click(SEL["valider"])
        page.wait_for_load_state("networkidle")
        if urlparse(page.url).path == CHEMINS["connexion"]:
            navigateur.close()
            raise SystemExit("Connexion refusée : vérifiez WOURI_MATRICULE et "
                             "WOURI_MOT_DE_PASSE dans .env")
        log.info("Connecté avec Playwright, page d'arrivée : %s", urlparse(page.url).path)

        page.wait_for_timeout(attente_ms)
        page.goto(client.base_url + CHEMINS["inventaire"])
        page.wait_for_load_state("networkidle")   # attend la fin des appels JavaScript

        for cookie in contexte.cookies():          # le client HTTP hérite de la session
            client.session.cookies.set(cookie["name"], cookie["value"],
                                       domain=cookie["domain"], path=cookie["path"])
        navigateur.close()

    if not appels_json:
        raise RuntimeError("Aucun appel JSON observé sur la page d'inventaire")
    log.info("API de l'inventaire découverte : %s", appels_json[0])
    return appels_json[0]


# --- 2. Espace client : catégorie suivie et liste des factures --------------
def lire_compte(client: ClientWouri) -> tuple[str, list[dict]]:
    rep = client.get(CHEMINS["compte"])
    if urlparse(rep.url).path == CHEMINS["connexion"]:
        raise RuntimeError("Session perdue : le site a redirigé vers la connexion")
    soup = BeautifulSoup(rep.text, "lxml")
    categorie = soup.select_one(SEL["categorie"]).get_text(strip=True)

    lignes = soup.select(SEL["factures"])
    entetes = [th.get_text(strip=True) for th in lignes[0].find_all("th")] if lignes else []
    factures = []
    for tr in lignes:
        lien = tr.find("a", href=True)
        if not lien:                              # ligne d'en-tête
            continue
        cellules = dict(zip(entetes, (td.get_text(strip=True) for td in tr.find_all("td"))))
        factures.append({
            "numero": cellules[COLONNES_COMPTE["numero"]],
            "date": datetime.strptime(cellules[COLONNES_COMPTE["date"]], "%d/%m/%Y").date(),
            "total_liste": montant(cellules.get(COLONNES_COMPTE["total"])),
            "url": urljoin(rep.url, lien["href"]),
        })
    log.info("Catégorie suivie : %s ; %d factures", categorie, len(factures))
    return categorie, factures


# --- 3. Factures PDF ----------------------------------------------------------
def lire_pdf(contenu: bytes) -> dict:
    """Extrait les lignes (tableau), le total TTC et le jeton (texte) d'une facture."""
    lignes = []
    with pdfplumber.open(io.BytesIO(contenu)) as pdf:
        texte = "\n".join(page.extract_text() or "" for page in pdf.pages)
        for page in pdf.pages:
            for tableau in page.extract_tables():
                for cellules in tableau:
                    if cellules and cellules[0] and RE_ISBN.fullmatch(cellules[0].strip()):
                        isbn, titre, quantite, prix_unitaire, total = cellules[:5]
                        lignes.append({"rang": len(lignes) + 1, "isbn": isbn, "titre": titre,
                                       "quantite": montant(quantite),
                                       "prix_unitaire": montant(prix_unitaire),
                                       "total": montant(total)})
    total = RE_TOTAL_PDF.search(texte)
    jeton = RE_JETON_PDF.search(texte)
    return {"lignes": lignes, "total": montant(total.group(1)) if total else None,
            "jeton": jeton.group(1) if jeton else None}


def collecter_factures(client: ClientWouri, liste: list[dict]) -> tuple[list[Facture], list[dict]]:
    dossier = BRUT / "factures"
    dossier.mkdir(parents=True, exist_ok=True)
    valides, rejets = [], []
    for f in liste:
        chemin = urlparse(f["url"]).path
        rep = client.get(chemin)
        (dossier / Path(chemin).name).write_bytes(rep.content)   # copie brute, pour preuve
        try:
            pdf = lire_pdf(rep.content)
            client.enregistrer_jeton(chemin, pdf["jeton"])
            valides.append(Facture(numero=f["numero"], date=f["date"],
                                   total_liste=f["total_liste"], total_affiche=pdf["total"],
                                   lignes=pdf["lignes"], jeton=pdf["jeton"],
                                   collecte_le=date.today()))
        except (ValidationError, ValueError) as e:
            motif = (e.errors(include_url=False, include_context=False)
                     if isinstance(e, ValidationError) else [{"msg": repr(e)}])
            rejets.append({"url": f["url"], "motif": motif})
            log.warning("Facture rejetée %s : %s", f["numero"], motif)
    return valides, rejets


# --- 4. Inventaire par l'API JSON ---------------------------------------------
def collecter_inventaire(client: ClientWouri, chemin_api: str) -> tuple[list[Composant], list[dict]]:
    donnees = client.get(chemin_api).json()
    composants, rejets = [], []
    for brut in donnees.get(CLE_COMPOSANTS, []):
        try:
            composants.append(Composant(**brut, collecte_le=date.today()))
        except ValidationError as e:
            rejets.append({"url": chemin_api, "motif": e.errors(include_url=False,
                                                                include_context=False)})
    log.info("Inventaire : %d composants", len(composants))
    return composants, rejets


# --- 5. Journaux ------------------------------------------------------------------
def telecharger_journaux(client: ClientWouri) -> list[Path]:
    """Télécharge tous les journaux listés sur la page. « mes-acces.log » est en
    temps réel : on l'appelle en dernier pour qu'il contienne toute notre collecte."""
    rep = client.get(CHEMINS["journaux"])
    liens = [urljoin(rep.url, a["href"])
             for a in BeautifulSoup(rep.text, "lxml").select(SEL["journaux"])]
    liens.sort(key=lambda url: "mes-acces" in url)   # mes-acces.log à la fin
    dossier = BRUT / "journaux"
    dossier.mkdir(parents=True, exist_ok=True)
    fichiers = []
    for url in liens:
        chemin = urlparse(url).path
        fichier = dossier / Path(chemin).name
        fichier.write_bytes(client.get(chemin).content)
        fichiers.append(fichier)
        log.info("Journal téléchargé : %s", fichier.name)
    return fichiers


# --- Stockage -------------------------------------------------------------------
def enregistrer(db, categorie: str, factures: list[Facture], composants: list[Composant],
                rejets: list[dict]) -> None:
    jour = date.today().isoformat()
    with open(config.SORTIES / "factures.jsonl", "w", encoding="utf-8") as f:
        for facture in factures:
            f.write(facture.model_dump_json() + "\n")
    with open(config.SORTIES / "inventaire.jsonl", "w", encoding="utf-8") as f:
        for composant in composants:
            f.write(composant.model_dump_json() + "\n")

    db.execute("INSERT OR REPLACE INTO compte(collecte_le, categorie_suivie) VALUES (?, ?)",
               (jour, categorie))
    db.execute("DELETE FROM lignes_facture WHERE collecte_le = ?", (jour,))
    for fa in factures:
        db.execute("INSERT OR REPLACE INTO factures(numero, collecte_le, date, total_liste,"
                   " total_affiche, jeton) VALUES (?, ?, ?, ?, ?, ?)",
                   (fa.numero, jour, fa.date.isoformat(), fa.total_liste, fa.total_affiche,
                    fa.jeton))
        db.executemany("INSERT INTO lignes_facture(numero, collecte_le, rang, isbn, titre,"
                       " quantite, prix_unitaire, total) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                       [(fa.numero, jour, l.rang, l.isbn, l.titre, l.quantite,
                         l.prix_unitaire, l.total) for l in fa.lignes])
    db.executemany("INSERT OR REPLACE INTO inventaire(produit, serveur, collecte_le, libelle,"
                   " version, exposition) VALUES (?, ?, ?, ?, ?, ?)",
                   [(c.produit, c.serveur, jour, c.libelle, c.version, c.exposition)
                    for c in composants])
    db.executemany("INSERT INTO rejets(collecte_le, url, motif) VALUES (?, ?, ?)",
                   [(jour, r["url"], json.dumps(r["motif"], ensure_ascii=False, default=str))
                    for r in rejets])
    db.commit()


def executer(client: ClientWouri) -> dict:
    chemin_api = connexion_et_decouverte(client)
    categorie, liste = lire_compte(client)
    factures, rejets_f = collecter_factures(client, liste)
    composants, rejets_i = collecter_inventaire(client, chemin_api)
    enregistrer(client.db, categorie, factures, composants, rejets_f + rejets_i)
    journaux = telecharger_journaux(client)
    return {"categorie": categorie, "api_inventaire": chemin_api,
            "factures": len(factures), "lignes": sum(len(f.lignes) for f in factures),
            "composants": len(composants), "rejets": len(rejets_f) + len(rejets_i),
            "journaux": [j.name for j in journaux]}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    client = ClientWouri()
    resultat = executer(client)
    print(json.dumps(resultat, ensure_ascii=False, indent=2))
    print(f"{client.nb_requetes} requêtes, {client.nb_429} réponses 429")
