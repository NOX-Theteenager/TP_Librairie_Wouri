"""Mission 4 (1re partie) : rapprochement des factures avec le catalogue.

Chaque ligne de facture est reliée au catalogue par l'ISBN (normalisé : 13
chiffres sans tirets, voir modeles.normaliser_isbn). Cinq contrôles :

- prix          : prix unitaire facturé différent du prix du catalogue ;
- isbn_inconnu  : ISBN absent du catalogue ;
- calcul_ligne  : quantité x prix unitaire différent du total de la ligne ;
- total_facture : somme des lignes différente du « Total TTC » du PDF ;
- total_liste   : total affiché dans /compte différent du total du PDF.

Limite : on compare au prix du catalogue le jour de la collecte, pas à la date
de la facture (le site ne publie pas d'historique des prix).
"""
import json
import logging
from datetime import date

from . import config, stockage

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS anomalies_facture (
    collecte_le    TEXT NOT NULL,
    numero         TEXT NOT NULL,
    rang           INTEGER,          -- NULL pour une anomalie sur la facture entière
    type           TEXT NOT NULL,
    isbn           TEXT,
    titre          TEXT,
    quantite       INTEGER,
    valeur_facture INTEGER,          -- prix facturé, ou total imprimé
    valeur_attendue INTEGER,         -- prix catalogue, ou total recalculé
    ecart          INTEGER           -- valeur_facture - valeur_attendue (par unité pour « prix »)
);
"""


def derniere_collecte(db, table: str) -> str | None:
    # Nom de table interne au code (jamais une donnée extérieure) : f-string sans risque.
    return db.execute(f"SELECT MAX(collecte_le) FROM {table}").fetchone()[0]


def rapprocher(db, jour_factures: str | None = None, jour_catalogue: str | None = None) -> list[dict]:
    jour_factures = jour_factures or derniere_collecte(db, "factures")
    jour_catalogue = jour_catalogue or derniere_collecte(db, "livres")
    if not jour_factures or not jour_catalogue:
        raise SystemExit("Base incomplète : lancez d'abord les missions 2 et 3")
    anomalies = []

    # 1. Contrôles ligne par ligne (LEFT JOIN : garde les lignes sans livre associé)
    lignes = db.execute("""
        SELECT l.numero, l.rang, l.isbn, l.titre, l.quantite, l.prix_unitaire, l.total,
               b.prix AS prix_catalogue
          FROM lignes_facture l
          LEFT JOIN livres b ON b.isbn = l.isbn AND b.collecte_le = ?
         WHERE l.collecte_le = ?
         ORDER BY l.numero, l.rang""", (jour_catalogue, jour_factures)).fetchall()
    for l in lignes:
        base = {"numero": l["numero"], "rang": l["rang"], "isbn": l["isbn"],
                "titre": l["titre"], "quantite": l["quantite"]}
        if l["prix_catalogue"] is None:
            anomalies.append({**base, "type": "isbn_inconnu", "valeur_facture": l["prix_unitaire"],
                              "valeur_attendue": None, "ecart": None})
        elif l["prix_unitaire"] != l["prix_catalogue"]:
            anomalies.append({**base, "type": "prix", "valeur_facture": l["prix_unitaire"],
                              "valeur_attendue": l["prix_catalogue"],
                              "ecart": l["prix_unitaire"] - l["prix_catalogue"]})
        attendu = l["quantite"] * l["prix_unitaire"]
        if l["total"] != attendu:
            anomalies.append({**base, "type": "calcul_ligne", "valeur_facture": l["total"],
                              "valeur_attendue": attendu, "ecart": l["total"] - attendu})

    # 2. Contrôles par facture : totaux
    factures = db.execute("""
        SELECT f.numero, f.total_affiche, f.total_liste, SUM(l.total) AS somme_lignes
          FROM factures f
          JOIN lignes_facture l ON l.numero = f.numero AND l.collecte_le = f.collecte_le
         WHERE f.collecte_le = ?
         GROUP BY f.numero ORDER BY f.numero""", (jour_factures,)).fetchall()
    for f in factures:
        base = {"numero": f["numero"], "rang": None, "isbn": None, "titre": None, "quantite": None}
        if f["total_affiche"] != f["somme_lignes"]:
            anomalies.append({**base, "type": "total_facture", "valeur_facture": f["total_affiche"],
                              "valeur_attendue": f["somme_lignes"],
                              "ecart": (f["total_affiche"] or 0) - f["somme_lignes"]})
        if f["total_liste"] is not None and f["total_liste"] != f["total_affiche"]:
            anomalies.append({**base, "type": "total_liste", "valeur_facture": f["total_liste"],
                              "valeur_attendue": f["total_affiche"],
                              "ecart": f["total_liste"] - (f["total_affiche"] or 0)})
    log.info("%d lignes et %d factures contrôlées : %d anomalies",
             len(lignes), len(factures), len(anomalies))
    return anomalies


def enregistrer(db, anomalies: list[dict]) -> None:
    jour = date.today().isoformat()
    db.executescript(SCHEMA)
    db.execute("DELETE FROM anomalies_facture WHERE collecte_le = ?", (jour,))
    colonnes = ["numero", "rang", "type", "isbn", "titre", "quantite",
                "valeur_facture", "valeur_attendue", "ecart"]
    db.executemany(f"INSERT INTO anomalies_facture(collecte_le, {', '.join(colonnes)})"
                   f" VALUES (?, {', '.join('?' * len(colonnes))})",
                   [(jour, *(a[c] for c in colonnes)) for a in anomalies])
    db.commit()
    with open(config.SORTIES / "anomalies_factures.jsonl", "w", encoding="utf-8") as f:
        for a in anomalies:
            f.write(json.dumps(a, ensure_ascii=False) + "\n")


def fcfa(n: int | None) -> str:
    return "—" if n is None else f"{n:,}".replace(",", " ") + " FCFA"


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    db = stockage.connexion()
    anomalies = rapprocher(db)
    enregistrer(db, anomalies)
    for a in anomalies:
        ligne = f"ligne {a['rang']} ({a['isbn']}, {a['titre']}, x{a['quantite']})" if a["rang"] else "facture entière"
        print(f"{a['numero']} | {a['type']:<13} | {ligne} | facturé {fcfa(a['valeur_facture'])}"
              f" | attendu {fcfa(a['valeur_attendue'])} | écart {fcfa(a['ecart'])}")
    if not anomalies:
        print("Aucune anomalie")
