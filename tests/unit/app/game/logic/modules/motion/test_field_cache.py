"""
@domain.test
@test.unit
@app.module
@physics.fields
@workflow.fluids
@workflow.gravity

# Ontology: Tests - tests.unit.app.game.logic.modules.motion.test_field_cache

Unit tests for Phase 11.02 FieldCache lifecycle, invalidation, Space retention,
Struts walkability, and precomputed sensor metadata.
"""
# Standard Libraries
from dataclasses import replace

# External Libraries
import pytest

# Application Libraries
import app.static.settings as settings
from app.game.board import Board
from app.game.logic.modules.motion.cache import (
    DIRECTION_VECTORS,
    SHORELINE_NORMALS,
)
from app.game.logic.relations import TerrainIndex
from app.static.semantics import (
    AssetCategories,
    AssetInstances,
    Buildings,
    Directions,
)

# Cython Libraries
from libs.core.models import (
    Dimensions,
    Hitbox,
    Multiple,
    Position,
)

# ---------------------------------------------------------------------------

pytestmark = [
    pytest.mark.app_module,
    pytest.mark.physics_fields,
]

# ---------------------------------------------------------------------------
# STATIC VECTOR TABLES & PRECOMPUTED SENSOR METADATA
# ---------------------------------------------------------------------------


def test_field_cache_cardinal_vectors_and_shoreline_normals():
    """
    Verifies cardinal fluid flow direction vectors and inward shoreline normal
    mappings remain orthogonal unit vectors.
    """
    assert DIRECTION_VECTORS[Directions.UP.value] == (0.0, -1.0)
    assert DIRECTION_VECTORS[Directions.DOWN.value] == (0.0, 1.0)
    assert DIRECTION_VECTORS[Directions.LEFT.value] == (-1.0, 0.0)
    assert DIRECTION_VECTORS[Directions.RIGHT.value] == (1.0, 0.0)

    assert SHORELINE_NORMALS[Directions.UP.value] == (0.0, 1.0)
    assert SHORELINE_NORMALS[Directions.DOWN.value] == (0.0, -1.0)
    assert SHORELINE_NORMALS[Directions.LEFT.value] == (1.0, 0.0)
    assert SHORELINE_NORMALS[Directions.RIGHT.value] == (-1.0, 0.0)


@pytest.mark.workflow_fluids
def test_field_cache_fluids_bundle_primitives_and_precomputed_velocity(
    mock_board,
    mock_asset,
    mock_field_cache,
):
    """
    Verifies FieldCache.fluids compiles 6-tuple primitives carrying integer
    elevation in slot 5, 1:1 lookup alignment, and precomputed (vx, vy) metadata.
    """
    layer = mock_board.player().state.layer
    mock_board.remove(list(mock_board.instances(AssetInstances.FLUIDS.value, layer)))

    fluid = mock_asset(AssetCategories.EFFECTS.value, AssetInstances.FLUIDS.value)
    fluid.taxonomy.name = "cache-meta-fluid"
    fluid.state.name = "cache-meta-fluid"
    fluid.state.layer = layer
    fluid.elevation = 2
    fluid.state.source = Directions.RIGHT.value
    fluid.state.flow = 3
    fluid.state.position = Position(5000, 5100)
    hb_a = Hitbox(Position(0, 0), Dimensions(64, 32))
    hb_b = Hitbox(Position(64, 0), Dimensions(32, 32))
    fluid.state.hitboxes = [hb_a, hb_b]
    mock_board.add([fluid])

    bundle = mock_field_cache.fluids(mock_board, layer)

    ux, uy = DIRECTION_VECTORS[fluid.state.source]
    expected_vel = (
        ux * fluid.state.flow * settings.BASE_FLOW_SPEED,
        uy * fluid.state.flow * settings.BASE_FLOW_SPEED,
    )

    assert bundle.built is True
    assert bundle.grid is not None
    assert bundle.primitives == [
        (0, 5000 + hb_a.position.x, 5100 + hb_a.position.y, hb_a.dimensions.w, hb_a.dimensions.l, 2),
        (1, 5000 + hb_b.position.x, 5100 + hb_b.position.y, hb_b.dimensions.w, hb_b.dimensions.l, 2),
    ]
    assert bundle.lookup == [fluid, fluid]
    assert bundle.meta == [expected_vel, expected_vel]
    # Repeated query at the same static_version returns the cached bundle instance
    assert mock_field_cache.fluids(mock_board, layer) is bundle


