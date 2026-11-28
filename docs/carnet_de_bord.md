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
