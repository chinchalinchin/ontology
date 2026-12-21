"""
@domain.concrete
@app.asset
@app.core
@asset.hitbox

# Ontology: Source - app.assets.hitboxes.core

Core HitboxSchema implementations.
"""
# Standard Libraries
from typing import (
    List,
    Union
)

# Application Libraries
from app.assets.base import HitboxSchema
from app.models.state import (
    AssetState,
    CraftState,
    GeographyState,
)
from app.models.properties import (
    AssetProperties,
    CraftProperties,
    GeographyProperties
)
from app.static.semantics import (
    Cliffs,
    Families
)

# Cython Libraries
from libs.core.models import Hitbox

_SURFACE_FAMILIES = frozenset((
    Families.PLATFORMS,
    Families.ROSTRUMS,
    Families.DIFFERENTIALS,
))


class StaticHitbox(HitboxSchema):
    """
    Resolves static hitboxes declared on immutable AssetProperties.
    """

    def elevations(self, 
        properties: AssetProperties, 
        state: AssetState
    ) -> List[int]:
        return [max(0, state.elevation if state.elevation is not None else 0)]
    
    def get(
        self,
        properties: AssetProperties,
        state: AssetState,
        elevation: int
    ) -> List[Hitbox]:
        target_e = max(0, state.elevation if state.elevation is not None else 0)
        if max(0, elevation) != target_e:
            return []
        if properties.hitboxes is None:
            return self._dimension_fallback(properties.dimensions)
        return properties.hitboxes

    
class DynamicHitbox(HitboxSchema):
    """
    Resolves mutable hitboxes declared on AssetState.
    """

    def elevations(self, 
        properties: AssetProperties, 
        state: AssetState
    ) -> List[int]:
        return [max(0, state.elevation if state.elevation is not None else 0)]
    
    def get(
        self,
        properties: AssetProperties,
        state: AssetState,
        elevation: int
    ) -> List[Hitbox]:
        target_e = max(0, state.elevation if state.elevation is not None else 0)
        if max(0, elevation) != target_e:
            return []
        if state.hitboxes is None:
            if properties.hitboxes is None:
                return self._dimension_fallback(properties.dimensions)
            return properties.hitboxes
        return state.hitboxes
    

class ElevatedHitbox(HitboxSchema):
    """
    Resolves single-tier and relative tier-indexed hitboxes for Crafts and Geography.

    For walkable multi-tier Geography families (platforms, rostrums, differentials),
    offsets `k < delta` act as solid collision obstructions while offset `k == delta`
    is exposed exclusively through `surface()` as a walkable deck or ascent tread.
    """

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


# -------------------------------------------------------------

class NoHitbox(HitboxSchema):
    """
    Null strategy for passable assets (tiles, passive effects, overlays).
    """

    def elevations(self, 
        properties: AssetProperties,
        state: AssetState
    ) -> List[int]:
        return []

    def get(
        self,
        properties: AssetProperties,
        state: AssetState,
        elevation: int
    ) -> List[Hitbox]:
        return []