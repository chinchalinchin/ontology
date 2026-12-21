"""
@domain.model
@category.geography
@app.asset
@asset.property

# Ontology: Source - app.models.properties.assets.geography

Geography Property Models.
"""
# Standard Libraries
from typing import (
    Dict,
    List, 
    Optional,
    Union
)
from dataclasses import (
    dataclass, 
    field
)

# Application Libraries
from app.models.adapters import (
    PydanticHitbox as Hitbox,
    Enumerated
)
from app.models.properties.core import (
    Relationship,
    Material,
    AssetProperties
)
from app.static.semantics import (
    Families
)

# --------------------------------------------------------------

@dataclass(slots=True, frozen=True)
class GeographyProperties(AssetProperties):
    family: Enumerated[Families] = Families.BANKS
    relations: Optional[Relationship] = None
    material: Optional[Material] = None
    mass: int = -1
    decks: Optional[List[Hitbox]] = field(default_factory=list)     # type: ignore
    hitboxes: Optional[Union[
        Dict[int, List[Hitbox]],                                    # type: ignore
        List[Hitbox]                                                # type: ignore
    ]] = field(default_factory=list)