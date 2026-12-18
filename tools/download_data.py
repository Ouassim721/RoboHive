"""Télécharge les deux jeux de données publics du projet dans data/raw (non versionné).

- Online Retail II (UCI ML Repository, id 502, CC BY 4.0) : ventes horodatées d'un e-commerçant.
- Fashion-MNIST (Zalando Research, licence MIT) : images d'articles de mode.
"""

from __future__ import annotations

import urllib.request
import zipfile
from pathlib import Path

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
UCI = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
FASHION = "https://raw.githubusercontent.com/zalandoresearch/fashion-mnist/master/data/fashion/"
FASHION_FILES = ["train-images-idx3-ubyte.gz", "train-labels-idx1-ubyte.gz",
                 "t10k-images-idx3-ubyte.gz", "t10k-labels-idx1-ubyte.gz"]


def fetch(url: str, target: Path) -> None:
    """Télécharge un fichier s'il est absent (écriture atomique : jamais de fichier tronqué)."""
    if target.exists():
        print("déjà présent :", target.name)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")
    print("téléchargement :", url)
    urllib.request.urlretrieve(url, partial)
    partial.replace(target)


if __name__ == "__main__":
    fetch(UCI, RAW / "uci" / "online_retail_II.zip")
    with zipfile.ZipFile(RAW / "uci" / "online_retail_II.zip") as archive:
        if not (RAW / "uci" / "online_retail_II.xlsx").exists():
            archive.extract("online_retail_II.xlsx", RAW / "uci")
    for name in FASHION_FILES:
        fetch(FASHION + name, RAW / "fashion" / name)
