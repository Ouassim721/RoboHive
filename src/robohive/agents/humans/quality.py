"""Opérateur qualité : l'humain dans la boucle de la reconnaissance d'images (F10, F11).

Quand le réseau de neurones hésite, la palette arrive ici. La personne regarde l'article et corrige la
catégorie : l'IA traite les cas faciles, l'humain garde la décision sur les cas difficiles.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import mesa

from robohive.agents.humans.body import HumanBody
from robohive.communication.acl import Performative
from robohive.warehouse.layout import Cell

if TYPE_CHECKING:
    from robohive.core.engine import WarehouseEngine


class QualityOperatorAgent(mesa.Agent):
    """Vérifie les palettes douteuses, une par une."""

    is_human = True
    role = "qualite"
    walking = False  # poste fixe, derrière une barrière

    def __init__(self, model: WarehouseEngine, index: int, cell: Cell) -> None:
        super().__init__(model)
        self.name = f"Q{index + 1}"
        self.body = HumanBody.create(model.config.humans, model.clock, index + 2)
        self.current: int | None = None
        self.work_left = 0.0
        self.intention = "En attente d'un article douteux"
        model.grid.place_agent(self, cell)

    def step(self) -> None:
        """Contrôle l'article en cours ou prend le suivant."""
        model = self.model
        if self.current is None:
            if self.body.on_break(model.tick) or self.body.take_break_if_due(model.tick, model.clock):
                self.intention = "En pause"
                return
            self.intention = "En attente d'un article douteux"
            if not model.quality_queue:
                return
            self.current = model.quality_queue.pop(0)
            self.work_left = model.config.work.quality_check
            self.intention = f"Je vérifie la palette {self.current}"
        self.body.work()
        self.work_left -= self.body.speed_factor
        if self.work_left <= 0:
            self._decide()

    def _decide(self) -> None:
        """Corrige l'étiquette, informe le gestionnaire de quais et relance le rangement."""
        model = self.model
        pallet = model.inventory.pallets[self.current]
        wrong = pallet.target_sku is not None and pallet.target_sku != pallet.sku
        pallet.target_sku, pallet.checked = pallet.sku, True
        model.metrics.count("erreurs_corrigees_par_humain" if wrong else "doutes_leves_par_humain")
        model.log("qualite", f"{self.name} {'corrige' if wrong else 'confirme'} la palette {pallet.id} : "
                             f"{model.catalog[pallet.sku].name}")
        model.send(Performative.INFORM, self.name, "journal", {"palette": pallet.id, "sku": pallet.sku},
                   ontology="qualite")
        model.dock_manager.post_putaway(pallet)
        self.current = None
