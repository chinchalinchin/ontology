"""
@domain.model
@category.resources
@app.asset
@asset.property

# Ontology: Source - app.models.properties.assets.resources

Resource Property Models.
"""
# Standard Libraries
from typing import (
    Dict, 
    List, 
    Union, 
    Optional
)
from dataclasses import (
    dataclass, 
    field
)

# Application Libraries
from app.static.semantics import (
    Actions,
    Lifespans,
    Blueprints,
)
from app.models.adapters import (
    PydanticHitbox as Hitbox,
    Enumerated
)
from app.models.properties.core import (
    AssetProperties,
    Action,
    Material,
)

# --------------------------------------------------------------

@dataclass(slots=True, frozen=True)
class ResourceProperties(AssetProperties):
    loot: str = None
    lifespan: Enumerated[Lifespans] = Lifespans.ANNUAL
    mass: int = 0
    hitboxes: Dict[str, Optional[List[Hitbox]]] = None              # type: ignore

# --------------------------------------------------------------

@dataclass(slots=True, frozen=True)
class SheetProperties(AssetProperties):
    stack: List[str] = field(default_factory=list)
    mass: int = 1
    actions: Union[
        str, 
        Dict[Enumerated[Actions], Action]
    ] = field(default_factory=dict)
    hitboxes: Optional[Union[
        List[Hitbox],                                               # type: ignore
        Dict[str, List[Hitbox]]                                     # type: ignore
    ]] = field(default_factory=list)

    
# --------------------------------------------------------------

@dataclass(slots=True, frozen=True)
class TileProperties(AssetProperties):
    friction: float = 0.0
    periods: int = 3

# --------------------------------------------------------------

@dataclass(slots=True, frozen=True)
class WidgetProperties(AssetProperties):
    frames: Optional[List[str]] = field(default_factory=list)
