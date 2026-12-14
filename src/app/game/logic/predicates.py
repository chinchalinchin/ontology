"""
@domain.logic
@app.module
@app.semantics

# Ontology: Source - app.game.logic.modules.predicates

Stateless Predicates for making assertions of Assets.
"""

# Application Libraries
from app.assets.base import Asset
from app.assets.hitboxes.core import NoHitbox
from app.static.semantics import (
    AssetCategories,
    AssetInstances,
    Directions,
    Families,
    Frequencies,
    LayerProjections
)

# Cython Libraries
from libs.core.models import Position

# -----------------------------------------------

def is_recurrent(asset: Asset) -> bool:
    """
    Returns True if adding, removing, or relayering this asset alters
    static colliders, navigational obstacles, or static environmental sensors.
    Excludes transient effects (splashes), projectiles, and dynamic bodies (m > 0).
    """
    if is_weight(asset):
        return asset.properties.mass == 0
    return (
        asset.category in (
            AssetCategories.CRAFTS,
            AssetCategories.GEOGRAPHY,
            AssetCategories.TILES,
            AssetCategories.RESOURCES,
        )
        or asset.instance == AssetInstances.FLUIDS
    )

# -----------------------------------------------

def is_material(asset: Asset) -> bool:
    """"""
    return asset.category in (
        AssetCategories.CRAFTS,
        AssetCategories.OBJECTS
    )

# -----------------------------------------------

def is_hole(asset: Asset) -> bool:
    """"""
    return asset.category == AssetCategories.GEOGRAPHY and (
        asset.properties.family == Families.SINKS
    )

# -----------------------------------------------

def is_weight(asset: Asset) -> bool:
    """
    Evaluates physical candidate qualification for weight caching, excluding
    sensors, non-physical categories, NoHitbox assets, passable MaterialHitbox
    crafts, and non-blocking Door out-projections.
    """
    if asset.category in (
        AssetCategories.CURSORS,
        AssetCategories.EFFECTS,
        AssetCategories.GEOGRAPHY,
        AssetCategories.TILES,
        AssetCategories.WIDGETS
    ):
        return False

    if asset.properties.mass < 0:
        return False

    if isinstance(asset.hitbox, NoHitbox):
        return False

    if (
        asset.instance == AssetCategories.CRAFTS
        and not asset.hitbox.is_obstacle(asset.state.blueprint)
    ):
        return False

    if (
        asset.instance == AssetInstances.DOORS 
        and asset.state.projection == LayerProjections.OUT
    ):
        return False

    return True

# -----------------------------------------------

def is_renderable(asset: Asset) -> bool:
    """Evaluates whether an Asset is renderable. If the Asset is prerendered, this method returns false."""
    return asset.category != AssetCategories.TILES or (
        asset.instance == AssetInstances.ENVIRON 
        and asset.elevation > 0
    )

# -----------------------------------------------

def is_obstacle(asset: Asset) -> bool:
    """
    Evaluates whether an Asset qualifies as a physical navigational obstacle.
    """
    return asset.instance in (
        AssetInstances.CHESTS,
        AssetInstances.SIGNS,
        AssetInstances.CRATES,
        AssetInstances.GATES,
        AssetInstances.STRUTS,
        AssetInstances.TREES,
    )

# -----------------------------------------------

def is_character(asset: Asset) -> bool:
    """
    Evaluates whether an Asset qualifies as a Character.
    """
    return asset.category == AssetCategories.SHEETS and asset.instance in (
        AssetInstances.SPRITES,
        AssetInstances.PLAYERS
    ) and asset.name

# -----------------------------------------------

def is_sprite(asset: Asset) -> bool: 
    """
    Evaluates whether an Asset qualifies as a Sprite.
    """
    return asset.instance in (
        AssetInstances.SPRITES,
        AssetInstances.PLAYERS
    ) 

# -----------------------------------------------

def is_kinematic(asset: Asset) -> bool:
    return asset.instance == AssetInstances.PLAYERS

# -----------------------------------------------

