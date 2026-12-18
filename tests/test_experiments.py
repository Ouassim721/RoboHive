"""Tests de la plateforme d'expériences (F20)."""

from __future__ import annotations

import pytest

from robohive.core.config import load_config
from robohive.experiments.campaigns import list_campaigns, make_jobs
from robohive.experiments.runner_ray import run_jobs


@pytest.mark.parametrize("name", list_campaigns())
def test_campaigns_are_valid(name):
    """Chaque variante de chaque campagne donne une configuration correcte, et toutes voient les mêmes graines."""
    jobs = make_jobs(name)
    for job in jobs:
        load_config(job.scenario, job.overrides)
    seeds = {(j.scenario, j.label): set() for j in jobs}
    for job in jobs:
        seeds[job.scenario, job.label].add(job.seed)
    assert len({frozenset(s) for s in seeds.values()}) == 1


def test_parallel_and_sequential_give_the_same_results():
    """Répartir le travail ne change aucun chiffre, à part le temps de calcul."""
    jobs = [j for j in make_jobs("planification", seeds=1) if j.scenario == "interblocage"][:2]
    sequential, parallel = run_jobs(jobs, workers=1), run_jobs(jobs, workers=2)
    for a, b in zip(sequential, parallel, strict=True):
        a.pop("duree_calcul_s")
        b.pop("duree_calcul_s")
        assert a == b
