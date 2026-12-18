"""Dessine les plans d'entrepôt et les enregistre en YAML (configs/layouts).

Les trois plans « petit », « moyen » et « mega » partagent la même logique : réception à gauche,
rayonnages au centre avec allées à sens unique alternées, emballage puis expédition à droite,
recharge et garage en bas. Le plan obtenu reste un simple dessin ASCII, modifiable à la main.
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def spread(count: int, low: int, high: int) -> list[int]:
    """Répartit `count` positions régulièrement entre `low` et `high`."""
    step = (high - low) / max(1, count - 1)
    return [round(low + i * step) for i in range(count)]


def draw(aisles: int, block: int, blocks: int, inbound: int, packing: int, outbound: int,
         chargers: int, top_parking: bool = False) -> list[str]:
    """Dessine un entrepôt.

    `aisles` : nombre de paires de colonnes de rayonnages ; `block` : hauteur d'un bloc ;
    `blocks` : nombre de blocs superposés ; `chargers` : nombre de stations de deux bornes.
    """
    shelf_left = 9
    shelf_right = shelf_left + 3 * aisles - 1
    width, height = shelf_right + 12, 4 + blocks * (block + 2) + 3
    grid = [["." for _ in range(width)] for _ in range(height)]

    def put(x: int, y: int, symbol: str) -> None:
        grid[y][x] = symbol

    for x in range(width):
        put(x, 0, "#"), put(x, height - 1, "#")
    for y in range(height):
        put(0, y, "#"), put(width - 1, y, "#")

    # Rayonnages : deux colonnes dos à dos puis une allée à sens unique, sens alterné.
    categories = "abcdef"
    for b in range(blocks):
        top = 3 + b * (block + 2)
        for a in range(aisles):
            x = shelf_left + 3 * a
            symbol = categories[(b % 2) * 3 + a * 3 // aisles]
            for y in range(top, top + block):
                put(x, y, symbol), put(x + 1, y, symbol)
                if a < aisles - 1:
                    put(x + 2, y, "v" if a % 2 == 0 else "^")

    low, high = 3, height - 8
    # Réception : quais contre le mur gauche, zone de dépose des palettes juste derrière.
    for y in spread(inbound, low, high - 4):
        put(1, y, "R")
        for dy in (0, 1):
            put(4, y + dy, "r"), put(5, y + dy, "#" if dy else "r")
    # Contrôle qualité puis maintenance, en bas à gauche.
    put(1, high, "Q"), put(1, high + 1, "Q")
    put(1, height - 3, "M"), put(1, height - 2, "#"), put(2, height - 2, "M")

    # Emballage : entrée P, poste humain o, sortie O ; expédition X contre le mur droit.
    px = shelf_right + 4
    for y in spread(packing, low, high):
        put(px, y, "P"), put(px + 1, y, "o"), put(px + 2, y, "O")
    for y in spread(outbound, low, high):
        put(width - 2, y, "X")

    # Bas de plan : stations de recharge (2 bornes chacune) et garage ; en haut, garage d'appoint.
    bottom = height - 2
    for x in range(shelf_left - 2, shelf_right + 2):
        put(x, bottom, "K")
    for x in spread(chargers, shelf_left + 2, shelf_right - 3):
        put(x, bottom, "C"), put(x + 1, bottom, "C")
    if top_parking:
        for x in range(shelf_left, shelf_right + 1):
            put(x, 1, "K")
    # Zone piétonne (salle de pause et supervision), fermée aux robots.
    for y in (height - 3, height - 2):
        for x in range(width - 7, width - 1):
            put(x, y, "H")
    return ["".join(row) for row in grid]


DEADLOCK = """\
#####################
#.KK...#######..XX..#
#......#######......#
#.aa.............bb.#
#.aa...#######...bb.#
#.aa...#######...bb.#
#R.....#######.....P#
#r.....#######....Oo#
##CCQM.#######.KKK..#
#####################
"""


def save(name: str, rows: list[str], note: str) -> None:
    """Écrit le plan et vérifie sa connexité."""
    from robohive.warehouse.layout import Layout

    path = ROOT / "configs" / "layouts" / f"{name}.yaml"
    body = "\n".join("  " + r for r in rows)
    path.write_text(f"# {note}\n# Légende : voir src/robohive/warehouse/layout.py\nmap: |\n{body}\n",
                    encoding="utf-8")
    layout = Layout(name, yaml.safe_load(path.read_text(encoding="utf-8"))["map"].splitlines())
    print(f"{name}: {layout.width}x{layout.height}, {len(layout.shelves)} étagères, "
          f"problèmes : {layout.check_connectivity() or 'aucun'}")


if __name__ == "__main__":
    save("petit", draw(3, 5, 2, 1, 2, 2, 1), "Petit entrepôt : tests rapides")
    save("moyen", draw(7, 7, 2, 3, 4, 4, 2), "Entrepôt de démonstration")
    save("mega", draw(16, 9, 4, 6, 10, 8, 8, top_parking=True), "Méga-entrepôt : tests de charge")
    save("interblocage", DEADLOCK.splitlines(), "Deux zones reliées par un couloir d'une case : piège à robots")
    for row in draw(7, 7, 2, 3, 4, 4, 2):
        print(row)
