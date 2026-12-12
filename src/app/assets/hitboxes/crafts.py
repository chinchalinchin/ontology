"""
@domain.concrete
@app.asset
@asset.hitbox
@category.crafts
@modality.material

# Ontology: Source - app.assets.hitboxes.crafts

Craft HitboxSchema implementations.

## TODOs

- With the implementation of Elevated Geography in Phase 11, the ElevatedHitbox has become more of a "core" implementation, since it is shred across Asset Categories. Should be moved to the appropriate module.
- Move static predicates into predicates module.
"""
# Standard Libraries
from typing import (
    Dict,
    List,
    Optional,
    Tuple,
    Union
)
import logging

# Application Libraries
import app.game.logic.predicates as predicates
from app.assets.base import HitboxSchema
from app.game.logic.relations import MaterialIndex
from app.models.state import (
    CraftState,
    GeographyState,
    StrataState
)
from app.models.properties import (
    CraftProperties,
    GeographyProperties
)
from app.static.semantics import (
    Cliffs,
    Families
)

# Cython Libraries
from libs.core.models import (
    Dimensions,
    Hitbox,
    Position
)

# ------------------------------------------------------

logger = logging.getLogger(__name__)

# ------------------------------------------------------

_SURFACE_FAMILIES = frozenset((
    Families.PLATFORMS,
    Families.ROSTRUMS,
    Families.DIFFERENTIALS,
))

_HORIZONTAL_CLIFFS = frozenset((
    Cliffs.NORTH,
    Cliffs.SOUTH,
    Cliffs.FACADE,
))


class ElevatedHitbox(HitboxSchema):
    """
    Resolves single-tier, relative tier-indexed, and embankment hitboxes for Crafts and Geography.

    For walkable multi-tier Geography families (platforms, rostrums, differentials),
    offsets `k < delta` act as solid collision obstructions while offset `k == delta`
    is exposed exclusively through `surface()` as a walkable deck or ascent tread.

    For `Families.EMBANKMENTS` (`cliffs`), `facade` blocks at `base_e`, upper rims
    block under-cliff entry at `base_e - 1`, and `Cliffs.NORTH` emits a thin top-edge
    barrier at `base_e` to prevent northward southward-freefall traps.
    """
    _EMBANKMENT_CACHE: Dict[Tuple[int, int], List[Hitbox]] = {}


    @classmethod
    def _cached_box(cls, w: int, l: int) -> List[Hitbox]:
        """Returns a cached origin-anchored Hitbox list for stretched embankment bounds."""
        if w <= 0 or l <= 0:
            return []
        key = (w, l)
        cached = cls._EMBANKMENT_CACHE.get(key)
        if cached is None:
            cached = [Hitbox(Position(0, 0), Dimensions(w, l))]
            cls._EMBANKMENT_CACHE[key] = cached
        return cached


    @staticmethod
    def _is_embankment(
        properties: Union[CraftProperties, GeographyProperties]
    ) -> bool:
        """Returns True for procedural cliff embankments."""
        return (
            isinstance(properties, GeographyProperties)
            and properties.family == Families.EMBANKMENTS
        )


    @staticmethod
    def _embankment_metrics(
        properties: GeographyProperties
    ) -> Tuple[int, int, int]:
        """Extracts canonical (unit_w, unit_l, rim_l) from static cliff hitboxes."""
        hitboxes = properties.hitboxes
        unit_w, unit_l, rim_l = 32, 32, 8
        if isinstance(hitboxes, dict):
            under = hitboxes.get(-1)
            if under:
                unit_w = under[0].dimensions.w
                unit_l = under[0].dimensions.l
            rim = hitboxes.get(0)
            if rim:
                rim_l = rim[0].dimensions.l
        return unit_w, unit_l, rim_l


    @staticmethod
    def _embankment_count(state: StrataState) -> int:
        """Resolves unit-tile span count along the active cardinal expansion axis."""
        if state.multiple is None:
            return 2
        if state.part in _HORIZONTAL_CLIFFS:
            return state.multiple.nx
        return state.multiple.ny


    @staticmethod
    def _is_surface_tiered(
        properties: Union[CraftProperties, GeographyProperties]
    ) -> bool:
        """Returns True when the highest hitbox tier defines a walkable summit or tread."""
        return (
            isinstance(properties, GeographyProperties)
            and properties.family in _SURFACE_FAMILIES
            and isinstance(properties.hitboxes, dict)
            and bool(properties.hitboxes)
        )


    @staticmethod
    def delta(properties: Union[CraftProperties, GeographyProperties]) -> int:
        """Derives vertical tier span from dict-keyed hitboxes (0 for flat assets)."""
        hitboxes = properties.hitboxes
        if isinstance(hitboxes, dict) and hitboxes:
            return max(hitboxes.keys())
        return 0


    def elevations(
        self,
        properties: Union[CraftProperties, GeographyProperties],
        state: Union[CraftState, GeographyState]
    ) -> List[int]:
        """Returns discrete elevation tiers participating in solid collision."""
        base_e = max(0, state.elevation if state.elevation is not None else 0)

        if (
            self._is_embankment(properties)
            and isinstance(state, StrataState)
            and state.part is not None
        ):
            if self._embankment_count(state) <= 0:
                return []
            if state.part == Cliffs.FACADE:
                return [base_e]
            if state.part == Cliffs.NORTH:
                return [base_e - 1, base_e] if base_e > 0 else [base_e]
            return [base_e - 1] if base_e > 0 else []

        hitboxes = properties.hitboxes
        if hitboxes is None:
            return [base_e] if properties.dimensions else []
        if not hitboxes:
            return []
        if isinstance(hitboxes, list):
            return [base_e]

        if self._is_surface_tiered(properties):
            top = max(hitboxes.keys())
            return [max(0, base_e + k) for k in hitboxes.keys() if k < top]

        return [max(0, base_e + k) for k in hitboxes.keys()]


    def get(
        self,
        properties: Union[CraftProperties, GeographyProperties],
        state: Union[CraftState, GeographyState],
        elevation: int
    ) -> List[Hitbox]:
        """Returns solid collision hitboxes at `elevation` (empty at summit deck tiers)."""
        base_e = max(0, state.elevation if state.elevation is not None else 0)
        target_e = max(0, elevation)

        if (
            self._is_embankment(properties)
            and isinstance(state, StrataState)
            and state.part is not None
        ):
            count = self._embankment_count(state)
            if count <= 0:
                return []
            unit_w, unit_l, rim_l = self._embankment_metrics(properties)
            is_horizontal = state.part in _HORIZONTAL_CLIFFS
            span_w = count * unit_w if is_horizontal else unit_w
            span_l = unit_l if is_horizontal else count * unit_l

            if state.part == Cliffs.FACADE:
                return self._cached_box(span_w, span_l) if target_e == base_e else []
            if base_e > 0 and target_e == base_e - 1:
                return self._cached_box(span_w, span_l)
            if state.part == Cliffs.NORTH and target_e == base_e:
                return self._cached_box(span_w, rim_l)
            return []

        hitboxes = properties.hitboxes
        if hitboxes is None:
            if target_e != base_e:
                return []
            return self._dimension_fallback(properties.dimensions)
        if not hitboxes:
            return []
        if isinstance(hitboxes, list):
            return hitboxes if target_e == base_e else []

        offset = target_e - base_e
        if self._is_surface_tiered(properties) and offset == max(hitboxes.keys()):
            return []
        return hitboxes.get(offset, []) or []


    def surface(
        self,
        properties: Union[CraftProperties, GeographyProperties],
        state: Union[CraftState, GeographyState],
        elevation: int
    ) -> List[Hitbox]:
        """
        Returns walkable summit deck or ascent tread hitboxes at `elevation` for
        platforms, rostrums, and differentials; returns [] for all other tiers/assets.
        """
        if not self._is_surface_tiered(properties):
            return []
        base_e = max(0, state.elevation if state.elevation is not None else 0)
        top = max(properties.hitboxes.keys())
        if max(0, elevation) != base_e + top:
            return []
        return properties.hitboxes.get(top, []) or []
    
    
