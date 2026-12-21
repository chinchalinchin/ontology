"""
@domain.logic
@app.modules
@physics.fields
@workflow.ecology
@workflow.fluids
@workflow.seasons

# Ontology: Source - app.game.logic.modules.fields

Superpositions Fields on the Board.

## TODOs

1. Anything that uses `math` should be using Cython libraries.
"""
# Standard Libraries
import math
from typing import List
from dataclasses import dataclass

# Application Libraries
import app.static.settings as settings

# -------------------------------------------

@dataclass(slots=True)
class StreamSegment:
    x1: float
    y1: float
    x2: float
    y2: float
    flow: int
    z: float = 0.0


@dataclass(slots=True)
class PoolSource:
    cx: float
    cy: float
    radius: float
    flow: int
    z: float = 0.0

# -------------------------------------------

class MoistureField:
    """
    Continuous 3D hydrological potential field obeying linear superposition.
    Evaluates moisture concentration from planar stream corridors and annular pools
    across discrete elevation tiers using screened exponential distance attenuation.
    """
    _streams: List[StreamSegment]
    _pools: List[PoolSource]
    sigma: float
    phi_0: float
    z_scale: float

    def __init__(
        self,
        sigma: float = settings.MOISTURE_DECAY_SIGMA,
        phi_0: float = settings.BASE_MOISTURE_POTENTIAL,
        z_scale: float = float(settings.TIER_DROP_DISTANCE)
    ):
        self._streams = []
        self._pools = []
        self.sigma = sigma
        self.phi_0 = phi_0
        self.z_scale = z_scale

    def add_stream(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        flow: int,
        z: float = 0.0
    ) -> None:
        """
        Registers a planar directional fluid stream corridor or branch line segment
        at elevation z.
        """
        if flow > 0:
            self._streams.append(StreamSegment(x1, y1, x2, y2, flow, z))

    def add_pool(
        self,
        cx: float,
        cy: float,
        radius: float,
        flow: int,
        z: float = 0.0
    ) -> None:
        """
        Registers a planar isotropic annular pool disk source at elevation z.
        """
        if flow > 0:
            self._pools.append(PoolSource(cx, cy, radius, flow, z))

    def evaluate(self, x: float, y: float, z: float = 0.0) -> float:
        """
        Evaluates cumulative moisture potential at target coordinate (x, y, z)
        via superposition across all registered linear and disk sources.
        """
        total_flux = 0.0

        # 1. Superposition of planar linear stream corridors
        for stream in self._streams:
            cutoff = self.sigma * stream.flow
            dz = (z - stream.z) * self.z_scale
            if abs(dz) > cutoff:
                continue

            dx = stream.x2 - stream.x1
            dy = stream.y2 - stream.y1
            len_sq = dx * dx + dy * dy

            if len_sq == 0.0:
                dist = math.hypot(x - stream.x1, y - stream.y1, dz)
            else:
                t = max(0.0, min(1.0, ((x - stream.x1) * dx + (y - stream.y1) * dy) / len_sq))
                proj_x = stream.x1 + t * dx
                proj_y = stream.y1 + t * dy
                dist = math.hypot(x - proj_x, y - proj_y, dz)

            if dist <= cutoff:
                total_flux += self.phi_0 * stream.flow * math.exp(-dist / self.sigma)

        # 2. Superposition of planar annular pool disks
        for pool in self._pools:
            cutoff = self.sigma * pool.flow
            dz = (z - pool.z) * self.z_scale
            if abs(dz) > cutoff:
                continue

            dist_xy = max(0.0, math.hypot(x - pool.cx, y - pool.cy) - pool.radius)
            dist = math.hypot(dist_xy, dz)
            if dist <= cutoff:
                total_flux += self.phi_0 * pool.flow * math.exp(-dist / self.sigma)

        return total_flux

    def clear(self) -> None:
        """
        Clears all registered stream and pool sources.
        """
        self._streams.clear()
        self._pools.clear()