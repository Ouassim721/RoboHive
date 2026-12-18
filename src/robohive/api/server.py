"""Serveur web : API REST, WebSocket et interface, en une seule commande.

[Cours Architectures — client-serveur] Une boucle unique fait avancer la session et diffuse les images à
tous les navigateurs connectés. Le calcul se fait dans un fil séparé pour que le serveur reste réactif.

Lancement : `python -m robohive.api.server` (ou `make demo`), puis http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import threading
import webbrowser
from contextlib import asynccontextmanager
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from robohive.api.replay import list_replays
from robohive.api.schemas import parse_command
from robohive.api.session import Session, load_chapters
from robohive.core.config import CONFIGS, ROOT, list_scenarios, read_yaml
from robohive.metrics.economics import jobs_report

FRAME_SECONDS = 1 / 20
SLOW_SECONDS = 0.5
DIST = ROOT / "frontend" / "dist"
FIGURES = ROOT / "experiments" / "results" / "figures"
# Seuls ces noms d'hôte sont acceptés : une page web malveillante ne peut pas piloter la démo à distance.
EXTRA_HOSTS = [h for h in os.environ.get("ROBOHIVE_HOSTS", "").split(",") if h]
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver", *EXTRA_HOSTS]


class Hub:
    """Relie la session aux navigateurs connectés."""

    def __init__(self) -> None:
        self.session = Session()
        self.clients: set[WebSocket] = set()
        self.lock = asyncio.Lock()  # la session n'est touchée que par un fil à la fois

    async def apply(self, data: Any) -> None:
        """Valide puis exécute un ordre, et diffuse aussitôt le résultat."""
        command = parse_command(data)
        async with self.lock:
            version = self.session.version
            await asyncio.to_thread(self.session.handle, command)
            messages = [self.session.initial()] if self.session.version != version else []
            messages.append(self.session.frame(slow=True))
            for message in messages:
                await self.broadcast(message)

    async def broadcast(self, message: dict[str, Any]) -> None:
        """Envoie un message à tous ; un client qui ne répond plus est oublié."""
        if not self.clients:
            return
        text = json.dumps(message, separators=(",", ":"))

        async def send(client: WebSocket) -> None:
            try:
                await asyncio.wait_for(client.send_text(text), 2)
            except (RuntimeError, WebSocketDisconnect, TimeoutError):
                self.clients.discard(client)

        await asyncio.gather(*(send(c) for c in list(self.clients)))

    async def run(self) -> None:
        """Boucle principale : avancer la session au rythme demandé, puis diffuser."""
        loop = asyncio.get_running_loop()
        previous = last_slow = loop.time()
        while True:
            now = loop.time()
            elapsed, previous = now - previous, now
            async with self.lock:
                # Sans spectateur, la scène attend : on ne rate rien en rechargeant la page.
                if self.clients and await asyncio.to_thread(self.session.elapse, min(elapsed, 0.25)):
                    slow = now - last_slow >= SLOW_SECONDS or self.session.finished
                    last_slow = now if slow else last_slow
                    await self.broadcast(await asyncio.to_thread(self.session.frame, slow))
            await asyncio.sleep(max(0.001, FRAME_SECONDS - (loop.time() - now)))


def _ignore_closed_browser(loop: asyncio.AbstractEventLoop, context: dict[str, Any]) -> None:
    """Sous Windows, fermer l'onglet affiche une longue erreur sans conséquence : on la tait, et elle seule."""
    if not isinstance(context.get("exception"), ConnectionResetError):
        loop.default_exception_handler(context)


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Démarre la boucle de simulation avec le serveur et l'arrête proprement."""
    asyncio.get_running_loop().set_exception_handler(_ignore_closed_browser)
    application.state.hub = Hub()
    task = asyncio.create_task(application.state.hub.run())
    yield
    task.cancel()
    application.state.hub.session.close()


