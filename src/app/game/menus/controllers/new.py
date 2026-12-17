"""
@domain.logic
@domain.concrete
@app.menu
@menu.controller
@workflow.hydration

# Ontology: Source - app.game.menus.controllers.new
"""
from __future__ import annotations

# Standard Libraries
import collections
import logging
from typing import TYPE_CHECKING

# Application Libraries
from app.game.menus.controllers.base import MenuController
from app.game.menus.core import Menu
from app.models.menus import TerminalEvent

if TYPE_CHECKING:
    from app.game.board import Board


logger = logging.getLogger(__name__)

class NewController(MenuController):
    def open(self, menu: Menu, board: Board, bus: collections.deque) -> None:
        pass

    def close(self, menu: Menu, board: Board, bus: collections.deque) -> None:
        pass

    def select(self, name: str, menu: Menu, board: Board, bus: collections.deque) -> None:
        pass

    def update(self, menu: Menu, board: Board, bus: collections.deque) -> None:
        # GUARD: Prevent transition loop while waiting for Engine to drain the TerminalEvent
        if board.loaded:
            return

        # TODO: everything

        # Set the flag to trip the guard clause on the next tick
        board.loaded = True
        bus.append(TerminalEvent())