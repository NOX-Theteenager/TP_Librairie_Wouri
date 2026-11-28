"""Client HTTP « poli » pour le site Wouri.

Toutes les requêtes vers le site passent par ici, ce qui garantit les règles
de la section 4 du sujet :
- User-Agent de la fiche ;
- robots.txt lu et appliqué (avec deux exceptions documentées, voir plus bas) ;
- délai minimal entre deux requêtes (Crawl-delay) ;
- réponse 429 : attente de la durée Retry-After, puis nouvel essai ;
- jeton de contrôle de chaque page enregistré dans la table controles ;
- chaque requête journalisée dans la table requetes (question 3 du rapport).
"""
import logging
import time
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

from . import config, stockage

log = logging.getLogger(__name__)

# Le robots.txt interdit /compte et /dsi/ à tous les robots. L'observatoire est
# l'outil interne de la DSI, commandé par la direction et authentifié avec nos
# propres identifiants : ces deux zones sont donc autorisées explicitement.
# Toute autre interdiction (/recherche par exemple) reste appliquée.
ZONES_AUTORISEES = ("/compte", "/dsi/")

DELAI_MINIMAL = 1.0      # secondes, même si le robots.txt ne demande rien
ESSAIS_MAX = 5           # tentatives après des 429 successifs


class AccesInterdit(Exception):
    """Chemin interdit par le robots.txt."""


class ClientWouri:
    def __init__(self, base_url: str = config.URL):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers["User-Agent"] = config.USER_AGENT
        self.db = stockage.connexion()
        self.nb_requetes = 0
        self.nb_429 = 0
        self._derniere = 0.0
        self.robots = RobotFileParser()
        self.delai = DELAI_MINIMAL
        self._charger_robots()

    # --- robots.txt --------------------------------------------------------
    def _charger_robots(self) -> None:
        try:
            rep = self._envoyer("GET", "/robots.txt", verifier_robots=False)
        except requests.ConnectionError:
            raise SystemExit(f"Site injoignable sur {self.base_url} : lancez d'abord "
                             "« python serveur.py » dans le dossier du site.") from None
        self.robots.parse(rep.text.splitlines())
        demande = self.robots.crawl_delay(config.USER_AGENT)
        if demande:
            self.delai = max(DELAI_MINIMAL, float(demande))
        log.info("robots.txt lu, délai retenu : %.1f s", self.delai)

    def autorise(self, chemin: str) -> bool:
        if chemin.startswith(ZONES_AUTORISEES):
            return True
        return self.robots.can_fetch(config.USER_AGENT, urljoin(self.base_url, chemin))

    # --- envoi ---------------------------------------------------------------
    def get(self, chemin: str, **kw) -> requests.Response:
        return self._envoyer("GET", chemin, **kw)

    def post(self, chemin: str, **kw) -> requests.Response:
        return self._envoyer("POST", chemin, **kw)

    def _envoyer(self, methode: str, chemin: str, verifier_robots: bool = True,
                 **kw) -> requests.Response:
        chemin = self._chemin(chemin)
        if verifier_robots and not self.autorise(chemin):
            raise AccesInterdit(chemin)
        for essai in range(1, ESSAIS_MAX + 1):
            self._patienter()
            debut = time.monotonic()
            rep = self.session.request(methode, self.base_url + chemin,
                                       timeout=30, **kw)
            self._journaliser(methode, chemin, rep.status_code, debut)
            if rep.status_code != 429:
                rep.raise_for_status()
                self.enregistrer_jeton(chemin, self.extraire_jeton(rep))
                return rep
            attente = self._retry_after(rep)
            log.warning("429 sur %s, attente de %.1f s (essai %d)", chemin, attente, essai)
            time.sleep(attente)
        raise RuntimeError(f"Trop de réponses 429 sur {chemin}")

    def _chemin(self, chemin: str) -> str:
        """Accepte une URL complète ou un chemin, renvoie le chemin."""
        if chemin.startswith("http"):
            u = urlparse(chemin)
            chemin = u.path + (f"?{u.query}" if u.query else "")
        return chemin if chemin.startswith("/") else "/" + chemin

    def _patienter(self) -> None:
        reste = self.delai - (time.monotonic() - self._derniere)
        if reste > 0:
            time.sleep(reste)
        self._derniere = time.monotonic()

    def _retry_after(self, rep: requests.Response) -> float:
        valeur = rep.headers.get("Retry-After", "")
        try:
            return max(float(valeur), self.delai)
        except ValueError:
            pass
        try:  # Retry-After peut aussi être une date HTTP
            cible = parsedate_to_datetime(valeur)
            return max((cible - datetime.now(cible.tzinfo)).total_seconds(), self.delai)
        except (TypeError, ValueError):
            return 2 * self.delai

    def _journaliser(self, methode: str, chemin: str, statut: int, debut: float) -> None:
        self.noter_requete(methode, chemin, statut, int((time.monotonic() - debut) * 1000))

    def noter_requete(self, methode: str, chemin: str, statut: int,
                      duree_ms: int | None = None) -> None:
        """Journalise une requête. Public : le navigateur Playwright s'en sert aussi,
        pour que ses requêtes soient comptées comme les nôtres (question 3)."""
        self.nb_requetes += 1
        self._derniere = time.monotonic()   # le délai court à partir de cette requête
        if statut == 429:
            self.nb_429 += 1
        self.db.execute(
            "INSERT INTO requetes(horodatage, methode, chemin, statut, duree_ms)"
            " VALUES (?, ?, ?, ?, ?)",
            (datetime.now().isoformat(timespec="seconds"), methode, chemin, statut, duree_ms))
        self.db.commit()

    # --- jetons de contrôle --------------------------------------------------
    # Emplacements du jeton : balise <meta> (HTML), clé "controle" (API JSON),
    # éventuel en-tête HTTP. Pour les PDF, il est dans le texte : voir espace_client.lire_pdf().
    @staticmethod
    def extraire_jeton(rep: requests.Response) -> str | None:
        for nom, valeur in rep.headers.items():
            if "controle" in nom.lower():
                return valeur
        type_contenu = rep.headers.get("Content-Type", "")
        if "html" in type_contenu:
            meta = BeautifulSoup(rep.text, "lxml").find("meta", attrs={"name": "wouri-controle"})
            if meta:
                return meta.get("content")
        if "json" in type_contenu:
            try:
                donnees = rep.json()
            except ValueError:
                return None
            if isinstance(donnees, dict) and donnees.get("controle"):
                return str(donnees["controle"])
        return None

    def enregistrer_jeton(self, chemin: str, jeton: str | None) -> None:
        if jeton:
            self.db.execute("INSERT OR REPLACE INTO controles(chemin, jeton, jour)"
                            " VALUES (?, ?, ?)", (chemin, jeton, date.today().isoformat()))
            self.db.commit()
