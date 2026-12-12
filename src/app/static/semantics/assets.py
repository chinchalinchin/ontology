"""
@domain.logic
@app.core
@app.asset
@app.semantics

# Ontology: Source - app.static.semantics.assets

Asset semantics enumerations.
"""
# Standard Libraries
from enum import (
    StrEnum,
    IntEnum
)

# -------------------------------------------------------
# -------------------------------- HIERARCHY ENUMERATIONS
# -------------------------------------------------------

class AssetCategories(StrEnum):
    """Enumeration of Asset Categories."""
    CRAFTS          = "crafts"
    CURSORS         = "cursors"
    EFFECTS         = "effects"
    GEOGRAPHY       = "geography"
    OBJECTS         = "objects"
    SHEETS          = "sheets"
    RESOURCES       = "resources"
    TILES           = "tiles"
    WIDGETS         = "widgets"

class AssetInstances(StrEnum):
    """Enumeration of Asset Instances."""
    # TILES
    CANOPY          = "canopy"
    ENVIRON         = "environ"
    GRID            = "grid"
    # CURSORS
    EXPRESSIONS     = "expressions"
    PROJECTILES     = "projectiles"
    # EFFECTS
    COLLECTABLES    = "collectables"
    FLUIDS          = "fluids"
    HAZARDS         = "hazards"
    PASSIVE         = "passive"
    REACTABLES      = "reactables"
    # GEOGRAPHY     
    EMBANKMENTS     = "embankments"
    LANDSCAPES      = "landscapes"
    FORMATIONS      = "formations"
    SHORELINES      = "shorelines"
    STRATA          = "strata"
    # OBJECTS
    CHESTS          = "chests"
    CRATES          = "crates"
    DEVICES         = "devices"
    DOORS           = "doors"
    GATES           = "gates"
    PLATES          = "plates"
    SIGNS           = "signs"
    RAFTS           = "rafts"
    # CRAFTS
    BRIDGES         = "bridges"
    DECOR           = "decor"
    STRUTS          = "struts"
    STAIRS          = "stairs"
    FORGES          = "forges"
    # SHEETS
    PIXIES          = "pixies"
    PLAYERS         = "players"
    SPRITES         = "sprites"
    ## SHEETS: EQUIPMENT
    WEAPONS         = "weapons"
    ARMOR           = "armor"
    UTILITIES       = "utilities"
    TOOLS           = "tools"
    SHIELDS         = "shields"
    # RESOURCES
    CROPS           = "crops"
    ORE             = "ore"
    TREES           = "trees"
    # WIDGETS
    BUTTONS         = "buttons"
    ICONS           = "icons"
    METERS          = "meters"
    PANES           = "panes"

# -------------------------------------------------------
# --------------------------------- GROUPING ENUMERATIONS
# -------------------------------------------------------
#   NOTE: Abstract groups of Assets.

class Spawnables(StrEnum):
    """Enumeration of Spawnable Assets."""
    COLLECTABLES    = "collectables"
    COMPOSITIONS    = "compositions"
    CROPS           = "crops"
    EXPRESSIONS     = "expressions"
    HAZARDS         = "hazards"
    ORE             = "ore"
    PROJECTILES     = "projectiles"
    STRUTS          = "struts"

class Equipment(StrEnum):
    """Enumeration of Equipment Sheets."""
    ARMOR           = "armor"
    SHIELDS         = "shields"
    TOOLS           = "tools"
    UTILITIES       = "utilities"
    WEAPONS         = "weapons"

class Widgets(StrEnum):
    """Enumeration of Widgets, physical and virtualized."""
    BUTTONS         = "buttons"
    ICONS           = "icons"
    GIZMOS          = "gizmos"
    METERS          = "meters"
    PANES           = "panes"

class Groups(StrEnum):
    """Enumeration of Asset Groups."""
    EQUIPMENT       = "equipment"
    SPAWNABLES      = "spawnables"
    WIDGETS         = "widgets"

# -------------------------------------------------------
# -------------------------------- FRAME SPACE PARTITIONS
# -------------------------------------------------------
#   NOTE: Different partitions of Asset image files.
#           Order matters.