@pytest.mark.workflow_fluids
def test_field_cache_shorelines_bundle_precomputed_normal_and_thickness(
    mock_board,
    mock_field_cache,
):
    """
    Verifies FieldCache.shorelines precomputes (nx, ny, thickness) metadata
    from SHORELINE_NORMALS and TerrainIndex.thickness with elevation embedded.
    """
    layer = mock_board.player().state.layer
    shore = mock_board.shorelines(layer)[0]
    other_shores = [s for s in mock_board.shorelines(layer) if s is not shore]
    mock_board.remove(other_shores)

    shore.elevation = 1
    shore.state.orientation = Directions.LEFT.value
    shore.state.position = Position(5200, 5300)
    hb_a = Hitbox(Position(0, 0), Dimensions(32, 64))
    hb_b = Hitbox(Position(0, 64), Dimensions(32, 64))
    shore.state.hitboxes = [hb_a, hb_b]

    bundle = mock_field_cache.shorelines(mock_board, layer)

    expected_nx, expected_ny = SHORELINE_NORMALS[shore.state.orientation]
    expected_meta = (
        expected_nx,
        expected_ny,
        TerrainIndex.thickness(shore.properties),
    )

    assert bundle.built is True
    assert bundle.grid is not None
    assert bundle.primitives == [
        (0, 5200 + hb_a.position.x, 5300 + hb_a.position.y, hb_a.dimensions.w, hb_a.dimensions.l, 1),
        (1, 5200 + hb_b.position.x, 5300 + hb_b.position.y, hb_b.dimensions.w, hb_b.dimensions.l, 1),
    ]
    assert bundle.lookup == [shore, shore]
    assert bundle.meta == [expected_meta, expected_meta]


def test_field_cache_bridges_bundle_primitives_and_empty_meta(
    mock_board,
    mock_asset,
    mock_field_cache,
):
    """
    Verifies FieldCache.bridges compiles 6-tuple primitives with elevation and
    keeps meta empty.
    """
    layer = mock_board.player().state.layer
    mock_board.remove(list(mock_board.bridges(layer)))

    bridge = mock_asset(AssetCategories.CRAFTS.value, AssetInstances.BRIDGES.value)
    bridge.taxonomy.name = "cache-meta-bridge"
    bridge.state.name = "cache-meta-bridge"
    bridge.state.layer = layer
    bridge.elevation = 1
    bridge.state.position = Position(5400, 5400)
    mock_board.add([bridge])

    bundle = mock_field_cache.bridges(mock_board, layer)

    expected_primitives = [
        (
            i,
            5400 + hb.position.x,
            5400 + hb.position.y,
            hb.dimensions.w,
            hb.dimensions.l,
            bridge.elevation,
        )
        for i, hb in enumerate(bridge.hitboxes)
    ]

    assert bundle.built is True
    assert bundle.meta == []
    assert bundle.primitives == expected_primitives
    assert bundle.lookup == [bridge] * len(bridge.hitboxes)


# ---------------------------------------------------------------------------
# INVALIDATION, SPACE RETENTION & BOARD ISOLATION
# ---------------------------------------------------------------------------


