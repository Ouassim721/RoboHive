"""Plan de l'entrepôt : grille, zones et graphe de navigation (F1).

[Cours SMA — l'environnement E et les objets passifs O d'un SMA] Le plan est l'environnement dans lequel
les agents sont situés. Il est décrit par un dessin ASCII dans `configs/layouts/*.yaml` : on voit
l'entrepôt en ouvrant le fichier.

Légende : `#` mur · `.` allée · `^ v < >` allée à sens unique · `a`-`f` étagère (catégorie) ·
`R` quai de réception · `r` dépose palettes · `P` entrée emballage · `o` poste humain · `O` sortie colis ·
`X` quai d'expédition · `C` borne de recharge · `K` garage · `M` maintenance · `Q` contrôle qualité ·
`H` zone piétonne (salle de pause, supervision).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from functools import lru_cache

import networkx as nx

from robohive.core.config import CONFIGS, read_yaml

Cell = tuple[int, int]
UNREACHABLE = 10**6

CATEGORIES = {"a": "electronique", "b": "livres", "c": "mode", "d": "maison", "e": "epicerie", "f": "jouets"}
CATEGORY_LABELS = {"electronique": "Électronique", "livres": "Livres", "mode": "Mode", "maison": "Maison",
                   "epicerie": "Épicerie sèche", "jouets": "Jouets"}
# Déplacements autorisés depuis chaque type d'allée (un sens unique n'en autorise qu'un seul).
ONE_WAY = {"^": (0, -1), "v": (0, 1), "<": (-1, 0), ">": (1, 0)}
DIRECTIONS = [(1, 0), (-1, 0), (0, 1), (0, -1)]
# Postes de travail : on y entre pour agir, on ne les traverse pas.
STATION_CELLS = set("RrPOXCKMQ")
FLOOR_CELLS = set(".^v<>")


@dataclass(frozen=True)
class ShelfSpot:
    """Emplacement physique d'une étagère et case d'allée depuis laquelle on y accède."""

    id: str
    cell: Cell
    access: Cell
    category: str


@dataclass
class Layout:
    """Grille analysée, prête pour la navigation."""

    name: str
    rows: list[str]
    width: int = 0
    height: int = 0
    cells: dict[str, list[Cell]] = field(default_factory=dict)
    shelves: list[ShelfSpot] = field(default_factory=list)
    neighbors: dict[Cell, list[Cell]] = field(default_factory=dict)
    reverse: dict[Cell, list[Cell]] = field(default_factory=dict)
    _distances: dict[Cell, dict[Cell, int]] = field(default_factory=dict)
    _walk: dict[Cell, dict[Cell, int]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Analyse le dessin : cases par symbole, graphe orienté, étagères."""
        self.height, self.width = len(self.rows), max(len(r) for r in self.rows)
        self.rows = [r.ljust(self.width, "#") for r in self.rows]
        for y, row in enumerate(self.rows):
            for x, char in enumerate(row):
                self.cells.setdefault(char, []).append((x, y))
        self._build_graph()
        self._build_shelves()

    def char(self, cell: Cell) -> str:
        """Symbole d'une case (`#` hors de la grille)."""
        x, y = cell
        return self.rows[y][x] if 0 <= x < self.width and 0 <= y < self.height else "#"

    def is_floor(self, cell: Cell) -> bool:
        """Vrai pour une allée que l'on peut traverser."""
        return self.char(cell) in FLOOR_CELLS

    def is_walkable(self, cell: Cell) -> bool:
        """Vrai pour toute case où un robot peut se trouver (allée ou poste)."""
        return self.char(cell) in FLOOR_CELLS or self.char(cell) in STATION_CELLS

    def _moves(self, cell: Cell) -> list[Cell]:
        """Cases accessibles en un pas, sens uniques respectés."""
        x, y = cell
        symbol = self.char(cell)
        directions = [ONE_WAY[symbol]] if symbol in ONE_WAY else DIRECTIONS
        result = []
        for dx, dy in directions:
            target = (x + dx, y + dy)
            kind = self.char(target)
            if not self.is_walkable(target):
                continue
            if symbol in STATION_CELLS and kind in STATION_CELLS:
                continue  # d'un poste, on ressort toujours par l'allée
            if kind in ONE_WAY and ONE_WAY[kind] == (-dx, -dy):
                continue  # interdiction de prendre un sens unique à contresens
            result.append(target)
        return result

    def _build_graph(self) -> None:
        """Construit les successeurs et les prédécesseurs de chaque case."""
        walkable = [c for s in FLOOR_CELLS | STATION_CELLS for c in self.cells.get(s, [])]
        self.reverse = {cell: [] for cell in walkable}
        for cell in walkable:
            self.neighbors[cell] = self._moves(cell)
            for target in self.neighbors[cell]:
                self.reverse[target].append(cell)

    def _build_shelves(self) -> None:
        """Nomme les étagères « A-01 » : lettre de la colonne de rayonnage, numéro de la case."""
        columns = sorted({x for symbol in CATEGORIES for x, _ in self.cells.get(symbol, [])})
        letters = {x: (chr(65 + i) if i < 26 else "A" + chr(65 + i - 26)) for i, x in enumerate(columns)}
        for x in columns:
            number = 0
            for y in range(self.height):
                symbol = self.char((x, y))
                if symbol not in CATEGORIES:
                    continue
                number += 1
                access = next((c for c in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
                               if self.is_floor(c)), None)
                if access is None:
                    raise ValueError(f"Étagère inaccessible en {(x, y)} dans le plan {self.name}")
                self.shelves.append(ShelfSpot(f"{letters[x]}-{number:02d}", (x, y), access, CATEGORIES[symbol]))

    def distances_to(self, goal: Cell) -> dict[Cell, int]:
        """Distance exacte de chaque case vers `goal` (parcours en largeur à rebours, mis en cache).

        Cette table sert d'heuristique **parfaite** à A* : sans trafic, h(n) est la vraie distance.
        """
        if goal not in self._distances:
            table = {goal: 0}
            queue = deque([goal])
            while queue:
                cell = queue.popleft()
                for previous in self.reverse.get(cell, []):
                    # Un poste n'est jamais traversé : il n'est que départ ou arrivée.
                    if previous in table:
                        continue
                    table[previous] = table[cell] + 1
                    if self.is_floor(previous):
                        queue.append(previous)
            self._distances[goal] = table
        return self._distances[goal]

    def walk_neighbors(self, cell: Cell) -> list[Cell]:
        """Voisines d'un piéton : il ignore les sens uniques et accède à la zone piétonne."""
        x, y = cell
        return [c for dx, dy in DIRECTIONS if self.is_walkable(c := (x + dx, y + dy)) or self.char(c) == "H"]

    def walk_distances_to(self, goal: Cell) -> dict[Cell, int]:
        """Distances à pied vers `goal` (même parcours en largeur, sans sens unique)."""
        if goal not in self._walk:
            table, queue = {goal: 0}, deque([goal])
            while queue:
                cell = queue.popleft()
                for previous in self.walk_neighbors(cell):
                    if previous not in table:
                        table[previous] = table[cell] + 1
                        queue.append(previous)
            self._walk[goal] = table
        return self._walk[goal]

    def distance(self, start: Cell, goal: Cell) -> int:
        """Longueur du plus court chemin de `start` à `goal` (très grand si inaccessible)."""
        return self.distances_to(goal).get(start, UNREACHABLE)

    def location_name(self, cell: Cell) -> str:
        """Nom compréhensible d'une case pour les phrases affichées."""
        names = {"R": "quai de réception", "r": "zone palettes", "P": "emballage", "O": "sortie colis",
                 "X": "quai d'expédition", "C": "borne", "K": "garage", "M": "maintenance", "Q": "contrôle qualité"}
        symbol = self.char(cell)
        if symbol in names:
            return f"{names[symbol]} {self.cells[symbol].index(cell) + 1}"
        near = next((s.id for s in self.shelves if s.access == cell), None)
        return f"allée {near}" if near else f"allée ({cell[0]},{cell[1]})"

    def check_connectivity(self) -> list[str]:
        """Vérifie que tout emplacement est atteignable **et** quittable. Renvoie les problèmes.

        On retire du graphe les trajets qui traverseraient un poste : deux allées reliées seulement par une
        borne de recharge ne sont pas vraiment reliées.
        """
        graph = nx.DiGraph((a, b) for a, targets in self.neighbors.items() for b in targets
                           if self.is_floor(a) and self.is_floor(b))
        largest = max(nx.strongly_connected_components(graph), key=len)
        problems = [f"étagère {s.id}" for s in self.shelves if s.access not in largest]
        for symbol in STATION_CELLS:
            for cell in self.cells.get(symbol, []):
                reachable = any(c in largest for c in self.reverse[cell])
                if not reachable or not any(c in largest for c in self.neighbors[cell]):
                    problems.append(f"poste {symbol}{cell}")
        return problems

    def to_dict(self) -> dict:
        """Description envoyée une seule fois à l'interface."""
        return {"name": self.name, "width": self.width, "height": self.height, "rows": self.rows,
                "shelves": [{"id": s.id, "cell": s.cell, "access": s.access, "category": s.category}
                            for s in self.shelves],
                "categories": CATEGORY_LABELS}


@lru_cache(maxsize=16)
def load_layout(name: str) -> Layout:
    """Charge un plan. Il est immuable, donc partagé entre les simulations (distances en cache)."""
    path = CONFIGS / "layouts" / f"{name}.yaml"
    if path.parent != CONFIGS / "layouts" or not path.exists():
        raise ValueError(f"Plan inconnu : {name}")
    return Layout(name=name, rows=read_yaml(path)["map"].splitlines())
