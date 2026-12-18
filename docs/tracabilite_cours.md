# Du cours au code

Chemins relatifs à `src/robohive/`. La dernière colonne dit où **voir** la notion dans l'interface.

| Notion du cours | Support | Fichier et fonction | Où la voir |
| --- | --- | --- | --- |
| Agent : autonomie, proactivité | SMA | `agents/robot.py` : `RobotAgent.perceive`, `deliberate`, `act` | Onglet Robot |
| Objet contre agent | SMA | `warehouse/shelves.py` (passif) contre `agents/robot.py` | Les étagères ne décident rien |
| Architecture BDI | SMA | `agents/robot.py` : `perceive` (croyances), `deliberate` (désirs, intention) | Onglet Robot, bulles de narration |
| Agent réactif | SMA | `safety/safety_layer.py` : `filter_humans`, `agents/charging_station.py` | Robot arrêté près d'une personne |
| Agent cognitif | SMA | `agents/order_manager.py`, `agents/dock_manager.py` | Onglets Commandes et Réception |
| Agent hybride | SMA | Robot : sécurité réactive au-dessous, BDI au-dessus | Idem |
| Interaction directe, actes de langage | SMA | `communication/acl.py` : `Performative`, `ACLMessage` | Onglet Messages |
| Interaction indirecte : tableau noir | SMA | `warehouse/inventory.py`, `planning/reservation_table.py` | Cases réservées sur le plan |
| Contract Net | SMA | `communication/protocols/contract_net.py` : `_open`, `_award` ; `agents/robot.py` : `estimate` | Traits d'enchères |
| Engagement et confiance | SMA | `agents/robot.py` : `commit` ; `core/engine.py` : `release_task` | Panne de robot : mission remise aux enchères |
| Négociation | SMA | `protocols/conflict_negotiation.py`, `protocols/charging_negotiation.py` | Croisement dans le couloir, file aux bornes |
| Coordination distribuée, élection | SMA | `protocols/election.py` : `watch_initiator` | Coupure du serveur central |
| Émergence | SMA, Architectures | `planning/traffic.py`, mode réactif | Trafic cumulé en écran partagé |
| Mesa | Architectures | `core/engine.py` : `WarehouseEngine(mesa.Model)` | Toute la simulation |
| SPADE, XMPP | Architectures, TP | `communication/spade_bus.py` | `python -m robohive.cli spade-demo` |
| Client-serveur | Architectures | `agents/fleet_supervisor.py`, `learning/forecasting/service.py` | Mode « hongrois » |
| Pair à pair | Architectures | Contract Net et négociations | Mode « Contract Net » |
| Ray Tasks | Architectures, `test_ray.py` | `experiments/runner_ray.py` : `run_jobs` | `python -m robohive.experiments.benchmark` |
| Ray Tune | Architectures | `experiments/fleet_sizing_tune.py` | Onglet Résultats |
| Ray Actors, Parameter Server | Architectures | `learning/federated/parameter_server.py`, `train.py` | Onglet Résultats |
| Apprentissage fédéré | SMA, Architectures | `federated_average` | Onglet Résultats |
| Défis : réseau imparfait, pannes | SMA | `communication/network.py`, `core/scenario.py` | Onglet Réglages |
| MDP (S, A, P, R, γ), Markov | MDP | `learning/rl/mdp.py` : `build_mdp` ; `docs/mdp_recharge.md` | Figure D4 |
| Équation de Bellman | MDP | `learning/rl/dynamic_programming.py` : `action_values` | Testée dans `tests/test_rl.py` |
| Value Iteration, Policy Iteration | PD | `value_iteration`, `policy_iteration` | Figure D4 |
| Q-Learning, ε-greedy, Q-table | Introduction, TP | `learning/rl/q_learning.py` : `QLearner.learn`, `epsilon_at` | Réglages : recharge apprise |
| Apprentissage puis évaluation | TP | `learning/rl/train.py` | Courbes D4 |
| DQN | Introduction | `learning/rl/dqn.py` | Courbes D4 |
