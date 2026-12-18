"""Messages FIPA-ACL : le langage commun de tous les agents (F14).

[Cours SMA — langages de communication entre agents, actes de langage (speech acts)]
Un message ne transporte pas seulement un contenu : sa **performative** exprime l'intention de
l'émetteur. `REQUEST` demande d'agir, `INFORM` affirme un fait, `PROPOSE` offre un service sous
conditions, `AGREE` engage celui qui l'envoie.
"""

from __future__ import annotations

import itertools
import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any

_ids = itertools.count(1)


class Performative(str, Enum):
    """Actes de langage utilisés dans RoboHive."""

    CFP = "CFP"
    PROPOSE = "PROPOSE"
    ACCEPT_PROPOSAL = "ACCEPT_PROPOSAL"
    REJECT_PROPOSAL = "REJECT_PROPOSAL"
    REQUEST = "REQUEST"
    AGREE = "AGREE"
    REFUSE = "REFUSE"
    INFORM = "INFORM"
    QUERY_IF = "QUERY_IF"
    CANCEL = "CANCEL"
    FAILURE = "FAILURE"


@dataclass
class ACLMessage:
    """Enveloppe FIPA-ACL.

    `ontology` précise le vocabulaire du contenu (« allocation », « recharge », « conflit », « flotte »...).
    `conversation_id` relie tous les messages d'un même échange ; `reply_with` / `in_reply_to` relient une
    réponse à la question exacte.
    """

    performative: Performative
    sender: str
    receiver: str
    content: dict[str, Any] = field(default_factory=dict)
    ontology: str = "allocation"
    conversation_id: str = ""
    reply_with: str = ""
    in_reply_to: str = ""
    id: int = field(default_factory=lambda: next(_ids))
    tick: int = 0

    def reply(self, performative: Performative, **content: Any) -> ACLMessage:
        """Construit la réponse : destinataire, conversation et référence sont remplis automatiquement."""
        return ACLMessage(performative, self.receiver, self.sender, content, self.ontology,
                          self.conversation_id, in_reply_to=self.reply_with)

    def to_json(self) -> str:
        """Sérialise le message pour un transport réseau (XMPP)."""
        return json.dumps(asdict(self) | {"performative": self.performative.value})

    @staticmethod
    def from_json(text: str) -> ACLMessage:
        """Reconstruit un message reçu du réseau."""
        data = json.loads(text)
        data["performative"] = Performative(data["performative"])
        return ACLMessage(**data)

    def to_dict(self) -> dict[str, Any]:
        """Version compacte pour l'inspecteur de messages de l'interface."""
        return {"id": self.id, "tick": self.tick, "p": self.performative.value, "from": self.sender,
                "to": self.receiver, "ontology": self.ontology, "conv": self.conversation_id,
                "content": self.content}
