"""
@domain.model
@category.widgets
@app.asset
@asset.property

# Ontology: Source - app.models.properties.assets.widgets

Widget Property Models.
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
from app.models.properties.core import (
    AssetProperties
)
# --------------------------------------------------------------

@dataclass(slots=True)
class TileProperties(AssetProperties):
    friction: float = 0.0
    periods: int = 3

# --------------------------------------------------------------

@dataclass(slots=True)
class WidgetProperties(AssetProperties):
    frames: Optional[List[str]] = field(default_factory=list)
