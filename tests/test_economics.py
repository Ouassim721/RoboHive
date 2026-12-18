"""Tests du modèle d'emplois (F19) : arithmétique vérifiable à la main, et conclusions prudentes."""

from __future__ import annotations

import pytest

from robohive.metrics.economics import hardship, jobs_by_mode, load_assumptions, sensitivity

CAPACITY = {"M1 manuel": 20.0, "M2 robotisé": 30.0, "M3 hybride": 30.0}


def test_manual_mode_is_the_reference():
    """Le mode manuel retrouve exactement l'effectif de départ."""
    jobs = jobs_by_mode(CAPACITY)
    assert sum(jobs["M1 manuel"].values()) == pytest.approx(load_assumptions()["emplois"]["reference_emplois"])
    assert jobs["M1 manuel"]["technicien"] == 0


def test_jobs_follow_productivity():
    """Deux fois plus de commandes par heure et par opérateur : deux fois moins d'opérateurs pour le même volume."""
    slow, fast = jobs_by_mode(CAPACITY), jobs_by_mode(CAPACITY | {"M3 hybride": 60.0})
    assert fast["M3 hybride"]["operateur"] == pytest.approx(slow["M3 hybride"]["operateur"] / 2)


def test_equal_volume_means_fewer_jobs_and_less_hardship():
    """Le modèle ne cache pas la perte d'emplois à volume égal, et montre la baisse de pénibilité."""
    jobs = jobs_by_mode(CAPACITY)
    assert sum(jobs["M3 hybride"].values()) < sum(jobs["M1 manuel"].values())
    assert hardship(jobs["M3 hybride"]) < hardship(jobs["M1 manuel"])
    assert sum(jobs["M3, volume accru"].values()) > sum(jobs["M3 hybride"].values())


def test_sensitivity_covers_each_assumption():
    """Chaque hypothèse numérique est testée à la baisse et à la hausse."""
    rows = {r["hypothese"]: r for r in sensitivity(CAPACITY)}
    assert {"volume_supplementaire", "quais_pour_100_commandes_h", "robots_par_technicien"} <= set(rows)
    assert rows["volume_supplementaire"]["plus"] > rows["volume_supplementaire"]["moins"]
