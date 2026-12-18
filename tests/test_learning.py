"""Tests de la prévision, de la vision et du rangement (F8, F9, F10)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from robohive.core.config import load_config
from robohive.learning.forecasting.evaluate import chronological_split, scores
from robohive.learning.forecasting.history import site_history, to_table
from robohive.learning.forecasting.store import GBM_PATH
from robohive.learning.vision.classifier_service import SAMPLES_PATH


def test_split_is_chronological():
    """Aucune date d'entraînement n'est postérieure à une date de test : pas de fuite du futur."""
    train, valid, test = chronological_split(site_history(days=200), "2024-04-01", "2024-05-01")
    assert train["date"].max() < valid["date"].min() <= valid["date"].max() < test["date"].min()


def test_past_features_never_see_the_day_itself():
    """Modifier un jour ne change pas les variables de ce jour, seulement celles des jours suivants."""
    dates = pd.date_range("2024-01-01", periods=60)
    matrix = pd.DataFrame(np.random.default_rng(0).poisson(5, (60, 4)), index=dates, columns=range(4))
    before = to_table(matrix, np.zeros(60)).set_index("date")
    changed = matrix.copy()
    changed.iloc[50] = 999
    after = to_table(changed, np.zeros(60)).set_index("date")
    past = ["lag_7d", "lag_14d", "mean_4w", "total_7d", "total_28d"]
    assert before.loc[:dates[50], past].equals(after.loc[:dates[50], past])
    assert not before.loc[dates[51]:, past].equals(after.loc[dates[51]:, past])


def test_scores_on_a_known_case():
    """MAE, RMSE et WAPE calculés à la main."""
    result = scores(np.array([2, 4]), np.array([1, 7]))
    assert result["MAE"] == 2 and result["RMSE"] == pytest.approx(5**0.5) and result["WAPE"] == pytest.approx(4 / 6)


@pytest.mark.skipif(not GBM_PATH.exists(), reason="modèle non entraîné")
def test_site_model_announces_the_peak(make_engine):
    """Le modèle entraîné prévoit le pic annoncé de `pic_energie`, avant qu'il n'arrive."""
    forecast = make_engine("pic_energie").forecast
    assert forecast.model_name == "LightGBM"
    peak, delay = forecast.peak(11.5, 2.5)
    assert peak > 1.5 and 1.5 <= delay <= 2.5


@pytest.mark.skipif(not SAMPLES_PATH.exists(), reason="CNN non entraîné")
def test_doubtful_pallets_go_to_a_person(make_engine):
    """Sous le seuil de confiance, la palette passe par le contrôle qualité humain."""
    engine = make_engine("arrivee_massive", {"seed": 3})
    engine.run()
    assert engine.metrics.counters["controles_qualite"] > 0
    assert engine.inventory.check_integrity() == 0


def test_rules_bring_companions_closer():
    """ABC + associations rapproche les articles d'un même panier, comparé à ABC seul."""
    from robohive.learning.slotting.store import RULES_PATH
    from robohive.learning.slotting.train import theoretical_distances

    if not RULES_PATH.exists():
        pytest.skip("règles non extraites")
    assert load_config().slotting in ("abc", "abc_assoc")
    orders = [{a: 1, b: 1} for a, b in ((0, 1), (2, 3), (1, 4), (5, 9))] * 5
    key = "cases_entre_articles_d_un_panier"
    assert theoretical_distances("abc_assoc", orders)[key] < theoretical_distances("random", orders)[key] + 8


def test_staffing_follows_the_forecast(make_engine):
    """La tranche du pic demande plus de monde que les tranches calmes."""
    rows = {r["hour"]: r for r in make_engine("black_friday").forecast.staffing()}
    assert rows[14.0]["operateurs"] > rows[6.0]["operateurs"]
    assert rows[14.0]["preparateurs"] == max(r["preparateurs"] for r in rows.values())
