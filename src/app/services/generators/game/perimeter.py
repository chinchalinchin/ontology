"""
@domain.system
@app.service
@workflow.generation
@workflow.collisions

# Ontology: Source - app.services.generators.game.perimeter

Dynamic perimeter generation partitioned by elevation.
"""
from __future__ import annotations

# Standard Libraries
import logging
from typing import (
    List,
    Dict,
    Optional,
    TYPE_CHECKING
)

# Application Libraries
from app.assets.hitboxes import ElevatedHitbox
from app.static.semantics import (
    AssetCategories,
    AssetInstances,
    Families
)

if TYPE_CHECKING:
    from app.game.board import Board

# Cython Libraries
import libs.core.math.geometry as geometry
from libs.core.models import (
    Boundary,
    Dimensions,
    Position
)

logger = logging.getLogger(__name__)


class Perimeter:
    """
    Derives simply-connected outer hulls of an environment partitioned by layer and elevation.
    """

    @classmethod
    def extract(cls, board: Board, layer: str, elevation: Optional[int] = None) -> List[tuple[int, int, int, int]]:
        """
        Extracts world-space AABB rectangles (x1, y1, x2, y2) forming the
        walkable footprint union for a layer and discrete elevation tier.
        """
        rects = []
        target_e = 0 if elevation is None else max(0, elevation)

        # 1. Map Tiles at their deployed elevation tier
        tiles = board.categories(AssetCategories.TILES, layer)
        for tile in tiles:
            if tile.taxonomy.instance == AssetInstances.ENVIRON:
                if max(0, tile.elevation) != target_e:
                    continue
            elif tile.taxonomy.instance == AssetInstances.CANOPY:
                if target_e != 0:
                    continue
            else:
                continue

            w = tile.properties.dimensions.w
            l = tile.properties.dimensions.l
            nx = tile.state.multiple.nx
            ny = tile.state.multiple.ny
            x1 = int(tile.state.position.x)
            y1 = int(tile.state.position.y)
            rects.append((x1, y1, x1 + (nx * w), y1 + (ny * l)))

        # 2. Map Elevated Craft Substrates (Bridges and Stair inclines at E > 0)
        if target_e > 0:
            crafts = board.categories(AssetCategories.CRAFTS, layer)
            for craft in crafts:
                base_e = max(0, craft.elevation)
                if craft.taxonomy.instance == AssetInstances.STAIRS:
                    if base_e + craft.state.delta == target_e:
                        x1 = int(craft.state.position.x)
                        y1 = int(craft.state.position.y)
                        hbs = craft.hitboxes
                        if hbs:
                            for hb in hbs:
                                hx1 = x1 + hb.position.x
                                hy1 = y1 + hb.position.y
                                rects.append((hx1, hy1, hx1 + hb.dimensions.w, hy1 + hb.dimensions.l))
                        else:
                            rects.append((x1, y1, x1 + craft.dimensions.w, y1 + craft.dimensions.l))
                elif craft.taxonomy.instance == AssetInstances.BRIDGES:
                    if base_e == target_e:
                        x1 = int(craft.state.position.x)
                        y1 = int(craft.state.position.y)
                        nx = craft.state.multiple.nx if craft.state.multiple else 1
                        ny = craft.state.multiple.ny if craft.state.multiple else 1
                        rects.append((
                            x1,
                            y1,
                            x1 + (nx * craft.dimensions.w),
                            y1 + (ny * craft.dimensions.l)
                        ))

        # 3. Map Multi-Tier Geography (Summit decks and carved Differential treads)
        for geo in board.categories(AssetCategories.GEOGRAPHY, layer):
            if not isinstance(geo.hitbox, ElevatedHitbox):
                continue

            family = geo.properties.family
            base_e = max(0, geo.elevation)
            delta = ElevatedHitbox.delta(geo.properties)
            if delta <= 0:
                continue

            summit_e = base_e + delta
            if family == Families.DIFFERENTIALS:
                # Union central ascent tread into both base_e (carves entrance channel) and summit_e
                if target_e == base_e or target_e == summit_e:
                    gx = int(geo.state.position.x)
                    gy = int(geo.state.position.y)
                    for hb in geo.hitbox.surface(geo.properties, geo.state, summit_e):
                        hx1 = gx + hb.position.x
                        hy1 = gy + hb.position.y
                        rects.append((hx1, hy1, hx1 + hb.dimensions.w, hy1 + hb.dimensions.l))
           
            elif family in (
                Families.PLATFORMS, 
                Families.ROSTRUMS
            ):
                if target_e == summit_e:
                    gx = int(geo.state.position.x)
                    gy = int(geo.state.position.y)
                    for hb in geo.hitbox.surface(geo.properties, geo.state, summit_e):
                        hx1 = gx + hb.position.x
                        hy1 = gy + hb.position.y
                        rects.append((hx1, hy1, hx1 + hb.dimensions.w, hy1 + hb.dimensions.l))

        # 4. Map Static Architecture
        objects = board.categories(AssetCategories.OBJECTS, layer)
        crafts = board.categories(AssetCategories.CRAFTS, layer)
        space = objects + crafts
        for obj in space:
            # Exclude movable bodies, dynamic crafts, and platforms from standard hulls
            mass = obj.properties.mass
            if mass > 0 or obj.taxonomy.instance in (
                AssetInstances.CRATES,
                AssetInstances.CHESTS,
                AssetInstances.RAFTS,
                AssetInstances.STAIRS,
                AssetInstances.BRIDGES
            ):
                continue

            # Elevation Partitioning: collapse <= 0 to Tier 0
            if target_e == 0:
                if obj.elevation > 0:
                    continue
            else:
                if obj.elevation != target_e:
                    continue

            x1 = int(obj.state.position.x)
            y1 = int(obj.state.position.y)
            rects.append((x1, y1, x1 + obj.dimensions.w, y1 + obj.dimensions.l))

        return rects

    @classmethod
    def generate(cls, board: Board, layer: str) -> Dict[int, List[Boundary]]:
        """Generates per-elevation perimeter hulls across tiles, crafts, and multi-tier geography."""
        weights = board.weights(layer)
        stairs = board.instances(AssetInstances.STAIRS, layer)
        tiles = board.instances(AssetInstances.ENVIRON, layer)
        geos = board.categories(AssetCategories.GEOGRAPHY, layer)

        # Collapse all non-positive elevations to Tier 0
        elevations = (
            {
                max(0, e)
                for w in weights
                for e in w.hitbox.elevations(w.properties, w.state)
            }
            | {
                max(0, s.elevation + s.state.delta)
                for s in stairs
            }
            | {
                max(0, t.elevation)
                for t in tiles
            }
            | {
                max(0, g.elevation + ElevatedHitbox.delta(g.properties))
                for g in geos
                if isinstance(g.hitbox, ElevatedHitbox)
            }
            | {0}
        )
        perimeters_by_tier: Dict[int, List[Boundary]] = {}

        for elevation in elevations:
            rects = cls.extract(board, layer, elevation=elevation)
            if not rects:
                continue

            raw_contours = geometry.contours(rects)
            perimeters_by_tier[elevation] = [
                Boundary(Position(x, y), Dimensions(w, l))
                for x, y, w, l, *_ in raw_contours
            ]
        return perimeters_by_tier