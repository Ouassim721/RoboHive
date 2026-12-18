# Journal d'avancement — RoboHive

Reprise après interruption : lire `CLAUDE.md`, puis ce fichier, puis continuer à la première case non cochée.

## Réponses de l'étudiant (18 décembre 2026) : ne jamais les redemander
1. Soutenance : **janvier 2027**. MUST et SHOULD complets ; COULD seulement s'il reste de la marge.
2. Disque presque plein : purge des **caches pip et npm** autorisée et faite.
3. Installations : **oui à tout** (paquets Python dans `.venv`, paquets npm dans `frontend/`, conteneur Docker Prosody).

## Environnement constaté
Windows 11, i5-1335U (12 fils), 31,6 Go de RAM, pas de GPU CUDA, Python 3.11, Node 24, Docker 29, pas de `make`.

## Sprints
- [x] 0 — Fondations
- [x] 1 — Entrepôt et robots
- [x] 2 — Visualisation v1
- [x] 3 — Chemins coopératifs et sécurité
- [x] 4 — SMA et communication
- [x] 5 — Prévision et énergie prédictive
- [x] 6 — Apprentissage par renforcement
- [x] 7 — Humains, modes, réception intelligente
- [x] 8 — Résilience
- [x] 9 — Évaluation et impact
- [x] 10 — Démo et finitions
- [x] Clôture

## Notes techniques utiles
- Le moteur contient déjà, en avance, la logique des sprints 3, 4, 7 (modes) et 8 ; ces sprints les valident et les montrent.
- SPADE : le serveur doit offrir TLS (le client refuse l'authentification en clair). SPADE court-circuite le serveur
  entre agents d'un même processus : `SpadeBus` passe donc par le client XMPP.
- Les PDF de `cours/` sont ignorés par git : le dépôt a un `origin` GitHub et ces supports appartiennent à l'enseignant.
- Projet clôturé le 18 décembre 2026. Bilan et actions restantes : `BILAN_FINAL.md`. Non faits : COULD (3D, CBS,
  stigmergie), prévision par catégorie, construction de l'image Docker complète (disque trop plein).
- `.gitattributes` est indispensable : sans lui, un clone sous Windows rend `models/forecast_gbm.txt` illisible.
