# Rapport : observatoire du SI de la Librairie Wouri

KIA-23-2A-181 · Master 1 Cybersécurité · KEYCE 2026-2027

> Document rempli au fil des missions. Les passages **[à compléter]** attendent les résultats des missions suivantes.

## 1. Architecture

```
observatoire/
  config.py      lecture du .env, User-Agent
  client.py      client HTTP poli (robots.txt, délai, 429, jetons, journal des requêtes)
  stockage.py    schéma SQLite (sorties/observatoire.db)
  modeles.py     modèles Pydantic (validation)
  catalogue.py   mission 2 (catalogue)
  espace_client.py  mission 3 (connexion, factures, inventaire, journaux)
  rapprochement.py  mission 4 (factures / catalogue)
```

Toutes les requêtes vers le site passent par `ClientWouri._envoyer()`. Aucune ne peut donc contourner les règles de collecte, et toutes sont comptées dans la table `requetes`.

## 2. Choix techniques

| Choix | Raison |
|---|---|
| JSON-LD plutôt que le tableau HTML des fiches | Format normalisé (schema.org), moins sensible aux changements de mise en page |
| Pagination par le lien « suivant » | Aucun nombre de pages écrit en dur : fonctionne avec une autre graine |
| Sélecteurs CSS regroupés dans `SEL` | Un seul endroit à corriger si la structure HTML change |
| Clé `(id, collecte_le)` dans `livres` | Un instantané par jour ; relancer le même jour ne crée pas de doublon |
| Requêtes SQL paramétrées (`?`) | Protection contre l'injection SQL |
| ISBN : format vérifié, clé de contrôle seulement signalée | 3 ISBN sur 4 du site ont une clé fausse ; les rejeter fausserait les statistiques |
| `CREATE TABLE IF NOT EXISTS` | Redémarrage possible depuis une base vide |
| Connexion avec Playwright, puis cookie transmis à `requests` | Le sujet impose Playwright pour la connexion ; ensuite, un client HTTP simple suffit, est plus rapide, et garde le délai, les jetons et le comptage |
| Inventaire lu par l'API JSON plutôt que par le HTML rendu | Voir section 5 bis |
| Découverte automatique de l'API (écoute des réponses `fetch`/`xhr` de type JSON) | Si l'API change de chemin dans une nouvelle version du site, le code la retrouve seul |
| Colonnes de la liste des factures lues par leur en-tête (`Facture`, `Date`, `Total`) | Résiste à un changement d'ordre des colonnes |
| PDF conservés dans `sorties/brut/` | Preuve de ce qui a été lu ; ce dossier (journaux avec adresses IP) est exclu de Git |

## 3. Difficultés

Voir le carnet de bord (`docs/carnet_de_bord.md`) pour le détail. En résumé : environnement Python cassé (venv Windows), réseau instable pendant les installations, navigateur Playwright non téléchargeable (remplacé par Chrome), règle ISBN trop stricte.

## 4. Limites

- Le catalogue est lu page par page à 1 requête/s : environ 7 minutes pour 400 livres.
- La validation ne contrôle pas la cohérence entre le prix affiché dans la liste et celui du JSON-LD **[à étudier]**.
- L'extraction des factures repose sur la détection de tableaux par `pdfplumber`. Un PDF sans tableau (texte libre ou image scannée) serait rejeté, pas lu.
- Une facture dont une seule ligne est invalide est rejetée en entier.
- La table `rejets` n'indique pas la mission d'origine ; elle se déduit de l'URL.
- **[à compléter]**

## 5. Résultats de la mission 2 (catégorie suivie)

