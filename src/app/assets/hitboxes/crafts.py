"""
@domain.concrete
@app.asset
@asset.hitbox
@category.crafts
@modality.material

# Ontology: Source - app.assets.hitboxes.crafts

Craft HitboxSchema implementations.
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
from app.models.state import CraftState
from app.models.properties import CraftProperties

# Cython Libraries
from libs.core.models import Hitbox

# ------------------------------------------------------

logger = logging.getLogger(__name__)

# ------------------------------------------------------
    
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