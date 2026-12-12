"""
@domain.model
@app.asset
@asset.state
@category.geography

# Ontology: Source - app.models.state.assets.geography

Geography State Models.
"""
# Standard Libraries
from typing import (
    List,
    Optional,
    Tuple
)
from dataclasses import dataclass, field

# Application Libraries
from app.static.semantics import (
    Biomes,
    Cliffs,
    Directions,
    Geologics,
    Seasons
)
from app.models.adapters import (
    PydanticPosition as Position,
    PydanticMultiple as Multiple,
    PydanticHitbox as Hitbox,
    Enumerated
)
from app.models.state.core import (
    AssetState
)

# ------------------------------------------------------------

@dataclass(slots=True)
class GeographyState(AssetState):
    """Base dynamic state shared by all deployed Geography assets."""
    position: Optional[Position] = None                 # type: ignore
    _keys: Optional[List[Tuple[str, int, int]]] = None

@dataclass(slots=True)
class ShorelineState(GeographyState):
    """Dynamic state for procedurally generated Fluid margin banks."""
    orientation: Enumerated[Directions] = Directions.DOWN
    season: Enumerated[Seasons] = Seasons.SPRING
    length: int = 0
    hitboxes: List[Hitbox] = field(default_factory=list)  # type: ignore

@dataclass(slots=True)
class StrataState(GeographyState):
    """Dynamic state for biome- and season-indexed multi-tier landforms."""
    biome: Enumerated[Biomes] = Biomes.TEMPERATE
    season: Enumerated[Seasons] = Seasons.SPRING

@dataclass(slots=True)
class LandscapeState(GeographyState):
    """Dynamic state for biome- and season-indexed ground-plane surfaces and sinks."""
    biome: Enumerated[Biomes] = Biomes.TEMPERATE
    season: Enumerated[Seasons] = Seasons.SPRING

@dataclass(slots=True)
class FormationState(GeographyState):
    """Dynamic state for Geologics-indexed geological formations."""
    material: Enumerated[Geologics] = Geologics.LIMESTONE

@dataclass(slots=True)
class EmbankmentState(GeographyState):
    """"""
    biome: Enumerated[Biomes] = Biomes.TEMPERATE
    season: Enumerated[Seasons] = Seasons.SPRING
    part: Optional[Enumerated[Cliffs]] = None
    multiple: Optional[Multiple] = None                   # type: ignore
    hitboxes: List[Hitbox] = field(default_factory=list)    # type: ignore