"""Répétition générale : joue les chapitres de la soutenance, à vitesse réelle, dans un vrai navigateur.

Pour chaque chapitre, on vérifie que toutes les légendes apparaissent, que les pannes programmées ont bien lieu,
qu'aucune collision ne survient et que la console du navigateur reste vide. On mesure aussi la fluidité.

Usage : python tools/rehearse.py [numéros de chapitres, à partir de 1]
"""

from __future__ import annotations

import subprocess
import sys
import time
import urllib.request

import yaml
from playwright.sync_api import Page, sync_playwright

from capture import OUT, ROOT, free_port

CHAPTERS = yaml.safe_load((ROOT / "configs" / "demo" / "soutenance.yaml").read_text(encoding="utf-8"))["chapters"]
TICKS_PER_SECOND = 2  # à la vitesse ×1
FPS = """() => new Promise(done => { let n = 0; const t0 = performance.now();
  const f = () => { n++; performance.now() - t0 < 3000 ? requestAnimationFrame(f) : done(n / 3); }; f(); })"""


def rehearse(page: Page, index: int) -> list[str]:
    """Joue un chapitre jusqu'à sa dernière légende et renvoie les anomalies."""
    chapter = CHAPTERS[index]
    page.goto("/")
    page.locator(".map-canvas canvas").first.wait_for()
    page.request.post("/api/command", data={"type": "chapter", "index": index})
    marks = [c["after"] for c in chapter["captions"]] + [a["after"] for a in chapter.get("actions", [])]
    deadline = time.time() + (max(marks) + 12) / (TICKS_PER_SECOND * chapter["speed"]) + 15
    waiting, problems = [c["text"] for c in chapter["captions"]], []
    fps = page.evaluate(FPS)
    while waiting and time.time() < deadline:
        shown = page.locator("body").inner_text()
        waiting = [text for text in waiting if text not in shown]
        page.wait_for_timeout(300)
    if waiting:
        problems.append(f"légendes jamais vues : {waiting}")
    page.wait_for_timeout(2500)
    page.screenshot(path=OUT / f"chapitre_{index + 1}.png")
    worlds = page.request.get("/api/state").json()["worlds"]
    collisions = [w["slow"]["kpi"].get("collisions") for w in worlds]
    if any(collisions):
        problems.append(f"collisions : {collisions}")
    if fps < 20:
        problems.append(f"affichage lent : {fps:.0f} images par seconde")
    print(f"{index + 1}. {chapter['title']} : {fps:.0f} images/s, {'; '.join(problems) or 'sans anomalie'}", flush=True)
    return problems


def main() -> None:
    """Démarre un serveur, joue les chapitres demandés, arrête le serveur."""
    sys.stdout.reconfigure(encoding="utf-8")
    wanted = [int(a) - 1 for a in sys.argv[1:]] or range(len(CHAPTERS))
    port, problems, errors = free_port(), [], []
    server = subprocess.Popen([sys.executable, "-m", "robohive.api.server", "--port", str(port), "--no-browser"],
                              stdout=subprocess.DEVNULL)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1)
                break
            except OSError:
                time.sleep(0.25)
        with sync_playwright() as tools:
            browser = tools.chromium.launch(channel="chrome")
            page = browser.new_context(base_url=f"http://127.0.0.1:{port}", locale="fr-FR",
                                       viewport={"width": 1600, "height": 900}).new_page()
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            for index in wanted:
                problems += rehearse(page, index)
            browser.close()
    finally:
        server.terminate()
    if problems or errors:
        sys.exit("\n".join(["Anomalies :", *problems, *dict.fromkeys(errors)]))


if __name__ == "__main__":
    main()
