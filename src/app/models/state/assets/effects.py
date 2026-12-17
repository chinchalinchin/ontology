"""
@domain.model
@app.asset
@asset.state
@category.effects

# Ontology: Source - app.models.state.effects

Effect State Models.
"""
# Standard Libraries
from typing import ( 
    List,
    Optional,
    Tuple,
    Dict
)
from dataclasses import dataclass, field

# Application Libraries
from app.static.semantics import (
    Reactions,
    Directions,
    Intentions,
    Inventories
)
from app.models.adapters import (
    PydanticPosition as Position, 
    PydanticHitbox as Hitbox,
    Enumerated
)
from app.models.state.core import (
    AnimationState,
    AssetState
)


# ------------------------------------------------------------
# ---------------------------------------------- EFFECT FIELDS
# ------------------------------------------------------------

@dataclass(slots=True)
class Damage:
    amount: int = 0
    duration: int = 0
    reaction: Enumerated[Reactions] = Reactions.BOUNCE

@dataclass(slots=True)
class Lot:
    inventory: Enumerated[Inventories] = Inventories.EQUIPMENT
    item: Optional[str] = None 
    quantity: int = 0

@dataclass(slots=True)
class Pool:
    x: int
    y: int
    w: int
    l: int

@dataclass(slots=True)
class Branch:
    position: Position # type: ignore
    source: Enumerated[Directions]
    flow: int
    length: int = 0
    hitboxes: List[Hitbox] = field(default_factory=list) # type: ignore

# ------------------------------------------------------------
# ---------------------------------------------- EFFECT STATES
# ------------------------------------------------------------

@dataclass(slots=True)
class EffectState(AssetState):
    position: Optional[Position] = None # type: ignore
    animation: AnimationState = field(default_factory=AnimationState)
    active: bool = True

@dataclass(slots=True)
class HazardState(EffectState):
    damage: Damage = field(default_factory=Damage)

@dataclass(slots=True)
class ReactableState(EffectState):
    intention: Enumerated[Intentions] = Intentions.INTERACT
    cooldown: int = 60
    active: bool = False

@dataclass(slots=True)
class CollectableState(EffectState):
    lot: Lot = field(default_factory=Lot)

@dataclass(slots=True)
class FluidState(EffectState):
    # Fluid Fields
    length: int = 0
    pool: Optional[Pool] = None
    branches: List[Branch] = field(default_factory=list)
    hitboxes: List[Hitbox] = field(default_factory=list) # type: ignore
    flow: int = 1
    source: Enumerated[Directions] = Directions.DOWN
    _keys: Dict[int, List[Tuple[str, int, int]]] = field(default_factory=dict)
    # TODO: candidate for Mutator component of Asset
    dirty: bool = True
    derived: bool = False