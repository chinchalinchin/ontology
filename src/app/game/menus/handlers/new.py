"""
@domain.concrete
@domain.system
@app.menu
@menu.handler
@workflow.hydration

# Ontology: Source - app.game.menus.handlers.new

State event handling implementation.
"""
# Standard Libraries
import logging

# Application Libraries
from app.static.semantics import Menus
from app.models.menus import (
    MenuEvent,
    NewEvent,
    NewContext
)
from app.game.menus.core import EventData
from app.game.menus.handlers.base import EventHandler

logger = logging.getLogger(__name__)


class NewEventHandler(EventHandler):
    def handle(self, event: NewEvent, data: EventData) -> None:
        if not data.board.designer:
            logger.warning("NewEvent received, but no Designer defined on Board")
            return
        
        data.board.designer.target = event.id    
        data.bus.append(MenuEvent(
            id=Menus.NEW, 
            context=NewContext(
                registry=next(iter(data.screens.values())).registry,
                screens=data.screens,
                screensize=next(iter(data.screens.values())).screensize
            )
        ))
