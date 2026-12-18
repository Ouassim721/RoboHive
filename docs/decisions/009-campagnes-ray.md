# ADR 009 — Campagnes de mesures décrites en YAML et exécutées avec Ray

**Statut** : accepté (Sprint 4)

## Décision
- Une campagne = un fichier `configs/experiments/*.yaml` : question posée, scénarios, variantes, indicateurs.
- Une simulation = une tâche Ray. Son résultat ne dépend que de sa description (scénario, réglages, graine).
- **Même graine = mêmes commandes**, quelle que soit la stratégie : les comparaisons sont appariées.
- Les figures ne lisent que les fichiers CSV produits : aucun chiffre n'est recopié à la main dans un graphique.
- Huit processus au plus, pour que l'ordinateur reste utilisable.

## Conséquences
- `make experiments` régénère tous les résultats et toutes les figures.
- Les écarts-types affichés viennent de 6 à 8 graines : assez pour voir les grandes différences, pas pour départager
  deux stratégies proches. Les rapports le rappellent.
