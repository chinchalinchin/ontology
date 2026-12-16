"""
@domain.model
@category.objects
@app.asset
@asset.property

# Ontology: Source - app.models.properties.assets.objects

Object Property Models.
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
from app.models.adapters import (
    PydanticHitbox as Hitbox,
)
from app.models.properties.core import (
    AssetProperties,
    Material,
)


# --------------------------------------------------------------

@dataclass(slots=True, frozen=True)
class ObjectProperties(AssetProperties):
    mass: int = 0
    count: int = 1
    material: Optional[Material] = None
    hitboxes: Optional[Union[
        Dict[str, List[Hitbox]],                                    # type: ignore
        List[Hitbox]]                                               # type: ignore
    ] = None 

# --------------------------------------------------------------