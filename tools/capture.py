"""Captures d'écran de l'interface réelle, pour les rapports et le README.

Le script démarre le serveur sur un port libre, pilote la page comme le ferait une personne, puis vérifie
qu'aucune erreur n'apparaît dans la console du navigateur. Il utilise Chrome, déjà installé.

Usage : python tools/capture.py [nom ...]      (sans nom : toutes les captures)
"""

from __future__ import annotations

import socket
import subprocess
import sys
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "images"


def free_port() -> int:
    """Port libre, pour ne pas gêner une démo déjà lancée."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def order(page: Page, **command) -> None:
    """Envoie un ordre au serveur."""
    answer = page.request.post("/api/command", data=command)
    assert answer.ok, answer.text()


def play(page: Page, scenario: str, hour: float, seconds: float = 3, **options) -> None:
    """Ouvre un scénario à une heure donnée et le laisse vivre quelques secondes."""
    order(page, type="start", scenario=scenario, skip_to=hour, **options)
    order(page, type="time", speed=1, paused=False)
    page.wait_for_timeout(int(seconds * 1000))


def overview(page: Page) -> None:
    """Vue générale d'une matinée normale."""
    play(page, "journee_type", 10.0)


def robot_sheet(page: Page) -> None:
    """Fiche BDI d'un robot."""
    play(page, "journee_type", 11.0)
    page.get_by_role("tab", name="Robot").click()
    page.locator(".chips button").nth(3).click()
    page.wait_for_timeout(1200)


def narration(page: Page) -> None:
    """Mode narration : toutes les intentions à l'écran."""
    play(page, "journee_type", 9.5, 1)
    page.get_by_role("button", name="Narration").click()
    page.wait_for_timeout(2500)


def split(page: Page) -> None:
    """Écran partagé : référence contre RoboHive."""
    play(page, "journee_type", 12.0, view="split")


def challenge(page: Page) -> None:
    """Défiez l'IA."""
    play(page, "defiez_ia", 10.4, view="challenge")


def messages(page: Page) -> None:
    """Inspecteur de messages FIPA-ACL et bulles d'enchères."""
    play(page, "journee_type", 10.5, allocation="cnp")
    page.get_by_role("tab", name="Messages").click()
    page.wait_for_timeout(1500)


def controls(page: Page) -> None:
    """Panneau de réglages."""
    play(page, "journee_type", 9.2, 1)
    page.get_by_role("tab", name="Réglages").click()
    page.wait_for_timeout(500)


def charts(page: Page) -> None:
    """Courbes de la journée."""
    play(page, "pic_energie", 14.0, 1.5)
    page.get_by_role("tab", name="Courbes").click()
    page.wait_for_timeout(1000)


def reception(page: Page) -> None:
    """Reconnaissance des articles à la réception."""
    play(page, "arrivee_massive", 9.0, 1.5)
    page.get_by_role("tab", name="Réception").click()
    page.wait_for_timeout(1000)


def trap(page: Page) -> None:
    """Piège à robots : interblocages à gauche, réservations à droite."""
    play(page, "interblocage", 10.5, view="split")


def negotiation(page: Page) -> None:
    """Deux robots négocient un passage (P2, sans réservations)."""
    play(page, "interblocage", 9.6, 0.5, planning="negotiation")
    order(page, type="time", speed=0.5)
    page.get_by_label("Bulles d'intention").check()
    for _ in range(60):  # on attend une vraie négociation, sans la provoquer
        world = page.request.get("/api/state").json()["worlds"][0]["fast"]
        if any(world["tick"] - n["tick"] <= 1 for n in world["negotiations"]):
            break
        page.wait_for_timeout(250)
    order(page, type="time", paused=True)
    page.wait_for_timeout(500)


def central_crash(page: Page) -> None:
    """Serveur central coupé : les robots élisent un remplaçant."""
    play(page, "panne_serveur_central", 11.15, allocation="cnp")


def breakdown(page: Page) -> None:
    """Robot en panne dans une allée, technicien en route."""
    play(page, "panne_robot", 10.06, 2)


def peak(page: Page) -> None:
    """Pic d'énergie : la référence a vidé sa flotte, RoboHive l'a préchargée."""
    play(page, "pic_energie", 12.3, 1, view="split")


def results(page: Page) -> None:
    """Onglet Résultats."""
    play(page, "journee_type", 10.0, 1)
    page.get_by_role("tab", name="Résultats").click()
    page.wait_for_timeout(1500)


def jobs(page: Page) -> None:
    """Panneau Emplois."""
    results(page)
    page.locator(".jobs").scroll_into_view_if_needed()
    page.locator(".jobs h4").scroll_into_view_if_needed()
    page.wait_for_timeout(300)


def staffing(page: Page) -> None:
    """Équipe à prévoir, d'après la prévision."""
    play(page, "black_friday", 12.0, 1)
    page.get_by_role("tab", name="Courbes").click()
    page.get_by_text("Équipe à prévoir").scroll_into_view_if_needed()
    page.wait_for_timeout(600)


SHOTS: dict[str, Callable[[Page], None]] = {
    f.__name__: f for f in (overview, robot_sheet, narration, split, challenge, messages, controls, charts, reception,
                              trap, negotiation, central_crash, breakdown, peak,
                              results, jobs, staffing)}


def main() -> None:
    """Démarre le serveur, prend les captures demandées, arrête le serveur."""
    OUT.mkdir(parents=True, exist_ok=True)
    port = free_port()
    server = subprocess.Popen([sys.executable, "-m", "robohive.api.server", "--port", str(port), "--no-browser"])
    errors: list[str] = []
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1)
                break
            except OSError:
                time.sleep(0.25)
        with sync_playwright() as tools:
            browser = tools.chromium.launch(channel="chrome")
            context = browser.new_context(base_url=f"http://127.0.0.1:{port}", viewport={"width": 1600, "height": 900},
                                          locale="fr-FR")
            page = context.new_page()
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            for name in sys.argv[1:] or SHOTS:
                page.goto("/")
                page.locator(".map-canvas canvas").first.wait_for()
                SHOTS[name](page)
                page.screenshot(path=OUT / f"{name}.png")
                print("capture :", name, flush=True)
            browser.close()
    finally:
        server.terminate()
    if errors:
        sys.exit("Erreurs dans la console du navigateur :\n" + "\n".join(dict.fromkeys(errors)))


if __name__ == "__main__":
    main()
