# Impact sur l'emploi, la santé et l'énergie

**En une phrase** : dans notre simulation, automatiser réduit fortement le nombre de postes à volume égal ; le mode
hybride en garde près de deux fois plus que le tout-robot, avec des postes bien moins pénibles et un meilleur service.

## Ce que disent les sources

| Constat | Source |
| --- | --- |
| La préparation de commandes peut représenter jusqu'à 55 % du coût d'exploitation d'un entrepôt. | [1] |
| Les déplacements prennent environ la moitié du temps de préparation. | [2], qui cite Tompkins et al. (1996) |
| Transport et logistique : manutentions manuelles (29 %) et port de charges (19 %) sont les premiers risques. | [3] |
| Environ un tiers des accidents du secteur sont des lombalgies, dues au port de charges dans 43 % des cas. | [4] |
| États-Unis, 1990-2007 : un robot industriel de plus pour mille travailleurs baisse le taux d'emploi de 0,2 point et les salaires de 0,42 %. | [5] |

## Ce que mesure la simulation
Campagnes `modes` et `capacite`, huit journées par mode, mêmes commandes.

| | M1 manuel | M2 robotisé | M3 hybride |
| --- | --- | --- | --- |
| Commandes à temps | 85 % | 90 % | **92 %** |
| Marche par préparateur (10 h) | 6,6 km | 0 | 0 |
| Erreurs de préparation | 6,9 | 0 | 1,6 |
| Coût direct par commande | 15,1 € | **6,0 €** | 7,4 € |
| Capacité maximale (commandes/h) | 37 | 43 | **47** |

Les coûts reposent sur des salaires et des amortissements supposés (`configs/economics.yaml`).

## Emplois : le calcul
On part d'un entrepôt manuel de 100 postes et on calcule les postes nécessaires pour le même volume.

![Postes par métier](../experiments/results/figures/f19_emplois.png)

| | Postes | Pénibilité (0 à 10) |
| --- | --- | --- |
| M1 manuel | 100 | 6,4 |
| M2 robotisé, même volume | 22 | 2,2 |
| M3 hybride, même volume | 39 | 3,0 |
| M3 hybride, capacité gagnée remplie (+26 % de commandes) | 46 | 3,1 |

**Il faudrait 3,2 fois plus de commandes pour que le mode hybride retrouve 100 postes.** La croissance seule ne suffit
donc pas : c'est une conclusion que nous assumons.

**Tient-elle si nos hypothèses sont fausses ?** En faisant varier chacune de ±50 %, le solde reste compris entre
−58 et −49 postes. Le signe ne change jamais.

## Transition proposée
Le mode hybride est retenu parce qu'il offre le meilleur service et le plus de postes d'arrivée.

| Aujourd'hui | Demain | Ce qu'il faut |
| --- | --- | --- |
| Préparateur à pied | Opérateur en station, sans marche | Quelques jours de prise en main |
| | Technicien de maintenance robotique | Une vraie formation qualifiante |
| | Superviseur de flotte, contrôle qualité | Formation interne |
| | Quais et transport, planification | Selon le profil |

Ces débouchés n'absorbent pas tout le monde. Un déploiement responsable suppose donc un rythme lent (départs naturels),
un budget de formation financé par une partie du gain par commande, et une négociation avec les salariés **avant**
l'installation. Les durées de formation sont des ordres de grandeur supposés.

## Éthique et sécurité
- La sécurité passe avant la productivité : un robot s'arrête à l'approche d'une personne. Aucune stratégie ne peut
  contourner cette règle (`safety/safety_layer.py`, testée à chaque pas).
- La fatigue simulée sert à déclencher des pauses, jamais à classer ou sanctionner quelqu'un.
- L'humain garde la main : arrêt d'urgence, affectation manuelle, décision finale sur les articles douteux.
- Apprentissage fédéré : les robots partagent des tables de valeurs, pas leur historique.

## Énergie
Sur la journée à pic, la recharge prédictive coûte 5,59 € d'électricité contre 5,10 € pour la recharge à 20 %, et
envoie 82 % des commandes à temps contre 62 %. Elle n'économise pas d'argent : elle achète de la disponibilité.

## Limites
- Nous ne simulons qu'un entrepôt : pas d'effet sur les concurrents, les fournisseurs, les fabricants de robots.
- Le prélèvement robotisé est idéalisé : saisir un objet quelconque reste difficile en réalité.
- Un horaire de travail par poste, sans distinguer les équipes.

## Références
1. R. de Koster, T. Le-Duc, K. J. Roodbergen (2007), *Design and control of warehouse order picking: a literature
   review*, European Journal of Operational Research 182(2), 481-501.
   https://pure.eur.nl/ws/portalfiles/portal/46713708/DesignandControl_2007.pdf
2. R. de Koster, K. J. Roodbergen, étude de cas de l'entrepôt Ankor (Erasmus University). https://repub.eur.nl/
   Chiffre de seconde main : l'ouvrage de Tompkins n'a pas été consulté.
3. INRS (2023), présentation sur les risques du transport et de la logistique.
   https://inrs.fr/dam/jcr:533f1eca-67b3-4676-9b1d-a5f3d0208d78/2_GOVAERE.pdf
4. INRS, brochure ED 6321. https://inrs.fr/dam/jcr:c2df20ff-fd31-46ea-b141-4c8bb5811950/ed6321.pdf
5. D. Acemoglu, P. Restrepo (2020), *Robots and Jobs: Evidence from US Labor Markets*, Journal of Political Economy.
   https://dspace.mit.edu/handle/1721.1/130324

Ces chiffres ont été relevés par recherche web le 18 décembre 2026 ; à relire dans les documents d'origine avant de
les citer à l'oral.
