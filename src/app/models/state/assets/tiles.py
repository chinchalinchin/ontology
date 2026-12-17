"""
@domain.model
@app.asset
@asset.state
@category.tiles

# Ontology: Source - app.models.state.tiles

Tile State Models.
"""
# Standard Libraries
from typing import (
    Optional,
    List,
    Tuple
)
from dataclasses import dataclass

# Application Libraries
from app.models.adapters import (
    PydanticPosition as Position, 
    PydanticMultiple as Multiple, 
    Enumerated,
)
from app.models.state.core import AssetState
from app.static.semantics import (
    Seasons,
    Cycles,
)
# ------------------------------------------------------------

@dataclass(slots=True)
class MultiplierState(AssetState):
    position: Optional[Position] = None # type: ignore
    multiple: Optional[Multiple] = None # type: ignore

    season: Enumerated[Seasons] = Seasons.SPRING
    cycle: Enumerated[Cycles] = Cycles.ONSET
    period: int = 0
    _keys: Optional[List[Tuple[str, int, int]]] = None