class MaterialHitbox(HitboxSchema):
    """
    Resolves blueprint-dependent hitboxes for Crafts via MaterialIndex.
    Passable blueprints emit [] while obstacle blueprints emit active hitboxes.
    """
    _materials: Optional[MaterialIndex]

    def __init__(self, materials: Optional[MaterialIndex] = None) -> None:
        """Initializes flyweight MaterialHitbox with an optional injected MaterialIndex."""
        if not hasattr(self, "_materials") or materials is not None:
            self._materials = materials

    def set_materials(self, materials: MaterialIndex) -> None:
        """Injects the compiled MaterialIndex relation from orchestration."""
        self._materials = materials

    def _resolve_materials(self) -> MaterialIndex:
        """Returns the injected MaterialIndex, binding once on unconfigured test paths."""
        materials = self._materials
        if materials is None:
            materials = MaterialIndex()
            self._materials = materials
        return materials

    def is_obstacle(self, blueprint: Optional[str]) -> bool:
        """Evaluates blueprint obstacle classification via the injected MaterialIndex."""
        return self._resolve_materials().is_obstacle(blueprint)

    def elevations(
        self,
        properties: CraftProperties,
        state: CraftState
    ) -> List[int]:
        if not self.is_obstacle(state.blueprint):
            return []
        return [max(0, state.elevation if state.elevation is not None else 0)]

    def get(
        self,
        properties: CraftProperties,
        state: CraftState,
        elevation: int,
    ) -> List[Hitbox]:
        if not self.is_obstacle(state.blueprint):
            return []

        target_e = max(0, state.elevation if state.elevation is not None else 0)
        if max(0, elevation) != target_e:
            return []

        if properties.hitboxes is None:
            return self._dimension_fallback(properties.dimensions)

        return properties.hitboxes.get(state.blueprint, []) or []