"""Calibration du générateur de commandes sur des ventes réelles (F2).

Source : Chen, D. (2012), *Online Retail II*, UCI Machine Learning Repository,
https://doi.org/10.24432/C5CG6D (CC BY 4.0) : transactions du 01/12/2009 au 09/12/2011 d'un
e-commerçant britannique. On en tire ce qui rend la simulation crédible :
- le profil horaire et hebdomadaire des commandes ;
- la distribution du nombre de références par commande ;
- la popularité des produits (loi de Pareto) ;
- les produits réellement achetés ensemble (utilisés par le slotting, F9).

Le résultat tient dans un petit fichier versionné, `configs/calibration_retail.json` : la simulation
fonctionne donc sans retélécharger les données.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from itertools import combinations

import numpy as np
import pandas as pd

from robohive.core.config import CONFIGS, ROOT

RAW = ROOT / "data" / "raw" / "uci" / "online_retail_II.xlsx"
CLEAN = ROOT / "data" / "processed" / "retail.csv.gz"
OUTPUT = CONFIGS / "calibration_retail.json"
TOP_PRODUCTS = 1200
SMALL_BASKET = 6


def load_retail() -> pd.DataFrame:
    """Lit et nettoie les ventes (annulations, quantités nulles et lignes de service exclues)."""
    if CLEAN.exists():
        return pd.read_csv(CLEAN, parse_dates=["InvoiceDate"], dtype={"Invoice": str, "StockCode": str})
    sheets = pd.read_excel(RAW, sheet_name=None, dtype={"Invoice": str, "StockCode": str})
    frame = pd.concat(sheets.values(), ignore_index=True)
    frame = frame[~frame["Invoice"].str.startswith("C") & (frame["Quantity"] > 0) & (frame["Price"] > 0)]
    # Un vrai produit a un code à 5 chiffres ; POST, DOT, M... sont des frais ou des corrections.
    frame = frame[frame["StockCode"].str.match(r"^\d{5}")]
    # Les deux feuilles se chevauchent en décembre 2010 : on retire les lignes en double.
    frame = frame.drop_duplicates(["Invoice", "StockCode", "Quantity", "InvoiceDate"])
    frame = frame[["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate"]]
    CLEAN.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(CLEAN, index=False)
    return frame


def calibrate(frame: pd.DataFrame) -> dict:
    """Calcule tous les paramètres statistiques à partir des ventes nettoyées."""
    orders = frame.groupby("Invoice").agg(date=("InvoiceDate", "min"), lines=("StockCode", "nunique"))
    hourly = orders["date"].dt.hour.value_counts().reindex(range(24), fill_value=0)
    weekday = orders["date"].dt.dayofweek.value_counts().reindex(range(7), fill_value=0)
    month = orders.groupby([orders["date"].dt.year, orders["date"].dt.month]).size()
    month = month.groupby(level=1).mean()

    # Popularité : part des commandes contenant chaque produit, par rang décroissant.
    popularity = frame.groupby("StockCode")["Invoice"].nunique().sort_values(ascending=False)
    top = popularity.head(TOP_PRODUCTS)
    rank = {code: i for i, code in enumerate(top.index)}
    share = popularity / popularity.sum()
    top20 = float(share.head(int(len(share) * 0.2)).sum())

    # Achats conjoints : pour chaque produit, ses dix compagnons les plus fréquents.
    pairs: dict[int, Counter] = defaultdict(Counter)
    known = frame[frame["StockCode"].isin(rank)]
    for _, codes in known.groupby("Invoice")["StockCode"]:
        ranks = sorted({rank[c] for c in codes if rank[c] < 400})
        if len(ranks) <= 25:  # les très gros paniers de grossistes ne disent rien des affinités
            for a, b in combinations(ranks, 2):
                pairs[a][b] += 1
                pairs[b][a] += 1

    small = orders.loc[orders["lines"] <= SMALL_BASKET, "lines"].value_counts(normalize=True).sort_index()
    return {
        "source": "Online Retail II, UCI Machine Learning Repository, doi:10.24432/C5CG6D (CC BY 4.0)",
        "n_orders": int(len(orders)), "n_lines": int(len(frame)),
        "period": [str(orders["date"].min().date()), str(orders["date"].max().date())],
        "hourly": [round(float(v), 5) for v in hourly / hourly.sum()],
        "weekday": [round(float(v), 4) for v in weekday / weekday[weekday > 0].mean()],
        "month": [round(float(v), 4) for v in month / month.mean()],
        "basket_lines": {str(k): round(float(v), 4) for k, v in small.items()},
        "small_basket_share": round(float((orders["lines"] <= SMALL_BASKET).mean()), 4),
        "popularity": [round(float(v), 7) for v in top / top.sum()],
        "pareto_top20_share": round(top20, 4),
        "companions": {str(a): [[int(b), int(n)] for b, n in c.most_common(10)] for a, c in sorted(pairs.items())},
    }


def load_calibration() -> dict:
    """Relit la calibration versionnée."""
    return json.loads(OUTPUT.read_text(encoding="utf-8"))


if __name__ == "__main__":
    result = calibrate(load_retail())
    OUTPUT.write_text(json.dumps(result), encoding="utf-8")
    print(f"{result['n_orders']} commandes, {result['n_lines']} lignes, période {result['period']}")
    print("profil horaire :", np.round(result["hourly"], 3).tolist())
    print("part des ventes des 20 % de produits les plus vendus :", result["pareto_top20_share"])
    print("paniers :", result["basket_lines"], "part des petits paniers :", result["small_basket_share"])
