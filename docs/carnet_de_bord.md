# Carnet de bord

## 27/11/2026 — Environnement

- **Erreur :** `pip install aiohttp` → `externally-managed-environment`.
  **Cause :** le dossier `.venv` avait été créé sous Windows (`Scripts\`, chemins `C:\Users\...`). Sous Linux, `pip` retombait sur le pip du système, protégé par la PEP 668.
  **Correction :** nouvel environnement Linux `python3 -m venv .venv-linux`. L'option `--break-system-packages` a été écartée car elle risque de casser le Python du système.
- **Erreur :** le `requirements.txt` du cours contenait des paquets système Ubuntu (`ufw`, `cloud-init`…), issus d'un `pip freeze` lancé hors environnement virtuel. Il n'a pas été utilisé.
- **Erreur :** installation interrompue (`connection broken`, puis `THESE PACKAGES DO NOT MATCH THE HASHES`). Réseau instable : un téléchargement tronqué ne correspondait pas à l'empreinte attendue. **Correction :** nouvel essai avec `--retries 10 --timeout 60`.

## 28/11/2026 — Exploration du site et client HTTP

- Fiche personnelle `fiche.env` créée selon la consigne de l'enseignant (matricule KIA-23-2A-181).
- Exploration manuelle avec `curl` : robots.txt, accueil, catalogue, fiche livre, page de connexion.
- **Constat :** le robots.txt interdit `/compte` et `/dsi/`, que les missions 3 et cyber demandent de collecter. **Décision :** accès autorisé et documenté (outil interne de la DSI, authentifié), voir `docs/cadrage.md`.
- **Constat :** le jeton de contrôle change d'une page à l'autre (il dépend du chemin, en plus du matricule et de la date). La table `controles` a donc pour clé `(chemin, jour)`.
- **Trace volontaire :** pendant l'exploration, une rafale de 12 requêtes a provoqué 6 réponses 429 (`Retry-After: 2`), puis un test du client avec délai nul en a provoqué une autre. Ces requêtes apparaissent dans le journal de mes accès ; elles ne font pas partie de la collecte normale.
- Client HTTP `observatoire/client.py` : délai de 1 s, gestion du 429, jetons, journal des requêtes. Testé : 4 pages en 4,0 s, `/recherche` refusé, 429 absorbé après 2 s.

## 28/11/2026 — Mission 2 (catalogue)

- **Erreur évitée :** la première version du modèle exigeait une clé de contrôle ISBN valide. Test sur 40 livres : 30 rejets. Le site génère des ISBN sans clé correcte. **Correction :** on vérifie seulement le format (13 chiffres, préfixe 978/979) ; la clé est signalée par la propriété `isbn_cle_ok`.
- **Erreur :** `BrowserType.launch: Executable doesn't exist ... chromium_headless_shell-1255`. Le Chromium en cache (build 1243) ne correspondait pas à Playwright 1.65.2 et le téléchargement a échoué. **Correction :** utilisation du Google Chrome installé (`channel="chrome"`).
- Test partiel : 20 fiches valides, 0 rejet, 41 requêtes en 40,4 s, 0 réponse 429.
- **Erreur :** `ConnectionRefusedError` au lancement de `python -m observatoire.catalogue`. Le site n'était plus démarré. **Correction :** relancer `python serveur.py` ; le client affiche désormais un message clair (`SystemExit`) au lieu d'une trace d'erreur.
- **Erreur :** `sqlite3.OperationalError: no such table: livres`. Les nouvelles tables n'avaient pas été ajoutées à `SCHEMA` dans `stockage.py`. **Correction :** tables `livres` et `rejets` ajoutées.
- **Erreur prévenue :** `json.dumps` échouait sur les erreurs Pydantic, car leur contexte contient un objet `ValueError`. **Correction :** `e.errors(include_url=False, include_context=False)`.
- **Collecte complète :** 400 livres valides, 0 rejet, 421 requêtes (1 robots.txt + 20 pages de liste + 400 fiches), 0 réponse 429, environ 7 minutes. 420 jetons de contrôle enregistrés (le robots.txt n'en a pas).
- **Correction :** en Histoire, deux livres ont la même note et le même prix (6 500 FCFA) ; leur ordre dans le top 3 n'était pas garanti. Ajout du titre comme troisième critère de tri (`ORDER BY note DESC, prix ASC, titre ASC`).
