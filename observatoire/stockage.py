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
"""


def connexion() -> sqlite3.Connection:
    config.SORTIES.mkdir(exist_ok=True)
    con = sqlite3.connect(config.BASE)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con
