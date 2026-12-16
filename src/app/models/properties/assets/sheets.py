"""
@domain.model
@category.sheets
@app.asset
@asset.property

# Ontology: Source - app.models.properties.assets.sheets

Sheet Property Models.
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
from app.static.semantics import Actions
from app.models.adapters import (
    PydanticHitbox as Hitbox,
    Enumerated
)
from app.models.properties.core import (
    AssetProperties,
    Action
)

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