def test_field_cache_retains_space_across_empty_and_non_empty_transitions(
    mock_board,
    mock_asset,
    mock_field_cache,
):
    """
    Verifies a bundle's persistent Space allocation is retained across
    static_version invalidations even when the layer momentarily has zero sensors.
    """
    layer = mock_board.player().state.layer
    mock_board.remove(list(mock_board.bridges(layer)))

    bridge_a = mock_asset(AssetCategories.CRAFTS.value, AssetInstances.BRIDGES.value)
    bridge_a.taxonomy.name = "retain-bridge-a"
    bridge_a.state.name = "retain-bridge-a"
    bridge_a.state.layer = layer
    bridge_a.elevation = 0
    bridge_a.state.position = Position(5500, 5500)
    mock_board.add([bridge_a])

    # 1. Populate non-empty bundle and capture persistent Space instance
    bundle = mock_field_cache.bridges(mock_board, layer)
    original_grid = bundle.grid
    assert bundle.built is True
    assert original_grid is not None
    assert len(bundle.primitives) == len(bridge_a.hitboxes)

    # 2. Remove all bridges -> bundle rebuilds empty without discarding Space
    mock_board.remove([bridge_a])
    empty_bundle = mock_field_cache.bridges(mock_board, layer)
    assert empty_bundle is bundle
    assert empty_bundle.built is True
    assert empty_bundle.primitives == []
    assert empty_bundle.lookup == []
    assert empty_bundle.grid is original_grid

    # 3. Re-add bridge -> repopulates the exact same retained Space
    bridge_b = mock_asset(AssetCategories.CRAFTS.value, AssetInstances.BRIDGES.value)
    bridge_b.taxonomy.name = "retain-bridge-b"
    bridge_b.state.name = "retain-bridge-b"
    bridge_b.state.layer = layer
    bridge_b.elevation = 0
    bridge_b.state.position = Position(5600, 5600)
    mock_board.add([bridge_b])

    rebuilt_bundle = mock_field_cache.bridges(mock_board, layer)
    assert rebuilt_bundle is bundle
    assert rebuilt_bundle.built is True
    assert rebuilt_bundle.lookup == [bridge_b] * len(bridge_b.hitboxes)
    assert rebuilt_bundle.grid is original_grid


@pytest.mark.workflow_gravity
def test_field_cache_static_version_invalidation_rebuilds_support_and_sensors(
    mock_board,
    mock_asset,
    mock_field_cache,
):
    """
    Verifies both asset mutations and explicit board.invalidate_statics(layer)
    invalidate cached sensor bundles and elevated support AABBs.
    """
    layer = mock_board.player().state.layer

    # Warm caches at current static_version
    initial_support = mock_field_cache.support(mock_board, layer, 1)
    bridge_bundle = mock_field_cache.bridges(mock_board, layer)
    initial_bridge_count = len(bridge_bundle.lookup)

    # Add walkable floor strut at E = 1 (bumps static_version)
    floor = mock_asset(AssetCategories.CRAFTS.value, AssetInstances.STRUTS.value)
    floor.taxonomy.name = "inv-floor-strut"
    floor.state.name = "inv-floor-strut"
    floor.state.layer = layer
    floor.elevation = 1
    floor.state.blueprint = Buildings.FLOORS.value
    floor.state.position = Position(5700, 5700)
    mock_board.add([floor])

    expected_aabb = (5700, 5700, int(floor.dimensions.w), int(floor.dimensions.l))
    updated_support = mock_field_cache.support(mock_board, layer, 1)
    assert expected_aabb not in initial_support
    assert expected_aabb in updated_support

    # Mutate floor coordinate in place and explicitly bump static_version
    floor.state.position = Position(5800, 5800)
    mock_board.invalidate_statics(layer)

    rebuilt_support = mock_field_cache.support(mock_board, layer, 1)
    moved_aabb = (5800, 5800, int(floor.dimensions.w), int(floor.dimensions.l))
    assert expected_aabb not in rebuilt_support
    assert moved_aabb in rebuilt_support
    assert len(mock_field_cache.bridges(mock_board, layer).lookup) == initial_bridge_count