FIGURE_TITLES = {
    "d1_allocation": "D1 et D8. Négocier vaut mieux qu'une règle naïve ou qu'un dispatcher humain",
    "d2_planification": "D2. Les réservations suppriment les interblocages",
    "d3_disponibilite": "D3. Robots disponibles autour du pic",
    "d3_energie": "D3. Quatre politiques de recharge",
    "d3_prevision": "Prévision des commandes sur de vraies ventes",
    "d4_politiques": "D4. Politiques de recharge : calculées et apprises",
    "d4_apprentissage": "D4. Le Q-Learning rejoint la solution exacte",
    "d4_federe": "Apprendre seul ou ensemble",
    "d5_panne_centrale": "D5. Le serveur central tombe : qui continue ?",
    "d5_messages": "D5. Le prix de la communication",
    "d6_modes": "D6. Humains, robots, ou les deux",
    "d7_resilience": "D7. Black Friday et pannes",
    "f9_rangement": "Ranger selon les ventes",
    "f10_vision": "Réception : quand appeler un humain ?",
    "f16_dimensionnement": "Combien de robots et de bornes ?",
    "f19_emplois": "Emplois selon l'organisation",
    "f20_ray": "Campagne séquentielle contre Ray"}

app = FastAPI(title="RoboHive", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)


@app.get("/api/health")
def health() -> dict[str, str]:
    """Le serveur est-il vivant ?"""
    return {"status": "ok"}


@app.get("/api/meta")
def meta() -> dict[str, Any]:
    """Listes affichées dans les menus."""
    scenarios = [{"name": n, "description": read_yaml(CONFIGS / "scenarios" / f"{n}.yaml").get("description", "")}
                 for n in list_scenarios()]
    chapters = [{"title": c["title"], "minutes": c.get("minutes"), "notes": c.get("notes", ""), "tab": c.get("tab")}
                for c in load_chapters()]
    figures = [{"file": f"{name}.png", "title": title} for name, title in FIGURE_TITLES.items()
               if (FIGURES / f"{name}.png").exists()]
    return {"scenarios": scenarios, "replays": list_replays(), "chapters": chapters, "figures": figures}


@app.get("/api/jobs")
def jobs() -> dict[str, Any]:
    """Modèle d'emplois (F19), calculé à partir des capacités mesurées."""
    report = jobs_report()
    if report is None:
        raise HTTPException(404, "Campagne « capacite » pas encore lancée")
    return report


@app.get("/api/state")
async def state() -> dict[str, Any]:
    """État complet à l'instant présent (utile pour les tests et le débogage)."""
    async with app.state.hub.lock:
        return app.state.hub.session.frame(slow=True)


@app.post("/api/command")
async def run_command(data: dict[str, Any]) -> dict[str, str]:
    """Même chose que par WebSocket, pour piloter la démo depuis un script."""
    try:
        await app.state.hub.apply(data)
    except (ValueError, ConnectionError) as error:  # ValidationError hérite de ValueError
        raise HTTPException(422, _explain(error)) from error
    return {"status": "ok"}


def _explain(error: Exception) -> str:
    """Message d'erreur court et lisible."""
    if isinstance(error, ValidationError):
        first = error.errors()[0]
        return f"Ordre invalide ({'.'.join(str(p) for p in first['loc'][2:])}) : {first['msg']}"
    return str(error)


@app.websocket("/ws")
async def stream(socket: WebSocket) -> None:
    """Flux d'images vers un navigateur, et ordres en retour."""
    origin = socket.headers.get("origin", "")
    if origin and origin.split("://")[-1].rsplit(":", 1)[0] not in ALLOWED_HOSTS:
        await socket.close(code=1008)
        return
    await socket.accept()
    hub: Hub = app.state.hub
    async with hub.lock:
        await socket.send_json(hub.session.initial())
        await socket.send_json(hub.session.frame(slow=True))
        hub.clients.add(socket)
    try:
        while True:
            data = await socket.receive_json()
            try:
                await hub.apply(data)
            except (ValueError, ConnectionError) as error:
                await socket.send_json({"type": "error", "text": _explain(error)})
    except WebSocketDisconnect:
        pass
    finally:
        hub.clients.discard(socket)


FIGURES.mkdir(parents=True, exist_ok=True)
app.mount("/figures", StaticFiles(directory=FIGURES), name="figures")
if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="interface")


def main() -> None:
    """Démarre le serveur et ouvre le navigateur."""
    parser = argparse.ArgumentParser(description="Démo RoboHive")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if not args.no_browser:
        threading.Timer(1.5, webbrowser.open, [f"http://127.0.0.1:{args.port}"]).start()
    print(f"RoboHive : http://127.0.0.1:{args.port}   (Ctrl+C pour arrêter)", flush=True)
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
