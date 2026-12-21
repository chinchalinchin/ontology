"""
@domain.model
@app.asset
@app.config

# Ontology: Source - app.models.configurations.assets.recipes

Models for typing the configuration attributes of Asset Recipes. 
"""
# Standard Libraries
from dataclasses import dataclass
from typing import Optional

# Application Libraries
from app.static.semantics import (
    FrameRecipe, 
    AnimationRecipe,
    HitboxRecipe
)
from app.models.configurations.core import Configuration

# ---------------------------------------------------------

@dataclass(slots=True, frozen=True)
class Recipe:
    frame: FrameRecipe = None
    animation: AnimationRecipe = None
    hitbox: Optional[HitboxRecipe] = HitboxRecipe.STATIC

@dataclass(slots=True, frozen=True)
class TileRecipe:
    canopy: Recipe = None
    environ: Recipe = None
    grid: Recipe = None

@dataclass(slots=True, frozen=True)
class CraftRecipe:
    bridges: Recipe = None
    platforms: Recipe = None
    stairs: Recipe = None
    struts: Recipe = None

@dataclass(slots=True, frozen=True)
class CursorRecipe:
    expressions: Recipe = None
    projectiles: Recipe = None

@dataclass(slots=True, frozen=True)
class EffectRecipe:
    hazards: Recipe = None
    passive: Recipe = None 
    collectables: Recipe = None
    reactables: Recipe = None
    fluids: Recipe = None

@dataclass(slots=True, frozen=True)
class GeographyRecipe:
    shorelines: Recipe = None
    strata: Recipe = None
    formations: Recipe = None
    landscapes: Recipe = None
    embankments: Recipe = None
    
@dataclass(slots=True, frozen=True)
class ObjectRecipe:
    chests: Recipe = None
    crates: Recipe = None
    doors: Recipe = None
    gates: Recipe = None
    obstacles: Recipe = None
    plates: Recipe = None
    signs: Recipe = None
    rafts: Recipe = None

@dataclass(slots=True, frozen=True)
class ResourceRecipe:
    crops: Recipe = None
    ore: Recipe = None
    trees: Recipe = None
    
@dataclass(slots=True, frozen=True)
class SheetRecipe:
    pixies: Recipe = None
    sprites: Recipe = None
    players: Recipe = None
    weapons: Recipe = None
    utilities: Recipe = None
    armor: Recipe = None
    tools: Recipe = None
    shields: Recipe = None

@dataclass(slots=True, frozen=True)
class WidgetRecipe:
    buttons: Recipe = None
    icons: Recipe = None
    meters: Recipe = None
    panes: Recipe = None
    
@dataclass(slots=True, frozen=True) 
class RecipeConfiguration(Configuration):
    """
    """
    tiles: TileRecipe = None
    crafts: CraftRecipe = None
    cursors: CursorRecipe = None
    effects: EffectRecipe = None
    geography: GeographyRecipe = None
    objects: ObjectRecipe = None
    sheets: SheetRecipe = None
    resources: ResourceRecipe = None
    widgets: WidgetRecipe = None