@pytest.mark.workflow_fluids
def test_field_cache_board_swap_isolation_and_clear(
    mock_board,
    mock_configurations_schema,
    mock_equipment,
    mock_asset,
    mock_field_cache,
):
    """
    Verifies switching Board instances resets cached layer data and clear()
    drops tracked Board and layer entries cleanly.
    """
    layer = mock_board.player().state.layer

    # Warm cache on Board A (contains testbed fluids)
    bundle_a = mock_field_cache.fluids(mock_board, layer)
    assert len(bundle_a.primitives) > 0

    # Construct isolated Board B with no fluids on the same layer
    player_b = mock_asset(AssetCategories.SHEETS.value, AssetInstances.PLAYERS.value)
    player_b.taxonomy.name = "cache-board-b-player"
    player_b.state.name = "cache-board-b-player"
    player_b.state.layer = layer
    board_b = Board(
        assets=[player_b],
        configurations=mock_configurations_schema,
        equipment=mock_equipment,
    )

    bundle_b = mock_field_cache.fluids(board_b, layer)
    assert bundle_b.built is True
    assert bundle_b.primitives == []
    assert bundle_b.lookup == []

    # Explicit clear() allows clean re-hydration when returning to Board A
    mock_field_cache.clear()
    rebuilt_a = mock_field_cache.fluids(mock_board, layer)
    assert rebuilt_a.built is True
    assert len(rebuilt_a.primitives) == len(bundle_a.primitives)


# ---------------------------------------------------------------------------
# ELEVATED SUBSTRATE SUPPORT & STRUTS WALKABILITY
# ---------------------------------------------------------------------------


@pytest.mark.workflow_gravity
def test_field_cache_struts_walkability_via_material_index(
    mock_board,
    mock_asset,
    mock_field_cache,
    mock_material_index,
):
    """
    Verifies FieldCache.support resolves Strut walkability through MaterialIndex:
    non-obstacle blueprints and sensor-mass (m < 0) struts provide support,
    while solid obstacle blueprints are excluded.
    """
    layer = mock_board.player().state.layer

    # 1. Non-obstacle blueprint (floors) at E = 1 -> supported
    floor = mock_asset(AssetCategories.CRAFTS.value, AssetInstances.STRUTS.value)
    floor.taxonomy.name = "walkable-floor-strut"
    floor.state.name = "walkable-floor-strut"
    floor.state.layer = layer
    floor.elevation = 1
    floor.state.blueprint = Buildings.FLOORS.value
    floor.state.position = Position(6000, 6000)

    # 2. Solid obstacle blueprint (walls) at E = 1 -> excluded
    wall = mock_asset(AssetCategories.CRAFTS.value, AssetInstances.STRUTS.value)
    wall.taxonomy.name = "solid-wall-strut"
    wall.state.name = "solid-wall-strut"
    wall.state.layer = layer
    wall.elevation = 1
    wall.state.blueprint = Buildings.WALLS.value
    wall.state.position = Position(6100, 6000)

    # 3. Obstacle blueprint with sensor mass (m < 0) at E = 1 -> supported
    sensor_wall = mock_asset(AssetCategories.CRAFTS.value, AssetInstances.STRUTS.value)
    sensor_wall.taxonomy.name = "sensor-wall-strut"
    sensor_wall.state.name = "sensor-wall-strut"
    sensor_wall.state.layer = layer
    sensor_wall.elevation = 1
    sensor_wall.state.blueprint = Buildings.WALLS.value
    sensor_wall.properties = replace(sensor_wall.properties, mass=-1)
    sensor_wall.state.position = Position(6200, 6000)

    # 4. Walkable floor at E = 2 -> excluded from E = 1, included in E = 2
    upper_floor = mock_asset(AssetCategories.CRAFTS.value, AssetInstances.STRUTS.value)
    upper_floor.taxonomy.name = "upper-floor-strut"
    upper_floor.state.name = "upper-floor-strut"
    upper_floor.state.layer = layer
    upper_floor.elevation = 2
    upper_floor.state.blueprint = Buildings.FLOORS.value
    upper_floor.state.position = Position(6300, 6000)

    mock_board.add([floor, wall, sensor_wall, upper_floor])

    tier_1 = mock_field_cache.support(mock_board, layer, 1)
    tier_2 = mock_field_cache.support(mock_board, layer, 2)

    floor_aabb = (6000, 6000, int(floor.dimensions.w), int(floor.dimensions.l))
    wall_aabb = (6100, 6000, int(wall.dimensions.w), int(wall.dimensions.l))
    sensor_aabb = (6200, 6000, int(sensor_wall.dimensions.w), int(sensor_wall.dimensions.l))
    upper_aabb = (6300, 6000, int(upper_floor.dimensions.w), int(upper_floor.dimensions.l))

    assert not mock_material_index.is_obstacle(Buildings.FLOORS.value)
    assert mock_material_index.is_obstacle(Buildings.WALLS.value)
    assert floor_aabb in tier_1
    assert wall_aabb not in tier_1
    assert sensor_aabb in tier_1
    assert upper_aabb not in tier_1
    assert upper_aabb in tier_2


