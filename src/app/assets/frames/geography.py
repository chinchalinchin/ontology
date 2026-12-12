"""
@domain.concrete
@app.asset
@asset.frame
@category.geography

# Ontology: Source - app.assets.frames.geography

Geography Frame implementations.
"""
# Standard Libraries
from typing import (
    Dict,
    List,
    Tuple,
    Union
)
import logging

# Application Libraries
import app.static.settings as settings
from app.assets.base import Frame
from app.models.properties import GeographyProperties
from app.models.state import (
    ShorelineState,
    StrataState,
    LandscapeState, 
    AssetState
)
from app.static.semantics import (
    Biomes,
    Directions,
    Seasons,
)

logger = logging.getLogger(__name__)


class BiomeFrame(Frame):
    """
    ## BiomeFrame

    Indexes 2D (Row: Biomes, Column: Seasons) atlases for seasonal Strata and
    Landscapes, memoizing active frame keys on `state._keys`.
    """

    def index(
        self,
        id: str,
        properties: GeographyProperties,
    ) -> Dict[str, Tuple[int, int, int, int]]:
        """Generates crop coordinates across canonical Biome rows and Season columns."""
        w = properties.dimensions.w
        l = properties.dimensions.l
        crops: Dict[str, Tuple[int, int, int, int]] = {}

        for row, biome in enumerate(Biomes):
            base_y = row * l
            for col, season in enumerate(Seasons):
                key = settings.SEPARATOR.join([id, biome, season])
                crops[key] = (col * w, base_y, w, l)

        return crops

    def keys(
        self,
        id: str,
        state: Union[StrataState, LandscapeState],
    ) -> List[Tuple[str, int, int]]:
        """Resolves and memoizes the active (biome, season) frame key."""
        if state._keys is not None:
            return state._keys

        key = settings.SEPARATOR.join([id, state.biome, state.season])
        state._keys = [(key, 0, 0)]
        return state._keys

        
class CardinalFrame(Frame):
    """
    ## CardinalFrame

    Indexes 4 cardinal orientation rows (North, West, South, East) across 4 calendar
    seasons and distal fractional slices, emitting repeating tile offsets along margin length.
    """

    CARDINAL_ROWS = {
        Directions.UP: 0,     # NORTH (Land North, Water South)
        Directions.LEFT: 1,   # WEST  (Land West, Water East)
        Directions.DOWN: 2,   # SOUTH (Land South, Water North)
        Directions.RIGHT: 3,  # EAST  (Land East, Water West)
    }

    def __init__(self, tile_w: int = 32, tile_l: int = 32):
        self.tile_w = tile_w
        self.tile_l = tile_l
        if not hasattr(self, "_dimensions"):
            self._dimensions: Dict[str, Tuple[int, int]] = {}

    def index(
        self,
        id: str,
        properties: GeographyProperties,
    ) -> Dict[str, Tuple[int, int, int, int]]:
        """
        Indexes a 4x4 atlas grid across calendar seasons (columns) and cardinal
        directions (rows), generating crop entries for full tiles and fractional remainder slices.
        """
        w = properties.dimensions.w
        l = properties.dimensions.l
        self.tile_w = w
        self.tile_l = l
        self._dimensions[id] = (w, l)
        crops: Dict[str, Tuple[int, int, int, int]] = {}

        for col, season in enumerate(Seasons):
            base_x = col * w
            for direction, row in self.CARDINAL_ROWS.items():
                base_y = row * l

                # 1. Base full tile key: {id}-{season}-{direction}
                full_key = settings.SEPARATOR.join([
                    id, 
                    season, 
                    direction
                ])
                crops[full_key] = (base_x, base_y, w, l)

                # 2. Fractional slices along the active propagation axis
                if direction in (
                    Directions.UP,
                    Directions.DOWN,
                ):
                    # Horizontal bank: sliced along width W
                    for s in range(1, w):
                        slice_key = settings.SEPARATOR.join([
                            id,
                            season,
                            direction,
                            str(s),
                        ])
                        crops[slice_key] = (base_x, base_y, s, l)
                else:
                    # Vertical bank: sliced along length L
                    for s in range(1, l):
                        slice_key = settings.SEPARATOR.join([
                            id,
                            season,
                            direction,
                            str(s),
                        ])
                        crops[slice_key] = (base_x, base_y, w, s)

        return crops

    def keys(self, id: str, state: ShorelineState) -> List[Tuple[str, int, int]]:
        """
        Emits repeated full-tile keys along state.length and a terminal fractional
        slice remainder for state.season. Memoizes result on state._keys.
        """
        if state._keys is not None:
            return state._keys

        length = state.length
        if length <= 0:
            state._keys = []
            return state._keys

        direction = state.orientation
        season = state.season
        full_key = settings.SEPARATOR.join([
            id,
            season,
            direction,
        ])
        w, l = self._dimensions.get(id, (self.tile_w, self.tile_l))
        frame_keys: List[Tuple[str, int, int]] = []

        if direction in (
            Directions.UP,
            Directions.DOWN,
        ):
            full_tiles = length // w
            rem = length % w

            for i in range(full_tiles):
                frame_keys.append((full_key, i * w, 0))

            if rem > 0:
                slice_key = settings.SEPARATOR.join([
                    id,
                    season,
                    direction,
                    str(rem),
                ])
                frame_keys.append((slice_key, full_tiles * w, 0))

        elif direction in (
            Directions.LEFT,
            Directions.RIGHT,
        ):
            full_tiles = length // l
            rem = length % l

            for i in range(full_tiles):
                frame_keys.append((full_key, 0, i * l))

            if rem > 0:
                slice_key = settings.SEPARATOR.join([
                    id,
                    season,
                    direction,
                    str(rem),
                ])
                frame_keys.append((slice_key, 0, full_tiles * l))

        state._keys = frame_keys
        return state._keys