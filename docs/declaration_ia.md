# Déclaration d'usage d'outils d'IA

Outil utilisé : Claude Code (Anthropic), assistant de programmation dans VS Code.

| Date | Demande faite | Résultat conservé | Vérification effectuée |
|---|---|---|---|
| 27/11 | Résoudre l'erreur `externally-managed-environment` | Diagnostic (venv Windows) et nouvel environnement Linux | Import de `aiohttp` testé |
| 28/11 | Analyse du sujet et plan de travail | Plan en 8 étapes | Relu et comparé au sujet |
| 28/11 | Exploration du site par HTTP | Constats sur robots.txt, jetons, limite de débit | Requêtes `curl` relues |
| 28/11 | Écriture du client HTTP (`client.py`, `config.py`, `stockage.py`) | Code conservé | Tests manuels : délai, robots.txt, 429, jetons |

Règle suivie : le code produit est expliqué avant d'être conservé, et testé contre le site.
