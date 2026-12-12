"""
@domain.logic
@app.module
@app.relation
@modality.material
@workflow.compositions
@workflow.geology

# Ontology: Source - app.game.logic.relations.materials

Relational index mapping Material Genera, Blueprint schemas, multiplication
strategies, obstacle predicates, geologic genesis rules, and intra-tier Substrates.
"""
from __future__ import annotations

# Standard Libraries
from typing import (
    Dict,
    Tuple,
    Optional,
    FrozenSet,
    Iterable,
    Set,
    TYPE_CHECKING
)
import logging

# Application Libraries
from app.assets.base import Singleton
from app.static.semantics import (
    AssetInstances,
    LayerProjections,
    Cliffs,
    Materials,
    MultiplicationStrategies,
    Substrates
)

if TYPE_CHECKING:
    from app.models.configurations.assets.materials import (
        MaterialPartition,
        MaterialsConfiguration
    )

logger = logging.getLogger(__name__)


class MaterialIndex(Singleton):
    """
    Compiled relational index for Material and Blueprint spaces.
    """
    _material_partitions: Dict[str, Tuple[str, ...]]
    _material_specs: Dict[str, Dict[str, MaterialPartition]]
    _material_to_genus: Dict[str, str]
    _genus_hosts: Dict[str, Tuple[str, ...]]
    _host_materials: Dict[str, Tuple[str, ...]]
    _blueprint_partitions: Dict[str, Tuple[str, ...]]
    _blueprint_strategies: Dict[str, Optional[str]]
    _blueprint_deltas: Dict[str, Dict[str, float]]
    _obstacle_blueprints: FrozenSet[str]
    _instance_substrates: Dict[str, int]
    _blueprint_substrates: Dict[str, int]

    def __init__(self):
        if not hasattr(self, "_material_partitions"):
            self._material_partitions = {}
            self._material_specs = {}
            self._material_to_genus = {}
            self._genus_hosts = {}
            self._host_materials = {}
            self._blueprint_partitions = {}
            self._blueprint_strategies = {}
            self._blueprint_deltas = {}
            self._obstacle_blueprints = frozenset()
            self._instance_substrates = {}
            self._blueprint_substrates = {}

    @classmethod
    def from_configuration(cls, config: MaterialsConfiguration) -> MaterialIndex:
        """
        Compiles relational lookup tables from MaterialsConfiguration.
        """
        index = cls()
        index._material_partitions = {}
        index._material_specs = {}
        index._material_to_genus = {}
        index._genus_hosts = {}
        index._host_materials = {}
        index._blueprint_partitions = {}
        index._blueprint_strategies = {}
        index._blueprint_deltas = {}
        index._instance_substrates = dict(config.substrates)
        index._blueprint_substrates = {}

        obstacles: Set[str] = set()

        # 1. Compile Material Genera, Host Genera & Partition Specifications
        for genus, mat_space in config.genera.items():
            ordered_keys = tuple(mat_space.partitions.keys())
            index._material_partitions[genus] = ordered_keys
            index._material_specs[genus] = dict(mat_space.partitions)
            index._genus_hosts[genus] = tuple(mat_space.hosts)
            for mat_key in ordered_keys:
                index._material_to_genus[mat_key] = genus

        # Resolve ordered host material keys across all host genera (order-independent)
        for genus, host_genera in index._genus_hosts.items():
            allowed_hosts = []
            for host_genus in host_genera:
                allowed_hosts.extend(index._material_partitions.get(host_genus, ()))
            index._host_materials[genus] = tuple(allowed_hosts)

        # 2. Compile Blueprint Schemas, Strategies, Obstacles & Substrates
        for schema, bp_space in config.blueprints.items():
            ordered_bps = tuple(bp_space.partitions.keys())
            index._blueprint_partitions[schema] = ordered_bps
            index._blueprint_strategies[schema] = bp_space.strategy
            index._blueprint_deltas[schema] = {}

            for bp_key, spec in bp_space.partitions.items():
                index._blueprint_deltas[schema][bp_key] = spec.delta
                index._blueprint_substrates[bp_key] = spec.substrate
                if spec.obstacle:
                    obstacles.add(bp_key)

        index._obstacle_blueprints = frozenset(obstacles)
        return index

    def materials(self, genus: str) -> Tuple[str, ...]:
        return self._material_partitions.get(genus, ())

    def genus(self, material_key: str) -> Optional[str]:
        """Returns the parent Material genus for a material key, or None."""
        return self._material_to_genus.get(material_key)

    def host_genera(self, genus: str) -> Tuple[str, ...]:
        """Returns the tuple of valid host genera for a material genus."""
        return self._genus_hosts.get(genus, ())

    def hosts(self, genus: str) -> Tuple[str, ...]:
        """Returns the ordered tuple of valid host materials across all host genera."""
        return self._host_materials.get(genus, ())

    def partition(
        self,
        material_key: str,
        genus: Optional[str] = None
    ) -> Optional[MaterialPartition]:
        """Resolves the compiled MaterialPartition specification for a material key."""
        target_genus = genus or self._material_to_genus.get(material_key)
        if not target_genus:
            return None
        return self._material_specs.get(target_genus, {}).get(material_key)

    def density(
        self,
        material_key: str,
        genus: Optional[str] = None
    ) -> float:
        """Returns the physical density factor for a material key."""
        spec = self.partition(material_key, genus)
        return spec.density if spec is not None else 1.0

    def scarcity(
        self,
        material_key: str,
        genus: Optional[str] = None
    ) -> float:
        """Returns the extraction scarcity factor for a material key."""
        spec = self.partition(material_key, genus)
        return spec.scarcity if spec is not None else 1.0

    def valuation(
        self,
        material_key: str,
        genus: Optional[str] = None
    ) -> float:
        """Returns the composite valuation scalar (density * scarcity) for a material key."""
        spec = self.partition(material_key, genus)
        if spec is None:
            return 1.0
        return spec.density * spec.scarcity

    def eligible(
        self,
        genus: str,
        biome: str,
        moisture: float = 0.0,
        adjacent: Iterable[str] = ()
    ) -> Tuple[str, ...]:
        """
        Returns ordered material keys in the genus whose environmental genesis
        constraints (biome, moisture threshold, and adjacent material) are satisfied.
        """
        specs = self._material_specs.get(genus)
        if not specs:
            return ()

        adjacent_set = set(adjacent) if adjacent else None
        matches = []
        for mat_key, spec in specs.items():
            if spec.biomes and biome not in spec.biomes:
                continue
            if spec.moisture is not None and moisture < spec.moisture:
                continue
            if spec.adjacent is not None:
                if not adjacent_set or spec.adjacent not in adjacent_set:
                    continue
            matches.append(mat_key)
        return tuple(matches)

    def geologics(
        self,
        biome: str,
        moisture: float = 0.0,
        adjacent: Iterable[str] = ()
    ) -> Tuple[str, ...]:
        """Returns eligible Geologic material keys for the given environmental conditions."""
        return self.eligible(Materials.GEOLOGICS, biome, moisture, adjacent)

    def dependents(
        self,
        genus: str = Materials.GEOLOGICS
    ) -> Tuple[Tuple[str, str], ...]:
        """
        Returns (material_key, required_adjacent) pairs for materials in the genus
        whose genesis depends on proximity to a previously placed material.
        """
        specs = self._material_specs.get(genus)
        if not specs:
            return ()
        return tuple(
            (mat_key, spec.adjacent)
            for mat_key, spec in specs.items()
            if spec.adjacent is not None
        )

    def blueprints(self, schema: str) -> Tuple[str, ...]:
        return self._blueprint_partitions.get(schema, ())

    def strategy(self, schema: Optional[str]) -> str:
        if not schema:
            return MultiplicationStrategies.SIMPLE
        return (
            self._blueprint_strategies.get(schema)
            or MultiplicationStrategies.SIMPLE
        )

    def is_obstacle(self, blueprint: Optional[str]) -> bool:
        if not blueprint:
            return False
        return blueprint in self._obstacle_blueprints

    def substrate(
        self,
        instance: str,
        blueprint: Optional[str] = None,
        projection: Optional[str] = None,
        asset_id: Optional[str] = None,
        part: Optional[str] = None
    ) -> int:
        """Resolves intra-elevation rendering substrate across instances, blueprints, and Strata parts."""
        if (
            instance == AssetInstances.DOORS
            and projection == LayerProjections.OUT
        ):
            return Substrates.OVERLAYS
        if instance == AssetInstances.STRUTS and blueprint:
            return self._blueprint_substrates.get(blueprint, Substrates.STANDARD)
        if instance == AssetInstances.STRATA:
            if part == Cliffs.FACADE:
                return Substrates.STANDARD
            if asset_id and asset_id in self._instance_substrates:
                return self._instance_substrates[asset_id]
        return self._instance_substrates.get(instance, Substrates.STANDARD)

    def blueprint_delta(
        self,
        schema: Optional[str],
        blueprint_key: Optional[str]
    ) -> float:
        if not schema or not blueprint_key:
            return 1.0
        return self._blueprint_deltas.get(schema, {}).get(blueprint_key, 1.0)