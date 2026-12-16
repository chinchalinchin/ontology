"""
@domain.model
@category.cursors
@category.widgets
@app.asset
@asset.property

# Ontology: Source - app.models.properties.assets.cursors

Asset Property Models.
"""
# Standard Libraries
from typing import (
    List, 
    Optional
)
from dataclasses import (
    dataclass, 
    field
)

# Application Libraries
from app.models.adapters import (
    PydanticHitbox as Hitbox,
)
from app.models.properties.core import AssetProperties

@dataclass(slots=True, frozen=True)
class CursorProperties(AssetProperties):
    frames: List[str] = field(default_factory=list)
    hitboxes: Optional[List[Hitbox]] = None                         # type: ignore
    rotation: Optional[int] = None
    weapon: Optional[str] = None