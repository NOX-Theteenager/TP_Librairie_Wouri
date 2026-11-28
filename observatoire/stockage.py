"""Base SQLite de l'observatoire. Les tables sont créées si elles manquent :
l'observatoire peut donc repartir d'une base vide (exigence de la soutenance)."""
import sqlite3

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS controles (
    chemin TEXT NOT NULL,
    jeton  TEXT NOT NULL,
    jour   TEXT NOT NULL,
    PRIMARY KEY (chemin, jour)
);
CREATE TABLE IF NOT EXISTS requetes (
    id         INTEGER PRIMARY KEY,
    horodatage TEXT NOT NULL,
    methode    TEXT NOT NULL,
    chemin     TEXT NOT NULL,
    statut     INTEGER,
    duree_ms   INTEGER
);
CREATE TABLE IF NOT EXISTS livres (
    id            INTEGER NOT NULL,
    collecte_le   TEXT    NOT NULL,
    isbn          TEXT    NOT NULL,
    titre         TEXT,
    auteur        TEXT,
    categorie     TEXT,
    prix          INTEGER,
    note          INTEGER,
    en_stock      INTEGER,
    disponibilite TEXT,
    parution      TEXT,
    url           TEXT,
    jeton         TEXT,
    PRIMARY KEY (id, collecte_le)
);
CREATE TABLE IF NOT EXISTS rejets (
    collecte_le TEXT NOT NULL,
    url         TEXT NOT NULL,
    motif       TEXT
);
CREATE TABLE IF NOT EXISTS compte (
    collecte_le      TEXT PRIMARY KEY,
    categorie_suivie TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS factures (
    numero        TEXT NOT NULL,
    collecte_le   TEXT NOT NULL,
    date          TEXT,
    total_liste   INTEGER,
    total_affiche INTEGER,
    jeton         TEXT,
    PRIMARY KEY (numero, collecte_le)
);
CREATE TABLE IF NOT EXISTS lignes_facture (
    numero        TEXT    NOT NULL,
    collecte_le   TEXT    NOT NULL,
    rang          INTEGER NOT NULL,
    isbn          TEXT,
    titre         TEXT,
    quantite      INTEGER,
    prix_unitaire INTEGER,
    total         INTEGER,
    PRIMARY KEY (numero, collecte_le, rang)
);
CREATE TABLE IF NOT EXISTS inventaire (
    produit     TEXT NOT NULL,
    serveur     TEXT NOT NULL,
    collecte_le TEXT NOT NULL,
    libelle     TEXT,
    version     TEXT,
    exposition  TEXT,
    PRIMARY KEY (produit, serveur, collecte_le)
);
"""


def connexion() -> sqlite3.Connection:
    config.SORTIES.mkdir(exist_ok=True)
    con = sqlite3.connect(config.BASE)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con
