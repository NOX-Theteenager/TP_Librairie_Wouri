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
  catalogue.py   mission 2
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

## 3. Difficultés

Voir le carnet de bord (`docs/carnet_de_bord.md`) pour le détail. En résumé : environnement Python cassé (venv Windows), réseau instable pendant les installations, navigateur Playwright non téléchargeable (remplacé par Chrome), règle ISBN trop stricte.

## 4. Limites

- Le catalogue est lu page par page à 1 requête/s : environ 7 minutes pour 400 livres.
- La validation ne contrôle pas la cohérence entre le prix affiché dans la liste et celui du JSON-LD **[à étudier]**.
- **[à compléter]**

## 5. Résultats de la mission 2 (catégorie suivie)

**[à compléter : catégorie, nombre de titres, prix moyen, ruptures, top 3]**

## 6. Réponses aux questions de la section 8

### Q1. Factures présentant des anomalies
**[à compléter en mission 4]** Tableau : facture, ligne (ISBN, titre), prix facturé, prix catalogue, écart ; puis les factures dont le total diffère de la somme des lignes.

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
- **[à compléter : connexion, factures, inventaire, journaux]**
