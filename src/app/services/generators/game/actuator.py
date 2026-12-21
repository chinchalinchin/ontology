"""
@domain.logic
@app.service
@workflow.generation
@workflow.fluids
@workflow.ecology

# Ontology: Source - app.services.generators.game.actuator

Package for constructing Fluid Effect flows and radial pools.
"""
from __future__ import annotations

# Standard Libraries
import logging
import math
from typing import (
    List,
    Optional,
    Tuple,
    TYPE_CHECKING,
)

# Application Libraries
import app.static.settings as settings
from app.assets.base import Asset
from app.game.logic.modules.fields import MoistureField
from app.models.state import (
    Branch,
    MultiplierState,
    Pool,
)
from app.static.semantics import (
    AssetCategories,
    AssetInstances,
    Directions,
    Families,
)

if TYPE_CHECKING:
    from app.game.board import Board

# Cython Libraries
from libs.core.math import geometry
from libs.core.models import (
    Dimensions,
    Hitbox,
    Position,
)

logger = logging.getLogger(__name__)


class Actuator:
    """
    Stateless service calculating raycast stream truncation, annular pooling,
    hydrological sink termination, multi-elevation fluid falls, and downstream
    flank bifurcation networks.
    """

    @staticmethod
    def _is_sink(asset: Optional[Asset]) -> bool:
        """Returns True if the struck asset is a hydrological sink Landscape."""
        return (
            asset is not None
            and asset.category == AssetCategories.GEOGRAPHY
            and asset.properties.family == Families.SINKS
        )

    @classmethod
    def purge_derived(cls, layer: str, board: Board) -> None:
        """Removes all managed elevation-drop continuation Fluid assets on the layer."""
        derived = [
            f for f in board.instances(AssetInstances.FLUIDS, layer)
            if f.state.derived
        ]
        if derived:
            board.remove(derived)

    @classmethod
    def _collect_obstacles(
        cls,
        fluid: Asset,
        board: Board,
        direction: str,
        origin_x: Optional[int] = None,
        origin_y: Optional[int] = None,
    ) -> List[Tuple]:
        layer = fluid.state.layer
        elevation = fluid.elevation if fluid.elevation > 0 else 0
        fx = origin_x if origin_x is not None else fluid.state.position.x
        fy = origin_y if origin_y is not None else fluid.state.position.y
        obstacle_tuples: List[Tuple] = []

        # 1. Environmental physical assets strictly restricted to immovable static bodies (mass == 0)
        # Collected ahead of perimeters so static obstacles flush with tier edges trigger pooling.
        candidates = set(board.weights(layer, elevation=elevation))
        candidates.update(board.obstacles(layer, elevation=elevation))

        for asset in candidates:
            if asset is fluid:
                continue

            if asset.category in (
                AssetCategories.SHEETS,
                AssetCategories.EFFECTS,
            ):
                continue

            if asset.instance == AssetInstances.RAFTS:
                continue

            if asset.instance == AssetInstances.GATES and (
                asset.state.switch
            ):
                continue

            if asset.properties.mass != 0:
                continue

            for hb in asset.hitbox.get(asset.properties, asset.state, elevation):
                ox = asset.state.position.x + hb.position.x
                oy = asset.state.position.y + hb.position.y
                ow = hb.dimensions.w
                ol = hb.dimensions.l

                if direction == Directions.UP and (
                    oy >= fy
                ):
                    continue
                elif direction == Directions.DOWN and (
                    (oy + ol) <= fy
                ):
                    continue
                elif direction == Directions.LEFT and (
                    ox >= fx
                ):
                    continue
                elif direction == Directions.RIGHT and (
                    (ox + ow) <= fx
                ):
                    continue

                obstacle_tuples.append((ox, oy, ow, ol, asset))

        # 2. Uphill Environ tiles (tile.elevation > elevation) act as static obstacles for bifurcation
        for tile in board.instances(AssetInstances.ENVIRON, layer):
            if tile.elevation <= elevation:
                continue

            tx = tile.state.position.x
            ty = tile.state.position.y
            tw = tile.dimensions.w * tile.state.multiple.nx
            tl = tile.dimensions.l * tile.state.multiple.ny

            if direction == Directions.UP and ty >= fy:
                continue
            elif direction == Directions.DOWN and (ty + tl) <= fy:
                continue
            elif direction == Directions.LEFT and tx >= fx:
                continue
            elif direction == Directions.RIGHT and (tx + tw) <= fx:
                continue

            obstacle_tuples.append((tx, ty, tw, tl, tile))

        # 3. Map boundaries from procedural perimeter sweep for current elevation tier
        perimeters = board.perimeters.get(layer, {}).get(elevation, [])
        for b in perimeters:
            if direction == Directions.DOWN and (
                b.position.y <= fy
            ):
                continue
            elif direction == Directions.UP and (
                (b.position.y + b.dimensions.l) >= fy
            ):
                continue
            elif direction == Directions.RIGHT and (
                b.position.x <= fx
            ):
                continue
            elif direction == Directions.LEFT and (
                (b.position.x + b.dimensions.w) >= fx
            ):
                continue

            obstacle_tuples.append((
                b.position.x,
                b.position.y,
                b.dimensions.w,
                b.dimensions.l,
                None,
            ))

        return obstacle_tuples

    @classmethod
    def _calculate_max_distance(
        cls,
        x: int,
        y: int,
        board: Board,
        layer: str,
        direction: str,
    ) -> int:
        sizes = board.size(layer)
        layer_size = sizes[0] if sizes else None

        if not layer_size or layer_size.w == 0 or layer_size.l == 0:
            return 10000

        if direction == Directions.DOWN:
            return max(0, layer_size.l - y)
        elif direction == Directions.UP:
            return max(0, y)
        elif direction == Directions.RIGHT:
            return max(0, layer_size.w - x)
        elif direction == Directions.LEFT:
            return max(0, x)

        return 10000

    @classmethod
    def _detect_elevation_drop(
        cls,
        layer: str,
        board: Board,
        ox: int,
        oy: int,
        fw: int,
        fl: int,
        direction: str,
        max_len: int,
        elevation: int,
        probe_beyond: bool = False,
    ) -> Optional[Tuple[int, int, Position]]:
        """
        Scans forward along a corridor at `elevation > 0` for the first Environ tile
        with `tile.elevation < elevation`. When `probe_beyond` is True, also samples
        one tile step past `max_len` to detect cliff drops coinciding with tier perimeters.
        Returns `(drop_distance, next_elevation, continuation_origin)` or `None`.
        """
        if elevation <= 0:
            return None

        step = settings.TILE_HASH_SIZE
        half = step // 2
        scan_limit = max_len + step if probe_beyond else max_len
        if scan_limit <= 0:
            return None

        if direction == Directions.DOWN:
            xs = [ox + x_off for x_off in range(half, max(fw, half + 1), step)]
            for dist in range(0, scan_limit, step):
                py = oy + dist + half
                for px in xs:
                    tile = board.tile(layer, Position(px, py))
                    if tile is not None and tile.elevation < elevation:
                        edge_y = (py // step) * step
                        drop_dist = max(0, edge_y - oy)
                        facade_offset = (elevation - tile.elevation) * step
                        return (
                            drop_dist,
                            tile.elevation,
                            Position(ox, edge_y + facade_offset),
                        )

        elif direction == Directions.UP:
            xs = [ox + x_off for x_off in range(half, max(fw, half + 1), step)]
            for dist in range(0, scan_limit, step):
                py = oy - dist - half
                if py < 0:
                    break
                for px in xs:
                    tile = board.tile(layer, Position(px, py))
                    if tile is not None and tile.elevation < elevation:
                        edge_y = ((py // step) + 1) * step
                        drop_dist = max(0, oy - edge_y)
                        return (
                            drop_dist,
                            tile.elevation,
                            Position(ox, edge_y),
                        )

        elif direction == Directions.RIGHT:
            ys = [oy + y_off for y_off in range(half, max(fl, half + 1), step)]
            for dist in range(0, scan_limit, step):
                px = ox + dist + half
                for py in ys:
                    tile = board.tile(layer, Position(px, py))
                    if tile is not None and tile.elevation < elevation:
                        edge_x = (px // step) * step
                        drop_dist = max(0, edge_x - ox)
                        return (
                            drop_dist,
                            tile.elevation,
                            Position(edge_x, oy),
                        )

        elif direction == Directions.LEFT:
            ys = [oy + y_off for y_off in range(half, max(fl, half + 1), step)]
            for dist in range(0, scan_limit, step):
                px = ox - dist - half
                if px < 0:
                    break
                for py in ys:
                    tile = board.tile(layer, Position(px, py))
                    if tile is not None and tile.elevation < elevation:
                        edge_x = ((px // step) + 1) * step
                        drop_dist = max(0, ox - edge_x)
                        return (
                            drop_dist,
                            tile.elevation,
                            Position(edge_x, oy),
                        )

        return None

    @classmethod
    def _discharge_drop(
        cls,
        fluid: Asset,
        board: Board,
        origin: Position,
        direction: str,
        flow: int,
        next_elevation: int,
    ) -> None:
        """
        Spawns and propagates a managed derived Fluid continuation at `next_elevation`
        when an elevated stream drops over a cliff edge within layer bounds.
        """
        if not board.cradle or flow <= 0:
            return

        layer = fluid.state.layer
        sizes = board.size(layer)
        layer_size = sizes[0] if sizes else None
        if layer_size and layer_size.w > 0 and layer_size.l > 0:
            if (
                origin.x < 0
                or origin.y < 0
                or origin.x >= layer_size.w
                or origin.y >= layer_size.l
            ):
                return

        continuation = board.cradle.spawn_fluid(
            id=fluid.id,
            layer=layer,
            position=origin,
            source=direction,
            flow=flow,
            elevation=next_elevation,
            derived=True,
        )
        board.add([continuation])
        cls.propagate(continuation, board)

    @classmethod
    def _build_stream_hitbox(
        cls,
        direction: str,
        length: int,
        fw: int,
        fl: int,
    ) -> Optional[Hitbox]:
        if length <= 0:
            return None

        if direction == Directions.DOWN:
            return Hitbox(Position(0, 0), Dimensions(fw, length))
        elif direction == Directions.UP:
            return Hitbox(Position(0, -length), Dimensions(fw, length))
        elif direction == Directions.RIGHT:
            return Hitbox(Position(0, 0), Dimensions(length, fl))
        elif direction == Directions.LEFT:
            return Hitbox(Position(-length, 0), Dimensions(length, fl))

        return None

    @classmethod
    def _partition_pool(
        cls,
        obstacle: Asset,
        fluid: Asset,
        flow: int,
        board: Optional[Board] = None,
    ) -> Tuple[Pool, List[Hitbox]]:
        """
        Calculates an annular pool boundary surrounding an obstacle struck by fluid.
        Snaps pool boundaries to tile grid multiples and clamps to layer bounds (Fix B017).
        """
        ox = obstacle.state.position.x
        oy = obstacle.state.position.y
        ow = obstacle.dimensions.w
        ol = obstacle.dimensions.l
        if isinstance(obstacle.state, MultiplierState):
            ow *= obstacle.state.multiple.nx
            ol *= obstacle.state.multiple.ny

        fw = fluid.properties.dimensions.w
        fl = fluid.properties.dimensions.l

        fx = fluid.state.position.x
        fy = fluid.state.position.y

        raw_min_x = ox - flow * fw
        raw_min_y = oy - flow * fl
        raw_max_x = ox + ow + flow * fw
        raw_max_y = oy + ol + flow * fl

        pool_x = max(0, int((raw_min_x // fw) * fw))
        pool_y = max(0, int((raw_min_y // fl) * fl))
        pool_end_x = int(((raw_max_x + fw - 1) // fw) * fw)
        pool_end_y = int(((raw_max_y + fl - 1) // fl) * fl)

        if board is not None:
            sizes = board.size(fluid.state.layer)
            layer_size = sizes[0] if sizes else None
            if layer_size and layer_size.w > 0 and layer_size.l > 0:
                pool_end_x = min(layer_size.w, pool_end_x)
                pool_end_y = min(layer_size.l, pool_end_y)

        pool_w = max(0, pool_end_x - pool_x)
        pool_l = max(0, pool_end_y - pool_y)

        pool_bounds = Pool(x=pool_x, y=pool_y, w=pool_w, l=pool_l)
        pool_hitboxes = (
            [Hitbox(Position(pool_x - fx, pool_y - fy), Dimensions(pool_w, pool_l))]
            if pool_w > 0 and pool_l > 0
            else []
        )

        return pool_bounds, pool_hitboxes

    @classmethod
    def _calculate_branch_discharges(
        cls,
        pool: Pool,
        direction: str,
        flow: int,
        fw: int,
        fl: int,
    ) -> List[Tuple[Position, str, int]]:
        """
        Derives secondary stream discharge coordinates flush with the downstream
        margin and lateral flanks of the annular pool.
        """
        child_flow = flow - 1
        if child_flow <= 0 or pool.w <= 0 or pool.l <= 0:
            return []

        if direction == Directions.DOWN:
            y = pool.y + pool.l
            left_pos = Position(pool.x, y)
            right_pos = Position(max(pool.x, pool.x + pool.w - fw), y)
            return [
                (left_pos, direction, child_flow),
                (right_pos, direction, child_flow)
            ]
        elif direction == Directions.UP:
            y = pool.y
            left_pos = Position(pool.x, y)
            right_pos = Position(max(pool.x, pool.x + pool.w - fw), y)
            return [
                (left_pos, direction, child_flow),
                (right_pos, direction, child_flow)
            ]
        elif direction == Directions.RIGHT:
            x = pool.x + pool.w
            top_pos = Position(x, pool.y)
            bottom_pos = Position(x, max(pool.y, pool.y + pool.l - fl))
            return [
                (top_pos, direction, child_flow),
                (bottom_pos, direction, child_flow)
            ]
        elif direction == Directions.LEFT:
            x = pool.x
            top_pos = Position(x, pool.y)
            bottom_pos = Position(x, max(pool.y, pool.y + pool.l - fl))
            return [
                (top_pos, direction, child_flow),
                (bottom_pos, direction, child_flow)
            ]
        return []

    @classmethod
    def _truncate_length_at_pool(
        cls,
        origin_x: int,
        origin_y: int,
        direction: str,
        pool_bounds: Pool,
    ) -> int:
        if direction == Directions.DOWN:
            return max(0, pool_bounds.y - origin_y)
        elif direction == Directions.UP:
            return max(0, origin_y - (pool_bounds.y + pool_bounds.l))
        elif direction == Directions.RIGHT:
            return max(0, pool_bounds.x - origin_x)
        elif direction == Directions.LEFT:
            return max(0, origin_x - (pool_bounds.x + pool_bounds.w))
        return 0

    @classmethod
    def _build_relative_branch_hitbox(
        cls,
        origin_pos: Position,
        fx: int,
        fy: int,
        branch_dir: str,
        b_len: int,
        fw: int,
        fl: int,
    ) -> Optional[Hitbox]:
        if b_len <= 0:
            return None
        if branch_dir == Directions.DOWN:
            return Hitbox(Position(origin_pos.x - fx, origin_pos.y - fy), Dimensions(fw, b_len))
        elif branch_dir == Directions.UP:
            return Hitbox(Position(origin_pos.x - fx, origin_pos.y - fy - b_len), Dimensions(fw, b_len))
        elif branch_dir == Directions.RIGHT:
            return Hitbox(Position(origin_pos.x - fx, origin_pos.y - fy), Dimensions(b_len, fl))
        elif branch_dir == Directions.LEFT:
            return Hitbox(Position(origin_pos.x - fx - b_len, origin_pos.y - fy), Dimensions(b_len, fl))
        return None

    @classmethod
    def _propagate_branches(
        cls,
        fluid: Asset,
        board: Board,
        parent_pool: Pool,
        direction: str,
        flow: int,
        branches: List[Branch],
        branch_compound_hitboxes: List[Hitbox],
    ) -> None:
        """
        Recursively raycasts flank continuation branches, partitioning secondary pools,
        terminating on hydrological sinks, and discharging elevation drops until flow
        is exhausted (Fix B016).
        """
        fw = fluid.properties.dimensions.w
        fl = fluid.properties.dimensions.l
        fx = fluid.state.position.x
        fy = fluid.state.position.y
        layer = fluid.state.layer
        elevation = fluid.elevation if fluid.elevation > 0 else 0

        discharges = cls._calculate_branch_discharges(
            parent_pool,
            direction,
            flow,
            fw,
            fl,
        )
        for origin_pos, branch_dir, child_flow in discharges:
            branch_obstacles = cls._collect_obstacles(
                fluid,
                board,
                branch_dir,
                origin_x=origin_pos.x,
                origin_y=origin_pos.y,
            )
            b_max_dist = cls._calculate_max_distance(
                origin_pos.x,
                origin_pos.y,
                board,
                layer,
                branch_dir,
            )
            b_len, b_struck = geometry.raycast(
                origin_pos.x,
                origin_pos.y,
                fw,
                fl,
                branch_dir,
                branch_obstacles,
                b_max_dist,
            )

            drop = cls._detect_elevation_drop(
                layer,
                board,
                origin_pos.x,
                origin_pos.y,
                fw,
                fl,
                branch_dir,
                b_len,
                elevation,
                probe_beyond=(b_struck is None),
            )
            if drop is not None:
                drop_dist, next_e, cont_pos = drop
                b_len = min(b_len, drop_dist)
                b_struck = None
                cls._discharge_drop(fluid, board, cont_pos, branch_dir, child_flow, next_e)

            b_pool_bounds: Optional[Pool] = None
            b_pool_hitboxes: List[Hitbox] = []

            if isinstance(b_struck, Asset) and child_flow > 1 and not cls._is_sink(b_struck):
                b_pool_bounds, b_pool_hitboxes = cls._partition_pool(
                    b_struck,
                    fluid,
                    child_flow,
                    board=board,
                )
                b_len = cls._truncate_length_at_pool(
                    origin_pos.x,
                    origin_pos.y,
                    branch_dir,
                    b_pool_bounds,
                )

            if b_len > 0:
                b_hb = cls._build_stream_hitbox(branch_dir, b_len, fw, fl)
                b_hitboxes = [b_hb] if b_hb else []
                branches.append(
                    Branch(
                        position=origin_pos,
                        source=branch_dir,
                        flow=child_flow,
                        length=b_len,
                        hitboxes=b_hitboxes,
                    )
                )
                rel_hb = cls._build_relative_branch_hitbox(
                    origin_pos,
                    fx,
                    fy,
                    branch_dir,
                    b_len,
                    fw,
                    fl,
                )
                if rel_hb:
                    branch_compound_hitboxes.append(rel_hb)

            if b_pool_hitboxes:
                branch_compound_hitboxes.extend(b_pool_hitboxes)

            if b_pool_bounds is not None and child_flow > 1:
                cls._propagate_branches(
                    fluid,
                    board,
                    b_pool_bounds,
                    branch_dir,
                    child_flow,
                    branches,
                    branch_compound_hitboxes,
                )

    @classmethod
    def compile_moisture_field(cls, layer: str, board: Board) -> MoistureField:
        """
        Constructs a 3D MoistureField representing the linear superposition of all active
        stream corridors, annular pools, and branches across the layer at their elevations.
        """
        field = MoistureField()
        layer_fluids = board.instances(AssetInstances.FLUIDS, layer)

        for fluid in layer_fluids:
            fx = fluid.state.position.x
            fy = fluid.state.position.y
            fw = fluid.properties.dimensions.w
            fl = fluid.properties.dimensions.l
            flow = fluid.state.flow
            length = fluid.state.length
            dir_val = fluid.state.source
            z = fluid.elevation

            # 1. Linear parent corridor line segment
            if length > 0 and flow > 0:
                mid_x = fx + (fw // 2)
                mid_y = fy + (fl // 2)
                if dir_val == Directions.DOWN:
                    field.add_stream(mid_x, fy, mid_x, fy + length, flow, z=z)
                elif dir_val == Directions.UP:
                    field.add_stream(mid_x, fy, mid_x, fy - length, flow, z=z)
                elif dir_val == Directions.RIGHT:
                    field.add_stream(fx, mid_y, fx + length, mid_y, flow, z=z)
                elif dir_val == Directions.LEFT:
                    field.add_stream(fx, mid_y, fx - length, mid_y, flow, z=z)

            # 2. Annular pool disk source
            pool = fluid.state.pool
            if pool and pool.w > 0 and pool.l > 0 and flow > 0:
                cx = pool.x + (pool.w / 2.0)
                cy = pool.y + (pool.l / 2.0)
                radius = 0.5 * math.hypot(pool.w, pool.l)
                field.add_pool(cx, cy, radius, flow, z=z)

            # 3. Flank child branch corridors
            if fluid.state.branches:
                for branch in fluid.state.branches:
                    if branch.length <= 0 or branch.flow <= 0:
                        continue
                    bx = branch.position.x
                    by = branch.position.y
                    b_mid_x = bx + (fw // 2)
                    b_mid_y = by + (fl // 2)
                    b_dir = branch.source

                    if b_dir == Directions.DOWN:
                        field.add_stream(b_mid_x, by, b_mid_x, by + branch.length, branch.flow, z=z)
                    elif b_dir == Directions.UP:
                        field.add_stream(b_mid_x, by, b_mid_x, by - branch.length, branch.flow, z=z)
                    elif b_dir == Directions.RIGHT:
                        field.add_stream(bx, b_mid_y, bx + branch.length, b_mid_y, branch.flow, z=z)
                    elif b_dir == Directions.LEFT:
                        field.add_stream(bx, b_mid_y, bx - branch.length, b_mid_y, branch.flow, z=z)

        return field

    @classmethod
    def propagate(
        cls,
        fluid: Asset,
        board: Board
    ) -> Tuple[int, Optional[Pool], List[Hitbox]]:
        """
        Truncates fluid corridor against map bounds, static obstacles, hydrological sinks,
        and downward elevation drops; expands annular pooling, raycasts downstream flank
        bifurcation branches, and compiles compound hitboxes.
        """
        direction = fluid.state.source
        flow = fluid.state.flow
        fw = fluid.properties.dimensions.w
        fl = fluid.properties.dimensions.l
        fx = fluid.state.position.x
        fy = fluid.state.position.y
        layer = fluid.state.layer
        elevation = fluid.elevation if fluid.elevation > 0 else 0

        fluid.frame.tile_w = fw
        fluid.frame.tile_l = fl

        obstacle_tuples = cls._collect_obstacles(fluid, board, direction)
        max_dist = cls._calculate_max_distance(fx, fy, board, layer, direction)

        stream_length, struck_obstacle = geometry.raycast(
            fx,
            fy,
            fw,
            fl,
            direction,
            obstacle_tuples,
            max_dist,
        )

        drop = cls._detect_elevation_drop(
            layer,
            board,
            fx,
            fy,
            fw,
            fl,
            direction,
            stream_length,
            elevation,
            probe_beyond=(struck_obstacle is None),
        )
        if drop is not None:
            drop_dist, next_e, cont_pos = drop
            stream_length = min(stream_length, drop_dist)
            struck_obstacle = None
            cls._discharge_drop(fluid, board, cont_pos, direction, flow, next_e)

        pool_bounds: Optional[Pool] = None
        pool_hitboxes: List[Hitbox] = []
        branches: List[Branch] = []
        branch_compound_hitboxes: List[Hitbox] = []

        # 1. Expand pool and truncate parent corridor at pool boundary (skip on sinks)
        if isinstance(struck_obstacle, Asset) and flow > 0 and not cls._is_sink(struck_obstacle):
            pool_bounds, pool_hitboxes = cls._partition_pool(
                struck_obstacle,
                fluid,
                flow,
                board=board,
            )
            stream_length = cls._truncate_length_at_pool(
                fx,
                fy,
                direction,
                pool_bounds,
            )

            # 2. Recursively bifurcate downstream flank continuation streams
            if flow > 1:
                cls._propagate_branches(
                    fluid,
                    board,
                    pool_bounds,
                    direction,
                    flow,
                    branches,
                    branch_compound_hitboxes,
                )

        # 3. Assemble compound relative hitboxes
        hitboxes: List[Hitbox] = []
        stream_hb = cls._build_stream_hitbox(direction, stream_length, fw, fl)
        if stream_hb:
            hitboxes.append(stream_hb)
        if pool_hitboxes:
            hitboxes.extend(pool_hitboxes)
        if branch_compound_hitboxes:
            hitboxes.extend(branch_compound_hitboxes)

        fluid.state.length = stream_length
        fluid.state.pool = pool_bounds
        fluid.state.branches = branches
        fluid.state.hitboxes = hitboxes
        fluid.state.dirty = False
        fluid.state._keys.clear()

        return stream_length, pool_bounds, hitboxes

    @classmethod
    def pump(cls, fluid: Asset, board: Board) -> Tuple[int, Optional[Pool], List[Hitbox]]:
        """
        Unified execution interface for isolated fluid propagation.
        """
        result = cls.propagate(fluid, board)
        layer = fluid.state.layer
        moisture_field = cls.compile_moisture_field(layer, board)
        board.set_moisture_field(layer, moisture_field)
        return result