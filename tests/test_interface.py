"""Tests de bout en bout : un vrai navigateur clique dans la vraie interface.

Notion du cours : boucle perception-décision-action, vue depuis la personne qui pilote le système.
Ces tests sont ignorés si l'interface n'est pas compilée ou si Chrome est absent.
"""

from __future__ import annotations

import subprocess
import sys
import time
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sync_api = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "frontend/dist/index.html").exists(), reason="interface non compilée")


@pytest.fixture(scope="module")
def page() -> Iterator[sync_api.Page]:
    """Démarre le serveur et ouvre la page dans Chrome ; échoue si la console signale une erreur."""
    from capture import free_port

    port = free_port()
    server = subprocess.Popen([sys.executable, "-m", "robohive.api.server", "--port", str(port), "--no-browser"])
    errors: list[str] = []
    try:
        for _ in range(80):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1)
                break
            except OSError:
                time.sleep(0.25)
        with sync_api.sync_playwright() as tools:
            try:
                browser = tools.chromium.launch(channel="chrome")
            except sync_api.Error:
                pytest.skip("Chrome absent")
            tab = browser.new_page(base_url=f"http://127.0.0.1:{port}", viewport={"width": 1600, "height": 900})
            tab.on("pageerror", lambda e: errors.append(str(e)))
            tab.goto("/")
            tab.locator(".map-canvas canvas").first.wait_for()
            yield tab
            browser.close()
    finally:
        server.terminate()
    assert not errors, errors


def state(page: sync_api.Page) -> dict:
    """État complet vu par le serveur."""
    return page.request.get("/api/state").json()


def test_pause_freezes_the_clock(page: sync_api.Page) -> None:
    """Pause fige l'horloge, « Pas à pas » avance d'un seul pas."""
    page.request.post("/api/command", data={"type": "time", "paused": False})
    page.get_by_role("button", name="Pause").click()
    page.wait_for_timeout(400)
    before = state(page)["worlds"][0]["fast"]["tick"]
    page.wait_for_timeout(700)
    assert state(page)["worlds"][0]["fast"]["tick"] == before
    page.get_by_role("button", name="Pas à pas").click()
    page.wait_for_timeout(400)
    assert state(page)["worlds"][0]["fast"]["tick"] == before + 1


def test_strategy_changes_live(page: sync_api.Page) -> None:
    """Changer l'algorithme dans les réglages agit sur la simulation en cours."""
    page.get_by_role("tab", name="Réglages").click()
    page.get_by_label("Qui fait quoi").select_option("hungarian")
    page.wait_for_timeout(500)
    assert state(page)["worlds"][0]["fast"]["strategy"]["allocation"] == "hungarian"


def test_person_assigns_a_task(page: sync_api.Page) -> None:
    """Défiez l'IA : choisir une mission puis un robot met ce robot au travail."""
    start = {"type": "start", "scenario": "defiez_ia", "view": "challenge", "skip_to": 10.4}
    page.request.post("/api/command", data=start)
    page.locator(".tasks button").first.click()
    chip = page.locator(".challenge .chips button").first
    name = (chip.text_content() or "").split()[0]
    chip.click()
    for _ in range(3):
        page.get_by_role("button", name="Pas à pas").click()
        page.wait_for_timeout(200)
    robot = next(r for r in state(page)["worlds"][0]["fast"]["robots"] if r["id"] == name)
    assert robot["task"], robot


def test_presenter_moves_through_chapters(page: sync_api.Page) -> None:
    """Page suivante lance le chapitre suivant, ouvre le bon onglet et affiche sa légende."""
    page.goto("/")
    page.locator(".map-canvas canvas").first.wait_for()
    page.keyboard.press("PageDown")
    page.get_by_text("1/8 · Visite de l'entrepôt").wait_for(timeout=15_000)
    page.keyboard.press("PageDown")
    page.get_by_text("2/8 · Un camion arrive").wait_for(timeout=15_000)
    sync_api.expect(page.get_by_role("tab", name="Réception")).to_have_attribute("aria-selected", "true")
    page.get_by_label("Chapitre précédent").click()
    page.get_by_text("1/8 · Visite de l'entrepôt").wait_for(timeout=15_000)