def is_stateless(asset: Asset) -> bool:
    """
    Evaluates whether an Asset has a State that persists when the Engine shuts down.
    """
    if asset.category in (
        AssetCategories.WIDGETS,
    ):
        return True

    if asset.instance in (
        AssetInstances.SHORELINES,
    ):
        return True

    if asset.instance == AssetInstances.FLUIDS and (
        asset.state.derived
    ):
        return True

    if asset.instance == AssetInstances.DOORS and (
        asset.state.projection == LayerProjections.OUT
    ): return True

    if asset.category == AssetCategories.EFFECTS:
        if (
            asset.properties.frequency
            and asset.properties.frequency.type == Frequencies.TEMPORARY
            and not asset.properties.frequency.persist
        ): return True

    if asset.category == AssetCategories.SHEETS and asset.instance not in (
        AssetInstances.SPRITES,
        AssetInstances.PLAYERS,
        AssetInstances.PIXIES
    ): return True

    if asset.category == AssetCategories.SHEETS and asset.instance not in (
        AssetInstances.SPRITES,
        AssetInstances.PLAYERS,
        AssetInstances.PIXIES
    ): return True

    return False

# -----------------------------------------------

def is_hazard(asset: Asset) -> bool:
    """
    Evaluates whether a non-weight sensor Asset represents an environmental
    navigational hazard (such as active Fluid corridors) that autonomous
    pathfinding should avoid without blocking solid collision physics.
    """
    return asset.instance == AssetInstances.FLUIDS

# -----------------------------------------------

def in_corridor(
    px: int,
    py: int,
    ox: int,
    oy: int,
    w: int,
    l: int,
    length: int,
    direction: str
) -> bool:
    """
    Evaluates whether integer coordinate (px, py) intersects a single directional
    fluid corridor using half-open AABB bounds without heap allocation.
    """
    if length <= 0:
        return False

    if direction == Directions.DOWN:
        return ox <= px < ox + w and oy <= py < oy + length
    if direction == Directions.UP:
        return ox <= px < ox + w and oy - length <= py < oy
    if direction == Directions.RIGHT:
        return ox <= px < ox + length and oy <= py < oy + l
    if direction == Directions.LEFT:
        return ox - length <= px < ox and oy <= py < oy + l

    return False

# -----------------------------------------------

def in_pool(position: Position, fluid: Asset) -> bool:
    """
    Evaluates whether a Cartesian coordinate intersects the annular pool of a fluid entity.
    """
    pool = fluid.state.pool
    if not pool or pool.w <= 0 or pool.l <= 0:
        return False

    px = int(position.x)
    py = int(position.y)
    return (
        pool.x <= px < pool.x + pool.w
        and pool.y <= py < pool.y + pool.l
    )

# -----------------------------------------------

def in_stream(position: Position, fluid: Asset) -> bool:
    """
    Evaluates whether a Cartesian coordinate intersects the parent corridor or
    any active child branch corridor of the specified fluid entity.
    """
    px = int(position.x)
    py = int(position.y)
    fw = fluid.properties.dimensions.w
    fl = fluid.properties.dimensions.l

    if in_corridor(
        px,
        py,
        int(fluid.state.position.x),
        int(fluid.state.position.y),
        fw,
        fl,
        fluid.state.length,
        fluid.state.source
    ):
        return True

    branches = fluid.state.branches
    if not branches:
        return False

    for branch in branches:
        if in_corridor(
            px,
            py,
            int(branch.position.x),
            int(branch.position.y),
            fw,
            fl,
            branch.length,
            branch.source
        ):
            return True

    return False

# -----------------------------------------------

def in_fluid(position: Position, fluid: Asset) -> bool:
    """
    Evaluates whether a Cartesian coordinate intersects either the annular pool
    or directional stream corridors of a fluid entity.
    """
    hitboxes = fluid.state.hitboxes
    if hitboxes:
        px = int(position.x)
        py = int(position.y)
        fx = int(fluid.state.position.x)
        fy = int(fluid.state.position.y)
        for hb in hitboxes:
            hx = fx + hb.position.x
            hy = fy + hb.position.y
            if (
                hx <= px < hx + hb.dimensions.w
                and hy <= py < hy + hb.dimensions.l
            ):
                return True

        for branch in fluid.state.branches or ():
            if not branch.hitboxes:
                continue
            bx = int(branch.position.x)
            by = int(branch.position.y)
            for hb in branch.hitboxes:
                hx = bx + hb.position.x
                hy = by + hb.position.y
                if (
                    hx <= px < hx + hb.dimensions.w
                    and hy <= py < hy + hb.dimensions.l
                ):
                    return True
        return False

    if in_pool(position, fluid):
        return True
    return in_stream(position, fluid)