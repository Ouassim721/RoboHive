# RoboHive

Un entrepôt simulé où douze robots négocient leurs missions, réservent leurs trajets et se rechargent avant les pics,
aux côtés d'une équipe humaine. Tout se voit en direct dans le navigateur.
Projet d'Intelligence Artificielle Distribuée, Master SDA.

![Vue générale](docs/images/overview.png)

## Essayer

Prérequis : Python 3.11, Node.js 20 ou plus. Docker est facultatif (agents SPADE seulement).

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
.\make.cmd setup      # une fois : dépendances et interface   (Linux/macOS : make setup)
.\make.cmd demo       # ouvre http://127.0.0.1:8000
```

Les modèles entraînés sont fournis : rien à télécharger pour la démonstration. L'onglet **Soutenance** lance les huit
chapitres commentés. Raccourcis : **P** pause, **N** narration, **flèche droite** un pas.

## Ce que montre le projet

| | Référence | RoboHive |
| --- | --- | --- |
| Commandes à temps, journée type (contre une allocation FIFO) | 47 % | **95 %** |
| Commandes à temps, serveur central en panne (contre un pilotage centralisé) | 26 % | **93 %** |
| Commandes à temps, pic de demande (contre la recharge à 20 %) | 62 % | **82 %** |
| Interblocages par jour (contre des chemins réactifs) | 190 | **0** |

Moyennes sur huit journées simulées ; débit, durées et coûts sont des hypothèses. Détails et limites dans le
rapport final.

| Même demande, deux organisations | Les robots négocient |
| --- | --- |
| ![Écran partagé](docs/images/split.png) | ![Négociation](docs/images/negotiation.png) |

## Commandes

| Commande | Effet |
| --- | --- |
| `.\make.cmd demo` | interface de démonstration |
| `.\make.cmd run` | une journée sans interface, avec ses indicateurs |
| `.\make.cmd test` | tous les tests |
| `.\make.cmd experiments` | toutes les campagnes et figures (environ 15 minutes) |
| `.\make.cmd data` puis `.\make.cmd train` | télécharge les jeux publics et réentraîne les modèles |
| `.\make.cmd spade` | simulation avec de vrais agents SPADE (Docker requis) |
| `.\make.cmd report` | régénère les rapports PDF |

## Se repérer

| Je cherche | C'est ici |
| --- | --- |
| Comment c'est construit | [docs/architecture.md](docs/architecture.md) |
| Où est telle notion du cours | [docs/tracabilite_cours.md](docs/tracabilite_cours.md) |
| Préparer l'oral | [docs/guide_soutenance.md](docs/guide_soutenance.md) |
| L'effet sur l'emploi | [docs/impact_societal.md](docs/impact_societal.md) |
| Pourquoi tel choix | [docs/decisions/](docs/decisions/) |
| Un mot inconnu | [docs/glossaire.md](docs/glossaire.md) |
| Les rapports datés | [rapports/](rapports/) |

Données : Online Retail II (UCI, CC BY 4.0) et Fashion-MNIST (Zalando Research, MIT).