@pytest.mark.workflow_gravity
def test_field_cache_support_elevated_environ_bridges_stairs_and_tiers(
    mock_board,
    mock_asset,
    mock_field_cache,
):
    """
    Verifies support() and support_tiers() aggregate elevated Environ tiles,
    Bridges, and multi-tier Stairs footprints while returning [] for E <= 0.
    """
    layer = mock_board.player().state.layer

    tile = mock_asset(AssetCategories.TILES.value, AssetInstances.ENVIRON.value)
    tile.taxonomy.name = "elevated-support-tile"
    tile.state.name = "elevated-support-tile"
    tile.state.layer = layer
    tile.elevation = 1
    tile.state.position = Position(6500, 6500)
    tile.state.multiple = Multiple(3, 2)

    bridge = mock_asset(AssetCategories.CRAFTS.value, AssetInstances.BRIDGES.value)
    bridge.taxonomy.name = "elevated-support-bridge"
    bridge.state.name = "elevated-support-bridge"
    bridge.state.layer = layer
    bridge.elevation = 1
    bridge.state.position = Position(6700, 6500)

    stairs = mock_asset(AssetCategories.CRAFTS.value, AssetInstances.STAIRS.value)
    stairs.taxonomy.name = "elevated-support-stairs"
    stairs.state.name = "elevated-support-stairs"
    stairs.state.layer = layer
    stairs.elevation = 0
    stairs.state.delta = 2
    stairs.state.position = Position(6900, 6500)

    mock_board.add([tile, bridge, stairs])

    assert mock_field_cache.support(mock_board, layer, 0) == []
    assert mock_field_cache.support(mock_board, layer, -1) == []

    support_map = mock_field_cache.support_tiers(mock_board, layer, 2)
    tier_3 = mock_field_cache.support(mock_board, layer, 3)

    tile_aabb = (
        6500,
        6500,
        int(tile.state.multiple.nx * tile.dimensions.w),
        int(tile.state.multiple.ny * tile.dimensions.l),
    )
    bridge_aabb = (6700, 6500, int(bridge.dimensions.w), int(bridge.dimensions.l))
    stairs_aabb = (6900, 6500, int(stairs.dimensions.w), int(stairs.dimensions.l))

    assert 1 in support_map and 2 in support_map
    assert tile_aabb in support_map[1]
    assert bridge_aabb in support_map[1]
    assert stairs_aabb in support_map[1]
    assert stairs_aabb in support_map[2]
    assert stairs_aabb not in tier_3