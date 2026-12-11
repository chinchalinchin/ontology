
"""
@domain.model
@app.config
@modality.material

# Ontology: Source - app.models.configurations.assets.materials

Material Configuration Models.
"""

# Standard Libraries
from typing import (
    Dict,
    List,
    Union,
    Optional,
    Tuple
)
from dataclasses import (
    dataclass, 
    field
)

# Application Libraries
from app.static.semantics import (
    AssetInstances,
    Biomes,
    Blueprints,
    Materials,
    Organics,
    Chromatics,
    Ceramics,
    Metallics,
    Geologics,
    MultiplicationStrategies,
    Buildings,
    Corridors,
    Columns,
    Decor,
    Enclosures,
    Orientations,
    Inclines,
    Directions,
    Substrates
)
from app.models.adapters import Enumerated
from app.models.configurations.core import Configuration

# ---------------------------------------------------------

@dataclass(slots=True)
class Cost:
    item: str
    quantity: int

@dataclass(slots=True, frozen=True)
class MaterialPartition:
    density: float = 1.0
    scarcity: float = 1.0
    biomes: Tuple[Enumerated[Biomes], ...] = ()
    moisture: Optional[float] = None
    adjacent: Optional[Enumerated[Geologics]] = None

@dataclass(slots=True, frozen=True)
class MaterialSpace:
    hosts: Optional[
        List[Enumerated[Materials]]
    ] = None
    partitions: Dict[Union[
        Enumerated[Organics], 
        Enumerated[Chromatics], 
        Enumerated[Ceramics], 
        Enumerated[Metallics],
        Enumerated[Geologics]
    ], MaterialPartition] = field(default_factory=dict)

@dataclass(slots=True, frozen=True)
class BlueprintPartition:
    delta: float = 1.0
    substrate: Enumerated[Substrates] = Substrates.STANDARD
    obstacle: bool = False

@dataclass(slots=True, frozen=True)
class BlueprintSpace:
    strategy: MultiplicationStrategies = MultiplicationStrategies.SIMPLE
    partitions: Dict[Union[
        Enumerated[Buildings],
        Enumerated[Corridors],
        Enumerated[Columns],
        Enumerated[Enclosures],
        Enumerated[Orientations],
        Enumerated[Directions],
        Enumerated[Decor],
        Enumerated[Inclines]
    ], BlueprintPartition] = field(default_factory=dict)

@dataclass(slots=True, frozen=True)
class MaterialsConfiguration(Configuration):
    genera: Dict[
        Enumerated[Materials], 
        MaterialSpace
    ] = field(default_factory=dict)
    blueprints: Dict[
        Enumerated[Blueprints], 
        BlueprintSpace
    ] = field(default_factory=dict)
    substrates: Dict[
        Enumerated[AssetInstances], 
        Substrates
    ] = field(default_factory=dict)