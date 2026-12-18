"""Contrôleur de trafic : fait avancer tous les robots d'un pas (F6).

[Cours SMA — coordination ; cours Architectures — émergence des embouteillages dans une simulation de masse]

À chaque pas :
1. chaque robot dit où il veut aller, selon la stratégie de chemins choisie ;
2. la couche de sécurité filtre ces souhaits (humains, puis conflits entre robots) ;
3. les robots avancent ; un contrôle indépendant compte les collisions (toujours 0 attendu) ;
4. les blocages sont analysés : négociation locale (P2), détection des cycles d'attente.

Stratégies : `reactive` (P0) chacun pour soi ; `negotiation` (P2) P0 + négociation des conflits ;
`cooperative` (P1 + P2) réservations espace-temps, la négociation ne servant plus qu'en dernier recours.
"""

from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING

from robohive.communication.protocols.conflict_negotiation import passing_priority, propose_yield
from robohive.planning.astar import astar
from robohive.planning.cooperative_astar import cooperative_path
from robohive.planning.deadlock import find_cycles
from robohive.planning.reservation_table import ReservationTable
from robohive.safety.safety_layer import SafetyLayer, count_collisions
from robohive.warehouse.layout import DIRECTIONS, STATION_CELLS, Cell

if TYPE_CHECKING:
    from robohive.agents.robot import RobotAgent
    from robohive.core.engine import WarehouseEngine

HUMAN_HORIZON = 4  # pas pendant lesquels on évite, en planifiant, les abords d'un humain


