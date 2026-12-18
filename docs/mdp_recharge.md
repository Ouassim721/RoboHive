# Le MDP de la recharge d'un robot

Question posée au robot toutes les dix minutes simulées : **travailler, aller charger, ou attendre ?**
Le code est dans `src/robohive/learning/rl/mdp.py`, les nombres dans `configs/learning.yaml`.

## (S, A, P, R, γ)

| Élément | Contenu |
| --- | --- |
| **S**, 240 états | batterie (10 tranches) × demande (faible, normale, pic annoncé, pic en cours) × tarif (plein, creux) × file à la borne (0, 1, 2 ou plus) |
| **A**, 3 actions | travailler, charger, attendre |
| **P** | travailler vide environ 3 % de batterie ; charger en rend 25 %, moins au-dessus de 80 % ; la file peut faire attendre ; demande, tarif et file évoluent au hasard, indépendamment du robot |
| **R** | + travail rendu (2,5 fois plus utile pendant un pic) ; −1 si indisponible pendant un pic ; − électricité ; −30 si la batterie tombe à zéro |
| **γ** | 0,97 : une décision par dix minutes, soit un horizon utile d'environ 5 heures |

Toutes ces valeurs sont des hypothèses de modélisation.

## Propriété de Markov
Il faut que l'état suffise à prévoir la suite, sans connaître le passé. Avec seulement « demande actuelle », ce serait
faux : le robot ne saurait pas qu'un pic approche. L'état **« pic annoncé »**, fourni par la prévision, rétablit la
propriété : c'est le lien entre le module de prévision et l'apprentissage.

Ce qui reste approché : la charge exacte à l'intérieur d'une tranche de 10 %, et la durée restante du pic.

## Rôle de γ
γ dit combien compte l'avenir. La figure `d4_politiques.png` le montre :
- **γ = 0,5** : le robot ne charge que sous 10 %. Il ne voit pas le pic venir.
- **γ = 0,9** (valeur du TP) : il anticipe un peu.
- **γ = 0,97** : il charge jusqu'à 40 % quand un pic est annoncé, jusqu'à 60 % quand la demande est faible, mais
  seulement sous 10 % pendant le pic. C'est la précharge, trouvée sans qu'on l'ait programmée.

## Trois façons de résoudre
1. **Programmation dynamique** (`dynamic_programming.py`) : on connaît P et R, on calcule. *Value Iteration* et
   *Policy Iteration* donnent exactement la même politique ; la seconde en 6 itérations, la première en 605 (γ = 0,97).
2. **Q-Learning** (`q_learning.py`) : on ne connaît ni P ni R, on essaie.
   `Q(s,a) ← Q(s,a) + α [r + γ max Q(s',a') − Q(s,a)]`, avec une exploration ε-greedy décroissante.
3. **DQN** (`dqn.py`) : même principe, un petit réseau remplace le tableau et lit la batterie exacte.

## Q-Learning et programmation dynamique doivent-ils donner la même chose ?
**Oui en théorie**, si l'on apprend sur le même MDP, en visitant tous les états et en diminuant α. Mesuré : après un
million d'essais, 99 % de la valeur optimale et 94 % d'actions identiques (moyenne de trois apprentissages). Les
6 % restants sont des états où deux actions se valent presque.

**Non dans l'entrepôt**, et c'est normal : le vrai environnement n'est pas exactement le MDP simplifié (consommation
selon la charge, trajets, autres robots). Le Q-Learning s'adapte à ce qu'il vit, la programmation dynamique au modèle
qu'on lui a donné.

## Écart assumé avec le TP
Le TP propose α = 0,1 constant et γ = 0,9. Avec un horizon long, α constant empêche Q de se stabiliser : chaque
tirage au sort secoue la table. Nous utilisons `α = max(0,005, 1 / (1 + visites / 100))`, qui vérifie les conditions de
convergence vues en cours tant que le plancher n'est pas atteint.