class Biomes(StrEnum):
    """"""
    CAVE            = "cave"
    DESERT          = "desert"
    HIGHLAND        = "highalnd"
    MARSH           = "marsh"
    TEMPERATE       = "temperate"
    TROPIC          = "tropic"
    TUNDRA          = "tundra"

class Families(StrEnum):
    """"""
    EMBANKMENTS     = "embankments"
    BANKS           = "banks"
    SURFACES        = "surfaces"
    SINKS           = "sinks"
    OBSTACLES       = "obstacles"
    ROSTRUMS        = "rostrums"
    PLATFORMS       = "platforms"
    DIFFERENTIALS   = "differentials"

class Cliffs(StrEnum):
    """"""
    NORTH           = "north"
    SOUTH           = "south"
    EAST            = "east"
    WEST            = "west"
    FACADE          = "facade"

class Frequencies(StrEnum):
    """Enumeration of Asset Frequencies."""
    CONTINUOUS      = "continuous"
    PERIODIC        = "periodic"
    TEMPORARY       = "temporary"

class Directions(StrEnum):
    """Enumeration of Asset Directions."""
    UP              = "up"
    LEFT            = "left"
    DOWN            = "down"
    RIGHT           = "right"

class Actions(StrEnum):
    """Enumeration of Asset Actions."""
    CAST            = "cast"
    THRUST          = "thrust"
    WALK            = "walk"
    SLASH           = "slash"
    SHOOT           = "shoot"
    DIE             = "die"

class Orientations(StrEnum):
    """Enumeration of Asset Orientations."""
    HORIZONTAL      = "horizontal"
    VERTICAL        = "vertical"

class Switches(IntEnum):
    """Enumeration of Asset Switch States."""
    ON              = 1
    OFF             = 0

class Gauges(IntEnum):
    EMPTY           = 0
    FULL            = 101
    
class Expressions(StrEnum):
    AGREEMENT       = "agreement"
    ANGER           = "anger"
    CONFUSION       = "confusion"
    CURIOSITY       = "curiosity"
    DISAGREEMENT    = "disagreement"
    LOQUACITY       = "loquacity"
    SURPRISE        = "surprise"
    TIRED           = "tired"

class Seasons(StrEnum):
    SPRING          = "spring"
    SUMMER          = "summer"
    AUTUMN          = "autumn"
    WINTER          = "winter"

class Cycles(StrEnum):
    ONSET           = "onset"
    PEAK            = "peak"
    DECLINE         = "decline"

class Lifespans(StrEnum):
    ANNUAL          = "annual"
    PERENNIAL       = "perennial"
    CENTENNIAL      = "centennial"

class AnnualStages(StrEnum):
    SPROUT          = "sprout"
    GROWTH          = "growth"
    STALK           = "stalk"
    BLOOM           = "bloom"
    STUMP           = "stump"

class PerennialStages(StrEnum):
    SAPLING         = "sapling"
    BUSH            = "bush"
    BRANCH          = "branch"
    ADULT           = "adult"
    VIBRANT         = "vibrant"
    HEALTHY         = "healthy"
    ABSCISE         = "abscise"
    SNOWCAPT        = "snowcapt"
    DYING           = "dying"
    DEAD            = "dead"
    STUMP           = "stump"

class CentennialStages(StrEnum):
    TRACE           = "trace"
    DEPOSIT         = "deposit"
    NUGGET          = "nugget"
    VEIN            = "vein"
    CRYSTAL         = "crystal"
    ALLOY           = "alloy"

class Materials(StrEnum):
    CERAMICS        = "ceramics"
    CHROMATICS      = "chromatics"
    ORGANICS        = "organics"
    GEOLOGICS       = "geologics"
    METALLICS       = "metallics"

class Organics(StrEnum):
    COTTON          = "cotton"
    THATCHES        = "thatches"
    WOOD            = "wood"

class Ceramics(StrEnum):
    CLAY            = "clay"

class Geologics(StrEnum):
    LIMESTONE       = "limestone"
    FELDSPAR        = "feldspar"
    GRANITE         = "granite"
    MARBLE          = "marble"
    
