# Bilan final — RoboHive (18 décembre 2026)

**Le projet est terminé et la démonstration fonctionne de bout en bout.** Tous les MUST et tous les SHOULD sont faits.
Les 206 tests passent (celui de SPADE est sauté si le serveur Docker est éteint), les huit chapitres de la soutenance ont été joués dans un vrai navigateur sans anomalie, et le
dépôt a été vérifié depuis un clone neuf. Rien n'a été poussé sur GitHub.

## 1. Ce qui a été réalisé

| Module | Statut |
| --- | --- |
| Entrepôt, commandes calées sur de vraies ventes, camions, robots (F1 à F4) | ✅ |
| Six stratégies d'allocation, dont Contract Net et enchères groupées (F5) | ✅ |
| Chemins coopératifs, sans collision ; négociation de passage (F6) | ✅ |
| Quatre politiques de recharge, tarifs, négociation des bornes (F7) | ✅ |
| Prévision : LightGBM, forêt aléatoire, LSTM, équipes à prévoir (F8) | ⚠️ pas de prévision par catégorie : le total suffit aux décisions prises |
| Rangement ABC et règles d'association (F9) | ✅ mais gain mesuré très faible |
| Reconnaissance d'articles par CNN, contrôle humain en cas de doute (F10) | ✅ |
| Humains simulés, trois modes d'exploitation (F11, F12) | ✅ |
| Pannes et réorganisation (F13) | ✅ |
| Messages FIPA-ACL, réseau imparfait, agents SPADE (F14) | ✅ |
| MDP, programmation dynamique, Q-Learning, DQN, fédéré (F15, §7) | ✅ |
| Dimensionnement avec Ray Tune, campagnes Ray (F16, F20) | ✅ |
| Défiez l'IA, interface, narration, replay (F17, F18) | ✅ |
| Emplois et coûts (F19) | ✅ |
| Image Docker « tout en un » | ⚠️ écrite mais pas construite : il ne reste que 13 Go de disque |
| Vue 3D, CBS, stigmergie (COULD) | ❌ non faits, premiers de la liste à couper |

## 2. Comment lancer
```powershell
.\make.cmd demo
```
Le navigateur s'ouvre sur **http://127.0.0.1:8000**. Pour la soutenance :
1. Appuyer sur **Page suivante** : le premier chapitre démarre. Même touche pour les suivants (huit chapitres, environ
   11 minutes). L'onglet **Soutenance** permet d'en choisir un directement.
2. **P** met en pause, **N** affiche les intentions de tous les robots.
3. En cas de souci : onglet Réglages, « Revoir un enregistrement ».

## 3. Résultats clés (huit journées simulées par variante)

| | Résultat | Figure (`experiments/results/figures/`) |
| --- | --- | --- |
| D1 | 95 % de commandes à temps avec les enchères groupées, 47 % avec une règle naïve. Contract Net (83 %) et optimum centralisé (80 %) sont équivalents | `d1_allocation` |
| D2 | 0 interblocage avec les réservations, 190 sans ; aucune collision | `d2_planification` |
| D3 | 82 % à temps avec la recharge prédictive, 62 % en rechargeant à 20 % | `d3_energie` |
| D4 | Le Q-Learning retrouve 94 % des actions de la solution exacte ; 79 % à temps dans l'entrepôt | `d4_politiques` |
| D5 | Serveur central en panne : 93 % à temps en négociant, 26 % en centralisé | `d5_panne_centrale` |
| D6 | Hybride 92 %, tout-robot 90 % (moins cher), manuel 85 % | `d6_modes` |
| D7 | Black Friday : 52 % contre 8 % pour la référence ; pannes de robots : 95 % contre 37 % | `d7_resilience` |
| D8 | 95 % contre 43 % pour un dispatcher humain **simulé** | `d1_allocation` |

**Moins favorable, à assumer à l'oral** : à volume égal, 100 postes deviennent 39 en hybride et 22 en tout-robot. La
politique apprise ne dépasse pas la règle prédictive, et le LSTM ne bat pas des arbres de décision. Les débits, durées
et coûts sont des hypothèses de simulation.

## 4. Où trouver quoi

| Quoi | Où |
| --- | --- |
| Rapport final et un rapport par sprint (0 à 10) | `rapports/2026-12-18_*.pdf` |
| Préparer l'oral : déroulé, parcours du code, questions et réponses | `docs/guide_soutenance.md` |
| Notion du cours → fichier | `docs/tracabilite_cours.md` |
| Emploi, éthique, sources | `docs/impact_societal.md` |
| MDP de la recharge expliqué | `docs/mdp_recharge.md` |
| Choix techniques et raisons | `docs/decisions/` |

## 5. Ce que tu dois faire

1. **Répéter la démo deux fois**, à deux, avec `docs/guide_soutenance.md` ouvert.
2. **Enregistrer une vidéo de secours** : lancer la démo, puis `Win + Maj + R` (Outil Capture d'écran) ou `Win + G`.
   Garder le fichier sur une clé USB. Je n'ai pas pu la produire : il n'y a pas d'outil vidéo installé.
3. **Relire les sources** de `docs/impact_societal.md` avant de les citer. Je les ai relevées par recherche web, sans
   lire les documents en entier ; la source 2 est de seconde main.
4. **Vérifier les noms des auteurs** en première page des rapports (Ouassim Derja, Badreddine Benhila). Pour corriger :
   ligne `#set document` et bandeau de `tools/make_report.py`, puis `.\make.cmd report`.
5. **Publier sur GitHub, si tu le souhaites** : `git push origin main dev --tags`. Les PDF du cours n'y seront pas :
   ils appartiennent à l'enseignant.
6. Facultatif : `.\make.cmd spade` pour montrer de vrais agents SPADE (Docker Desktop lancé).
7. Facultatif : libérer environ 10 Go, puis `docker compose -f docker/docker-compose.yml --profile app up`, pour tester
   la version tout en conteneurs.

## 6. Limites et améliorations
- Monde en cases de cinq mètres, prélèvement robotisé idéalisé, un seul plan pour les mesures principales.
- Huit journées par variante : assez pour les grands écarts, pas pour départager deux stratégies proches.
- Le dispatcher humain est un modèle. Faire jouer quelques camarades à « Défiez l'IA » donnerait de vraies mesures.
- Pour cent robots et plus, il faudrait n'interroger que les plus proches lors des enchères.

## 7. Conseils de préparation
- Savoir expliquer sans notes : le Contract Net, l'équation de Bellman, la couche de sécurité, le rôle de γ.
- Ouvrir d'avance les huit fichiers du parcours de code (section 4 du guide).
- Dire soi-même ce qui n'a pas marché : c'est plus convaincant que d'attendre la question.
- Le jour J : ordinateur branché, autres applications fermées, démo lancée dix minutes avant.
