# Architecture

```
 Navigateur (React + PixiJS)
        ▲  images 10 à 20 fois par seconde      │ ordres (pause, panne, stratégie...)
        │  WebSocket                            ▼
 api/server.py ── api/session.py : une ou deux simulations côte à côte, replay, chapitres
        │
        ▼
 core/engine.py : WarehouseEngine(mesa.Model), un pas = 10 secondes
   1. événements        core/scenario.py, orders/generator.py, orders/trucks.py
   2. décision          agents/  ──  allocation/, energy/, learning/
   3. communication     communication/ : LocalBus ou SpadeBus (XMPP), réseau imparfait
   4. circulation       planning/ : A*, réservations, négociation
   5. sécurité          safety/ : dernier mot, toujours
   6. mesure            metrics/
        ▲
        │ même moteur, sans interface
 experiments/ : campagnes Ray ─► CSV ─► figures ─► rapports et onglet Résultats
```

## Principes
- **Un seul moteur** pour la démonstration, les tests et les mesures. Ce que l'on montre est ce que l'on a mesuré.
- **Stratégies interchangeables** : allocation, circulation, énergie et transport des messages se choisissent dans la
  configuration, et pour les trois premières en direct dans l'interface.
- **La sécurité est une couche à part**, appliquée après toutes les décisions : aucune stratégie ne peut la contourner.
- **Reproductible** : une graine fixe tout. Deux stratégies comparées reçoivent les mêmes commandes.
- **Aucun paramètre caché** : tout est dans `configs/`, validé par Pydantic, qui refuse une clé inconnue.

## Une journée dans la vie d'une commande
1. `orders/generator.py` crée la commande ; `agents/order_manager.py` réserve le stock et ouvre une mission.
2. `allocation/batch_auction.py` regroupe les commandes proches ; `protocols/contract_net.py` lance l'appel d'offres.
3. Chaque robot calcule son coût (`agents/robot.py`, `estimate`) et propose ou refuse en expliquant pourquoi.
4. Le gagnant s'engage, puis réserve ses cases (`planning/cooperative_astar.py`).
5. Il prélève, dépose à une station ; une personne emballe (`agents/packing_station.py`).
6. `agents/dock_manager.py` fait charger les colis dans le camion du bon transporteur avant son départ.

## Où sont stockées les choses
| Quoi | Où | Dans git |
| --- | --- | --- |
| Réglages, scénarios, campagnes, chapitres | `configs/` | oui |
| Modèles entraînés (3,5 Mo) | `models/` | oui, la démo marche sans entraînement |
| Résultats et figures | `experiments/results/` | oui |
| Données publiques brutes | `data/` | non, `make data` les télécharge |
| Supports de cours PDF | `cours/` | non, ils appartiennent à l'enseignant |

Les décisions importantes et leurs raisons sont dans `docs/decisions/`.
