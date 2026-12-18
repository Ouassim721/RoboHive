"""Règles d'association : quels produits sont achetés ensemble ? (F9, analyse du panier)

Pour deux produits A et B, sur l'ensemble des commandes :
    support(A,B)    = part des commandes contenant A et B
    confiance(A→B)  = support(A,B) / support(A)        « parmi ceux qui ont pris A, combien ont pris B ? »
    lift(A,B)       = support(A,B) / (support(A) × support(B))   > 1 : ensemble plus souvent que par hasard

**FP-Growth** (bibliothèque mlxtend) trouve les paires fréquentes sans tester toutes les combinaisons, contrairement à
Apriori. Les paniers viennent des ventes réelles Online Retail II ; le produit réel de rang i correspond au produit i du
catalogue.
"""

from __future__ import annotations

import pandas as pd
from mlxtend.frequent_patterns import association_rules, fpgrowth

from robohive.orders.calibration import load_retail

PRODUCTS = 250        # produits les plus vendus, suffisants pour nos entrepôts
MAX_BASKET = 25       # les très gros paniers de grossistes ne disent rien des affinités
MIN_SUPPORT = 0.002
MIN_LIFT = 1.5


def basket_table(products: int = PRODUCTS) -> pd.DataFrame:
    """Tableau booléen commandes × produits (numérotés par rang de vente)."""
    sales = load_retail()[["Invoice", "StockCode"]].drop_duplicates()
    rank = {code: i for i, code in enumerate(sales["StockCode"].value_counts().index[:products])}
    # Même classement que la calibration : nombre de commandes contenant le produit.
    sales = sales[sales["StockCode"].isin(rank)].assign(product=lambda d: d["StockCode"].map(rank))
    size = sales.groupby("Invoice")["product"].transform("size")
    sales = sales[(size >= 2) & (size <= MAX_BASKET)]
    table = pd.crosstab(sales["Invoice"], sales["product"]).astype(bool)
    return table.reindex(columns=range(products), fill_value=False)


def mine_rules(table: pd.DataFrame) -> pd.DataFrame:
    """Paires de produits associées, les plus fréquentes d'abord."""
    frequent = fpgrowth(table, min_support=MIN_SUPPORT, use_colnames=True, max_len=2)
    rules = association_rules(frequent, metric="lift", min_threshold=MIN_LIFT)
    rules = rules.assign(a=rules["antecedents"].map(min), b=rules["consequents"].map(min))
    rules = rules[rules["a"] < rules["b"]]  # une ligne par paire, la règle étant ici symétrique
    return rules[["a", "b", "support", "confidence", "lift"]].sort_values("support", ascending=False)
