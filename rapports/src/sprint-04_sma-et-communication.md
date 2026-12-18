---
title: "Sprint 4 — Agents et communication"
subtitle: "Contract Net, messages FIPA-ACL, et ce qui se passe quand le serveur tombe"
date: 2026-12-18
output: sprint-04_sma-et-communication
---
# 1. Résumé exécutif
Les missions se négocient entre robots. Les enchères groupées envoient 95 % des commandes à temps, contre 47 % pour une règle naïve et 43 % pour un dispatcher humain simulé. Quand le serveur central tombe, le système centralisé s'arrête ; le système négocié continue.

# 2. Objectifs et statut
| Objectif | Statut |
| --- | --- |
| Messages ACL, réseau imparfait | Atteint |
| Contract Net, hongrois, enchères groupées | Atteint |
| Mêmes protocoles sur SPADE (XMPP) | Atteint, testé avec un vrai serveur |
| Négociation des bornes de recharge | Atteint |

# 3. Ce qui a été construit
![Serveur coupé : le robot élu R01 lance les appels d'offres ; les nombres sont les prix proposés](../../docs/images/central_crash.png)

# 4. Décisions de conception
- ADR 006 : SPADE passe par un bus qui borne l'attente ; les campagnes utilisent un bus local, beaucoup plus rapide.
- ADR 009 : campagnes décrites en YAML, exécutées avec Ray.
- Si l'initiateur disparaît, un robot est élu : `protocols/election.py`.

# 5. Lien avec le cours
| Notion | Où |
| --- | --- |
| Actes de langage | `communication/acl.py` : `Performative` |
| Contract Net | `protocols/contract_net.py` : `_open`, `_award` |
| Client-serveur contre pair à pair | `agents/fleet_supervisor.py` contre Contract Net |
| SPADE | `communication/spade_bus.py` |

# 6. Résultats
![Six façons de distribuer le travail](../../experiments/results/figures/d1_allocation.png)

![Panne du serveur central](../../experiments/results/figures/d5_panne_centrale.png)

![Le prix de la communication](../../experiments/results/figures/d5_messages.png)

- Contract Net et hongrois sont **équivalents ici** (83 % et 80 %, écarts-types larges). Le hongrois est optimal à un instant donné, pas sur la journée : il ne connaît pas les commandes suivantes.
- Tant que le serveur fonctionne, le centralisé est même un peu plus rapide (51 min contre 59, scénario `panne_robot`) avec cinq fois moins de messages. La décentralisation se paie ; elle rapporte quand le serveur tombe.
- 30 % de messages perdus rallongent le délai de 7 à 17 % selon la stratégie, sans bloquer le système.

# 7. Problèmes rencontrés et solutions
- SPADE livre directement les messages entre agents d'un même processus, sans passer par le serveur : le bus utilise donc le client XMPP.
- Le contrat est perdu si le message d'acceptation se perd : délai de garde, puis nouvelle annonce.

# 8. Pour comprendre le code
1. `communication/acl.py` — un message.
2. `agents/robot.py` : `estimate` — le coût proposé, et `refusal_reason` — pourquoi refuser.
3. `protocols/contract_net.py` — l'initiateur.
4. `allocation/batch_auction.py` — regrouper avant d'annoncer.

# 9. Questions probables de l'enseignant
- **Pourquoi ne pas tout centraliser ?** C'est un point de défaillance unique : figure ci-dessus, le compteur s'arrête à 11 h.
- **Que se passe-t-il si un robot gagne puis tombe en panne ?** Son engagement est annulé et la mission repart aux enchères (`release_task`).

# 10. Suite
Sprint 5 : prévoir la demande pour recharger au bon moment.
