"""
@domain.concrete
@app.asset
@asset.frame
@category.tiles

# Ontology: Source - app.assets.frames.tiles

Package for Tile Frame implementations. 

"""
# Standard Libraries
from typing import (
    List,
    Optional,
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
    CalendarState,
    MultiplierState
)
from app.models.properties import (
    TileProperties
)

logger = logging.getLogger(__name__)


class SeasonalFrame(Frame):
    """
    Indexes seasonal Environ tile atlases across (Row: Seasons, Column: Cycles x Periods)
    and projects memoized tiled frame keys for elevated (E > 0) renderables.
    """
    _dimensions: Dict[str, Tuple[int, int]] = {}
    _periods: Dict[str, int] = {}

    def index(self, id: str, properties: TileProperties) -> Dict[str, Tuple[int, int, int, int]]:
        """Indexes seasonal crop rectangles and caches unit tile dimensions and period count."""
        w = properties.dimensions.w
        l = properties.dimensions.l
        self._dimensions[id] = (w, l)
        self._periods[id] = properties.periods

        crops: Dict[str, Tuple[int, int, int, int]] = {}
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

    def keys(self, id: str, state: Optional[MultiplierState]) -> List[Tuple[str, int, int]]:
        """
        Emits memoized (era_key, ix * w, iy * l) offsets across state.multiple so
        elevated Environ tiles render directly inside render.assemble without calendar access.
        """
        if state is None:
            return [(
                settings.SEPARATOR.join([
                    id,
                    Seasons.SPRING,
                    Cycles.ONSET,
                    str(0)
                ]),
                0,
                0
            )]

        if state._keys is not None:
            return state._keys

        w, l = self._dimensions.get(id, (32, 32))
        periods = self._periods.get(id, 1)
        base = min(state.period, periods - 1)
        frame_key = settings.SEPARATOR.join([
            id,
            state.season,
            state.cycle,
            str(base)
        ])

        state._keys = [ (frame_key, 0, 0) ]
        # nx = state.multiple.nx 
        # ny = state.multiple.ny
        # state._keys = [
        #     (frame_key, ix * w, iy * l)
        #     for iy in range(ny)
        #     for ix in range(nx)
        # ]
        return state._keys