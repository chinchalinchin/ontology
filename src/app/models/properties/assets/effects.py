"""
@domain.model
@category.effects
@app.asset
@asset.property

# Ontology: Source - app.models.properties.assets.effect

Effect Property Models.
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
    PydanticHitbox as Hitbox
)
from app.models.properties.core import (
    AssetProperties,
    Frequency,
)

# --------------------------------------------------------------

@dataclass(slots=True, frozen=True)
class EffectProperties(AssetProperties):
    count: int = 1
    frequency: Frequency = field(default_factory=Frequency)
    mass: int = -1
    hitboxes: Optional[List[Hitbox]] = None                         # type: ignore