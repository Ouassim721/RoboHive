# Guide de soutenance

## 1. Avant de commencer (10 minutes avant)
1. Fermer les applications lourdes, brancher l'ordinateur, couper les mises à jour.
2. `.\make.cmd demo` : le navigateur s'ouvre sur http://127.0.0.1:8000. Passer en plein écran (F11).
3. Onglet **Soutenance** : lancer le premier chapitre, puis mettre en pause (touche **P**).
4. Plan de secours prêt : onglet Réglages, « Revoir un enregistrement », ou la vidéo enregistrée à l'avance.

Raccourcis : **P** pause, **N** narration (toutes les intentions à l'écran), **flèche droite** un pas,
**Page suivante** et **Page précédente** pour changer de chapitre (une télécommande de présentation fonctionne aussi).

## 2. Le fil de la démonstration (environ 11 minutes)

| # | Chapitre | Montrer | Phrase à dire |
| --- | --- | --- | --- |
| 1 | Visite | Légende, clic sur un robot | « Chaque robot décide lui-même ; voici ce qu'il croit et ce qu'il veut. » |
| 2 | Un camion arrive | Onglet Réception | « Le réseau hésite : il demande à une personne, et il a raison, car il s'était trompé. » |
| 3 | Les robots négocient | Onglet Messages, traits d'enchères | « C'est le Contract Net du cours, message par message. » |
| 4 | Anticiper le pic | Écran partagé | « Mêmes commandes, mêmes robots. Seule l'organisation change. » |
| 5 | Panne de robot | Robot rouge, technicien | « Sa mission repart aux enchères. Réparer reste un métier humain. » |
| 6 | Serveur coupé | Écran partagé | « À gauche tout s'arrête. À droite, un robot est élu. » |
| 7 | À vous de jouer | L'enseignant joue | « Vous avez exactement les mêmes commandes que l'IA. » |
| 8 | Résultats et emplois | Onglet Résultats | « Voici ce que nous avons mesuré, et ce que nous avons supposé. » |

Chaque chapitre repart d'une scène neuve : on peut en sauter un, le recommencer ou changer l'ordre.

## 3. Les huit résultats à retenir

| | Résultat | Chiffres (huit journées simulées) |
| --- | --- | --- |
| D1 | Négocier vaut mieux qu'une règle naïve | 95 % à temps contre 47 % |
| D2 | Réserver les cases supprime les blocages | 0 interblocage contre 190 |
| D3 | Recharger avant le pic | 82 % à temps contre 62 % |
| D4 | Un robot apprend quand se recharger | 79 % à temps ; 94 % des actions de la solution exacte |
| D5 | Sans serveur central, on survit à sa panne | 93 % à temps contre 26 % |
| D6 | L'hybride a le meilleur service | 92 %, contre 90 % (robots) et 85 % (manuel) |
| D7 | Le système encaisse Black Friday et pannes | 52 % contre 8 % ; 95 % contre 37 % |
| D8 | L'IA fait mieux qu'un dispatcher humain simulé | 95 % contre 43 % |

## 4. Parcours du code en dix minutes
Suivre cet ordre, une idée par fichier :
1. `core/engine.py`, `step` : les six étapes d'un pas de temps.
2. `agents/robot.py`, `perceive`, `deliberate`, `act` : le BDI.
3. `communication/protocols/contract_net.py`, `_open` puis `_award` : l'appel d'offres.
4. `agents/robot.py`, `estimate` : comment un robot calcule son prix.
5. `planning/cooperative_astar.py`, `cooperative_path` : A* avec le temps.
6. `safety/safety_layer.py`, `filter_humans` : le dernier mot.
7. `energy/policies.py`, `PredictivePolicy.decide` : recharger avant le pic.
8. `learning/rl/mdp.py` puis `dynamic_programming.py` puis `q_learning.py` : du cours au code.

La correspondance complète est dans `docs/tracabilite_cours.md`.

## 5. Questions probables

**En quoi est-ce de l'IA distribuée, et pas un programme central ?**
Aucun composant ne connaît le plan de tous. Chaque robot calcule son coût, propose, s'engage. La preuve : on coupe le
serveur et le travail continue.

**Un vrai système multi-agents ou une animation ?**
Changez une stratégie en direct : le comportement change. `python -m robohive.cli spade-demo` fait passer les mêmes
messages par de vrais agents SPADE et un serveur XMPP.

**Pourquoi votre solution négociée fait-elle aussi bien que l'optimum ?**
L'algorithme hongrois est optimal à un instant, pas sur la journée. Nos enchères groupées ont en plus le droit de réunir
plusieurs commandes dans une tournée. À format égal (une mission à la fois), Contract Net et hongrois sont équivalents
aux incertitudes près : 83 % et 80 %.

**Le décentralisé est-il toujours meilleur ?**
Non. Sans panne et à demande modérée, le centralisé est un peu plus rapide, avec cinq fois moins de messages.

**Markov est-il respecté dans votre MDP ?**
Approximativement. Nous avons ajouté l'état « pic annoncé » justement pour cela. Voir `docs/mdp_recharge.md`.

**Pourquoi γ = 0,97 et non 0,9 comme dans le TP ?**
Une décision dure dix minutes. Avec 0,9, le robot regarde à peine deux heures devant lui et prépare mal le pic.

**Vos données sont-elles réelles ?**
Les ventes (Online Retail II) et les images (Fashion-MNIST) le sont. Elles donnent la forme de la demande et les
affinités d'achat. Le débit, les durées et les coûts sont des hypothèses, rassemblées dans `configs/`.

**Comment savez-vous que ce n'est pas un coup de chance ?**
Huit journées différentes par variante, les mêmes pour toutes, avec l'écart-type sur les figures. Quand deux
stratégies sont trop proches, nous le disons.

**L'automatisation détruit-elle des emplois ?**
À volume égal, oui : 100 postes deviennent 39 en hybride, 22 en tout-robot. Nous proposons l'hybride et une transition
progressive, sans prétendre que la croissance compense. Voir `docs/impact_societal.md`.

**Qu'est-ce qui n'a pas marché ?**
Le rangement par règles d'association n'apporte presque rien dans notre entrepôt. Le LSTM ne bat pas des arbres de
décision. La politique apprise ne dépasse pas la règle prédictive.

**Et si l'on passe à cent robots ?**
Le nombre de messages du Contract Net augmente avec le nombre de robots. Il faudrait n'interroger que les robots proches.

## 6. Répartir la parole
Une personne pilote l'interface pendant que l'autre commente, puis on échange au chapitre 5. Chacun doit pouvoir
expliquer le Contract Net, l'équation de Bellman et la couche de sécurité.
