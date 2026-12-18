---
title: "Sprint 2 — Visualisation"
subtitle: "Voir chaque robot travailler, en direct, dans le navigateur"
date: 2026-12-18
output: sprint-02_visualisation
---
# 1. Résumé exécutif
Une commande lance la simulation et ouvre l'interface. On y voit chaque robot, son état, son chemin, sa charge, sa batterie et son intention ; on peut accélérer, mettre en pause, changer de stratégie et provoquer des incidents en direct. L'exigence n°1 du cahier des charges est couverte.

![Vue générale d'une matinée](../../docs/images/overview.png)

# 2. Objectifs et statut
| Objectif | Statut |
| --- | --- |
| Plan animé, légende permanente, contrôle du temps | Atteint |
| Fiche robot (croyances, désirs, intention), journal, indicateurs | Atteint |
| Inspecteur de messages, courbes, réglages en direct | Atteint (en avance) |
| Narration, écran partagé, Défiez l'IA | Première version |
| Chapitres de soutenance | Un chapitre d'essai, les autres au Sprint 10 |

# 3. Ce qui a été construit
Le serveur `api/server.py` fait avancer le moteur et envoie son état par WebSocket. La page est dans `frontend/` : `map/WarehouseView.ts` dessine le plan, `panels/` contient les panneaux.

# 4. Décisions de conception
ADR 007 : un seul processus, deux rythmes d'envoi, deux graphiques alignés plutôt qu'un graphique à deux échelles.

# 5. Lien avec le cours
| Notion | Où la voir |
| --- | --- |
| BDI | Onglet Robot |
| FIPA-ACL, Contract Net | Onglet Messages, traits d'enchères sur le plan |
| Émergence des embouteillages | Écran partagé, case « Trafic cumulé » |

# 6. Résultats
![Même flux de commandes, deux organisations](../../docs/images/split.png)

À 12 h, sur la journée type (graine 1) : 53 commandes emballées pour la référence contre 90 pour RoboHive, 64 interblocages contre 0. C'est une seule exécution, à titre d'illustration.

Trois tests pilotent un vrai navigateur : pause et pas à pas, changement de stratégie, affectation d'une mission à la main.

# 7. Problèmes rencontrés et solutions
- **Camion mis à quai deux fois** : l'arrivée était perçue directement puis annoncée par message. Corrigé dans `agents/dock_manager.py`, vérifié par un test ; les mesures du Sprint 1 ont été refaites.
- **Étiquettes illisibles en écran partagé** : les robots grossissent quand le plan rétrécit.
- **Bulles coupées** au bord du plan : elles restent maintenant dans le cadre.

# 8. Pour comprendre le code
1. `api/session.py` — une ou deux simulations côte à côte.
2. `api/snapshot.py` — ce qui est envoyé à la page.
3. `frontend/src/store.ts` — réception des données.
4. `frontend/src/map/WarehouseView.ts` — dessin du plan.

# 9. Questions probables de l'enseignant
- **L'animation est-elle préenregistrée ?** Non : changer une stratégie modifie aussitôt le comportement. Un mode Replay distinct existe comme secours.
- **La comparaison est-elle équitable ?** Les deux côtés ont la même graine, les mêmes commandes et la même flotte.

# 10. Suite
Sprint 3 : démontrer les chemins coopératifs et la sécurité.
