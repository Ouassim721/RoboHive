---
title: "Sprint 0 — Fondations"
subtitle: "Environnement, données, outils et premier parallélisme"
date: 2026-12-18
output: sprint-00_fondations
---
# 1. Résumé exécutif
Le projet dispose d'un environnement isolé, d'une structure conforme au cahier des charges, d'un serveur XMPP local pour SPADE, d'un générateur de rapports PDF et de données réelles. L'exemple du cours `test_seq.py` / `test_ray.py` a été repris : 8 tâches d'une seconde prennent 8,0 s en séquentiel et 1,01 s avec Ray.

# 2. Objectifs et statut
| Objectif | Statut |
| --- | --- |
| Questions uniques, lecture des cours | Atteint (réponses dans `PROGRESS.md`) |
| Structure, configuration, outils | Atteint |
| Serveur XMPP dans Docker | Atteint, testé par un échange entre deux agents SPADE |
| Données publiques | Atteint (Online Retail II, Fashion-MNIST) |
| Benchmark Ray | Atteint |

# 3. Ce qui a été construit
- `configs/` : toutes les valeurs réglables, vérifiées par Pydantic (`core/config.py`).
- `tools/tasks.py` : une seule définition des commandes, pour Windows et Linux.
- `docker/` : Prosody, accessible uniquement depuis la machine locale.
- `tools/make_layouts.py` : quatre plans d'entrepôt, avec contrôle automatique de l'accessibilité.

# 4. Décisions de conception
ADR 001 (environnement local sans `make`), ADR 002 (Typst plutôt que LaTeX), ADR 003 (un pas de 10 s, une case de 5 m).

# 5. Lien avec le cours
| Notion | Où |
| --- | --- |
| Ray Tasks, `@ray.remote`, `ray.get` | `experiments/ray_hello.py:main` |
| SPADE et XMPP | `docker/xmpp/prosody.cfg.lua`, `communication/spade_bus.py` |

# 6. Résultats
| Exécution | Durée de 8 tâches de 1 s |
| --- | --- |
| Séquentielle | 8,00 s |
| Ray, 8 processus | 1,01 s (accélération 7,9) |

Le démarrage des processus Ray n'est pas compté. Ces tâches ne font qu'attendre : l'accélération sera plus faible sur de vrais calculs, ce que mesurera le Sprint 9.

# 7. Problèmes rencontrés et solutions
- **Disque presque plein** (1,5 Go libres) : caches pip et npm vidés avec l'accord de l'étudiant.
- **Authentification SPADE refusée** : le client exige une liaison chiffrée. TLS a été activé sur le serveur plutôt que d'affaiblir le client.

# 8. Pour comprendre le code
1. `core/config.py:load_config` fusionne défaut, scénario et surcharges, puis valide.
2. `experiments/ray_hello.py:main` compare les deux exécutions.
3. `tools/make_layouts.py` dessine les plans.

# 9. Questions probables de l'enseignant
- **Pourquoi l'accélération n'est-elle pas exactement 8 ?** Envoyer les tâches et rapatrier les résultats a un coût.
- **Pourquoi un serveur XMPP ?** SPADE fait voyager les messages FIPA-ACL sur ce protocole ; chaque agent y possède une adresse.

# 10. Suite
Sprint 1 : l'entrepôt, les robots et les commandes.
