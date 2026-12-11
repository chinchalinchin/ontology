"""
@app.service
@modality.material
@workflow.compositions

# Ontology: Source - app.services.markets.materializer

Service for calculating dynamic crafting and construction costs via MaterialIndex.
"""
# Standard Libraries
from typing import (
    List,
    Optional
)

# Application Libraries
from app.static.semantics import (
    Materials,
    Chromatics,
    Orientations,
    MultiplicationStrategies
)
from app.game.logic.relations.materials import MaterialIndex
from app.models.configurations import Cost
from app.models.properties import Material

# Cython Libraries
from libs.core.models import (
    Dimensions,
    Multiple
)

UNIT_FOOTPRINT = 1024.0


class Materializer:
    """
    Computes crafting and construction costs from normalized asset area,
    blueprint volume deltas, and composite material valuations (density * scarcity).
    """
    materials: MaterialIndex

    def __init__(self, materials: MaterialIndex):
        self.materials = materials

    def _total_units(
        self,
        strategy: str,
        blueprint_key: Optional[str],
        nx: int,
        ny: int
    ) -> int:
        if strategy == MultiplicationStrategies.EXPANSION:
            return nx * (ny + 2)
        if strategy == MultiplicationStrategies.PERIMETER:
            return 2 * (nx + ny + 2)
        if strategy == MultiplicationStrategies.ORIENTED:
            return nx if blueprint_key == Orientations.HORIZONTAL else ny
        return nx * ny

    def cost(
        self,
        dimensions: Dimensions,
        material_key: str,
        blueprint_key: Optional[str] = None,
        materials: Optional[Material] = None,
        blueprints: Optional[str] = None,
        multiple: Optional[Multiple] = None
    ) -> List[Cost]:
        """
        Calculates material quantities for an asset deployment across standard
        and chromatic host-plus-dye material genera.
        """
        nx = multiple.nx if multiple and multiple.nx else 1
        ny = multiple.ny if multiple and multiple.ny else 1

        strategy = self.materials.strategy(blueprints)
        total_units = self._total_units(strategy, blueprint_key, nx, ny)
        norm_area = ((dimensions.w * dimensions.l) / UNIT_FOOTPRINT) * total_units
        delta = self.materials.blueprint_delta(blueprints, blueprint_key)

        costs: List[Cost] = []

        if materials and materials.genus == Materials.CHROMATICS:
            host_item = materials.host
            mu_host = self.materials.valuation(host_item)
            host_qty = max(1, round(norm_area * mu_host * delta))
            costs.append(Cost(item=host_item, quantity=host_qty))

            if material_key != Chromatics.NEUTRAL:
                mu_dye = self.materials.valuation(
                    material_key,
                    Materials.CHROMATICS
                )
                dye_qty = max(1, round(norm_area * mu_dye))
                costs.append(Cost(item=material_key, quantity=dye_qty))
            return costs

        genus = materials.genus if materials else None
        mu_mat = self.materials.valuation(material_key, genus)
        qty = max(1, round(norm_area * mu_mat * delta))
        costs.append(Cost(item=material_key, quantity=qty))
        return costs