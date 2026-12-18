"""Tests de l'apprentissage par renforcement (§7) : MDP, programmation dynamique, Q-Learning, agrégation fédérée."""

from __future__ import annotations

import numpy as np
import pytest

from robohive.learning.federated.parameter_server import ParameterServer, federated_average
from robohive.learning.rl.dynamic_programming import action_values, policy_iteration, value_iteration
from robohive.learning.rl.environment import ChargingEnv
from robohive.learning.rl.mdp import CHARGE, N_ACTIONS, N_STATES, WORK, build_mdp, demand_level, encode, state_index
from robohive.learning.rl.q_learning import QLearner, epsilon_at, train_on_mdp


def test_transitions_are_probabilities():
    """Chaque ligne de P somme à 1 : le modèle décrit bien tous les futurs possibles."""
    mdp = build_mdp()
    assert mdp.P.shape == (N_ACTIONS, N_STATES, N_STATES)
    assert np.allclose(mdp.P.sum(axis=2), 1) and (mdp.P >= 0).all()


def test_states_are_numbered_without_collision():
    """Deux situations différentes n'ont jamais le même numéro."""
    numbers = {encode(b, d, t, q) for b in range(10) for d in range(4) for t in range(2) for q in range(3)}
    assert numbers == set(range(N_STATES))
    assert state_index(99.9, 1.0, 1.0, False, 7) == encode(9, 1, 0, 2)


def test_demand_level_separates_announced_and_current_peak():
    """C'est cette distinction qui rend la précharge apprenable."""
    assert [demand_level(*x) for x in ((0.4, 0.5), (1.0, 1.1), (1.0, 2.0), (2.0, 2.0))] == [0, 1, 2, 3]


@pytest.mark.parametrize("gamma", [0.5, 0.9, 0.97])
def test_value_and_policy_iteration_agree(gamma):
    """Les deux algorithmes du cours trouvent la même solution, et elle vérifie l'équation de Bellman."""
    mdp = build_mdp(gamma)
    by_value, by_policy = value_iteration(mdp), policy_iteration(mdp)
    assert np.array_equal(by_value.policy, by_policy.policy)
    assert np.allclose(by_value.V, action_values(mdp, by_value.V).max(axis=1), atol=1e-6)
    assert by_policy.iterations < by_value.iterations


def test_value_iteration_is_a_contraction():
    """[Cours ch. 3] L'écart est multiplié par au plus γ à chaque passage."""
    mdp = build_mdp()
    history = np.array(value_iteration(mdp).history)
    assert (history[1:] <= mdp.gamma * history[:-1] + 1e-12).all()


def test_optimal_policy_makes_sense():
    """Batterie vide : charger. Batterie pleine en plein pic : travailler. Pic annoncé : charger plus tôt."""
    policy = value_iteration(build_mdp()).policy
    assert policy[encode(0, 1, 0, 0)] == CHARGE
    assert policy[encode(9, 3, 0, 0)] == WORK
    levels = {d: sum(policy[encode(b, d, 0, 0)] == CHARGE for b in range(10)) for d in (1, 2, 3)}
    assert levels[2] > levels[1] >= levels[3]


def test_q_learning_approaches_the_exact_solution():
    """Sans voir P ni R, l'apprentissage retrouve l'essentiel de la politique optimale."""
    mdp = build_mdp(0.5)  # horizon court : convergence rapide, test en quelques secondes
    learner = QLearner(mdp.gamma, seed=1)
    policy = train_on_mdp(learner, mdp, 200_000, lambda p: epsilon_at(p, 1.0, 0.2))[-1][1]
    assert (policy == value_iteration(mdp).policy).mean() > 0.85


def test_one_update_follows_the_formula():
    """Q ← Q + α [r + γ max Q(s') − Q], calculé à la main."""
    learner = QLearner(0.9, alpha=0.1)
    learner.Q[7] = [1.0, 3.0, 2.0]
    learner.learn(4, 1, 5.0, 7)
    assert learner.Q[4, 1] == pytest.approx(0.1 * (5 + 0.9 * 3))


def test_environment_punishes_an_empty_battery():
    """Travailler sans jamais charger finit par immobiliser le robot."""
    env = ChargingEnv(1)
    env.reset()
    rewards = [env.step(WORK)[1] for _ in range(env.length)]
    assert env.flats >= 1 and min(rewards) < -20


def test_federated_average_weights_by_visits():
    """Un robot sans expérience d'un état n'influence pas sa valeur ; l'inconnu reste inchangé."""
    current = np.array([[9.0, 9.0]])
    result = federated_average(current, [np.array([[1.0, 5.0]]), np.array([[4.0, 7.0]])],
                               [np.array([[3, 0]]), np.array([[1, 0]])])
    assert result.tolist() == [[1.75, 9.0]]


def test_parameter_server_rounds():
    """PULL, PUSH, agrégation : une version par tour."""
    server = ParameterServer(np.zeros((1, 2)))
    server.push(np.array([[2.0, 0.0]]), np.array([[1, 0]]))
    assert server.aggregate() == 1
    assert server.pull().tolist() == [[2.0, 0.0]]
