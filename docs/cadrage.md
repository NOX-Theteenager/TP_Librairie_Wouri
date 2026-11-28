# Mission 1 : cadrage des sources

Date des constats : 28/11/2026. Les éléments marqués **[à compléter]** seront vérifiés avant le rendu.

## 1. Vue d'ensemble

| Source | Type de collecte | robots.txt | Conditions / licence | Limite de débit | Données personnelles (loi n° 2024/017) |
|---|---|---|---|---|---|
| Site Wouri, catalogue | Pages Web HTML statiques + bloc JSON-LD | Autorisé | Site d'évaluation, contenu fictif | `Crawl-delay: 1` ; 429 + `Retry-After: 2` au-delà d'environ 6 requêtes rapprochées | Aucune (auteurs fictifs) |
| Site Wouri, espace client (`/compte`) | Pages Web avec connexion + documents PDF | **Interdit** (`Disallow: /compte`) | Accès avec nos identifiants personnels | idem | Matricule, compte client, factures |
| Site Wouri, espace DSI (`/dsi/`) | Page rendue en JavaScript + API JSON (`/dsi/api/inventaire`) ; journaux au format Apache « combined » (fichiers texte) | **Interdit** (`Disallow: /dsi/`) | Accès interne DSI | idem | **Adresses IP et User-Agent** des visiteurs dans les journaux |
| NVD (NIST) | API JSON paginée (`services.nvd.nist.gov/rest/json/cves/2.0`) | Pas de robots.txt pour l'API (404) | Conditions d'utilisation de l'API NVD : données publiques, mention « This product uses the NVD API but is not endorsed or certified by the NVD » | 5 requêtes / 30 s sans clé, 50 / 30 s avec clé ; 6 s conseillées entre deux requêtes | Aucune |
| CERT-FR | Pages Web HTML + export JSON par avis | `Disallow: /pdf`, `/tar`, `/js`, `/fonts`, `/fiche/` ; avis autorisés | Licence ouverte Etalab 2.0 (réutilisation libre avec mention de la source et de la date) | Non publiée : on s'impose 2 s entre deux requêtes | Aucune |
| endoflife.date | API JSON (version bêta) | **[à compléter]** (site injoignable le 28/11 au matin) | Projet communautaire, licence MIT **[à vérifier]** | Non publiée : 1 s entre deux requêtes | Aucune |

## 2. Pages du site Wouri

| Catégorie | Pages | Méthode de collecte |
|---|---|---|
| Statiques | `/`, `/catalogue/page-N.html`, `/livre/<slug>-<id>.html`, `/robots.txt` | `requests` + BeautifulSoup |
| Avec connexion | `/connexion` (formulaire, champ caché `csrf`, réponse 302 vers `/compte`, cookie `session_wouri` HttpOnly, SameSite=Lax) ; `/compte` (catégorie suivie, liste des factures) ; `/compte/factures/<numéro>.pdf` ; `/dsi/` ; `/dsi/journaux/` et ses fichiers `.log` | Connexion avec Playwright (exigé par le sujet), puis cookie de session transmis au client HTTP |
| Rendues en JavaScript | `/dsi/inventaire` : la page arrive avec une `<div id="inventaire">` vide ; le script `/static/inventaire.js` appelle `GET /dsi/api/inventaire` (JSON) et construit le tableau | Appel direct de l'API JSON, découverte automatiquement en observant le trafic du navigateur |
| Interdites et non collectées | `/recherche` | Aucune : inutile pour les missions |

## 3. Décision sur `/compte` et `/dsi/`

Le robots.txt interdit ces deux zones à tous les robots. L'observatoire y accède quand même, pour les raisons suivantes :

- il est commandé par la direction de la Librairie Wouri (contexte du sujet) et exploité par la DSI : c'est un outil interne, pas un robot tiers ;
- il s'authentifie avec un compte nominatif, ce qui le rend identifiable et révocable ;
- le robots.txt s'adresse aux robots d'exploration anonymes et n'est pas un contrôle d'accès ;
- toutes les autres règles restent appliquées dans ces zones : délai de 1 s, `Retry-After`, User-Agent identifiant.

Dans le code, l'exception est limitée et visible : constante `ZONES_AUTORISEES` dans `observatoire/client.py`. Toute autre interdiction (`/recherche`) reste bloquante.

## 4. Données personnelles (loi n° 2024/017)

- **Journaux d'accès :** les adresses IP et les User-Agent sont des données personnelles. Ils ne sont utilisés que pour la sécurité (finalité : analyse de l'incident). Ils ne sont pas publiés, et le rapport quotidien ne montre que l'IP du robot fautif et des agrégats.
- **Espace client :** les factures concernent notre propre compte de test.
- **Notre User-Agent :** il contient notre matricule et notre courriel, envoyés **uniquement** au site Wouri. Les sources publiques reçoivent un User-Agent sans donnée personnelle (`USER_AGENT_PUBLIC`), selon le principe de minimisation.
- **Secrets :** identifiants et clé NVD dans `.env` (droits 600), exclu de Git.

## 5. Rythme de collecte retenu

- **Une exécution par jour, le matin.** C'est le besoin exprimé par la direction, et le catalogue ne change pas plus vite.
- **Site Wouri :** une requête par seconde au plus (`Crawl-delay`), respect de `Retry-After` en cas de 429, une seule collecte à la fois. Une collecte complète du catalogue représente environ 421 requêtes, soit 7 minutes.
- **NVD :** 6 s entre deux requêtes, avec ou sans clé.
- **CERT-FR :** 2 s entre deux requêtes ; avis du mois en cours seulement.
- **endoflife.date :** une requête par composant de l'inventaire, 1 s d'écart.