class TrafficController:
    """Planifie, sécurise et exécute les déplacements."""

    def __init__(self, engine: WarehouseEngine) -> None:
        self.engine = engine
        self.config = engine.config.planning
        self.cooperative = self.negotiates = False
        humans = engine.config.humans
        self.safety = SafetyLayer(humans.halo_stop, humans.halo_slow)
        self.table = ReservationTable()
        self.plans: dict[str, tuple[int, list[Cell], Cell]] = {}   # robot -> (instant de départ, cases, but)
        self.routes: dict[str, tuple[Cell, list[Cell]]] = {}       # robot -> (but, chemin individuel)
        self.cooldown: dict[str, int] = {}                         # robots chargés : un pas sur deux
        self.spills: set[Cell] = set()                             # allées bloquées (produit renversé)
        self.blocked: set[Cell] = set()                            # allées bloquées + robots en panne
        self._detours: dict[tuple[Cell, bool], dict[Cell, int]] = {}
        self.blocked_by: dict[str, str] = {}
        self.deadlocks_seen: dict[frozenset[str], int] = {}
        self.negotiations: deque[dict] = deque(maxlen=12)
        self.heat: dict[Cell, int] = {}
        self.set_strategy(self.config.strategy)

    def set_strategy(self, name: str) -> None:
        """Choisit la stratégie de chemins ; les anciens plans et réservations sont oubliés."""
        self.cooperative = name == "cooperative"
        self.negotiates = name != "reactive"
        self.table = ReservationTable()
        self.plans.clear()
        self.routes.clear()

    # --- Carte praticable -------------------------------------------------------------------------------
    def relaxed_neighbors(self, cell: Cell) -> list[Cell]:
        """Voisines sans tenir compte des sens uniques (manœuvre de dégagement)."""
        x, y = cell
        layout = self.engine.layout
        return [c for dx, dy in DIRECTIONS if layout.is_walkable(c := (x + dx, y + dy))
                and not (layout.char(cell) in STATION_CELLS and layout.char(c) in STATION_CELLS)]

    def _refresh_blocked(self) -> None:
        """Met à jour les cases impraticables ; les distances de détour sont recalculées si elles changent."""
        blocked = self.spills | {r.pos for r in self.engine.robots.values() if r.broken}
        if blocked != self.blocked:
            self.blocked = blocked
            self._detours.clear()
            self.routes.clear()
            self.plans.clear()

    def _map_for(self, robot: RobotAgent, goal: Cell) -> tuple[dict[Cell, int], object]:
        """Distances vers le but et fonction de voisinage à utiliser.

        Sans obstacle : distances précalculées du plan. Avec obstacles : distances recalculées. Si le robot
        est enfermé derrière un obstacle dans un sens unique, il a le droit de reculer.
        """
        layout = self.engine.layout
        if not self.blocked and robot.yield_cell is None:
            table = layout.distances_to(goal)
            if robot.pos in table:
                return table, layout.neighbors.__getitem__
        for relaxed in (False, True):
            if relaxed is False and robot.yield_cell is not None:
                continue
            table = self._detour(goal, relaxed)
            if robot.pos in table:
                return table, self.relaxed_neighbors if relaxed else layout.neighbors.__getitem__
        return {}, layout.neighbors.__getitem__

    def _detour(self, goal: Cell, relaxed: bool) -> dict[Cell, int]:
        """Distances vers `goal` en évitant les cases bloquées (parcours en largeur à rebours)."""
        key = (goal, relaxed)
        if key not in self._detours:
            layout, table, queue = self.engine.layout, {goal: 0}, deque([goal])
            while queue:
                cell = queue.popleft()
                for previous in (self.relaxed_neighbors(cell) if relaxed else layout.reverse[cell]):
                    if previous in table:
                        continue
                    table[previous] = table[cell] + 1
                    if layout.is_floor(previous) and previous not in self.blocked:
                        queue.append(previous)
            if len(self._detours) > 400:
                self._detours.clear()
            self._detours[key] = table
        return self._detours[key]

    def static_path(self, robot: RobotAgent, limit: int) -> list[Cell]:
        """Prochaines cases du plus court chemin hors trafic (descente des distances)."""
        goal = robot.goal
        if goal is None:
            return []
        table, neighbors = self._map_for(robot, goal)
        path, cell = [], robot.pos
        while cell != goal and len(path) < limit and cell in table:
            options = [c for c in neighbors(cell) if c in table and (c == goal or c not in self.blocked)]
            if not options:
                break
            cell = min(options, key=table.__getitem__)
            path.append(cell)
        return path

    def planned_path(self, robot: RobotAgent) -> list[Cell]:
        """Chemin à dessiner en pointillés dans l'interface."""
        if robot.goal is None or robot.pos == robot.goal:
            return []
        if self.cooperative and robot.name in self.plans:
            start, cells, _ = self.plans[robot.name]
            ahead = cells[self.engine.tick - start:]
            path = [c for i, c in enumerate(ahead) if i == 0 or c != ahead[i - 1]]
            return path[1:] if path and path[0] == robot.pos else path
        return self.static_path(robot, 40)

    # --- Boucle principale --------------------------------------------------------------------------------
    def step(self) -> None:
        """Déplace tous les robots d'au plus une case."""
        engine = self.engine
        robots = list(engine.robots.values())
        if not robots:
            return
        self._refresh_blocked()
        humans = [h.pos for h in engine.humans if h.walking]
        if self.cooperative:
            self._plan_cooperatively(robots, humans)
        positions = {r.name: r.pos for r in robots}
        desired: dict[str, Cell] = {}
        for robot in robots:
            wish = robot.pos if robot.broken or robot.goal is None else self._next_cell(robot)
            if wish in self.blocked:
                wish = robot.pos
            desired[robot.name], robot.safety = self.safety.filter_humans(robot.pos, wish, humans, engine.tick)
            if robot.safety == "stop":
                engine.metrics.safety_stop(robot.name, engine.tick)
        rank = {r.name: passing_priority(r) for r in robots}
        final, refused = self.safety.arbitrate(positions, desired, rank)
        engine.metrics.count("collisions", count_collisions(positions, final))
        for robot in robots:
            self._apply(robot, final[robot.name], refused)
        self._analyse_blockages(robots, refused)

    def _apply(self, robot: RobotAgent, cell: Cell, refused: dict[str, str]) -> None:
        """Déplace un robot et met à jour ses compteurs."""
        if robot.name in refused and robot.stalled == 0:
            self.engine.metrics.count("quasi_collisions")  # freinage de dernière minute, compté une fois
        robot.moved = cell != robot.pos
        if robot.moved:
            self.engine.grid.move_agent(robot, cell)
            self.heat[cell] = self.heat.get(cell, 0) + 1
            if robot.cargo.loaded:
                robot.distance_loaded += 1
                self.cooldown[robot.name] = self.engine.tick + 1
            else:
                robot.distance_empty += 1
            robot.stalled = 0
        elif robot.goal is not None and robot.pos != robot.goal:
            robot.stalled += 1
        else:
            robot.stalled = 0

    def _next_cell(self, robot: RobotAgent) -> Cell:
        """Prochaine case souhaitée selon la stratégie."""
        if robot.pos == robot.goal:
            return robot.pos
        if self.cooperative:
            plan = self.plans.get(robot.name)
            index = self.engine.tick - plan[0] + 1 if plan else 0
            return plan[1][index] if plan and index < len(plan[1]) else robot.pos
        if robot.cargo.loaded and self.cooldown.get(robot.name, 0) >= self.engine.tick:
            return robot.pos  # vitesse réduite de moitié en charge
        if self._must_queue(robot):
            return robot.pos
        path = self._individual_route(robot)
        return path[0] if path else robot.pos

    def _must_queue(self, robot: RobotAgent) -> bool:
        """Règle de circulation « laisser sortir avant d'entrer ».

        Un poste n'a qu'une seule issue : se coller devant enfermerait le robot qui s'y trouve. On attend donc
        à deux cases tant que le poste visé est occupé.
        """
        layout, goal = self.engine.layout, robot.goal
        if layout.char(goal) not in STATION_CELLS or layout.distance(robot.pos, goal) != 2:
            return False
        return any(r.pos == goal for r in self.engine.robots.values() if r is not robot)

    # --- P0 : chacun pour soi -------------------------------------------------------------------------------
    def _individual_route(self, robot: RobotAgent) -> list[Cell]:
        """Chemin A* individuel, recalculé seulement si le but change ou si le robot a été dévié."""
        goal, route = self.routes.get(robot.name, (None, []))
        while route and route[0] == robot.pos:
            route.pop(0)
        adjacent = bool(route) and abs(route[0][0] - robot.pos[0]) + abs(route[0][1] - robot.pos[1]) == 1
        if goal != robot.goal or not adjacent:
            route = self._compute_route(robot, self.blocked)
        self.routes[robot.name] = (robot.goal, route)
        return route

    def _compute_route(self, robot: RobotAgent, avoid: set[Cell]) -> list[Cell]:
        """Lance A* en évitant un ensemble de cases."""
        heuristic, neighbors = self._map_for(robot, robot.goal)
        return astar(robot.pos, robot.goal, neighbors, heuristic, frozenset(avoid - {robot.goal})) or []

    def _recover(self, robot: RobotAgent) -> None:
        """Dernier recours de P0 : contourner le gêneur, sinon faire un pas de côté au hasard."""
        others = {r.pos for r in self.engine.robots.values() if r is not robot}
        route = self._compute_route(robot, self.blocked | others)
        if not route:
            free = [c for c in self.relaxed_neighbors(robot.pos) if c not in others and self.engine.layout.is_floor(c)]
            if free:
                robot.yield_cell = free[int(self.engine.rng.integers(len(free)))]
                robot.yield_until = self.engine.tick + self.config.yield_ticks
        self.routes[robot.name] = (robot.goal, route)
        robot.stalled = 0

    # --- P1 : réservations -----------------------------------------------------------------------------------
    def _plan_cooperatively(self, robots: list[RobotAgent], humans: list[Cell]) -> None:
        """Met à jour les plans périmés, robots prioritaires d'abord."""
        tick = self.engine.tick
        if tick % 4 == 0:
            self.table.prune(tick)
        stationary = {r.pos: (r.busy_until(), r.name) for r in robots if r.pos == r.goal or r.goal is None}
        near = {(x + dx, y + dy) for x, y in humans for dx in (-1, 0, 1) for dy in (-1, 0, 1)}

        def forbidden_for(name: str):
            def forbidden(cell: Cell, t: int) -> bool:
                if cell in self.blocked or (cell in near and t <= tick + HUMAN_HORIZON):
                    return True
                until, owner = stationary.get(cell, (0, name))
                return owner != name and t < until
            return forbidden

        todo = [r for r in robots if self._needs_plan(r)]
        for robot in sorted(todo, key=lambda r: (-r.cargo.loaded, -passing_priority(r))):
            self.table.release(robot.name)
            self.plans.pop(robot.name, None)
            if robot.broken or robot.goal is None or robot.pos == robot.goal:
                continue
            heuristic, neighbors = self._map_for(robot, robot.goal)
            path = cooperative_path(robot.name, robot.pos, robot.goal, tick, window=self.config.window,
                                    step=2 if robot.cargo.loaded else 1, neighbors=neighbors, heuristic=heuristic,
                                    table=self.table, forbidden=forbidden_for(robot.name))
            if path is None:
                # Aucun trajet, même en attendant : le robot garde sa case et les autres replanifieront.
                for victim in self.table.force(robot.name, robot.pos, tick, 3):
                    self.plans.pop(victim, None)
                continue
            self.table.reserve(robot.name, path, tick)
            self.plans[robot.name] = (tick, path, robot.goal)

    def _needs_plan(self, robot: RobotAgent) -> bool:
        """Faut-il replanifier ? But changé, plan trop entamé, ou position différente de la prévision."""
        plan = self.plans.get(robot.name)
        if plan is None:
            return True
        start, cells, goal = plan
        index = self.engine.tick - start
        if goal != robot.goal or index >= self.config.replan_every or index >= len(cells):
            return True
        return cells[index] != robot.pos

    # --- Blocages ------------------------------------------------------------------------------------------------
    def _blocker_of(self, robot: RobotAgent, at: dict[Cell, RobotAgent], refused: dict[str, str]
                    ) -> RobotAgent | None:
        """Robot qui empêche celui-ci d'avancer.

        On regarde dans l'ordre : le refus de la couche de sécurité, le chemin réellement suivi, puis le plus
        court chemin. Attention : il existe souvent plusieurs plus courts chemins ; consulter un autre chemin
        que celui du robot ferait manquer le vrai gêneur.
        """
        if robot.name in refused:
            return self.engine.robots.get(refused[robot.name])
        if not self.cooperative and self._must_queue(robot):
            return at.get(robot.goal)
        route = [] if self.cooperative else self.routes.get(robot.name, (None, []))[1]
        path = route or self.static_path(robot, 1)
        return at.get(path[0]) if path else None

    def _analyse_blockages(self, robots: list[RobotAgent], refused: dict[str, str]) -> None:
        """Qui attend qui ? Négocie, détecte les interblocages et les résout."""
        cfg, tick = self.config, self.engine.tick
        at = {r.pos: r for r in robots}
        self.blocked_by = {}
        for robot in robots:
            if robot.stalled == 0:
                continue
            blocker = self._blocker_of(robot, at, refused)
            if blocker is None or blocker is robot:
                continue
            self.blocked_by[robot.name] = blocker.name
            if self.negotiates and robot.stalled >= cfg.negotiation_after_ticks and not blocker.broken:
                propose_yield(robot, blocker)
            if robot.stalled >= cfg.recovery_after_ticks:
                self._recover(robot)
        stuck = {a: b for a, b in self.blocked_by.items()
                 if self.engine.robots[a].stalled >= cfg.deadlock_after_ticks}
        self._record_deadlocks(find_cycles(stuck), tick)

    def _record_deadlocks(self, cycles: list[frozenset[str]], tick: int) -> None:
        """Compte chaque interblocage une seule fois, tant qu'il dure."""
        self.deadlocks_seen = {c: t for c, t in self.deadlocks_seen.items() if c in cycles or tick - t < 15}
        for cycle in cycles:
            if cycle not in self.deadlocks_seen:
                self.engine.metrics.count("interblocages")
                self.engine.log("conflit", f"Interblocage entre {', '.join(sorted(cycle))}")
            self.deadlocks_seen[cycle] = tick

    def note_negotiation(self, sender: str, receiver: str, text: str) -> None:
        """Mémorise un échange pour dessiner la ligne de négociation entre les deux robots."""
        self.negotiations.append({"a": sender, "b": receiver, "text": text, "tick": self.engine.tick})