class Metallics(StrEnum):
    COPPER          = "copper"
    IRON            = "iron"
    GOLD            = "gold"

class Chromatics(StrEnum):
    NEUTRAL         = "neutral"
    BLUE            = "blue"
    RED             = "red"
    YELLOW          = "yellow"
    GREEN           = "green"

class Blueprints(StrEnum):
    BUILDINGS       = "buildings"
    CORRIDORS       = "corridors"
    COLUMNS         = "columns"
    DECOR           = "decor"
    DIRECTIONS      = "directions"
    ENCLOSURES      = "enclosures"
    ORIENTATIONS    = "orientations"
    INCLINES        = "inclines"

class Buildings(StrEnum):
    FLOORS          = "floors"
    WALLS           = "walls"
    FLATS           = "flats"
    ROOFS           = "roofs"
    PATHS           = "paths"
    HALLS           = "halls"

class Corridors(StrEnum):
    SOLIDS          = "solids"
    STRIPES         = "stripes"
    DESIGNS         = "designs"

class Columns(StrEnum):
    CROWNS          = "crowns"
    SHAFTS          = "shafts"
    BASES           = "bases"

class Decor(StrEnum):
    DECOR           = "decor"
    
class Enclosures(StrEnum):
    NORTH           = "north"
    EAST            = "east"
    SOUTH           = "south"
    WEST            = "west"

class Inclines(StrEnum):
    UP              = "up"
    LEFT            = "left"
    RIGHT           = "right"
    
# -------------------------------------------------------
# ------------------------------------ ASSET ENUMERATIONS
# -------------------------------------------------------
#   NOTE: These are required Assets.

class RequiredAssets(StrEnum):
    PLAYER          = "player"
    
class ExpressionsPalette(StrEnum):
    SPEECH          = "speech"
    BUFFS           = "buffs"

class EffectsPalette(StrEnum):
    SPLASH          = "splash"

class ArmorPalette(StrEnum):
    LEATHER         = "leather"
    COPPER          = "copper"
    IRON            = "iron"
    GOLD            = "gold"

class CropPalette(StrEnum):
    CARROT          = "carrot"
    LETTUCE         = "lettuce"
    MAIZE           = "maize"
    RADISH          = "radish"
    WATERMELON      = "watermelon"
    TOMATO          = "tomato"
    MUSHROOM        = "mushroom"
    PEPPER          = "pepper"
    PINEAPPLE       = "pineapple"
    BERRY           = "berry"
    CHARD           = "chard"

class ItemPalette(StrEnum):
    BOMB            = "bomb"
    CONTAINER       = "container"
    KEY             = "key"
    ARROW           = "arrow"
    BOLT            = "bolt"
    COIN            = "coin"

class MaterialPalette(StrEnum):
    COTTON          = "cotton"
    THATCHES        = "thatches"
    WOOD            = "wood"
    RED             = "red-dye"
    BLUE            = "blue-dye"
    YELLOW          = "yellow-dye"
    GREEN           = "green-dye"
    CLAY            = "clay"
    MARBLE          = "marble"
    GRANITE         = "granite"
    FELDSPAR        = "feldspar"
    IRON            = "iron"
    COPPER          = "copper"
    GOLD            = "gold"

class ShieldPalette(StrEnum):
    BUCKLER         = "buckler"
    KITE            = "kite"
    EMBLEM          = "emblem"

class UtilityPalette(StrEnum):
    LANTERN         = "lantern"
    STAVE           = "stave"
    SAPPHIRE        = "sapphire"
    EMERALD         = "emerald"
    RUBY            = "ruby"

class ToolPalette(StrEnum):
    SHOVEL          = "shovel"
    AXE             = "axe"
    PICKAXE         = "pickaxe"
    HAMMER          = "hammer"
    HOE             = "hoe"
    SCYTHE          = "scythe"

class WeaponPalette(StrEnum):
    SWORD           = "sword"
    DAGGER          = "dagger"
    KNIFE           = "knife"
    SPEAR           = "spear"
    LONGBOW         = "longbow"
    CROSSBOW        = "crossbow"
    CANE            = "cane"