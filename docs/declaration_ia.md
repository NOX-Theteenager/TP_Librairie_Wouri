# Déclaration d'usage d'outils d'IA

Outil utilisé : Claude Code (Anthropic), assistant de programmation dans VS Code.

| Date | Demande faite | Résultat conservé | Vérification effectuée |
|---|---|---|---|
| 27/11 | Résoudre l'erreur `externally-managed-environment` | Diagnostic (venv Windows) et nouvel environnement Linux | Import de `aiohttp` testé |
| 28/11 | Analyse du sujet et plan de travail | Plan en 8 étapes | Relu et comparé au sujet |
| 28/11 | Exploration du site par HTTP | Constats sur robots.txt, jetons, limite de débit | Requêtes `curl` relues |
| 28/11 | Écriture du client HTTP (`client.py`, `config.py`, `stockage.py`) | Code conservé | Tests manuels : délai, robots.txt, 429, jetons |
| 28/11 | Modèle Pydantic, collecte du catalogue, stockage JSONL/SQLite, statistiques | Code conservé après correction de la règle ISBN proposée par l'IA (trop stricte) | Tests sur 40 fiches réelles et sur des livres fictifs (départage, doublons, rejets) |
| 28/11 | Brouillons du cadrage (`docs/cadrage.md`) et du rapport (`docs/rapport.md`) | Structure et constats vérifiables conservés | robots.txt des sources publiques relevés avec `curl` |
| 28/11 | Mission 3 : exploration Playwright, `espace_client.py`, modèles facture et composant, adaptation du client | Code conservé ; diagnostic de l'erreur 500 (reportlab manquant côté site) | Exécution complète contre le site ; contrôle des 15 lignes de facture et des 9 jetons en base |
| 28/11 | Mission 4 : module `rapprochement.py` | Code conservé | Exécution sur les données réelles (4 anomalies, vérifiées à la main sur les PDF) ; cas fabriqués pour les contrôles sans occurrence |
| 28/11 | Rédaction du rapport écrit au format Word (`docs/Rapport_Observatoire_Wouri.docx`) | Structure et texte conservés, à relire et compléter ; volets non réalisés signalés comme tels | Chiffres recalculés depuis la base et les journaux ; deux chiffres corrigés (moyenne des visiteurs, période du bingbot) ; audit typographique et validation du fichier |

Règle suivie : le code produit est expliqué avant d'être conservé, et testé contre le site.
