"""Fabrique : nom de configuration -> stratégie d'allocation."""

from __future__ import annotations

from robohive.allocation.base import Allocator
from robohive.allocation.batch_auction import BatchAuctionAllocator
from robohive.allocation.cnp import ContractNetAllocator
from robohive.allocation.fifo import FifoAllocator
from robohive.allocation.human_dispatcher import HumanDispatcherAllocator, ManualAllocator
from robohive.allocation.hungarian import HungarianAllocator
from robohive.allocation.nearest import NearestAllocator

STRATEGIES: dict[str, type[Allocator]] = {
    cls.name: cls for cls in (FifoAllocator, NearestAllocator, HungarianAllocator, ContractNetAllocator,
                              BatchAuctionAllocator, HumanDispatcherAllocator, ManualAllocator)}


def make_allocator(name: str, engine) -> Allocator:
    """Crée la stratégie demandée."""
    return STRATEGIES[name](engine)
