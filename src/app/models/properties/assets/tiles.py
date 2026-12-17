"""
@domain.model
@category.tiles
@app.asset
@asset.property

# Ontology: Source - app.models.properties.assets.tiles

Tile Property Model.
"""
# Standard Libraries
from dataclasses import dataclass

# Application Libraries
from app.models.properties.core import AssetProperties

# --------------------------------------------------------------

@dataclass(slots=True, frozen=True)
class TileProperties(AssetProperties):
    friction: float = 0.0
    periods: int = 3