Catégorie suivie (lue dans l'espace client) : **Poésie**. Collecte du 28/11/2026 : 400 livres valides, 0 rejet.

| Indicateur | Valeur |
|---|---|
| Nombre de titres | 43 |
| Prix moyen | 18 756 FCFA |
| Ruptures de stock | 17 |
| Top 3 (note, puis prix croissant) | 1. L'Heure du Littoral, tome 4 (5/5, 7 500 FCFA) ; 2. La Maison de l'Adamaoua (5/5, 8 000 FCFA) ; 3. La Nuit de Limbé (5/5, 14 250 FCFA) |

Ces valeurs dépendent de la graine et seront recalculées à la soutenance.

## 5 bis. Mission 3 : espace client et inventaire

**Résultats du 28/11/2026 :** catégorie suivie **Poésie** ; 6 factures, 15 lignes, 0 rejet ; 6 composants d'inventaire ; 2 journaux (`incident-2026-11-03.log`, 22 409 lignes ; `mes-acces.log`). Exécution : 18 requêtes, 0 réponse 429, environ 15 s.

**Identification de la requête de l'inventaire.** La page `/dsi/inventaire` arrive avec un conteneur vide. En écoutant les réponses reçues par le navigateur (événement `response` de Playwright, l'équivalent de l'onglet Réseau des outils de développement), on observe que le script `/static/inventaire.js` appelle `GET /dsi/api/inventaire`. La réponse est un JSON : `genere_le`, `controle` (jeton) et `composants` (produit, libellé, version, serveur, exposition).

**Méthode retenue et justification.** On appelle directement cette API avec le client HTTP plutôt que de lire le tableau rendu par le navigateur :
- données déjà structurées (pas d'analyse HTML), avec un identifiant technique (`produit`) utile pour interroger endoflife.date et la NVD ;
- une seule requête au lieu de trois (page, script, API) ;
- pas de navigateur à faire tourner : moins de mémoire et de temps (comparaison chiffrée prévue dans le volet ASI) ;
- la requête passe par le client poli : délai, jeton `controle` enregistré, requête comptée.
Limite : l'API est interne et non documentée, donc elle peut changer. C'est pour cela que son chemin est découvert automatiquement à chaque exécution.

**Emplacement des jetons de contrôle :** balise `<meta name="wouri-controle">` (HTML), clé `controle` (API JSON), ligne `Contrôle : …` dans le texte des PDF. Les journaux `.log` n'en ont pas.

## 6. Réponses aux questions de la section 8

### Q1. Factures présentant des anomalies
Rapprochement par l'ISBN (`observatoire/rapprochement.py`) des 15 lignes des 6 factures avec le catalogue collecté le 28/11/2026. **4 anomalies sur 4 factures.**

**Écarts de prix (prix unitaire facturé ≠ prix du catalogue) :**

| Facture | Ligne | ISBN | Titre | Qté | Prix facturé | Prix catalogue | Écart unitaire | Écart sur la ligne |
|---|---|---|---|---|---|---|---|---|
| 2026-2067 | 1 | 9782653562066 | Les Voix d'Akwa, tome 4 | 2 | 18 750 FCFA | 19 750 FCFA | −1 000 FCFA | −2 000 FCFA |
| 2026-5839 | 2 | 9782812567675 | Le Chant de la Sanaga | 2 | 5 250 FCFA | 5 750 FCFA | −500 FCFA | −1 000 FCFA |
| 2026-7054 | 2 | 9782389624479 | Le Marché de l'Adamaoua, tome 3 | 3 | 15 750 FCFA | 17 250 FCFA | −1 500 FCFA | −4 500 FCFA |

**Total de facture différent de la somme des lignes :**

| Facture | Total TTC imprimé | Somme des lignes | Écart |
|---|---|---|---|
| 2026-9879 | 196 250 FCFA | 200 750 FCFA (75 000 + 83 250 + 42 500) | −4 500 FCFA |

Les quatre anomalies jouent **contre la librairie** : 11 500 FCFA facturés en moins au total. Aucun ISBN inconnu, aucune erreur quantité × prix, et les totaux de la liste `/compte` correspondent aux PDF.

**Limite :** le prix de référence est celui du catalogue le jour de la collecte. Le site ne publie pas d'historique, donc on ne peut pas exclure un changement de prix entre la date de la facture (septembre-octobre) et aujourd'hui. Chaque exécution quotidienne conservant un instantané du catalogue, l'historique se constituera avec le temps.

### Q2. Robot responsable de l'incident du 3 novembre
**[à compléter, volet cyber]** IP, User-Agent, période, nombre de requêtes, débit maximal, pages visées. Différences avec le robot d'indexation (respect du robots.txt et du délai, vérification DNS inverse) et avec les visiteurs (rythme, pages, ressources statiques).

### Q3. Requêtes envoyées et réponses 429
Mesuré par la table `requetes` :

```sql
SELECT date(horodatage) AS jour, COUNT(*) AS requetes, SUM(statut = 429) AS r429
  FROM requetes GROUP BY jour;
```

Collecte du catalogue seule : 1 (robots.txt) + 20 (pages de liste) + 400 (fiches) = **421 requêtes**. **[à compléter avec la collecte complète]**

### Q4. Composants en fin de vie et ordre de mise à jour
**[à compléter, volet ASI]**

### Q5. Comment Wouri pourrait détecter ou limiter notre collecte
- Notre User-Agent contient notre matricule et notre courriel : nous sommes identifiables directement.
- Signature de rythme : une requête toutes les 1,0 s très régulière, à heure fixe chaque matin, sans chargement des CSS ni des images.
- Parcours systématique : pages 1 à 20 dans l'ordre, puis les 400 fiches.
- Jetons de contrôle propres à notre matricule.
- Mesures possibles : limite de débit par IP ou par compte, liste d'autorisation pour l'observatoire interne, durée de session courte, alerte sur le nombre de fiches visitées par heure.

### Q6. Parties du code dépendant de la structure du site
- `catalogue.py` : `PREMIERE_PAGE` et le dictionnaire `SEL` (sélecteurs CSS), la forme `aria-label="N sur 5"` de la note, les intitulés `Parution` et `Disponibilité`, les clés du JSON-LD (`name`, `author.name`, `genre`, `isbn`, `offers.price`, `offers.availability`).
- `client.py` : la balise `<meta name="wouri-controle">`, les chemins `ZONES_AUTORISEES`.
- `espace_client.py` : le dictionnaire `CHEMINS` (`/connexion`, `/compte`, `/dsi/inventaire`, `/dsi/journaux/`) ; le dictionnaire `SEL` (champs `#matricule`, `#mot_de_passe`, bouton du formulaire `#form-connexion`, `.categorie-suivie`, `table.factures`, `ul.journaux a`) ; les intitulés de colonnes `COLONNES_COMPTE` ; le format de date `JJ/MM/AAAA` ; la clé `composants` de l'API ; dans les PDF, l'ordre des colonnes (ISBN, désignation, quantité, prix unitaire, total) et les libellés `Total TTC` et `Contrôle`.
- Le chemin de l'API d'inventaire, lui, n'est **pas** écrit en dur : il est découvert à chaque exécution.
