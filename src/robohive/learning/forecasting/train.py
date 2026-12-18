"""Entraîne et compare les modèles de prévision, puis enregistre celui du site (F8).

Deux étapes :
1. comparaison sur les ventes **réelles** (références, forêt aléatoire, LightGBM, LSTM) ;
2. entraînement du modèle du site, utilisé par la politique d'énergie E2, avec le même découpage.

Usage : python -m robohive.learning.forecasting.train
"""

from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from robohive.core.config import ROOT
from robohive.learning.forecasting.baselines import seasonal_mean, seasonal_naive
from robohive.learning.forecasting.evaluate import chronological_split, scores
from robohive.learning.forecasting.features import CALENDAR
from robohive.learning.forecasting.gbm import predict_gbm, train_gbm
from robohive.learning.forecasting.history import HOLIDAYS, PAST, retail_history, retail_matrix, site_history
from robohive.learning.forecasting.lstm import train_lstm
from robohive.learning.forecasting.store import GBM_PATH

RESULTS = ROOT / "experiments" / "results"
RETAIL_SPLIT = ("2011-06-01", "2011-09-01")
SITE_SPLIT = ("2025-06-01", "2025-09-01")


def compare_on_real_sales() -> tuple[dict, pd.DataFrame]:
    """Toutes les méthodes sur les ventes réelles ; test : septembre à décembre 2011, jamais vu."""
    table = retail_history()
    train, valid, test = chronological_split(table, *RETAIL_SPLIT)
    features = [c for c in CALENDAR if c != "promo"] + PAST  # promotions inconnues dans ces données
    predictions = {"Naïve saisonnière": seasonal_naive(test), "Moyenne saisonnière": seasonal_mean(test)}

    known = pd.concat([train, valid])  # la forêt n'a pas d'arrêt anticipé : elle profite aussi de la validation
    forest = RandomForestRegressor(200, min_samples_leaf=5, max_features=0.5, n_jobs=4, random_state=1)
    predictions["Forêt aléatoire"] = forest.fit(known[features], known["orders"]).predict(test[features])
    predictions["LightGBM"] = predict_gbm(train_gbm(train, valid, features), test, features)

    matrix = retail_matrix()
    holiday = matrix.index.isin(HOLIDAYS).astype(float)
    limits = [int(matrix.index.searchsorted(pd.Timestamp(d))) for d in RETAIL_SPLIT]
    runs = [train_lstm(matrix, holiday, *limits, seed=seed)[0][limits[1]:].ravel() for seed in (1, 2, 3)]
    predictions["LSTM"] = np.mean(runs, axis=0)  # moyenne de trois initialisations : résultat plus stable

    detail = test[["date", "hour", "orders"]].copy()
    for name, values in predictions.items():
        detail[name] = values
    return {name: scores(test["orders"], values) for name, values in predictions.items()}, detail


def train_site_model() -> dict:
    """Modèle du site : calendrier et promotions annoncées -> demande relative au jour moyen."""
    train, valid, test = chronological_split(site_history(), *SITE_SPLIT)
    model = train_gbm(train, valid, CALENDAR, target="relative")
    GBM_PATH.parent.mkdir(exist_ok=True)
    GBM_PATH.write_text(model.model_to_string(), encoding="utf-8", newline="\n")
    scale = float(test["orders"].sum() / test["relative"].sum())
    peaks = test[test["promo"] > 1.4]
    result = {"LightGBM du site": scores(test["orders"], predict_gbm(model, test, CALENDAR) * scale),
              "Naïve saisonnière": scores(test["orders"], seasonal_naive(test))}
    result["LightGBM du site, créneaux en promotion"] = scores(peaks["orders"],
                                                               predict_gbm(model, peaks, CALENDAR) * scale)
    result["Naïve saisonnière, créneaux en promotion"] = scores(peaks["orders"], seasonal_naive(peaks))
    return result


def main() -> None:
    """Entraîne, évalue, enregistre."""
    start = time.perf_counter()
    real, detail = compare_on_real_sales()
    site = train_site_model()
    RESULTS.mkdir(parents=True, exist_ok=True)
    detail.to_csv(RESULTS / "prevision_test.csv", index=False, float_format="%.3f")
    report = {"ventes_reelles": {"decoupage": RETAIL_SPLIT, "scores": real},
              "site_simule": {"decoupage": SITE_SPLIT, "scores": site}}
    (RESULTS / "prevision.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    for title, part in (("Ventes réelles", real), ("Site simulé", site)):
        print(f"\n{title}\n{pd.DataFrame(part).T.round(3).to_string()}")
    print(f"\nModèle enregistré : {GBM_PATH.relative_to(ROOT)} ({time.perf_counter() - start:.0f} s)")


if __name__ == "__main__":
    main()
