"""
@domain.concrete
@app.asset
@asset.frame
@category.tiles

# Ontology: Source - app.assets.frames.tiles

Package for Tile Frame implementations. 

"""
# Stamdard Libraries
from typing import (
    List,
    Tuple,
    Dict
)
import logging

# Application Libraries
import app.static.settings as settings
from app.static.semantics import (
    Seasons,
    Cycles
)
from app.assets.base import Frame
from app.models.state import (
    AssetState,
    CalendarState
)
from app.models.properties import (
    TileProperties
)

logger = logging.getLogger(__name__)


class SeasonalFrame(Frame):
    def index(self, id: str, properties: TileProperties) -> Dict[str, Tuple[int, int, int, int]]:
        w = properties.dimensions.w
        l = properties.dimensions.l
        crops = {}
        for row, season in enumerate(Seasons):
            for col_cycle, cycle in enumerate(Cycles):
                for period in range(properties.periods):
                    col = col_cycle * properties.periods + period
                    key = settings.SEPARATOR.join([
                        id, 
                        season, 
                        cycle, 
                        str(period)
                    ])
                    crops[key] = (col * w, row * l, w, l)
        return crops

    def eras(self, id: str, properties: TileProperties, calendar: CalendarState) -> List[Tuple[str, int, int]]:
        # TODO: need some way to do modular arithmetic on calendar.period with
        #       tiles.properties.period, i.e. need to allow variable periods. 
        # TODO: with the addition of properties, this would seem to become an animation.
        #       I believe eras() should be deprecated, and Tiles should implement
        #       an Animation class. 
        #       In other words, this logic is essentially equivalent to storing
        #       some field, say `season`, on the TileState and performing the modular
        #       arithmetic as part of its Animation logic.
        base = min(calendar.period, properties.periods - 1)
        key = settings.SEPARATOR.join([
            id, 
            calendar.season, 
            calendar.cycle, 
            str(base)
        ])
        return [(key, 0, 0)]

    def keys(self, id: str, state: AssetState) -> List[Tuple[str, int, int]]:
        # Fallback if accessed outside of macro-temporal canvas baking
        return [(
            settings.SEPARATOR.join([
                id,
                Seasons.SPRING,
                Cycles.ONSET,
                "0"
            ]),0, 0)]