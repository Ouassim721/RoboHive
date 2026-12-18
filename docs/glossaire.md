# Glossaire

| Terme | En une phrase |
| --- | --- |
| **Agent** | Programme autonome qui perçoit, décide et agit pour atteindre ses buts. Un robot en est un, une étagère non. |
| **BDI** | *Beliefs, Desires, Intentions* : ce que l'agent croit, ce qu'il voudrait, ce qu'il s'est engagé à faire. |
| **FIPA-ACL** | Langage standard des messages entre agents : chaque message a une intention (demander, proposer, accepter...). |
| **Contract Net (CNP)** | Appel d'offres entre agents : annonce, propositions, attribution au meilleur coût. |
| **Enchères groupées** | Contract Net où l'on propose des lots de commandes proches au lieu d'une seule. |
| **Algorithme hongrois** | Calcule l'affectation de coût total minimal ; demande un serveur qui voit tout. |
| **Baseline / référence** | Solution simple à laquelle on se compare. |
| **A\*** | Recherche du plus court chemin guidée par une estimation de la distance restante. |
| **A\* espace-temps** | Même chose en ajoutant l'instant : une case peut être libre maintenant et occupée dans dix secondes. |
| **Table de réservations** | Tableau partagé « telle case, à tel instant, pour tel robot ». |
| **Interblocage** | Des robots s'attendent mutuellement et plus aucun n'avance. |
| **Halo de sécurité** | Zone autour d'une personne où les robots ralentissent, puis s'arrêtent. |
| **MDP** | Problème de décision décrit par états, actions, transitions, récompenses et γ. |
| **Programmation dynamique** | Calcul de la meilleure politique quand le modèle est connu. |
| **Q-Learning** | Apprentissage de la valeur de chaque action par essais, sans modèle. |
| **ε-greedy** | Le plus souvent la meilleure action connue, parfois une action au hasard pour explorer. |
| **DQN** | Q-Learning dont le tableau est remplacé par un réseau de neurones. |
| **Apprentissage fédéré** | Chacun apprend de son côté ; on ne partage que les modèles, pas les données. |
| **Parameter Server** | Service qui garde le modèle commun, le distribue et agrège les mises à jour. |
| **LightGBM / forêt aléatoire** | Modèles de prévision faits de nombreux petits arbres de décision. |
| **LSTM** | Réseau de neurones à mémoire, adapté aux séries temporelles. |
| **MAE, RMSE, WAPE** | Erreur moyenne, erreur qui pénalise les gros écarts, erreur rapportée au volume. |
| **CNN** | Réseau de neurones pour les images. |
| **Calibration** | Faire en sorte que « 90 % de confiance » soit juste environ 9 fois sur 10. |
| **Slotting** | Choix de l'emplacement de chaque produit. |
| **ABC** | Classement des produits : A très vendus, B moyens, C rares. |
| **Support, confiance, lift** | Fréquence d'achat conjoint ; probabilité de B sachant A ; force du lien par rapport au hasard. |
| **Goods-to-person** | Les produits viennent à la personne, qui ne marche plus. |
| **SLA / à temps** | Commande partie avant l'heure limite promise. |
| **Graine** | Nombre qui fixe le hasard : même graine, mêmes commandes, même journée. |
| **Ray** | Bibliothèque Python qui répartit des calculs sur plusieurs cœurs ou machines. |
| **Mesa, SPADE** | Bibliothèques multi-agents : simulation en masse ; agents communiquant par messagerie XMPP. |
