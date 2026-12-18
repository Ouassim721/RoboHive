# CAHIER DES CHARGES — Projet IAD « RoboHive »

## Entrepôt intelligent multi-agents : robots autonomes qui réceptionnent, rangent, préparent et expédient les commandes, gèrent leur énergie, coopèrent entre eux et avec les humains

> **Module** : Intelligence Artificielle Distribuée (Master SDA)
> **Étudiants** : Ouassim Derja et Badreddine Benhila
> **Destinataire principal** : Claude Code (agent de développement), puis l'étudiant et l'enseignant.
> **Version** : 1.0, 18/12/2026 (projet de **réalisation**, exécution **autonome** par Claude Code)

> ⚠️ **Nature du projet** : c'est un **projet de réalisation**, pas un projet de recherche. On ne vise aucune contribution scientifique. Les comparaisons et mesures servent uniquement à **valider et justifier** le système réalisé (montrer qu'il résout un vrai problème mieux que les solutions classiques et que les humains seuls), pas à produire de la connaissance nouvelle. Priorités : une application qui fonctionne, **une simulation où l'on voit clairement chaque robot travailler**, un code propre et expliqué.

---

## 0. Comment Claude Code doit lire et utiliser ce document

1. Ce document est **la source de vérité** du projet. Lis-le en entier avant d'écrire la moindre ligne de code.
2. Les supports de cours sont dans le dossier du projet (PDF `1_Introduction`, `2_MDP`, `3_PD`, `Architectures_`, `Présentation_-SMA`, `TP-QL-Spade`, et les scripts `test_seq.py` / `test_ray.py`). **Lis-les** : chaque choix technique doit pouvoir être relié à une notion du cours (matrice de traçabilité, §18). Au Sprint 0, déplace-les dans `cours/`.
3. Au **Sprint 0**, crée `CLAUDE.md` (règles permanentes des §13 et §14 : standards de code, mode autonome, rapports, bilan final) et `PROGRESS.md` (journal d'avancement : sprint en cours, tâches faites/restantes, décisions, réponses de l'étudiant). En cas d'interruption, une nouvelle session relit `CLAUDE.md` puis `PROGRESS.md` et reprend exactement là où tu t'étais arrêté.
4. Le projet est **pédagogique** : l'étudiant doit **expliquer chaque ligne de Python** à la soutenance. La lisibilité et les commentaires priment sur la virtuosité.
5. Priorités **MoSCoW** (MUST / SHOULD / COULD) : ne commence jamais un COULD tant qu'un MUST n'est pas terminé, testé et documenté.
6. Aucun chiffre « réel » (coût, salaires, énergie, statistiques logistiques, emplois) sans **source citée** ; sinon il est marqué **« hypothèse de simulation »**.
7. **Mode autonome** (§14) : l'étudiant n'intervient qu'**une seule fois, au début**. Ensuite tu travailles seul jusqu'à la fin. Face à un choix, prends la décision la plus raisonnable, documente-la (ADR) et continue. Ce que tu ne peux pas faire toi-même va dans les « Actions requises de l'étudiant » du bilan final.
8. Vérifie les versions actuelles des bibliothèques (Mesa 3.x, SPADE 4.x, Ray…) avant de coder et note-les dans le rapport du Sprint 0.
9. **Exigence n° 1 de l'étudiant : l'observabilité.** Il doit pouvoir **voir clairement les robots travailler** : qui fait quoi, pourquoi, vers où, avec quelle batterie, avec qui il négocie. Toute fonctionnalité doit avoir une **traduction visuelle** dans l'interface (§10).

---

## 1. Contexte

### 1.1 Le sujet

