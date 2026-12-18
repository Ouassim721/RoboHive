"""Deep Q-Network : la Q-table remplacée par un réseau de neurones (§7.3, SHOULD).

[Cours ch. 1 — approximation de la fonction de valeur] Une table oblige à découper la batterie en dix tranches. Le
réseau reçoit l'état **continu** (batterie exacte, prévision chiffrée, délai avant le pic) et généralise entre états
voisins. Deux astuces stabilisent l'apprentissage :
- **mémoire de rejeu** : on apprend sur des transitions tirées au hasard, pour casser leur corrélation ;
- **réseau cible** : la valeur visée  r + γ max_a' Q_cible(s',a')  est calculée par une copie figée, mise à jour
  de temps en temps. On utilise la variante « double » : le réseau courant choisit a', la copie l'évalue.
"""

from __future__ import annotations

import copy

import numpy as np
import torch
from torch import nn

from robohive.learning.rl.environment import ChargingEnv
from robohive.learning.rl.mdp import N_ACTIONS, load_learning
from robohive.learning.rl.q_learning import epsilon_at

N_INPUTS = 6
REWARD_SCALE = 0.1  # récompenses ramenées près de 1 : gradients mieux conditionnés


def make_network(hidden: int) -> nn.Module:
    """Petit perceptron à deux couches cachées."""
    return nn.Sequential(nn.Linear(N_INPUTS, hidden), nn.ReLU(), nn.Linear(hidden, hidden), nn.ReLU(),
                         nn.Linear(hidden, N_ACTIONS))


def train_dqn(seed: int = 1) -> tuple[nn.Module, list[float]]:
    """Entraîne le DQN. Renvoie le réseau et la récompense de chaque journée."""
    cfg = load_learning()
    c, gamma = cfg["dqn"], cfg["mdp"]["gamma"]
    torch.manual_seed(seed)
    torch.set_num_threads(2)
    rng, env = np.random.default_rng(seed), ChargingEnv(seed)
    net = make_network(c["hidden"])
    target = copy.deepcopy(net)
    optimizer = torch.optim.Adam(net.parameters(), lr=c["learning_rate"])
    size = c["buffer"]
    observed, after = np.zeros((size, N_INPUTS), np.float32), np.zeros((size, N_INPUTS), np.float32)
    actions, rewards = np.zeros(size, np.int64), np.zeros(size, np.float32)
    returns, total = [], 0.0
    env.reset()
    state = env.observation
    for step in range(c["steps"]):
        if rng.random() < epsilon_at(step / c["steps"], 1.0, 0.05, 0.5):
            action = int(rng.integers(N_ACTIONS))
        else:
            with torch.no_grad():
                action = int(net(torch.from_numpy(state)).argmax())
        _, reward, done = env.step(action)
        total += reward
        following = env.observation
        slot = step % size
        observed[slot], actions[slot], rewards[slot], after[slot] = state, action, reward * REWARD_SCALE, following
        state = following
        if done:
            returns.append(total)
            total = 0.0
            env.reset()
            state = env.observation
        if step >= 1000 and step % 2 == 0:
            batch = rng.integers(min(step + 1, size), size=c["batch"])
            with torch.no_grad():
                future = torch.from_numpy(after[batch])
                best = net(future).argmax(1, keepdim=True)
                goal = torch.from_numpy(rewards[batch]) + gamma * target(future).gather(1, best).squeeze(1)
            value = net(torch.from_numpy(observed[batch])).gather(1, torch.from_numpy(actions[batch])[:, None])
            loss = nn.functional.smooth_l1_loss(value.squeeze(1), goal)
            optimizer.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(), 5.0)
            optimizer.step()
        if step % c["target_update"] == 0:
            target.load_state_dict(net.state_dict())
    return net.eval(), returns


def greedy(net: nn.Module):
    """Politique gloutonne du réseau, pour l'évaluation."""
    def choose(env: ChargingEnv) -> int:
        with torch.no_grad():
            return int(net(torch.from_numpy(env.observation)).argmax())
    return choose
