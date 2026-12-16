"""
@domain.model
@category.crafts
@category.widgets
@app.asset
@asset.property

# Ontology: Source - app.models.properties.assets

Asset Property Models.
"""
# Standard Libraries
from typing import (
    Dict, 
    List, 
    Union, 
    Optional
)
from dataclasses import dataclass

# Application Libraries
from app.static.semantics import Blueprints
from app.models.adapters import (
    PydanticHitbox as Hitbox,
    Enumerated
)
from app.models.properties.core import (
    AssetProperties,
    Material,
)

# --------------------------------------------------------------

@dataclass(slots=True, frozen=True)
class CraftProperties(AssetProperties):
    mass: int = 0
    material: Optional[Material] = None
    blueprints: Optional[Enumerated[Blueprints]] = None
    hitboxes: Optional[Union[
        Dict[int, List[Hitbox]],                                    # type: ignore
        Dict[str, Optional[List[Hitbox]]],                          # type: ignore
        List[Hitbox]]                                               # type: ignore
    ] = None 