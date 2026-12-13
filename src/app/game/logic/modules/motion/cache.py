"""
@domain.logic
@app.module
@physics.fields
@workflow.fluids
@workflow.gravity

# Ontology: Source - app.game.logic.modules.motion.cache

Versioned static sensor and elevated-substrate cache owned by MotionMechanics.
"""
from __future__ import annotations

# Standard Libraries
from dataclasses import (
    dataclass,
    field
)
from typing import (
    Dict,
    List,
    Optional,
    Tuple,
    TYPE_CHECKING
)

# Application Libraries
import app.static.settings as settings
from app.assets.base import Asset
from app.game.logic.relations import (
    MaterialIndex,
    TerrainIndex
)
from app.static.semantics import (
    AssetCategories,
    AssetInstances,
    Directions
)

if TYPE_CHECKING:
    from app.game.board import Board

# Cython Libraries
import libs.core.physics.queries as queries
from libs.core.math.space import Space

DIRECTION_VECTORS: Dict[str, Tuple[float, float]] = {
    Directions.UP: (0.0, -1.0),
    Directions.DOWN: (0.0, 1.0),
    Directions.LEFT: (-1.0, 0.0),
    Directions.RIGHT: (1.0, 0.0),
}

SHORELINE_NORMALS: Dict[str, Tuple[float, float]] = {
    Directions.UP: (0.0, 1.0),     # Land North -> Inward water normal points South (+Y)
    Directions.DOWN: (0.0, -1.0),  # Land South -> Inward water normal points North (-Y)
    Directions.LEFT: (1.0, 0.0),   # Land West  -> Inward water normal points East (+X)
    Directions.RIGHT: (-1.0, 0.0), # Land East  -> Inward water normal points West (-X)
}

# -----------------------------------------------------------------------------


@dataclass(slots=True)
class SensorBundle:
    """
    Cached 6-tuple primitives `(idx, x, y, w, l, elevation)`, 1:1 parent lookup
    table, precomputed static field scalars, and persistent Space grid.
    """
    primitives: List[Tuple[int, int, int, int, int, int]] = field(default_factory=list)
    lookup: List[Asset] = field(default_factory=list)
    meta: List[Tuple] = field(default_factory=list)
    grid: Optional[Space] = None
    built: bool = False

    def reset(self) -> None:
        """Clears cached sensor lists while retaining the allocated Space grid."""
        self.primitives.clear()
        self.lookup.clear()
        self.meta.clear()
        if self.grid is not None:
            self.grid.clear()
        self.built = False


@dataclass(slots=True)
class LayerFieldCache:
    """Per-layer static environmental sensor bundles and elevated substrate support tables."""
    version: int
    bridges: SensorBundle = field(default_factory=SensorBundle)
    shorelines: SensorBundle = field(default_factory=SensorBundle)
    fluids: SensorBundle = field(default_factory=SensorBundle)
    support_aabbs: Dict[int, List[Tuple[int, int, int, int]]] = field(default_factory=dict)

    def reset(self, version: int) -> None:
        """Resets cached layer structures to a new static_version in place."""
        self.version = version
        self.bridges.reset()
        self.shorelines.reset()
        self.fluids.reset()
        self.support_aabbs.clear()


