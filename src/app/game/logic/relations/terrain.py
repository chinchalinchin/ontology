"""
@domain.logic
@app.module
@app.relation
@workflow.generation
@workflow.geology
@workflow.fluids

# Ontology: Source - app.game.logic.relations.terrain

Unified relational index mapping Geography properties (Shorelines, Strata,
Formations, Landscapes) by family, Biome/Fluid relations, and hitbox metrics.
"""
from __future__ import annotations

# Standard Libraries
from dataclasses import dataclass
from typing import (
    Dict,
    List,
    Optional,
    Tuple,
    TYPE_CHECKING
)
import logging

# Application Libraries
from app.models.abstracts import Singleton
from app.static.semantics import (
    Biomes,
    Families
)

if TYPE_CHECKING:
    from app.models.properties import GeographyProperties

logger = logging.getLogger(__name__)

# ---------------------------------------------------


@dataclass(slots=True, frozen=True)
class TerrainEntry:
    """Compiled structural metadata derived from a single GeographyProperties schema."""
    id: str
    family: str
    environs: Tuple[str, ...]
    fluid: Optional[str]
    delta: int
    thickness: int
    area: int


class TerrainIndex(Singleton):
    """
    Unified relational index for all Geography instances.

    Absorbs Shoreline resolution while indexing Strata, Formations, and Landscapes
    by functional Family, Biome/Fluid foreign keys, and hitbox-derived geometry.
    """
    _shorelines: Dict[Tuple[str, Optional[str]], str]
    _entries: Dict[str, TerrainEntry]
    _by_family: Dict[str, Tuple[TerrainEntry, ...]]

    def __init__(self) -> None:
        self._shorelines = {}
        self._entries = {}
        self._by_family = {}

    # ------------------------------------------------ DERIVED METRICS

    @staticmethod
    def delta(properties: GeographyProperties) -> int:
        """Derives elevation tier span from dict-keyed hitboxes (0 for flat assets)."""
        hitboxes = properties.hitboxes
        if isinstance(hitboxes, dict) and hitboxes:
            return max(hitboxes.keys())
        return 0

    @staticmethod
    def thickness(properties: GeographyProperties) -> int:
        """Derives canonical strip thickness from static bank hitboxes."""
        hitboxes = properties.hitboxes
        if isinstance(hitboxes, list) and hitboxes:
            hb = hitboxes[0]
            return min(hb.dimensions.w, hb.dimensions.l)
        return 0

    @staticmethod
    def footprint_area(properties: GeographyProperties) -> int:
        """Computes total tier-0 base hitbox area in square pixels."""
        hitboxes = properties.hitboxes
        if not hitboxes:
            return 0
        base_hbs = hitboxes.get(0, []) if isinstance(hitboxes, dict) else hitboxes
        if not base_hbs:
            return 0
        return sum(hb.dimensions.w * hb.dimensions.l for hb in base_hbs)

    # ------------------------------------------------ COMPILATION

    @classmethod
    def from_properties(
        cls,
        shorelines: Dict[str, GeographyProperties],
        strata: Optional[Dict[str, GeographyProperties]] = None,
        formations: Optional[Dict[str, GeographyProperties]] = None,
        landscapes: Optional[Dict[str, GeographyProperties]] = None
    ) -> TerrainIndex:
        """Compiles relational lookup tables from all four Geography property maps."""
        index = cls()
        index._shorelines = {}
        index._entries = {}

        grouped: Dict[str, List[TerrainEntry]] = {}

        tables = (
            shorelines,
            strata or {},
            formations or {},
            landscapes or {}
        )

        for table in tables:
            for asset_id, props in table.items():
                rel = props.relations
                environs = tuple(rel.environ) if (rel is not None and rel.environ) else ()
                fluid = rel.fluid if rel is not None else None

                entry = TerrainEntry(
                    id=asset_id,
                    family=props.family,
                    environs=environs,
                    fluid=fluid,
                    delta=cls.delta(props),
                    thickness=cls.thickness(props),
                    area=cls.footprint_area(props)
                )
                index._entries[asset_id] = entry
                grouped.setdefault(props.family, []).append(entry)

                if props.family == Families.BANKS:
                    for env in environs:
                        index._shorelines[(env, fluid)] = asset_id

        # Pre-sort obstacles descending by base footprint area for deterministic upland scaling
        if Families.OBSTACLES in grouped:
            grouped[Families.OBSTACLES].sort(key=lambda e: (-e.area, e.id))

        index._by_family = {
            fam: tuple(entries)
            for fam, entries in grouped.items()
        }
        return index

    # ------------------------------------------------ INTERNAL PREDICATES

    @staticmethod
    def _matches_biome(entry: TerrainEntry, biome: Optional[str]) -> bool:
        """
        Evaluates biome eligibility. Assets with explicit `environ` relations bind
        strictly to those biomes; unrestricted assets apply to overworld biomes only.
        """
        if biome is None:
            return not entry.environs or Biomes.CAVE not in entry.environs
        if entry.environs:
            return biome in entry.environs
        return biome != Biomes.CAVE

    # ------------------------------------------------ SHORELINE RESOLUTION

    def resolve(
        self,
        environ_id: str,
        fluid_id: Optional[str] = None,
        season: Optional[str] = None
    ) -> Optional[str]:
        """Resolves the Shoreline bank Asset ID for an (environ, fluid) interface."""
        match = self._shorelines.get((environ_id, fluid_id))
        if match is not None:
            return match
        if fluid_id is not None:
            return self._shorelines.get((environ_id, None))
        return None

    # ------------------------------------------------ ASSET METADATA QUERIES

    def entry(self, asset_id: str) -> Optional[TerrainEntry]:
        """Returns compiled TerrainEntry metadata for a Geography Asset ID."""
        return self._entries.get(asset_id)

    def asset_delta(self, asset_id: str) -> int:
        """Returns cached elevation delta for a Geography Asset ID."""
        item = self._entries.get(asset_id)
        return item.delta if item is not None else 0

    def asset_thickness(self, asset_id: str) -> int:
        """Returns cached canonical bank thickness for a Shoreline Asset ID."""
        item = self._entries.get(asset_id)
        return item.thickness if item is not None else 0

    def asset_area(self, asset_id: str) -> int:
        """Returns cached tier-0 hitbox area for a Geography Asset ID."""
        item = self._entries.get(asset_id)
        return item.area if item is not None else 0

    # ------------------------------------------------ FAMILY QUERIES

    def _query_family(
        self,
        family: str,
        biome: Optional[str] = None,
        delta: Optional[int] = None
    ) -> Tuple[str, ...]:
        """Filters compiled entries for a single Geography family by biome and delta."""
        entries = self._by_family.get(family)
        if not entries:
            return ()
        return tuple(
            e.id
            for e in entries
            if self._matches_biome(e, biome)
            and (delta is None or e.delta == delta)
        )

    def differentials(
        self,
        biome: Optional[str] = None,
        delta: Optional[int] = None
    ) -> Tuple[str, ...]:
        """Returns eligible elevation-bridging Strata IDs (e.g. ledges)."""
        return self._query_family(Families.DIFFERENTIALS, biome=biome, delta=delta)

    def platforms(
        self,
        biome: Optional[str] = None,
        delta: Optional[int] = None
    ) -> Tuple[str, ...]:
        """Returns eligible biome-bound elevated Strata IDs (e.g. shelves, mesas)."""
        return self._query_family(Families.PLATFORMS, biome=biome, delta=delta)

    def rostrums(
        self,
        biome: Optional[str] = None,
        delta: Optional[int] = None
    ) -> Tuple[str, ...]:
        """Returns eligible geologic elevated Formation IDs (e.g. ridges, plateaus)."""
        return self._query_family(Families.ROSTRUMS, biome=biome, delta=delta)

    def surfaces(self, biome: Optional[str] = None) -> Tuple[str, ...]:
        """Returns eligible walkable Landscape IDs (e.g. mounds)."""
        return self._query_family(Families.SURFACES, biome=biome)

    def sinks(self, biome: Optional[str] = None) -> Tuple[str, ...]:
        """Returns eligible hydrological sink Landscape IDs (e.g. holes)."""
        return self._query_family(Families.SINKS, biome=biome)

    def embankments(self, biome: Optional[str] = None) -> Tuple[str, ...]:
        """Returns eligible embankment Strata IDs (e.g. cliffs)."""
        return self._query_family(Families.EMBANKMENTS, biome=biome)

    def default_fluid(self) -> Optional[str]:
        """Returns the primary fluid ID declared across registered Shoreline banks."""
        for entry in self._by_family.get(Families.BANKS, ()):
            if entry.fluid is not None:
                return entry.fluid
        return None
    
    # ------------------------------------------------ OBSTACLE FORMATION QUERIES

    def alluvial(
        self,
        biome: str,
        fluid: Optional[str] = None
    ) -> Tuple[str, ...]:
        """Returns fluid-bound obstacle Formation IDs eligible at ground elevation (E == 0)."""
        entries = self._by_family.get(Families.OBSTACLES)
        if not entries:
            return ()
        return tuple(
            e.id
            for e in entries
            if e.fluid is not None
            and (fluid is None or e.fluid == fluid)
            and self._matches_biome(e, biome)
        )

    def upland(self, biome: str) -> Tuple[str, ...]:
        """
        Returns non-fluid obstacle Formation IDs eligible on elevated terrain (E > 0),
        ordered descending by base hitbox footprint area.
        """
        entries = self._by_family.get(Families.OBSTACLES)
        if not entries:
            return ()
        return tuple(
            e.id
            for e in entries
            if e.fluid is None
            and self._matches_biome(e, biome)
        )

    def upland_weights(
        self,
        biome: str,
        elevation: int
    ) -> Tuple[Tuple[str, float], ...]:
        """
        Computes elevation-scaled selection weights for upland obstacles using base
        hitbox area: larger formations dominate lower tiers while smaller formations
        dominate higher elevations.
        """
        if elevation <= 0:
            return ()
        candidates = [
            self._entries[asset_id]
            for asset_id in self.upland(biome)
        ]
        if not candidates:
            return ()

        max_area = max(e.area for e in candidates) or 1
        target_ratio = 2.0 ** (-0.5 * (elevation - 1))

        return tuple(
            (e.id, 1.0 / (0.1 + abs((e.area / max_area) - target_ratio)))
            for e in candidates
        )

    def obstacles(
        self,
        biome: str,
        elevation: int,
        moisture: float = 0.0,
        fluid: Optional[str] = None
    ) -> Tuple[str, ...]:
        """
        Resolves eligible obstacle Formation IDs for a coordinate:
        - E == 0 with positive moisture: alluvial fluid-bound obstacles
        - E > 0: upland obstacles ordered descending by hitbox area
        """
        if elevation <= 0:
            if moisture <= 0.0:
                return ()
            return self.alluvial(biome, fluid=fluid)
        return self.upland(biome)