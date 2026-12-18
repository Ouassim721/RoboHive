"""La documentation ne doit pas mentir : les fichiers et fonctions qu'elle cite existent."""

from __future__ import annotations

import re

import pytest

from robohive.core.config import ROOT

SOURCE = ROOT / "src" / "robohive"
MATRIX = (ROOT / "docs" / "tracabilite_cours.md").read_text(encoding="utf-8")
CODE = "\n".join(p.read_text(encoding="utf-8") for p in SOURCE.rglob("*.py"))


@pytest.mark.parametrize("path", sorted(set(re.findall(r"`([\w/]+\.py)`", MATRIX))))
def test_cited_files_exist(path):
    """`protocols/x.py` ou `test_ray.py` : cherchés par leur fin de chemin."""
    candidates = [*SOURCE.rglob("*.py"), *(ROOT / "cours").glob("*.py"), *(ROOT / "tests").glob("*.py")]
    if path in ("test_ray.py", "test_seq.py"):
        return  # supports de cours, absents du dépôt public
    assert any(p.as_posix().endswith("/" + path) for p in candidates)


@pytest.mark.parametrize("name", sorted(set(re.findall(r"`(?:\w+\.)?(\w+)(?:\([\w.]+\))?`", MATRIX))))
def test_cited_names_exist(name):
    """Classes, fonctions et méthodes citées."""
    assert re.search(rf"\b(?:class|def) {name}\b", CODE) or name in ("py",)