class FieldCache:
    """
    Manages Board- and static_version-synchronized environmental sensor grids
    and tier-indexed walkable substrate AABBs for MotionMechanics.
    """
    cell_size: int
    _board: Optional[Board]
    _layers: Dict[str, LayerFieldCache]
    _materials: MaterialIndex

    def __init__(
        self,
        materials: MaterialIndex,
        cell_size: int = 64
    ) -> None:
        """Initializes an empty FieldCache bound to an injected MaterialIndex."""
        self.cell_size = cell_size
        self._board = None
        self._layers = {}
        self._materials = materials

    def clear(self) -> None:
        """Drops all cached layer entries and releases the tracked Board reference."""
        self._layers.clear()
        self._board = None

    # ------------------------------------------------ INTERNAL HELPERS

    def _layer(self, board: Board, layer: str) -> LayerFieldCache:
        """
        Retrieves the LayerFieldCache synchronized to `board.static_version(layer)`,
        resetting in place on version bumps to retain persistent Space allocations.
        """
        if self._board is not board:
            self._layers.clear()
            self._board = board

        version = board.static_version(layer)
        entry = self._layers.get(layer)
        if entry is None:
            entry = LayerFieldCache(version=version)
            self._layers[layer] = entry
            return entry

        if entry.version != version:
            entry.reset(version)
        return entry

    def _finalize_bundle(self, bundle: SensorBundle) -> SensorBundle:
        """Populates the bundle's persistent Space grid and marks it built."""
        if bundle.primitives:
            if bundle.grid is None:
                bundle.grid = Space(
                    cell_size=self.cell_size,
                    max_entities=max(256, len(bundle.primitives) + 64)
                )
            queries.populate_bounds(bundle.primitives, bundle.grid)
        bundle.built = True
        return bundle

    def _extract_support_aabbs(
        self,
        board: Board,
        layer: str,
        elevation: int
    ) -> List[Tuple[int, int, int, int]]:
        """
        Extracts primitive (x, y, w, l) AABB tuples for all walkable substrates
        at discrete elevation tier E > 0 (Environ tiles, Geography decks, and Crafts).
        """
        aabbs: List[Tuple[int, int, int, int]] = []

        # 1. Elevated Environ Tiles at tier E
        for tile in board.instances(AssetInstances.ENVIRON, layer):
            if tile.elevation == elevation:
                aabbs.append((
                    int(tile.state.position.x),
                    int(tile.state.position.y),
                    int(tile.state.multiple.nx * tile.dimensions.w),
                    int(tile.state.multiple.ny * tile.dimensions.l)
                ))

        # 2. Walkable Multi-Tier Geography Decks (platforms, rostrums, differentials)
        for geo in board.categories(AssetCategories.GEOGRAPHY, layer):
            decks = geo.properties.decks
            if not decks:
                continue
            deck_hbs = decks.get(elevation - geo.elevation)
            if not deck_hbs:
                continue
            gx = int(geo.state.position.x)
            gy = int(geo.state.position.y)
            for hb in deck_hbs:
                aabbs.append((
                    gx + hb.position.x,
                    gy + hb.position.y,
                    hb.dimensions.w,
                    hb.dimensions.l
                ))

        # 3. Elevated Crafts (Stairs, Bridges, non-obstacle Struts)
        for craft in board.categories(AssetCategories.CRAFTS, layer):
            inst = craft.taxonomy.instance
            base_e = craft.elevation

            if inst == AssetInstances.STAIRS:
                # Full stair tread bounds keep ascending/descending entities supported
                if base_e < elevation <= base_e + craft.state.delta:
                    aabbs.append((
                        int(craft.state.position.x),
                        int(craft.state.position.y),
                        int(craft.dimensions.w),
                        int(craft.dimensions.l)
                    ))

            elif inst == AssetInstances.BRIDGES:
                if base_e == elevation:
                    aabbs.append((
                        int(craft.state.position.x),
                        int(craft.state.position.y),
                        int(craft.dimensions.w),
                        int(craft.dimensions.l)
                    ))

            elif inst == AssetInstances.STRUTS:
                if base_e != elevation:
                    continue
                if (
                    craft.properties.mass < 0
                    or not self._materials.is_obstacle(craft.state.blueprint)
                ):
                    aabbs.append((
                        int(craft.state.position.x),
                        int(craft.state.position.y),
                        int(craft.dimensions.w),
                        int(craft.dimensions.l)
                    ))

        return aabbs

    # ------------------------------------------------ PUBLIC QUERIES

    def bridges(self, board: Board, layer: str) -> SensorBundle:
        """Lazily compiles and returns the cached Bridge sensor bundle for the layer."""
        bundle = self._layer(board, layer).bridges
        if bundle.built:
            return bundle

        idx = 0
        for bridge in board.instances(AssetInstances.BRIDGES, layer):
            sx = bridge.state.position.x
            sy = bridge.state.position.y
            elev = bridge.elevation
            for hb in bridge.hitboxes:
                bundle.primitives.append((
                    idx,
                    sx + hb.position.x,
                    sy + hb.position.y,
                    hb.dimensions.w,
                    hb.dimensions.l,
                    elev
                ))
                bundle.lookup.append(bridge)
                idx += 1

        return self._finalize_bundle(bundle)

    def shorelines(self, board: Board, layer: str) -> SensorBundle:
        """
        Lazily compiles and returns the cached Shoreline sensor bundle with
        precomputed `(nx, ny, thickness)` metadata per primitive.
        """
        bundle = self._layer(board, layer).shorelines
        if bundle.built:
            return bundle

        idx = 0
        for shore in board.instances(AssetInstances.SHORELINES, layer):
            sx = shore.state.position.x
            sy = shore.state.position.y
            elev = shore.elevation
            nx, ny = SHORELINE_NORMALS.get(shore.state.orientation, (0.0, 0.0))
            thickness = TerrainIndex.thickness(shore.properties)
            meta_entry = (nx, ny, thickness)
            for hb in shore.hitboxes:
                bundle.primitives.append((
                    idx,
                    sx + hb.position.x,
                    sy + hb.position.y,
                    hb.dimensions.w,
                    hb.dimensions.l,
                    elev
                ))
                bundle.lookup.append(shore)
                bundle.meta.append(meta_entry)
                idx += 1

        return self._finalize_bundle(bundle)

    def fluids(self, board: Board, layer: str) -> SensorBundle:
        """
        Lazily compiles and returns the cached Fluid sensor bundle with
        precomputed `(vx, vy)` current velocity metadata per primitive.
        """
        bundle = self._layer(board, layer).fluids
        if bundle.built:
            return bundle

        idx = 0
        for fluid in board.instances(AssetInstances.FLUIDS, layer):
            sx = fluid.state.position.x
            sy = fluid.state.position.y
            elev = fluid.elevation
            ux, uy = DIRECTION_VECTORS.get(fluid.state.source, (0.0, 0.0))
            speed = fluid.state.flow * settings.BASE_FLOW_SPEED
            vel_entry = (ux * speed, uy * speed)
            for hb in fluid.hitboxes:
                bundle.primitives.append((
                    idx,
                    sx + hb.position.x,
                    sy + hb.position.y,
                    hb.dimensions.w,
                    hb.dimensions.l,
                    elev
                ))
                bundle.lookup.append(fluid)
                bundle.meta.append(vel_entry)
                idx += 1

        return self._finalize_bundle(bundle)

    def support(
        self,
        board: Board,
        layer: str,
        elevation: int
    ) -> List[Tuple[int, int, int, int]]:
        """Returns cached walkable substrate AABBs for a single elevation tier E > 0."""
        if elevation <= 0:
            return []
        support_aabbs = self._layer(board, layer).support_aabbs
        cached = support_aabbs.get(elevation)
        if cached is not None:
            return cached
        extracted = self._extract_support_aabbs(board, layer, elevation)
        support_aabbs[elevation] = extracted
        return extracted

    def support_tiers(
        self,
        board: Board,
        layer: str,
        max_elevation: int
    ) -> Dict[int, List[Tuple[int, int, int, int]]]:
        """
        Ensures walkable substrate AABBs are cached for tiers `1..max_elevation`
        and returns the layer's tier-indexed support dictionary for Cython freefall.
        """
        support_aabbs = self._layer(board, layer).support_aabbs
        for tier in range(1, max_elevation + 1):
            if tier not in support_aabbs:
                support_aabbs[tier] = self._extract_support_aabbs(board, layer, tier)
        return support_aabbs