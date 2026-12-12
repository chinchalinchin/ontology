"""
@domain.concrete
@domain.logic
@app.menu
@menu.handler
@workflow.seasons

# Ontology: Source - app.game.menus.handlers.seasons

Season event handling implementation.
"""
# Standard Libraries
import logging

# Application Libraries
from app.static.semantics import (
    AssetCategories,
    AssetInstances
)
from app.models.menus import SeasonEvent
from app.game.menus.core import EventData
from app.game.menus.handlers.base import EventHandler

logger = logging.getLogger(__name__)

_SEASONAL_GEOGRAPHY = (
    AssetInstances.SHORELINES,
    AssetInstances.STRATA,
    AssetInstances.LANDSCAPES,
)


class SeasonEventHandler(EventHandler):
    """
    Handles macro-temporal SeasonEvents by synchronizing seasonal geography and
    elevated Environ tile states, invalidating frame key caches, and triggering
    static canvas reconstruction.
    """

    def handle(self, event: SeasonEvent, data: EventData) -> None:
        if not data.board:
            return

        active_season = data.board.calendar.season
        cycle = data.board.calendar.cycle
        period = data.board.calendar.period

        logger.info(
            f"SeasonEventHandler: Received SeasonEvent for season='{active_season}' "
            f"(Cycle='{cycle}', Period={period})"
        )

        # 1. Screen Reconstruction: Re-bake tier-0 seasonal tile canvases
        if data.screens:
            for layer, screen in data.screens.items():
                tiles = data.board.categories(AssetCategories.TILES, layer)
                logger.info(
                    f"SeasonEventHandler: Triggering canvas reconstruction for layer='{layer}' "
                    f"({len(tiles)} tiles) to season='{active_season}'."
                )
                screen.reconstruct(tiles, data.board.calendar)

        # 2. Seasonal Geography Frame Invalidation (Shorelines, Strata/Cliffs, Landscapes)
        updated_geo = 0
        for instance in _SEASONAL_GEOGRAPHY:
            for asset in data.board.instances(instance):
                prev_season = asset.state.season
                asset.state.season = active_season
                asset.state._keys = None
                updated_geo += 1
                logger.debug(
                    f"SeasonEventHandler: Updated {instance} '{asset.name}' "
                    f"season '{prev_season}' -> '{active_season}' (_keys invalidated)."
                )

        # 3. Elevated Environ Tile Frame Invalidation (E > 0 renderables)
        updated_tiles = 0
        for tile in data.board.instances(AssetInstances.ENVIRON):
            if tile.elevation <= 0:
                continue
            tile.state.season = active_season
            tile.state.cycle = cycle
            tile.state.period = period
            tile.state._keys = None
            updated_tiles += 1

        logger.info(
            f"SeasonEventHandler: Synchronized {updated_geo} seasonal geography assets "
            f"and {updated_tiles} elevated Environ tiles to season='{active_season}'."
        )