"""
@domain.logic
@app.module
@physics.fields
@workflow.fluids
@workflow.gravity

# Ontology: Source - app.game.logic.modules.motion.fields

Stateless environmental field resolution module for MotionMechanics.

## TODOs

- I believe this needs further modularized into a motions.fields module that abstracts the Asset Field handler. I think Assets should probably register and implement a FieldHandler, i.e. Rafts can declare,

```yaml
recipes:
    objects:
        rafts:
            frame: single
            animation: none
            hitbox: static
            field: <handler>
```

Similarly for other Assets that need particular logic applied to them in Fields.
"""
from __future__ import annotations

# Standard Libraries
from typing import (
    Dict,
    List,
    Optional,
    Tuple,
    TYPE_CHECKING
)

# Application Libraries
import app.static.settings as settings
from app.assets.base import Asset
from app.game.logic.modules.motion.cache import FieldCache
from app.static.semantics import (
    AssetInstances,
    EffectsPalette
)

if TYPE_CHECKING:
    from app.game.board import Board

# Cython Libraries
import libs.core.math.physics as physics
from libs.core.math.space import Space
from libs.core.models import Position

# -----------------------------------------------------------------------------
# HELPERS
# -----------------------------------------------------------------------------


def _spawn_splash(board: Board, layer: str, asset: Asset) -> None:
    """Spawns a splash passive effect at the asset's feet on its active elevation."""
    splash_pos = Position(
        int(asset.state.position.x),
        int(asset.state.position.y + (asset.dimensions.l // 2))
    )
    splash = board.cradle.spawn_passive(
        EffectsPalette.SPLASH,
        layer,
        splash_pos
    )
    splash.elevation = asset.elevation
    board.add([splash])


def _resolve_landing_overlap(
    asset: Asset,
    board: Board,
    layer: str,
    elevation: int
) -> None:
    """
    Ejects a newly landed entity clear of solid static obstructions at the
    landing elevation tier via Cython physics.eject.
    """
    statics = board.statics(layer, elevation)
    if not statics:
        return

    mover_hbs = asset.hitbox.get(asset.properties, asset.state, elevation)
    if not mover_hbs:
        return

    static_tuples = [
        (
            obs.state.position.x,
            obs.state.position.y,
            obs.dimensions.w,
            obs.dimensions.l,
            obs.hitbox.get(obs.properties, obs.state, elevation)
        )
        for obs in statics
    ]
    physics.eject(asset.state.position, mover_hbs, static_tuples)


# -----------------------------------------------------------------------------
# FIELD RESOLUTION PASSES
# -----------------------------------------------------------------------------

def _update_gravity(
    l_assets: List[Asset],
    board: Board,
    layer: str,
    delta: float,
    cache: FieldCache
) -> set[int]:
    """
    Evaluates elevated substrate support, accelerates unsupported entities
    downward (+Y), and decrements elevation E -> E - 1 per TIER_DROP_DISTANCE.
    Returns indices of entities remaining airborne at the end of the tick.
    """
    falling_indices: set[int] = set()

    for i, asset in enumerate(l_assets):
        elev = asset.elevation
        triggers = asset.state.mutators.triggers
        params = asset.state.mutators.parameters

        if elev <= 0:
            if triggers.falling:
                asset.elevation = 0
                triggers.falling = False
                params.descension = 0.0
            continue

        hbs = asset.hitbox.get(asset.properties, asset.state, elev)

        # 1. Detect substrate walk-off at E > 0
        if not triggers.falling:
            tier_aabbs = cache.support(board, layer, elev)
            if physics.supported(
                asset.state.position.x,
                asset.state.position.y,
                asset.dimensions.w,
                asset.dimensions.l,
                hbs,
                tier_aabbs
            ):
                continue

            triggers.falling = True
            params.descension = 0.0
            asset.state.position.ry = 0.0
            asset.state.velocity.vy = max(0.0, asset.state.velocity.vy)

        # 2. Step gravitational freefall and multi-tier landing in Cython
        support_map = cache.support_tiers(board, layer, elev)
        new_elev, new_descension, still_falling, landed = physics.step_freefall(
            asset.state.position,
            asset.state.velocity,
            elev,
            params.descension,
            asset.dimensions.w,
            asset.dimensions.l,
            hbs,
            support_map,
            settings.GRAVITY_ACCELERATION,
            settings.TERMINAL_VELOCITY,
            settings.TIER_DROP_DISTANCE,
            delta
        )

        asset.elevation = new_elev
        params.descension = new_descension
        triggers.falling = still_falling

        if landed:
            _resolve_landing_overlap(asset, board, layer, new_elev)
        elif still_falling:
            falling_indices.add(i)

    return falling_indices


def _update_rafts(rafts: List[Asset], board: Board, cache: FieldCache) -> None:
    """Passively accelerates dynamic Rafts along intersecting fluid current vectors."""
    if not rafts:
        return

    layer_rafts: Dict[str, List[Asset]] = {}
    for raft in rafts:
        layer_rafts.setdefault(raft.state.layer, []).append(raft)

    for layer, l_rafts in layer_rafts.items():
        fluid_bundle = cache.fluids(board, layer)
        if not fluid_bundle.primitives:
            for raft in l_rafts:
                raft.state.velocity.vx = 0.0
                raft.state.velocity.vy = 0.0
            continue

        raft_primitives = [r.primitive(i) for i, r in enumerate(l_rafts)]
        raft_elevs = [r.elevation for r in l_rafts]
        matches = physics.query_bounds(
            raft_primitives,
            fluid_bundle.primitives,
            fluid_bundle.grid,
            raft_elevs
        )
        if not matches:
            for raft in l_rafts:
                raft.state.velocity.vx = 0.0
                raft.state.velocity.vy = 0.0
            continue

        raft_flows: Dict[int, List[float]] = {}
        for r_idx, f_prim_idx in matches:
            fvx, fvy = fluid_bundle.meta[f_prim_idx]
            flow = raft_flows.get(r_idx)
            if flow is None:
                raft_flows[r_idx] = [fvx, fvy]
            else:
                flow[0] += fvx
                flow[1] += fvy

        for i, raft in enumerate(l_rafts):
            flow = raft_flows.get(i)
            if flow is not None:
                raft.state.velocity.vx = flow[0]
                raft.state.velocity.vy = flow[1]
            else:
                raft.state.velocity.vx = 0.0
                raft.state.velocity.vy = 0.0


def _resolve_surfaces(
    l_assets: List[Asset],
    asset_primitives: List[Tuple],
    asset_elevs: List[int],
    board: Board,
    layer: str,
    cache: FieldCache,
    grid: Space
) -> set[int]:
    """
    Evaluates Bridge and Raft surface interception, suppressing submersion
    and applying Galilean Raft velocity to passengers.
    Returns indices of assets riding on a surface.
    """
    on_surface: set[int] = set()

    bridge_bundle = cache.bridges(board, layer)
    if bridge_bundle.primitives:
        bridge_matches = physics.query_bounds(
            asset_primitives,
            bridge_bundle.primitives,
            bridge_bundle.grid,
            asset_elevs
        )
        for a_idx, _ in bridge_matches:
            on_surface.add(a_idx)
            l_assets[a_idx].state.mutators.triggers.submerged = False

    layer_rafts = board.instances(AssetInstances.RAFTS, layer)
    if not layer_rafts:
        return on_surface

    raft_prims = [r.primitive(i) for i, r in enumerate(layer_rafts)]
    raft_matches = physics.bipartite(asset_primitives, raft_prims, grid)
    for a_idx, r_idx in raft_matches:
        if a_idx in on_surface:
            continue
        asset = l_assets[a_idx]
        raft = layer_rafts[r_idx]
        if asset.elevation != raft.elevation:
            continue
        on_surface.add(a_idx)
        asset.state.velocity.vx += raft.state.velocity.vx
        asset.state.velocity.vy += raft.state.velocity.vy
        asset.state.mutators.triggers.submerged = False

    return on_surface


def _resolve_shorelines(
    immersible_assets: List[Asset],
    immersible_primitives: List[Tuple],
    immersible_elevs: List[int],
    board: Board,
    layer: str,
    cache: FieldCache
) -> set[int]:
    """
    Evaluates virtual Shoreline edge crossings, applying inward drop nudges
    and spawning splash effects upon water entry.
    Returns indices into `immersible_assets` intersecting any shoreline.
    """
    in_shoreline: set[int] = set()
    shore_bundle = cache.shorelines(board, layer)
    if not shore_bundle.primitives:
        return in_shoreline

    shore_matches = physics.query_bounds(
        immersible_primitives,
        shore_bundle.primitives,
        shore_bundle.grid,
        immersible_elevs
    )
    if not shore_matches:
        return in_shoreline

    for sub_idx, s_prim_idx in shore_matches:
        asset = immersible_assets[sub_idx]
        in_shoreline.add(sub_idx)

        if asset.state.mutators.triggers.submerged:
            continue

        nx, ny, thickness = shore_bundle.meta[s_prim_idx]
        v_dot = (asset.state.velocity.vx * nx) + (asset.state.velocity.vy * ny)
        if v_dot <= 0.0:
            continue

        if nx != 0.0:
            asset.state.position.x += int(nx * (thickness + (asset.dimensions.w // 2)))
        if ny != 0.0:
            asset.state.position.y += int(ny * (thickness + (asset.dimensions.l // 2)))
        asset.state.mutators.triggers.submerged = True
        _spawn_splash(board, layer, asset)

    return in_shoreline


def _resolve_fluids(
    immersible_assets: List[Asset],
    immersible_primitives: List[Tuple],
    immersible_elevs: List[int],
    in_shoreline: set[int],
    board: Board,
    layer: str,
    cache: FieldCache
) -> None:
    """
    Evaluates direct Fluid immersion, applying vector superposition for active
    currents, managing the submerged mutator, and spawning entry splashes.
    """
    fluid_bundle = cache.fluids(board, layer)
    fluid_matches = (
        physics.query_bounds(
            immersible_primitives,
            fluid_bundle.primitives,
            fluid_bundle.grid,
            immersible_elevs
        )
        if fluid_bundle.primitives
        else []
    )

    if not fluid_matches:
        for sub_idx, asset in enumerate(immersible_assets):
            if sub_idx not in in_shoreline:
                asset.state.mutators.triggers.submerged = False
        return

    fluid_flows: Dict[int, List[float]] = {}
    for sub_idx, f_prim_idx in fluid_matches:
        fvx, fvy = fluid_bundle.meta[f_prim_idx]
        flow = fluid_flows.get(sub_idx)
        if flow is None:
            fluid_flows[sub_idx] = [fvx, fvy]
        else:
            flow[0] += fvx
            flow[1] += fvy

    for sub_idx, asset in enumerate(immersible_assets):
        flow = fluid_flows.get(sub_idx)
        if flow is None:
            if sub_idx not in in_shoreline:
                asset.state.mutators.triggers.submerged = False
            continue

        if asset.instance == AssetInstances.CRATES:
            asset.state.velocity.vx = flow[0]
            asset.state.velocity.vy = flow[1]
        else:
            asset.state.velocity.vx += flow[0]
            asset.state.velocity.vy += flow[1]

        was_submerged = asset.state.mutators.triggers.submerged
        asset.state.mutators.triggers.submerged = True
        if not was_submerged:
            _spawn_splash(board, layer, asset)


# -----------------------------------------------------------------------------
# ENTRYPOINT
# -----------------------------------------------------------------------------


def update(
    assets: List[Asset],
    board: Board,
    delta: float,
    cache: FieldCache,
    grid: Optional[Space] = None
) -> None:
    """
    Executes environmental field resolution passes across active mutable entities:
    0. Geometric gravity evaluation and multi-tier freefall stepping.
    1. Passive hydrodynamic drift for Rafts.
    2. Surface Interception (Bridges & Rafts) suppressing submersion and shoreline checks.
    3. Virtual Edge Traversals (Shorelines) with drop nudges and splash particles.
    4. Direct Immersion (Fluids) with vector superposition and submerged activation.
    """
    if grid is None:
        grid = Space()

    rafts = [
        a for a in assets
        if a.instance == AssetInstances.RAFTS
    ]
    _update_rafts(rafts, board, cache)

    target_assets = [
        a for a in assets
        if a.instance not in (
            AssetInstances.RAFTS,
            AssetInstances.PROJECTILES
        )
    ]
    if not target_assets:
        return

    layer_assets: Dict[str, List[Asset]] = {}
    for asset in target_assets:
        layer_assets.setdefault(asset.state.layer, []).append(asset)

    for layer, l_assets in layer_assets.items():
        # 0. Gravity & Elevation Tier Support
        falling_indices = _update_gravity(l_assets, board, layer, delta, cache)
        if falling_indices:
            l_assets = [
                a for i, a in enumerate(l_assets)
                if i not in falling_indices
            ]
            if not l_assets:
                continue

        asset_primitives = [a.primitive(i) for i, a in enumerate(l_assets)]
        asset_elevs = [a.elevation for a in l_assets]

        # 1. Surface Hierarchy Interception (Bridges & Rafts)
        on_surface = _resolve_surfaces(
            l_assets,
            asset_primitives,
            asset_elevs,
            board,
            layer,
            cache,
            grid
        )

        if not on_surface:
            immersible_assets = l_assets
            immersible_primitives = asset_primitives
            immersible_elevs = asset_elevs
        else:
            immersible_assets = []
            immersible_primitives = []
            immersible_elevs = []
            for i, asset in enumerate(l_assets):
                if i not in on_surface:
                    immersible_assets.append(asset)
                    immersible_primitives.append(asset_primitives[i])
                    immersible_elevs.append(asset_elevs[i])
            if not immersible_assets:
                continue

        # 2. Virtual Edge Crossing (Shorelines)
        in_shoreline = _resolve_shorelines(
            immersible_assets,
            immersible_primitives,
            immersible_elevs,
            board,
            layer,
            cache
        )

        # 3. Direct Environmental Fluid Immersion
        _resolve_fluids(
            immersible_assets,
            immersible_primitives,
            immersible_elevs,
            in_shoreline,
            board,
            layer,
            cache
        )