Un entrepôt de type e-commerce (à la manière des centres de distribution d'Amazon) :

1. **Réception** : des camions livrent des palettes de produits ; des robots les déchargent.
2. **Rangement (put-away)** : les robots rangent chaque produit dans le rayonnage (_shelf_) de sa catégorie, à la bonne place.
3. **Commandes** : quand une commande arrive, un robot va chercher le ou les produits et les apporte à la zone de préparation.
4. **Expédition** : les colis sont chargés dans le camion de livraison correspondant.
5. **Contraintes** : les robots évitent les collisions et les blocages ; leur **batterie** se vide et ils doivent se recharger aux **stations de recharge** de l'entrepôt ; si tous les robots se rechargent au moment d'un pic de commandes, plus personne ne travaille. Il faut donc **prédire les pics** (Machine Learning) et planifier l'énergie de la flotte.

### 1.2 Nom du projet

**RoboHive** : une ruche (_hive_) où chaque robot, comme une abeille, est autonome mais coopère avec les autres pour l'objectif commun. C'est l'image même d'un système multi-agents.

---

## 2. Problématique réelle et objectifs

### 2.1 Problèmes réels adressés

1. **Explosion du e-commerce et exigence de rapidité** : livraison en 24 h, pics extrêmes (soldes, Black Friday, fêtes).
2. **Pénibilité du travail humain** : dans un entrepôt manuel, un préparateur marche de longues distances par jour (donnée à sourcer), avec des charges répétées, d'où fatigue, erreurs et troubles musculo-squelettiques.
3. **Coordination d'une flotte** : sans intelligence collective, des dizaines de robots dans des allées étroites créent bouchons, collisions et interblocages (_deadlocks_).
4. **Énergie** : une batterie mal gérée immobilise un robot au pire moment ; un robot à plat au milieu d'une allée bloque les autres et doit être récupéré par un technicien.
5. **Robustesse** : un système de pilotage centralisé est un point unique de défaillance.
6. **Impact social** : l'automatisation menace des emplois. Le système doit proposer une **transition** (requalification, nouveaux métiers, croissance).

### 2.2 Objectif général

> **Réaliser un entrepôt simulé, observable en temps réel, dans lequel des robots autonomes communiquent, négocient leurs tâches et leurs recharges, évitent collisions et blocages, apprennent à gérer leur énergie et anticipent les pics de commandes, puis démontrer concrètement ce que cette intelligence distribuée apporte par rapport aux humains seuls et aux solutions classiques.**

### 2.3 Objectifs de démonstration (preuves de valeur, mesurées simplement, §9)

- **D1** : l'allocation des tâches par **négociation (Contract Net)** est plus efficace qu'une allocation naïve (premier arrivé / robot le plus proche), et proche de l'optimum centralisé (algorithme hongrois).
- **D2** : la planification de chemins **coopérative** (réservations) élimine collisions et interblocages, contrairement à l'évitement purement réactif.
- **D3** : la gestion **prédictive** de l'énergie (prévision des pics + recharge anticipée) garde assez de robots disponibles au moment du pic, contrairement à la règle « je recharge quand je suis à 20 % ».
- **D4** : un robot apprend par renforcement **quand se recharger** (MDP résolu par programmation dynamique, puis Q-Learning), en lien direct avec le cours et le TP.
- **D5** : les architectures du cours ont des compromis visibles : le **pilotage centralisé** est efficace mais s'effondre si le serveur tombe ; le **P2P** continue ; la communication a un coût.
- **D6** : comparaison des **modes d'exploitation** : humains seuls / robots seuls / **hybride humains + robots** (le meilleur compromis performance-emploi).
- **D7** : le système encaisse un **pic de type Black Friday** et des **pannes** (robot, station, serveur) en se réorganisant.
- **D8** : l'IA fait mieux qu'un **dispatcher humain** (simulé, puis réel avec le mode « Défiez l'IA »).

---

## 3. Périmètre fonctionnel (modules)

### F1 — Plan de l'entrepôt — **MUST**

- Grille 2D paramétrable (ordre de grandeur : 40 × 25 cellules, lisible à l'écran) avec des **zones** :
  - **quais de réception** (camions entrants) et **zone de dépose des palettes** ;
  - **rayonnages par catégorie** (ex. électronique, livres, mode, maison, alimentaire sec, jouets), chaque emplacement ayant une capacité et un taux de remplissage ;
  - **stations de préparation/emballage** (_packing_) ;
  - **quais d'expédition** (camions sortants par destination ou transporteur) ;
  - **stations de recharge** (nombre de places limité) ;
  - **zone de maintenance** ; **zone de contrôle qualité** ;
  - **allées**, dont certaines à **sens unique** (règles de circulation, comme des routes) ; **zones piétonnes humaines**.
- Plan défini en YAML (plusieurs plans fournis : petit, moyen, « méga-entrepôt » pour les tests de charge).
- **Critères** : chargement d'un plan en < 1 s ; test de connexité (tout emplacement est atteignable depuis les quais).

### F2 — Produits, stock et commandes réalistes — **MUST**

- Catalogue de produits (SKU) avec catégorie, poids, volume et popularité.
- **Popularité réaliste (loi de Pareto, analyse ABC)** : peu de produits font la majorité des ventes.
- **Calibration sur données réelles** : jeu public _Online Retail II_ (UCI ML Repository, transactions horodatées d'un vrai e-commerçant). On en tire le **profil horaire et hebdomadaire des commandes**, la **taille des paniers** et la **distribution de popularité des produits**. Citer la source ; si le téléchargement échoue, générateur synthétique documenté comme tel.
- Générateur de commandes horodatées (heure, jour, saison, événements promotionnels type Black Friday), avec **priorités** (standard, express, premium) et **échéances** (heure de départ du camion).
- Inventaire tenu par un **agent d'inventaire** (WMS) qui joue le rôle de **tableau noir (blackboard)** du cours : les robots y lisent et écrivent les emplacements et les quantités.

### F3 — Robots autonomes (AMR) — **MUST**

- Déplacement case par case sur la grille (pas de temps discret), vitesse plus faible quand le robot est chargé.
- États visibles : `IDLE`, `MOVING_TO_PICK`, `PICKING`, `CARRYING`, `DROPPING`, `UNLOADING_TRUCK`, `PUTTING_AWAY`, `GOING_TO_CHARGE`, `WAITING_CHARGER`, `CHARGING`, `BROKEN`, `YIELDING` (cède le passage).
- **Batterie** : consommation selon le déplacement (à vide / chargé), l'arrêt et la manipulation ; recharge à vitesse non linéaire (rapide jusqu'à 80 %, puis plus lente, comme une vraie batterie lithium) ; robot **à plat** = immobilisé jusqu'à intervention d'un technicien humain.
- Capteurs simulés : cellules voisines (obstacles, robots, humains).
- **Architecture d'agent hybride** (cours SMA) : couche réactive (arrêt d'urgence devant un humain ou un obstacle) + couche cognitive (croyances, désirs, intentions : BDI simplifié).
- **Explicabilité** : chaque robot expose son intention courante en langage clair (« Je vais en B-14 chercher 2 × casque audio pour la commande #1042, batterie 63 %, ETA 18 s »).

### F4 — Camions et quais — **MUST**

- **Camions entrants** : arrivée selon un planning avec retards aléatoires ; contenu (palettes de SKU) ; le **gestionnaire de quais** attribue un quai.
- **Camions sortants** : un par transporteur ou destination, avec une **heure de départ** ; une commande non chargée à temps est **en retard** (KPI).
- Déchargement et chargement par les robots (et/ou les humains selon le mode).

### F5 — Allocation des tâches — **MUST**

Tâches : décharger, ranger, prélever (_pick_), apporter à l'emballage, charger un camion, réapprovisionner.
Stratégies interchangeables (patron Stratégie) :
| # | Stratégie | Idée | Rôle |
|---|---|---|---|
| A0 | **FIFO / aléatoire** | La tâche va au premier robot libre | Baseline naïve |
| A1 | **Glouton plus proche** | Le robot libre le plus proche | Heuristique classique |
| A2 | **Centralisé optimal (hongrois)** | Un serveur central résout l'affectation optimale robots ↔ tâches à chaque cycle | Client-serveur ; référence d'efficacité ; point unique de défaillance |
| A3 | **Contract Net Protocol (CNP)** | Le gestionnaire de commandes lance un `CFP` ; les robots répondent par un `PROPOSE` (coût = distance + pénalité batterie + file de tâches + compatibilité de charge) ; le meilleur reçoit `ACCEPT_PROPOSAL`, les autres `REJECT_PROPOSAL` ; le gagnant confirme par `INFORM` à la fin | Cœur SMA / SPADE du cours |
| A4 | **Enchères séquentielles avec regroupement** | Un robot peut enchérir sur un **lot** de commandes proches (_batch picking_) | Amélioration intelligente : un trajet, plusieurs commandes |
| A5 | **Dispatcher humain simulé** | Voir F11 | Comparaison humaine |

- **Réallocation** : si un robot tombe en panne ou doit se recharger d'urgence, il **annule** sa tâche (`CANCEL`) et elle est remise aux enchères.
- **Critères** : les bulles d'enchères sont visibles dans l'interface (§10) ; aucune tâche perdue (test d'intégrité).

### F6 — Planification de chemins multi-agents (MAPF) et anti-collision — **MUST**

| #   | Méthode                                                                         | Idée                                                                                                                                     |
| --- | ------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| P0  | **A\* individuel + évitement réactif**                                          | Chacun planifie seul ; s'il y a un robot devant, il attend. Montre collisions évitées « de justesse », bouchons, **interblocages**       |
| P1  | **Planification priorisée avec table de réservations** (Cooperative A* / WHCA*) | Chaque robot réserve les cellules (x, y, t) de son chemin dans l'espace-temps ; les suivants planifient autour                           |
| P2  | **Négociation locale des conflits**                                             | Deux robots face à face négocient qui cède (`PROPOSE` / `ACCEPT`) selon la priorité de la commande, la batterie et la charge transportée |
| P3  | **COULD — Conflict-Based Search (CBS)**                                         | Solveur centralisé optimal sur un petit nombre de robots, pour comparer                                                                  |

- **Détection et résolution des interblocages** (cycle d'attente) avec un mécanisme visible (le robot qui cède recule ou se range dans une alcôve).
- **Règles de circulation** : allées à sens unique, priorité aux robots chargés, ralentissement près des humains.
- **Critères** : zéro collision avec P1/P2 sur tous les scénarios (test automatisé) ; nombre d'interblocages mesuré pour P0.

### F7 — Gestion de l'énergie et stations de recharge — **MUST**

- Stations de recharge = **agents** avec un nombre de places limité et une **file d'attente**.
- **Négociation de créneau** : le robot envoie un `REQUEST` (niveau de batterie, urgence) ; la station répond `AGREE` avec un créneau, ou `REFUSE` en proposant une autre station ou un horaire.
- Politiques comparées :
  | # | Politique | Idée |
  |---|---|---|
  | E0 | **Seuil fixe** | Recharge à 20 % jusqu'à 100 % (le problème décrit par l'étudiant : plein de robots en charge en même temps) |
  | E1 | **Opportuniste** | Recharge partielle dès qu'un robot est inactif près d'une station |
  | E2 | **Prédictive (ML)** | Utilise la prévision de commandes (F8) : on charge **avant** le pic et on garantit un **nombre minimal de robots disponibles** à chaque créneau |
  | E3 | **Apprise par RL** | Politique apprise (§7) |
- **Tarification de l'électricité heures pleines / heures creuses** (hypothèse de simulation paramétrable) : recharger en heures creuses réduit le coût, mais pas au détriment du service. C'est un vrai compromis, visible.
- **Jauge de disponibilité de la flotte** en direct face à la courbe de demande prévue.

### F8 — Prévision des commandes par Machine Learning — **MUST (base) / SHOULD (DL)**

- Cible : nombre de commandes par tranche de 15 / 30 / 60 min, et par catégorie.
- Variables : heure (encodage cyclique), jour, mois, jours fériés, événements promotionnels, valeurs passées.
- Modèles : **naïf saisonnier (baseline obligatoire)** → Random Forest / Gradient Boosting (LightGBM ou XGBoost) → **SHOULD** : **LSTM/GRU** (PyTorch, petit modèle entraînable sur CPU).
- Validation **chronologique** (pas de fuite du futur).
- Utilisations : (a) gestion prédictive de l'énergie (E2), (b) **planification des équipes humaines** (combien de préparateurs et techniciens par créneau), (c) **dimensionnement** de la flotte, (d) tableau de bord (« pic prévu à 18 h : 14 robots préchargés »).

### F9 — Optimisation du rangement (slotting) — **SHOULD**

- **ABC slotting** : les produits les plus demandés sont rangés près des stations d'emballage.
- **Règles d'association** (market basket analysis, Apriori / FP-Growth) sur les paniers : les produits souvent achetés ensemble sont rangés côte à côte.
- **Avant / après visible** : heatmap des trajets et distance totale parcourue.

### F10 — Reconnaissance des produits par Deep Learning à la réception — **SHOULD**

- Problème réel : à la réception, il faut identifier la catégorie d'un article pour l'envoyer au bon rayonnage.
- **CNN** (PyTorch) entraîné sur **Fashion-MNIST** (10 catégories d'articles de mode, téléchargeable via torchvision) : l'entrepôt RoboHive est présenté comme un entrepôt de **mode e-commerce** pour la partie réception (les autres catégories gardent un étiquetage code-barres simulé).
- Entraînement sur CPU (petit CNN, quelques minutes).
- Dans la simulation : chaque article déchargé a une image ; le CNN prédit la catégorie et une **confiance**.
  - Confiance ≥ seuil : rangement automatique.
  - Confiance < seuil : envoi en **zone de contrôle qualité** où un **humain vérifie** (humain dans la boucle : un emploi conservé et valorisé).
  - Erreur non détectée : produit mal rangé, retrouvé plus tard avec un délai (conséquence mesurée).
- **Visible** : l'image de l'article, la catégorie prédite et la confiance s'affichent dans l'interface à la réception.

### F11 — Agents humains — **MUST**

- **Préparateur humain** (mode manuel et mode hybride) : marche plus lentement qu'un robot, **fatigue** qui augmente avec la distance et les heures (vitesse réduite, taux d'erreur croissant), pauses obligatoires, distance parcourue comptabilisée.
- **Technicien** : intervient sur les robots en panne ou à plat (se déplace, répare, durée d'intervention).
- **Opérateur qualité** : vérifie les articles douteux (F10).
- **Superviseur** : surveille la flotte et peut reprendre la main (arrêt d'urgence, réaffectation manuelle).
- **Dispatcher humain simulé** (baseline A5) : affecte les tâches avec une vision limitée, un temps de décision et de la fatigue.
- **Sécurité** : chaque humain a un **halo de sécurité** ; les robots ralentissent dans la zone et s'arrêtent si un humain est trop proche (règle réactive prioritaire, non contournable).

### F12 — Modes d'exploitation comparés (D6) — **MUST**

| Mode                             | Description                                                                                                                                                                                                                                   |
| -------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **M1 — Manuel**                  | Uniquement des humains (_person-to-goods_) : ils marchent dans les allées pour prélever                                                                                                                                                       |
| **M2 — Robotisé**                | Uniquement des robots (prélèvement automatique simplifié)                                                                                                                                                                                     |
| **M3 — Hybride goods-to-person** | Les robots apportent les produits aux **stations où travaillent des humains**, qui prélèvent et emballent sans marcher (le principe des systèmes de type Kiva). Les humains restent au cœur du système, avec une pénibilité fortement réduite |

Comparaison sur : commandes/heure, délai commande → expédition, retards, erreurs, distance marchée par les humains, coût par commande (hypothèses sourcées), **nombre et type d'emplois**.

### F13 — Résilience et pannes — **SHOULD**

- Injection de pannes en direct : robot en panne au milieu d'une allée (obstacle + tâche réallouée), station de recharge hors service, allée bloquée (produit renversé), camion en retard, **crash du serveur central**, perte de messages.
- Démonstration clé : en mode **centralisé (A2)**, on coupe le serveur, tout s'arrête ; en mode **CNP (A3)**, les robots continuent à se répartir le travail entre eux.
- KPI : temps de récupération, commandes perdues ou retardées.

### F14 — Communication FIPA-ACL et transports — **MUST**

- Messages ACL : `performative`, `sender`, `receiver`, `content`, `ontology`, `conversation_id`, `reply_with`, `in_reply_to`.
- Performatives : `CFP`, `PROPOSE`, `ACCEPT_PROPOSAL`, `REJECT_PROPOSAL`, `REQUEST`, `AGREE`, `REFUSE`, `INFORM`, `QUERY_IF`, `CANCEL`, `FAILURE`.
- **Une interface, deux transports** : `LocalBus` (en mémoire, rapide, pour les campagnes Ray) et `SpadeBus` (vrais agents SPADE sur XMPP, pour la démonstration distribuée). La logique des agents est identique.
- Réseau imparfait simulé : latence, perte de messages, partition. Comptage des messages par type.

### F15 — Apprentissage fédéré de la politique de recharge — **SHOULD**

- Chaque robot apprend sa politique de recharge (Q-Learning) ; un **Parameter Server** (Ray Actor) agrège les Q-tables (moyenne pondérée, FedAvg simplifié) et redistribue.
- Comparaison indépendant vs fédéré (vitesse d'apprentissage). **COULD** : asynchrone et Gossip.

### F16 — Dimensionnement de la flotte avec Ray Tune — **SHOULD**

- Question d'exploitation très concrète : **combien de robots et de stations de recharge** pour tenir un objectif de service (ex. 95 % des commandes expédiées à temps) au moindre coût ?
- Ray Tune explore en parallèle (nombre de robots, nombre de bornes, seuils de batterie) ; résultat affiché sous forme de carte « coût vs taux de service ». C'est l'usage exact de Ray Tune vu en cours, appliqué à un vrai problème de décision.

### F17 — Mode « Défiez l'IA » — **SHOULD**

- Un humain réel (l'enseignant pendant la soutenance !) joue le **dispatcher** : il glisse-dépose les commandes entrantes sur les robots de son choix. En parallèle, sur la même graine, le système CNP gère une copie identique de l'entrepôt. Score en direct : commandes à temps, distance, retards.

### F18 — Tableau de bord et visualisation observable — **MUST**

Voir §10 (exigence n° 1).

### F19 — Analyse socio-économique — **MUST**

Voir §11.

### F20 — Plateforme d'expériences distribuées (Ray) — **MUST**

Voir §9.

---

## 4. Catalogue des agents

| Agent                  | Type (cours SMA)                    | Perceptions                                      | Actions                                                    | Communication                                                     | Framework                  |
| ---------------------- | ----------------------------------- | ------------------------------------------------ | ---------------------------------------------------------- | ----------------------------------------------------------------- | -------------------------- |
| `RobotAgent`           | Hybride (réactif + BDI)             | Cellules voisines, batterie, tâche, réservations | Se déplacer, prendre, déposer, céder, aller charger        | `PROPOSE`, `INFORM`, `REQUEST`, `CANCEL`, négociation de conflits | Mesa + SPADE / LocalBus    |
| `OrderManagerAgent`    | Cognitif                            | Commandes entrantes, échéances                   | Créer des tâches, lancer des `CFP`, regrouper              | Contract Net (initiateur)                                         | SPADE                      |
| `InventoryAgent` (WMS) | Tableau noir                        | Stock, emplacements                              | Réserver un emplacement, mettre à jour le stock            | `QUERY_IF`, `INFORM`                                              | Service                    |
| `ChargingStationAgent` | Réactif + planification de créneaux | Places, file, tarif électrique                   | Allouer un créneau                                         | `REQUEST` → `AGREE` / `REFUSE`                                    | SPADE                      |
| `DockManagerAgent`     | Cognitif                            | Camions, quais, horaires                         | Attribuer les quais, déclencher déchargement et chargement | `INFORM`, `CFP`                                                   | SPADE                      |
| `TruckAgent`           | Réactif                             | Horaire, contenu                                 | Arriver, attendre, partir                                  | `INFORM`                                                          | Mesa                       |
| `FleetSupervisorAgent` | Cognitif centralisé                 | Vue globale                                      | Affectation optimale (A2)                                  | Client-serveur                                                    | Mode centralisé uniquement |
| `HumanPickerAgent`     | Réactif + fatigue                   | Allées, commandes, robots proches                | Marcher, prélever, emballer, faire une pause               | Indirecte                                                         | Mesa                       |
| `TechnicianAgent`      | Réactif                             | Alertes de panne                                 | Se déplacer, réparer, remorquer                            | `INFORM` reçu                                                     | Mesa                       |
| `QualityOperatorAgent` | Réactif                             | Articles douteux                                 | Valider ou corriger la catégorie                           | `INFORM`                                                          | Mesa                       |
| `HumanDispatcherAgent` | Réactif limité                      | Vue partielle, bruitée                           | Affecter les tâches                                        | Aucune                                                            | Mesa                       |
| `ForecastService`      | Service                             | Historique, calendrier                           | Prédire la demande                                         | Client-serveur                                                    | Python                     |
| `ParameterServerActor` | Agrégateur                          | Q-tables                                         | Agréger, redistribuer                                      | Push / Pull                                                       | Ray Actor                  |

> À la soutenance, montrer la distinction **objet vs agent** : une étagère est un objet passif ; un robot est proactif (il prend l'initiative d'aller se recharger avant le pic).

---

## 5. Synthèse des stratégies comparées

| Dimension            | Baseline naïve                  | Classique       | Centralisé     | Distribué / intelligent                        |
| -------------------- | ------------------------------- | --------------- | -------------- | ---------------------------------------------- |
| Allocation           | A0 FIFO                         | A1 plus proche  | A2 hongrois    | **A3 CNP**, **A4 enchères groupées**           |
| Chemins              | P0 A\* réactif                  | —               | P3 CBS (COULD) | **P1 réservations**, **P2 négociation**        |
| Énergie              | E0 seuil 20 %                   | E1 opportuniste | —              | **E2 prédictive**, **E3 RL**                   |
| Humains              | A5 dispatcher humain, M1 manuel | —               | —              | **M3 hybride**                                 |
| Configuration finale | —                               | —               | —              | **Hybride RoboHive** : A4 + P1/P2 + E2/E3 + M3 |

Toutes les stratégies implémentent une interface commune et sont sélectionnées par configuration YAML.

---

## 6. Démonstration phare : architectures de communication (D5)

| Paradigme                     | Implémentation                                                                             | Lien cours                  |
| ----------------------------- | ------------------------------------------------------------------------------------------ | --------------------------- |
| Sans communication            | Robots réactifs, A\* individuel (P0)                                                       | Agents réactifs             |
| Client-serveur                | `FleetSupervisorAgent` (A2)                                                                | Architecture client-serveur |
| P2P direct                    | Contract Net (A3), négociation de conflits (P2)                                            | P2P, SPADE, speech acts     |
| Indirect : tableau noir       | `InventoryAgent` + table de réservations partagée                                          | Blackboard                  |
| Indirect : stigmergie (COULD) | Les robots déposent des « phéromones » sur les cellules encombrées, que les autres évitent | Stigmergie                  |
| Parameter Server              | Apprentissage fédéré de la recharge (F15)                                                  | Parameter Server            |

**Livrable** : un graphique simple **performance vs nombre de messages échangés**, plus un tableau de robustesse (0 %, 10 %, 30 % de perte de messages ; panne du serveur central).

---

## 7. Spécifications ML / RL / DL

### 7.1 MDP de la recharge d'un robot (cours ch. 2)

Documenter explicitement **(S, A, P, R, γ)** dans le code et dans `docs/` :

- **États S** : niveau de batterie discrétisé (ex. 10 niveaux), niveau de demande prévu (faible / moyen / fort / pic), tarif électrique (creux / plein), file à la station la plus proche (0 / 1 / 2+).
- **Actions A** : `travailler` (accepter une tâche), `aller_charger`, `attendre`.
- **Transitions P** : consommation par tâche, recharge par pas de temps, évolution de la demande.
- **Récompense R** : + commande servie ; − forte pénalité si la batterie tombe à zéro (robot immobilisé, technicien mobilisé) ; − pénalité d'indisponibilité pendant un pic ; − coût de l'électricité selon le tarif.
- Discuter la **propriété de Markov** et le rôle de **γ** (court terme : servir maintenant ; long terme : être disponible au pic).

### 7.2 Programmation dynamique (cours ch. 3) — **MUST**

- Sur la version simplifiée du MDP où le **modèle de transition est connu**, résoudre par **Value Iteration** et **Policy Iteration**. Afficher la politique optimale sous forme de **carte lisible** (batterie × demande → action).
- C'est l'illustration parfaite du cours : quand le modèle est connu, on planifie ; quand il ne l'est pas, on apprend (7.3).

### 7.3 Q-Learning (prolongement du TP) — **MUST**

- Dans la simulation complète (modèle inconnu) : `Q(s,a) ← Q(s,a) + α [r + γ max_a' Q(s',a') − Q(s,a)]`, ε-greedy avec décroissance, α = 0,1 et γ = 0,9 par défaut (comme le TP), phases d'apprentissage et d'évaluation séparées, sauvegarde des Q-tables.
- **Comparer la politique apprise à celle de la programmation dynamique** : doivent-elles converger ? Pourquoi peuvent-elles différer ?
- **SHOULD** : DQN (PyTorch, CPU) avec un état continu (batterie exacte, prévision numérique).

### 7.4 Prévision (F8), slotting (F9) et vision (F10)

Spécifiés dans leurs modules. Notebooks reproductibles dans `notebooks/` ; tout doit s'entraîner **sur CPU** pour que le projet soit livré sans intervention. Des notebooks Colab optionnels peuvent être fournis pour des entraînements plus longs.

---

## 8. Scénarios (YAML dans `configs/scenarios/`)

| Scénario                      | Contenu                                                                                    | Sert à                                 |
| ----------------------------- | ------------------------------------------------------------------------------------------ | -------------------------------------- |
| `journee_type`                | Journée complète : réceptions le matin, vagues de commandes, départs de camions programmés | Démo phare                             |
| `black_friday`                | Pic de commandes ×5, camions supplémentaires                                               | D3, D7                                 |
| `pic_energie`                 | Pic de commandes juste après une période où beaucoup de robots ont travaillé               | D3 (le problème décrit par l'étudiant) |
| `arrivee_massive`             | Trois camions entrants en même temps                                                       | Réception, quais                       |
| `panne_robot`                 | Robot en panne dans une allée centrale                                                     | F13                                    |
| `panne_serveur_central`       | Crash du superviseur                                                                       | D5                                     |
| `reseau_degrade`              | 30 % de messages perdus                                                                    | D5                                     |
| `allee_bloquee`               | Produit renversé                                                                           | Replanification                        |
| `nuit_heures_creuses`         | Peu de commandes, électricité bon marché                                                   | Recharge intelligente                  |
| `manuel_vs_hybride_vs_robots` | Même demande, trois modes                                                                  | D6                                     |
| `defiez_ia`                   | Dispatcher humain réel contre CNP                                                          | D8                                     |
| `interblocage`                | Mini-entrepôt conçu pour provoquer des interblocages                                       | D2 (pédagogique)                       |

---

## 9. Métriques et protocole d'évaluation

### 9.1 KPI

- **Service** : commandes traitées par heure, délai commande → expédition (moyen et percentile 95), % de commandes à temps, commandes en retard.
- **Flotte** : taux d'utilisation des robots, temps d'inactivité, distance parcourue (à vide / chargé), **disponibilité** (robots opérationnels / total) au cours de la journée, temps d'attente aux stations.
- **Sûreté** : collisions (doit être 0 en mode intelligent), quasi-collisions, interblocages, arrêts de sécurité près des humains.
- **Énergie** : consommation, coût électrique (heures pleines / creuses), robots tombés à plat.
- **Humains** : distance marchée, niveau de fatigue, erreurs de prélèvement, charge de travail.
- **Qualité** : erreurs de catégorie (F10), produits mal rangés, envois en contrôle qualité.
- **Communication** : messages par seconde et par type.
- **Économie** : coût par commande (hypothèses documentées).

### 9.2 Protocole (simple et honnête, pas un protocole d'article)

- Chaque couple (stratégie × scénario) est exécuté sur **5 à 10 graines**, en parallèle avec **Ray**.
- Résultats : moyenne ± écart-type, en **graphiques clairs** ; **même graine = même flux de commandes** pour comparer équitablement.
- Tout est régénéré par `make experiments`, sans retouche manuelle.
- **Benchmark Ray** (lien avec `test_seq.py` / `test_ray.py`) : temps de la campagne en séquentiel vs Ray selon le nombre de cœurs.
- Ne **jamais** inventer de résultats : tout est mesuré par exécution réelle.

---

## 10. Visualisation : voir clairement les robots travailler (exigence n° 1)

### 10.1 Principes

- **Lisibilité avant tout** : vue 2D de dessus, nette, avec un code couleur constant et une **légende permanente**. Chaque robot doit être identifiable et son activité compréhensible **sans explication orale**.
- **Chaque décision a une trace visuelle** : intention, chemin, enchère, négociation, recharge.
- **Contrôle du temps** : pause, **pas à pas**, ralenti (0,25×) jusqu'à accéléré (50×), pour pouvoir expliquer pendant la soutenance.

### 10.2 Architecture

- **Backend** : FastAPI + WebSocket, qui diffuse l'état (robots, humains, camions, stock, messages, KPI) à chaque pas.
- **Frontend** : application web séparée (Vite + React + TypeScript + PixiJS pour le rendu 2D, plus une bibliothèque de graphiques). Thème sombre soigné, icônes vectorielles, animations interpolées entre les cases (mouvement fluide, pas de « saut »).

### 10.3 Ce que l'on voit à l'écran

**Le plan** :

- zones colorées et étiquetées (Réception, Rayonnages par catégorie, Emballage, Expédition, Recharge, Maintenance, Contrôle qualité) ;
- étagères colorées par catégorie, avec une **jauge de remplissage** ;
- allées à sens unique matérialisées par des flèches discrètes au sol.

**Les robots** :

- identifiant (`R07`) ; **couleur selon l'état** (gris : inactif, bleu : va prélever, vert : transporte, violet : range, orange : va charger, jaune pulsé : en charge, rouge : en panne, blanc clignotant : cède le passage) ;
- **barre de batterie** au-dessus du robot (vert → orange → rouge) ;
- **icône de l'article transporté** (couleur de sa catégorie) ;
- **chemin planifié** en pointillés et **cellules réservées** en transparence (la table de réservations P1 devient visible) ;
- **bulle d'intention** au survol ou en mode « narration » (« Je vais en B-14 chercher la commande #1042 ») ;
- petite animation lors des prises et des déposes.

**Les humains** : silhouettes distinctes avec un **halo de sécurité** ; les robots qui ralentissent dans le halo sont mis en évidence.

**Les camions** : animés aux quais, avec le nombre de palettes restantes et un compte à rebours avant le départ.

**Les communications** :

- **bulles d'enchères Contract Net** : quand une commande arrive, on voit le `CFP` partir, les robots répondre avec leur coût, puis le gagnant mis en surbrillance ;
- **lignes de négociation** entre deux robots en conflit (qui cède et pourquoi) ;
- **inspecteur de messages FIPA-ACL** en direct (filtrable par robot et par performative).

**Les panneaux** :

- **flux des commandes** : chaque commande avec son statut (reçue → attribuée à R07 → prélevée → emballée → chargée), sa priorité et son échéance ;
- **fiche du robot** au clic : état, tâche, batterie (graphique de l'historique), distance, croyances / désirs / intentions, derniers messages ;
- **mode « suivre »** : la caméra suit un robot choisi ;
- **KPI en direct** et **jauge de disponibilité de la flotte vs demande prévue** (on voit les robots se précharger avant le pic) ;
- **heatmap** de trafic dans les allées (avant / après slotting) ;
- **journal d'événements** en langage clair (« 10:42 — R12 en panne en C-08, tâche #1050 remise aux enchères, remportée par R03 ») ;
- **réception** : image de l'article, catégorie prédite par le CNN et confiance (F10) ;
- **panneau de contrôle** : choix des stratégies, vitesse, déclencher un pic, une panne, couper le serveur central, bloquer une allée, régler la perte de messages, ajouter ou retirer des robots en direct.

### 10.4 Modes spéciaux

- **Mode narration** (MUST) : vitesse lente, bulles d'intention affichées en permanence, événements commentés à l'écran. Idéal pour expliquer le fonctionnement pendant la soutenance.
- **Écran partagé** (SHOULD) : même entrepôt, même flux de commandes ; à gauche la baseline (FIFO + A\* réactif + seuil 20 %), à droite RoboHive ; compteurs comparatifs en direct.
- **Défiez l'IA** (SHOULD) : F17.
- **Replay** (SHOULD) : rejouer une simulation enregistrée (secours si la démo live pose problème).
- **COULD** : vue 3D isométrique (Three.js) en option, uniquement si la vue 2D est parfaite.

### 10.5 Scénario de soutenance (~10–12 min de démo, à affiner au dernier sprint)

1. _(1 min)_ Mode narration : visite de l'entrepôt, des zones et des agents.
2. _(1,5 min)_ Un camion arrive : les robots déchargent ; le CNN reconnaît les articles ; un article douteux part en contrôle qualité humain.
3. _(1,5 min)_ Des commandes arrivent : bulles d'enchères Contract Net, chemins et réservations visibles, deux robots négocient un croisement.
4. _(1,5 min)_ La jauge de prévision annonce un pic : les robots se préchargent ; en écran partagé, la baseline se retrouve avec la moitié de sa flotte en charge au mauvais moment.
5. _(1 min)_ Panne d'un robot dans une allée : réallocation et contournement ; un technicien intervient.
6. _(1 min)_ On coupe le serveur central : le mode centralisé s'arrête, le mode CNP continue.
7. _(1,5 min)_ « Monsieur, à vous de jouer » : l'enseignant joue le dispatcher face à l'IA.
8. _(1 min)_ Graphiques de résultats et impact social (modes manuel / robotisé / hybride, emplois).
9. Ensuite : explication du code Python guidée par la matrice de traçabilité.

---

## 11. Impact socio-économique, éthique, limites

### 11.1 Emplois et transition (exigence de l'étudiant)

Produire `docs/impact_societal.md` et `src/robohive/metrics/economics.py` :

- **Scénario de référence** : un entrepôt manuel de N emplois (N = 100 par défaut, paramétrable).
- **Ce que le système change** : moins de marche et de port de charges ; les tâches répétitives passent aux robots.
- **Plan de transition proposé (mode hybride M3, choisi pour cette raison)** :
  - préparateurs → **opérateurs aux stations goods-to-person** (prélèvement et emballage sans marcher) ;
  - → **techniciens de maintenance robotique** (après formation) ;
  - → **superviseurs de flotte** (salle de contrôle, gestion des exceptions, reprise en main) ;
  - → **contrôle qualité** (vérification des articles douteux, F10 : l'humain dans la boucle) ;
  - → **logistique et transport** (quais, chargement, livraison) ;
  - → **analystes de données** et **planificateurs** (prévisions, dimensionnement).
- **Modèle de croissance** : la capacité gagnée (commandes/heure) permet de traiter plus de volume ; ce volume supplémentaire crée de nouveaux postes. Le simulateur calcule la répartition des emplois selon le mode et le volume, avec des **hypothèses explicites et une analyse de sensibilité simple** (le résultat tient-il si une hypothèse varie de ±50 % ?).
- **Afficher** dans l'interface un panneau « Emplois » qui compare M1 / M2 / M3 (nombre et type de postes, pénibilité).

### 11.2 Éthique et sécurité

- Sécurité des humains prioritaire sur la productivité (règle réactive non contournable, testée).
- Pas de surveillance individuelle abusive des salariés : la fatigue simulée sert à **adapter la charge** (pauses, rotation des tâches), pas à sanctionner.
- L'humain garde la main : arrêt d'urgence et reprise manuelle.

### 11.3 Limites (honnêteté, appréciée en soutenance)

- Grille discrète et physique simplifiée, prélèvement robotisé idéalisé (en réalité très difficile pour certains objets), batteries modélisées simplement, coûts approximatifs, écart simulation / réalité.

---

## 12. Architecture technique

### 12.1 Pile technologique (versions à confirmer au Sprint 0)

- **Python 3.11+** (`uv` recommandé, sinon venv/conda).
- **Mesa 3.x** (simulation multi-agents sur grille), **networkx** (graphe de navigation), **numpy / pandas**, **scipy** (`linear_sum_assignment` pour l'algorithme hongrois).
- **SPADE 4.x** (agents FIPA-ACL sur XMPP) : serveur XMPP intégré si disponible, sinon Prosody / ejabberd via **Docker**.
- **Ray** (Core, Actors, Tune).
- **scikit-learn, LightGBM / XGBoost, mlxtend** (règles d'association), **PyTorch + torchvision** (LSTM, CNN, DQN), tous sur CPU.
- **FastAPI + uvicorn + WebSocket** ; frontend **Vite + React + TypeScript + PixiJS**.
- **pydantic + YAML**, **pytest**, **ruff**, journalisation.
- **Docker Compose** : serveur XMPP + backend + frontend.
- **Rapports PDF** : Markdown/Jinja2 → PDF via **Typst** (paquet Python `typst`) ou WeasyPrint dans Docker ; choisir le plus robuste sur la machine de l'étudiant.
- **Google Colab Pro** : optionnel uniquement (Claude Code ne peut pas l'exécuter).

### 12.2 Architecture logicielle

```
               ┌───────────────────── Frontend web (PixiJS) ─────────────────────┐
               │ plan · robots · chemins · bulles CNP · KPI · inspecteur · défi  │
               └───────────────────────────────▲──────────────────────────────────┘
                                               │ WebSocket (état) / REST (commandes)
┌──────────────────────────────────────────────┴──────────────────────────────────────────┐
│ API FastAPI ──► WarehouseEngine (Mesa 3, temps discret)                                  │
│   ├─ Layout (grille, zones)   ├─ Inventory (blackboard)   ├─ Orders / Trucks (YAML)      │
│   ├─ Agents (robots, humains, stations, quais)            ├─ Metrics (KPI, énergie, emplois)│
│   ├─ TaskAllocation (A0–A5) ──► PathPlanning (P0–P3) ──► Safety layer (non contournable)│
│   └─ EnergyPolicy (E0–E3)                                                              │
│                MessageBus (interface) ─┬─ LocalBus (mémoire)                            │
│                                        └─ SpadeBus (XMPP) ◄──► serveur XMPP (Docker)    │
│  ForecastService (ML/DL)  ·  RL (DP, Q-Learning, DQN)  ·  ParameterServer (Ray Actor)   │
│  Vision (CNN Fashion-MNIST)  ·  Slotting (ABC, règles d'association)                     │
└──────────────────────────────────────────────────────────────────────────────────────────┘
Ray local : campagnes (stratégies × scénarios × graines), Ray Tune (dimensionnement), RL fédéré.
```

**Synchronisation simulation / SPADE** : à chaque pas, les agents disposent d'une **fenêtre de décision bornée** (timeout) ; sans réponse à temps, un **comportement de repli sûr** s'applique (le robot attend sur place). Documenter ce choix (défi « synchronisation et cohérence » de l'IAD).

### 12.3 Organisation du répertoire (à respecter)

```
robohive/
├── README.md                  # présentation, installation, lancement en 1 commande, captures
├── CLAUDE.md                  # règles permanentes pour Claude Code (Sprint 0)
├── PROGRESS.md                # journal d'avancement pour reprise après interruption
├── BILAN_FINAL.md             # message de fin de campagne (§14.4)
├── CAHIER_DES_CHARGES_ROBOHIVE.md   # ce document
├── pyproject.toml
├── Makefile                   # make setup | test | run | demo | experiments | report
├── docker/
│   ├── docker-compose.yml
│   └── xmpp/
├── cours/                     # supports de cours fournis
├── configs/
│   ├── default.yaml
│   ├── layouts/               # plans d'entrepôt (petit, moyen, méga, interblocage)
│   ├── scenarios/             # un YAML par scénario (§8)
│   └── experiments/           # campagnes Ray
├── data/ (raw/, processed/)   # non versionné
├── models/                    # Q-tables, poids LSTM / CNN / DQN + fiche du modèle
├── src/robohive/
│   ├── core/                  # config, horloge, graines, événements, journalisation
│   ├── warehouse/             # layout.py, zones.py, shelves.py, inventory.py (blackboard)
│   ├── orders/                # catalog.py, generator.py, orders.py, trucks.py, docks.py
│   ├── agents/                # robot.py, order_manager.py, charging_station.py, dock_manager.py,
│   │                          # fleet_supervisor.py, humans/ (picker, technician, quality, dispatcher)
│   ├── communication/         # acl.py, bus.py, spade_bus.py, network.py,
│   │                          # protocols/ (contract_net.py, charging_negotiation.py, conflict_negotiation.py)
│   ├── allocation/            # fifo.py, nearest.py, hungarian.py, cnp.py, batch_auction.py, human_dispatcher.py
│   ├── planning/              # astar.py, reservation_table.py, cooperative_astar.py, deadlock.py, cbs.py
│   ├── energy/                # battery.py, policies (threshold, opportunistic, predictive, rl), tariffs.py
│   ├── safety/                # zones de sécurité humaines, arrêt d'urgence
│   ├── learning/
│   │   ├── rl/                # mdp.py, dynamic_programming.py, q_learning.py, dqn.py
│   │   ├── federated/         # parameter_server.py
│   │   ├── forecasting/       # features.py, baselines.py, gbm.py, lstm.py, evaluate.py
│   │   ├── slotting/          # abc.py, association_rules.py
│   │   └── vision/            # cnn.py, train.py, classifier_service.py
│   ├── metrics/               # kpis.py, energy.py, humans.py, economics.py (emplois)
│   ├── experiments/           # runner_ray.py, campaigns.py, fleet_sizing_tune.py, plots.py
│   └── api/                   # FastAPI, websocket, schémas
├── frontend/                  # application web (séparée, fine, bien structurée)
├── notebooks/                 # forecasting, rl, vision, analyse des résultats (+ versions Colab optionnelles)
├── experiments/results/       # CSV, figures, tableaux générés
├── tests/                     # unitaires et intégration
├── docs/
│   ├── architecture.md
│   ├── decisions/             # ADR
│   ├── tracabilite_cours.md
│   ├── guide_soutenance.md    # parcours du code + questions probables + réponses
│   ├── impact_societal.md
│   └── glossaire.md
├── rapports/
│   ├── src/
│   ├── AAAA-MM-JJ_sprint-NN_<titre>.pdf
│   └── AAAA-MM-JJ_rapport-final.pdf
└── tools/
    └── make_report.py
```

---

## 13. Standards de code et exigences pédagogiques

1. **Langue** : noms en anglais ; **commentaires, docstrings et documentation en français**.
2. **Chaque module** commence par une docstring : rôle, notion du cours (ex. `[Cours SMA — Contract Net, CFP/PROPOSE]`, `[Cours PD — Value Iteration]`, `[Cours Architectures — Parameter Server]`), lien avec le reste du système.
3. **Chaque classe et fonction** : docstring (rôle, paramètres, retour). Commentaires qui expliquent le **pourquoi**.
4. **Formules et algorithmes** (A\*, Bellman, Q-Learning, hongrois, FedAvg, modèle de batterie) écrits en commentaire au-dessus de leur implémentation, avec la référence.
5. **Simplicité d'abord** : fonctions courtes, une classe = une responsabilité, pas d'abstraction inutile.
6. Typage partout ; `ruff` sans erreur.
7. **Tests** : unitaires pour chaque module MUST (dont : aucune collision, aucune tâche perdue, intégrité du stock, règle de sécurité humaine) ; intégration par scénario ; tout passe avant la fin de chaque sprint.
8. **Reproductibilité** : générateurs à graine ; aucune constante magique (tout dans les YAML).
9. **Performance cible** (indicative) : 30 robots + 10 humains fluides à l'écran ; 100+ robots en mode sans interface pour les campagnes.
10. **Documentation vivante** : `docs/tracabilite_cours.md` et `docs/guide_soutenance.md` mis à jour à chaque sprint.
11. **Git** : le dépôt existe déjà (`.git` présent) ; ne le réinitialise pas. Branche `dev` créée depuis la branche courante, commits fréquents et atomiques (messages en français, style `feat:`, `fix:`, `docs:`…), un tag par fin de sprint. À la clôture, fusion de `dev` dans la branche principale si tous les tests passent. **Aucun `push`**, aucune réécriture d'historique. `.gitignore` pour données, modèles lourds, environnements et secrets.

---

## 14. Processus de travail (autonome)

### 14.1 Mode de travail autonome

1. **Point de départ unique** : pose **en une seule fois** les questions du §14.3, attends les réponses, puis **ne t'arrête plus**.
2. Enchaîne **tous les sprints** (§15) sans demander de validation. Fin de chaque sprint : tests, rapport PDF daté, tag git, mise à jour de `PROGRESS.md`, puis sprint suivant immédiatement.
3. **Face à un choix** : décision la plus raisonnable au regard de ce document, ADR dans `docs/decisions/`, et tu continues.
4. **Face à un blocage** : plans B du §16 ; sinon contournement documenté, noté pour le bilan final, et tu **continues le reste du projet**. Ne reste jamais bloqué.
5. **Ce que tu ne peux pas faire** (Colab, compte à créer, licence à accepter, vérification visuelle humaine) : prépare tout pour que l'étudiant n'ait qu'à exécuter, puis ajoute l'action au bilan final.
6. **Vérifie ton propre travail** : tests, exécution réelle des scénarios, backend lancé (API qui répond, WebSocket qui diffuse), frontend construit sans erreur. Si possible, capture des images de l'interface pour les rapports et le README. Rien n'est « terminé » sans avoir été exécuté.
7. **Reprise** : `PROGRESS.md` mis à jour après chaque tâche significative ; une nouvelle session reprend sans redemander les réponses déjà données.
8. **Sécurité** : n'agis que dans le dossier du projet ; pas de `push` ; pas d'installation système globale sans nécessité ; environnement virtuel et Docker privilégiés.

### 14.2 Rapports datés

- **Un rapport par sprint** : `rapports/AAAA-MM-JJ_sprint-NN_<titre>.pdf`, généré sans pause.
- **Un rapport final** : `rapports/AAAA-MM-JJ_rapport-final.pdf` (système complet, architecture, résultats D1 à D8, correspondance avec le cours, limites, améliorations).
- Générés par `tools/make_report.py`. Contenu « intelligent », pas une liste de fichiers :
  1. **Résumé exécutif** (5 lignes) : ce qui marche maintenant et ce que ça apporte.
  2. **Objectifs du sprint** et statut (atteint / partiel / reporté, avec la raison).
  3. **Ce qui a été construit** : schéma, modules principaux, **captures de la simulation**.
  4. **Décisions de conception** : options, choix, justification, conséquences (renvoi aux ADR).
  5. **Lien avec le cours** : notions mobilisées et où les trouver dans le code (fichier:fonction).
  6. **Résultats** : KPI, figures, tests.
  7. **Problèmes rencontrés et solutions.**
  8. **Pour comprendre le code** : parcours guidé des 3 à 5 fonctions clés du sprint.
  9. **Questions probables de l'enseignant**, avec des éléments de réponse.
  10. **Points en suspens** et plan du sprint suivant.

### 14.3 Questions à poser une seule fois, au début

Détecte d'abord toi-même OS, cœurs CPU, RAM, versions de Python / Node / Docker, Docker Desktop lancé ou non, état du dépôt git. Puis demande en un seul message uniquement :

1. **Date de soutenance** (pour calibrer le périmètre MoSCoW).
2. Accord pour installer les dépendances manquantes (Python, Node.js) et utiliser Docker.
3. Toute autre information indispensable identifiée à la lecture des cours.
   Consigne les réponses dans `PROGRESS.md`. Sans réponse : valeur par défaut raisonnable, notée, et tu continues.

### 14.4 Bilan final (obligatoire, en fin de campagne)

Écris `BILAN_FINAL.md` **et** affiche son contenu dans ton dernier message, clairement :

1. **Ce qui a été réalisé** : modules et fonctionnalités avec statut (✅ terminé et testé / ⚠️ partiel + raison / ❌ non réalisé + raison).
2. **Comment lancer** : commandes exactes, URL de l'interface, marche à suivre du scénario de soutenance.
3. **Résultats clés** (D1 à D8) avec renvoi aux figures.
4. **Où trouver quoi** : rapports PDF (avec dates), guide de soutenance, traçabilité cours ↔ code.
5. **Actions requises de l'étudiant pour aller plus loin** (s'il y en a) : liste **numérotée, précise et exécutable** (commande ou manipulation exacte, raison, ce que ça débloque).
6. **Limites connues et idées d'amélioration.**
7. **Conseils de préparation** : lire `docs/guide_soutenance.md`, répéter la démo, enregistrer une vidéo de secours.

---

## 15. Planning des sprints (enchaînés sans pause, ajustables selon la date de soutenance)

| Sprint                                           | Contenu                                                                                                                                                                                                                                                 | Priorité                       | Définition de « terminé »                                       |
| ------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------ | --------------------------------------------------------------- |
| **0 — Fondations**                               | Questions uniques (§14.3), lecture des cours, structure du dépôt, `CLAUDE.md`, `PROGRESS.md`, branche `dev`, environnement, Docker (XMPP), outils, générateur de rapports PDF, benchmark Ray « hello world » (reprise de `test_seq.py` / `test_ray.py`) | MUST                           | `make setup` et `make test` passent ; premier rapport PDF       |
| **1 — Entrepôt et robots**                       | F1 plan, F2 catalogue et commandes (calibration Online Retail II), F3 robots + batterie, F4 camions et quais, A0/A1, P0, E0, KPI de base                                                                                                                | MUST                           | Journée simulée sans interface, stock cohérent, KPI exportés    |
| **2 — Visualisation v1**                         | API FastAPI + WebSocket, frontend : plan, robots colorés par état, batteries, chemins, camions, flux de commandes, contrôle du temps (pause, pas à pas, vitesse), légende                                                                               | MUST                           | On voit clairement les robots travailler, lancé en une commande |
| **3 — Chemins coopératifs et sécurité**          | F6 P1 réservations + P2 négociation + détection d'interblocages, F11 humains + halo de sécurité, scénario `interblocage`                                                                                                                                | MUST                           | Zéro collision testé ; réservations et négociations visibles    |
| **4 — SMA et communication**                     | F14 (ACL, LocalBus, SpadeBus, réseau imparfait), A3 Contract Net, A2 hongrois centralisé, A4 enchères groupées, F7 négociation de créneaux de recharge, bulles d'enchères et inspecteur ACL                                                             | MUST                           | Stratégies sur les deux transports ; bulles CNP visibles        |
| **5 — Prévision et énergie prédictive**          | F8 (baselines, GBM, LSTM), E1, E2, jauge de disponibilité vs demande prévue, tarifs électriques, scénario `pic_energie`                                                                                                                                 | MUST                           | Les robots se préchargent avant le pic, visible et mesuré       |
| **6 — Apprentissage par renforcement**           | MDP documenté, Value / Policy Iteration (carte de politique), Q-Learning (E3), comparaison PD vs QL ; SHOULD : DQN, F15 fédéré (Parameter Server)                                                                                                       | MUST / SHOULD                  | Politiques comparées ; courbes d'apprentissage                  |
| **7 — Humains, modes et réception intelligente** | F12 modes M1 / M2 / M3, A5 dispatcher humain simulé, F10 CNN Fashion-MNIST + contrôle qualité humain, F9 slotting (ABC + règles d'association)                                                                                                          | MUST / SHOULD                  | Comparaison des 3 modes ; CNN visible à la réception            |
| **8 — Résilience**                               | F13 pannes (robot, station, allée, serveur central en direct), réallocation, technicien                                                                                                                                                                 | SHOULD                         | Démonstration de panne du central ; tableau de robustesse       |
| **9 — Évaluation et impact**                     | Campagnes Ray, graphiques D1 à D8, F16 dimensionnement Ray Tune, F19 emplois et économie (panneau Emplois), configuration finale hybride                                                                                                                | MUST                           | Tout régénérable par `make experiments`                         |
| **10 — Démo et finitions**                       | Mode narration, écran partagé, F17 Défiez l'IA, replay, polissage visuel, scénario de soutenance scripté, guide de soutenance final, README avec captures                                                                                               | MUST (narration, doc) / SHOULD | Démo complète exécutée de bout en bout sans erreur              |
| **Clôture**                                      | Rapport final daté, fusion `dev` → branche principale si les tests passent, `BILAN_FINAL.md` et message final (§14.4)                                                                                                                                   | MUST                           | Bilan affiché à l'étudiant                                      |

> Si le temps manque, couper dans cet ordre : vue 3D, CBS, stigmergie, DQN, apprentissage fédéré, slotting par règles d'association. **Ne jamais couper** : visualisation claire et mode narration, Contract Net, chemins sans collision, énergie prédictive, comparaison aux humains et des 3 modes, code commenté, guide de soutenance, rapports et bilan final.

---

## 16. Risques et plans de secours

| Risque                                                                 | Plan B                                                                                               |
| ---------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| SPADE / XMPP instable ou lent                                          | `LocalBus` pour les campagnes ; SPADE pour la démo avec moins d'agents ; serveur XMPP en Docker      |
| Interface lente avec beaucoup de robots                                | Réduire le nombre d'éléments affichés, rendu PixiJS par lots, mode sans interface pour les campagnes |
| Interblocages persistants                                              | Priorités fixes de secours, alcôves de garage, durée d'attente maximale puis replanification         |
| Le RL n'apprend pas                                                    | Vérifier la récompense, réduire l'espace d'états, s'appuyer sur la politique de PD comme référence   |
| Téléchargement de données impossible (Online Retail II, Fashion-MNIST) | Générateur synthétique documenté ; téléchargement manuel ajouté aux actions du bilan final           |
| Entraînement trop long sur CPU                                         | Modèles plus petits ; notebook Colab optionnel mentionné dans le bilan                               |
| Docker Desktop non lancé                                               | Serveur XMPP intégré à SPADE ou `LocalBus` seul ; signaler dans le bilan comment activer SPADE       |
| Démo live qui plante le jour J                                         | Mode replay et vidéo de secours                                                                      |
| Dépassement du temps                                                   | MoSCoW strict (§15)                                                                                  |

---

## 17. Critères d'acceptation finaux (checklist de soutenance)

- [ ] `make demo` (ou `docker compose up`) lance toute la démo ; **on voit clairement chaque robot travailler** (état, batterie, chemin, tâche, intention).
- [ ] Mode narration et contrôle du temps (pause, pas à pas, vitesse) fonctionnels.
- [ ] Contract Net visible (bulles d'enchères) et comparé à FIFO, au plus proche et au hongrois centralisé.
- [ ] Zéro collision avec la planification coopérative ; interblocages démontrés et résolus.
- [ ] Gestion d'énergie prédictive visible (préchargement avant le pic) et comparée au seuil fixe.
- [ ] MDP de recharge résolu par programmation dynamique **et** appris par Q-Learning (lien TP).
- [ ] Prévision ML validée chronologiquement contre une baseline ; au moins une méthode Deep Learning (LSTM ou CNN) intégrée.
- [ ] Humains simulés (préparateurs, techniciens, contrôle qualité, dispatcher) et comparaison M1 / M2 / M3.
- [ ] Panne du serveur central démontrée (centralisé vs P2P).
- [ ] Résultats mesurés sur plusieurs graines, en graphiques, régénérables automatiquement.
- [ ] Analyse d'impact (emplois, pénibilité, énergie) avec sources, hypothèses et limites.
- [ ] Tous les tests passent ; code commenté en français avec renvois au cours.
- [ ] Rapports PDF datés (sprints + final) dans `rapports/` ; `docs/guide_soutenance.md` et `docs/tracabilite_cours.md` complets.
- [ ] `BILAN_FINAL.md` présent et affiché à l'étudiant, avec la liste précise des actions qui lui restent (s'il y en a).

---

## 18. Matrice de traçabilité cours ↔ projet (à compléter avec les chemins exacts)

| Notion du cours                                                                    | Support                      | Où dans le projet                                                                             |
| ---------------------------------------------------------------------------------- | ---------------------------- | --------------------------------------------------------------------------------------------- |
| Agent, autonomie, proactivité, objet vs agent                                      | SMA                          | `agents/robot.py` (vs étagère passive)                                                        |
| Agents réactifs / cognitifs / hybrides                                             | SMA                          | humains et camions (réactifs), gestionnaire de commandes (cognitif), robots (hybrides)        |
| Interaction directe (ACL) / indirecte (tableau noir, stigmergie)                   | SMA                          | `communication/`, `warehouse/inventory.py`, `planning/reservation_table.py`                   |
| Speech acts : CFP, PROPOSE, ACCEPT, REJECT, REQUEST, AGREE, REFUSE, INFORM, CANCEL | SMA                          | `communication/acl.py`, `protocols/`                                                          |
| Coordination, coopération, négociation                                             | SMA                          | `allocation/cnp.py`, `protocols/conflict_negotiation.py`, `protocols/charging_negotiation.py` |
| Engagements et confiance                                                           | SMA                          | engagement du gagnant CNP, `CANCEL` et réallocation                                           |
| Mesa (simulation de masse, émergence)                                              | Architectures                | `WarehouseEngine`, émergence des bouchons dans les allées                                     |
| SPADE (agents qui négocient)                                                       | Architectures / TP           | `communication/spade_bus.py`                                                                  |
| Ray Tasks / Actors / Tune                                                          | Architectures, `test_ray.py` | `experiments/runner_ray.py`, `fleet_sizing_tune.py`, `federated/parameter_server.py`          |
| Client-serveur                                                                     | Architectures                | `FleetSupervisorAgent`, `ForecastService`                                                     |
| P2P                                                                                | Architectures                | Contract Net, négociation de conflits                                                         |
| Parameter Server                                                                   | Architectures                | `federated/parameter_server.py`                                                               |
| Défis de l'IAD (pannes, synchronisation, réseau, cohérence)                        | SMA                          | F13, §12.2, `communication/network.py`                                                        |
| RL : agent, environnement, récompense, politique                                   | Introduction RL              | `learning/rl/`                                                                                |
| Exploration / exploitation, ε-greedy                                               | Introduction RL, TP          | `q_learning.py`                                                                               |
| MDP (S, A, P, R, γ), Markov, Bellman                                               | MDP                          | `learning/rl/mdp.py`                                                                          |
| Programmation dynamique : Policy / Value Iteration                                 | PD                           | `learning/rl/dynamic_programming.py`                                                          |
| Q-Learning, phases apprentissage / évaluation, Q-table                             | TP Q-Learning / SPADE        | `learning/rl/q_learning.py`                                                                   |
| Apprentissage fédéré et confidentialité                                            | SMA / Architectures          | F15                                                                                           |

---

_Fin du cahier des charges. Claude Code : pose une seule fois les questions du §14.3, puis réalise tout le projet en autonomie, du Sprint 0 à la clôture, et termine par le bilan final (§14.4)._
