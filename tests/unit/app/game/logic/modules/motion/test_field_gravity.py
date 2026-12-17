"""
@domain.test
@test.unit
@app.module
@physics.fields
@workflow.gravity

# Ontology: Tests - tests.unit.app.game.logic.test_gravity

Unit tests for Phase 07.03 trigonometric gravity, multi-tier step-down, and stair tread support.
"""
# External Libraries
import pytest

# Application Libraries
import app.static.settings as settings
from app.game.board import Board
from app.game.logic.modules.motion import fields
from app.static.semantics import (
    AssetCategories,
    AssetInstances,
    Buildings,
    Directions,
    Mechanics,
)

# Cython Libraries
from libs.core.models import (
    Dimensions,
    Hitbox,
    Position,
    Velocity,
)


# ---------------------------------------------------------------------------

pytestmark = [
    pytest.mark.app_mechanic,
    pytest.mark.physics_motion,
    pytest.mark.workflow_gravity
]

# ---------------------------------------------------------------------------

def test_gravity_stairs_ascent_tread_support(
    mock_mechanic,
    mock_board,
    mock_bus,
    mock_payload,
):
    """
    Verifies an entity ascending Stairs from E = 0 -> 1 remains supported by the
    full stair tread bounding box after CollisionMechanics._traverse_stairs promotes
    its elevation to E = 1.
    """
    payload = mock_payload()
    collision = mock_mechanic(Mechanics.COLLISION.value)
    motion = mock_mechanic(Mechanics.MOTION.value)
    player = mock_board.player()
    stairs = mock_board.instances(AssetInstances.STAIRS.value)[0]

    stairs.elevation = 0
    stairs.state.delta = 1
    stairs.state.blueprint = Directions.UP.value
    stairs.state.position = Position(500, 500)

    # Position player on the stair tread moving North (vy < 0, tread_progress <= 0.85)
    player.elevation = 0
    player.state.position = Position(
        stairs.state.position.x,
        stairs.state.position.y - player.dimensions.l + int(stairs.dimensions.l * 0.5),
    )
    player.state.velocity = Velocity(0.0, -20.0)
    player.state.mutators.triggers.falling = False

    # 1. CollisionMechanics promotes player elevation 0 -> 1 on the stair tread
    collision.update(mock_board, 0.016, mock_bus, payload)
    assert player.elevation == 1

    # 2. MotionMechanics evaluates gravity support at E = 1; stair tread prevents freefall
    motion.update(mock_board, 0.016, mock_bus, payload)
    assert player.elevation == 1
    assert player.state.mutators.triggers.falling is False
    
def test_gravity_single_tier_freefall_drop_distance(
    mock_mechanic,
    mock_board,
    mock_bus,
    mock_payload,
):
    """
    Verifies an unsupported entity at E = 1 enters freefall and descends exactly
    TIER_DROP_DISTANCE (int(32 * tan(60 deg)) = 55 px) before landing at E = 0.
    """
    payload = mock_payload()
    motion = mock_mechanic(Mechanics.MOTION.value)
    player = mock_board.player()

    initial_x = 300
    initial_y = 100
    player.elevation = 1
    player.state.position = Position(initial_x, initial_y)
    player.state.velocity = Velocity(0.0, 0.0)
    player.state.mutators.triggers.falling = False
    player.state.mutators.parameters.descension = 0.0

    # Tick 1 triggers freefall
    motion.update(mock_board, 0.016, mock_bus, payload)
    assert player.state.mutators.triggers.falling is True
    assert player.state.velocity.vy > 0.0

    # Step until landing
    for _ in range(120):
        if not player.state.mutators.triggers.falling:
            break
        motion.update(mock_board, 0.016, mock_bus, payload)

    assert settings.TIER_DROP_DISTANCE == 55
    assert player.state.mutators.triggers.falling is False
    assert player.elevation == 0
    assert player.state.mutators.parameters.descension == 0.0
    assert player.state.velocity.vy == 0.0
    assert player.state.position.y == initial_y + settings.TIER_DROP_DISTANCE


def test_gravity_multi_tier_intermediate_landing(
    mock_mechanic,
    mock_board,
    mock_bus,
    mock_payload,
):
    """
    Verifies an entity stepping off an E = 2 ledge onto an underlying E = 1 substrate
    transitions E: 2 -> 1 after TIER_DROP_DISTANCE pixels and lands at E = 1 without
    dropping to E = 0.
    """
    payload = mock_payload()
    motion = mock_mechanic(Mechanics.MOTION.value)
    player = mock_board.player()
    strut = mock_board.instances(AssetInstances.STRUTS.value)[0]

    initial_x = 300
    initial_y = 100
    hb = player.hitboxes[0]

    # Configure a walkable floor strut at E = 1 aligned with the player's landing hitbox
    strut.elevation = 1
    strut.state.blueprint = Buildings.FLOORS.value
    strut.state.position = Position(
        initial_x + hb.position.x,
        initial_y + settings.TIER_DROP_DISTANCE + hb.position.y,
    )

    # Deploy player at E = 2 above the E = 1 floor (unsupported at E = 2)
    player.elevation = 2
    player.state.position = Position(initial_x, initial_y)
    player.state.velocity = Velocity(0.0, 0.0)
    player.state.mutators.triggers.falling = False
    player.state.mutators.parameters.descension = 0.0

    for _ in range(120):
        motion.update(mock_board, 0.016, mock_bus, payload)
        if not player.state.mutators.triggers.falling:
            break

    assert player.state.mutators.triggers.falling is False
    assert player.elevation == 1
    assert player.state.velocity.vy == 0.0
    assert player.state.position.y == initial_y + settings.TIER_DROP_DISTANCE


def test_gravity_multi_tier_continuous_freefall_to_ground(
    mock_mechanic,
    mock_board,
    mock_bus,
    mock_payload,
):
    """
    Verifies an entity stepping off an E = 2 ledge with no E = 1 substrate below
    falls continuously through E = 1 and lands at E = 0 after 2 * TIER_DROP_DISTANCE (110 px).
    """
    payload = mock_payload()
    motion = mock_mechanic(Mechanics.MOTION.value)
    player = mock_board.player()

    initial_x = 300
    initial_y = 100
    player.elevation = 2
    player.state.position = Position(initial_x, initial_y)
    player.state.velocity = Velocity(0.0, 0.0)
    player.state.mutators.triggers.falling = False
    player.state.mutators.parameters.descension = 0.0

    observed_intermediate_tier_falling = False
    for _ in range(240):
        motion.update(mock_board, 0.016, mock_bus, payload)
        if player.elevation == 1 and player.state.mutators.triggers.falling:
            observed_intermediate_tier_falling = True
        if not player.state.mutators.triggers.falling:
            break

    assert observed_intermediate_tier_falling is True
    assert player.state.mutators.triggers.falling is False
    assert player.elevation == 0
    assert player.state.velocity.vy == 0.0
    assert player.state.position.y == initial_y + (2 * settings.TIER_DROP_DISTANCE)


def test_gravity_freefall_suppresses_locomotion_and_collisions(
    mock_mechanic,
    mock_board,
    mock_bus,
    mock_payload,
):
    """
    Verifies voluntary directional input and Phase 2 solid collisions are suppressed
    while an entity is airborne (falling == True).
    """
    motion = mock_mechanic(Mechanics.MOTION.value)
    collision = mock_mechanic(Mechanics.COLLISION.value)
    player = mock_board.player()
    crate = mock_board.instances(AssetInstances.CRATES.value)[0]

    player.elevation = 1
    player.state.position = Position(300, 100)
    player.state.velocity = Velocity(0.0, 0.0)
    player.state.mutators.triggers.falling = False

    # Place crate at the exact same coordinate on E = 1
    crate.elevation = 1
    crate.state.position = Position(300, 100)
    crate.state.velocity = Velocity(0.0, 0.0)
    crate.state.mutators.triggers.falling = True

    # Tick 1: Enter freefall with no input
    motion.update(mock_board, 0.016, mock_bus, mock_payload())
    assert player.state.mutators.triggers.falling is True

    # Tick 2: Provide horizontal input ("right") while already airborne
    motion.update(mock_board, 0.016, mock_bus, mock_payload(goals=["right"]))
    collision.update(mock_board, 0.016, mock_bus, mock_payload(goals=["right"]))

    assert player.state.mutators.triggers.falling is True
    assert player.state.velocity.vx == 0.0
    assert player.state.position.x == 300


def test_gravity_freefall_preserves_horizontal_momentum_and_suppresses_air_control(
    mock_mechanic,
    mock_board,
    mock_bus,
    mock_payload,
):
    """
    Verifies initial horizontal momentum (vx) is preserved in a parabolic arc during
    freefall while mid-air directional input changes and Phase 2 collisions are suppressed.
    """
    motion = mock_mechanic(Mechanics.MOTION.value)
    collision = mock_mechanic(Mechanics.COLLISION.value)
    player = mock_board.player()
    crate = mock_board.instances(AssetInstances.CRATES.value)[0]

    player.elevation = 1
    player.state.position = Position(300, 100)
    player.state.velocity = Velocity(50.0, 0.0)
    player.state.mutators.triggers.falling = True

    # Place crate overlapping player on E = 1
    crate.elevation = 1
    crate.state.position = Position(300, 100)
    crate.state.velocity = Velocity(0.0, 0.0)
    crate.state.mutators.triggers.falling = True

    # Attempt to steer "left" mid-air while player is already falling with vx = 50.0
    air_payload = mock_payload(goals=["left"])
    motion.update(mock_board, 0.016, mock_bus, air_payload)
    collision.update(mock_board, 0.016, mock_bus, air_payload)

    assert player.state.mutators.triggers.falling is True
    assert player.state.velocity.vx == 50.0
    assert player.state.position.x >= 300

def test_gravity_bridge_supports_elevated_entity(
    mock_mechanic,
    mock_board,
    mock_bus,
    mock_payload,
):
    """
    Verifies a Bridge deployed at elevation E = 1 supports an entity at E = 1
    without triggering freefall.
    """
    payload = mock_payload()
    motion = mock_mechanic(Mechanics.MOTION.value)
    player = mock_board.player()
    bridge = mock_board.instances(AssetInstances.BRIDGES.value)[0]
    hb = player.hitboxes[0]

    bridge.elevation = 1
    bridge.state.position = Position(300, 100)

    player.elevation = 1
    player.state.mutators.triggers.falling = False
    player.state.position = Position(
        bridge.state.position.x - hb.position.x,
        bridge.state.position.y - hb.position.y,
    )
    player.state.velocity = Velocity(0.0, 0.0)

    motion.update(mock_board, 0.016, mock_bus, payload)

    assert player.elevation == 1
    assert player.state.mutators.triggers.falling is False


def test_gravity_freefall_onset_clamps_upward_velocity(
    mock_mechanic,
    mock_board,
    mock_bus,
    mock_payload,
):
    """
    Verifies stepping off an elevated ledge with negative vertical velocity clamps
    vy >= 0 before applying gravitational acceleration.
    """
    payload = mock_payload()
    motion = mock_mechanic(Mechanics.MOTION.value)
    player = mock_board.player()
    delta = 0.016

    player.elevation = 1
    player.state.position = Position(300, 100)
    player.state.velocity = Velocity(0.0, -50.0)
    player.state.mutators.triggers.falling = False
    player.state.mutators.parameters.descension = 0.0

    motion.update(mock_board, delta, mock_bus, payload)

    expected_vy = min(settings.TERMINAL_VELOCITY, settings.GRAVITY_ACCELERATION * delta)
    assert player.state.mutators.triggers.falling is True
    assert pytest.approx(player.state.velocity.vy, rel=1e-5) == expected_vy


def test_gravity_freefall_clamps_to_terminal_velocity(
    mock_mechanic,
    mock_board,
    mock_bus,
    mock_payload,
):
    """
    Verifies vertical freefall speed never exceeds settings.TERMINAL_VELOCITY.
    """
    payload = mock_payload()
    motion = mock_mechanic(Mechanics.MOTION.value)
    player = mock_board.player()

    player.elevation = 2
    player.state.position = Position(300, 100)
    player.state.velocity = Velocity(0.0, float(settings.TERMINAL_VELOCITY))
    player.state.mutators.triggers.falling = True
    player.state.mutators.parameters.descension = 0.0

    motion.update(mock_board, 0.001, mock_bus, payload)

    assert player.state.velocity.vy == settings.TERMINAL_VELOCITY


def test_gravity_ground_tier_clears_stale_falling_state(
    mock_mechanic,
    mock_board,
    mock_bus,
    mock_payload,
):
    """
    Verifies an entity at elevation <= 0 with triggers.falling == True recovers cleanly
    to elevation = 0, falling = False, and descension = 0.0.
    """
    payload = mock_payload()
    motion = mock_mechanic(Mechanics.MOTION.value)
    player = mock_board.player()

    player.elevation = 0
    player.state.position = Position(300, 100)
    player.state.mutators.triggers.falling = True
    player.state.mutators.parameters.descension = 25.0

    motion.update(mock_board, 0.016, mock_bus, payload)

    assert player.elevation == 0
    assert player.state.mutators.triggers.falling is False
    assert player.state.mutators.parameters.descension == 0.0

@pytest.mark.physics_fields
def test_fields_support_aabb_cache_invalidates_on_strut_add_and_remove(
    mock_board,
    mock_asset,
    mock_field_cache,
):
    """
    Verifies FieldCache elevated support AABBs invalidate when walkable floor
    Struts are added to or removed from the Board.
    """
    player = mock_board.player()
    layer = player.state.layer
    hb = player.hitboxes[0]

    # 1. No elevated support at isolated (5000, 5000) -> enters freefall (warms cache)
    player.elevation = 1
    player.state.position = Position(5000, 5000)
    player.state.velocity = Velocity(0.0, 0.0)
    player.state.mutators.triggers.falling = False
    player.state.mutators.parameters.descension = 0.0

    fields.update([player], mock_board, 0.016, mock_field_cache)
    assert player.state.mutators.triggers.falling is True

    # 2. Add a walkable floor strut at E = 1 -> invalidates static_version & supports player
    floor = mock_asset(AssetCategories.CRAFTS.value, AssetInstances.STRUTS.value)
    floor.taxonomy.name = "cached-floor-strut"
    floor.state.name = "cached-floor-strut"
    floor.state.layer = layer
    floor.elevation = 1
    floor.state.blueprint = Buildings.FLOORS.value
    floor.state.position = Position(5000 + hb.position.x, 5000 + hb.position.y)
    mock_board.add([floor])

    player.elevation = 1
    player.state.position = Position(5000, 5000)
    player.state.velocity = Velocity(0.0, 0.0)
    player.state.mutators.triggers.falling = False
    player.state.mutators.parameters.descension = 0.0

    fields.update([player], mock_board, 0.016, mock_field_cache)
    assert player.state.mutators.triggers.falling is False

    # 3. Remove floor strut -> cache rebuilds and player falls again
    mock_board.remove([floor])
    fields.update([player], mock_board, 0.016, mock_field_cache)
    assert player.state.mutators.triggers.falling is True


@pytest.mark.physics_fields
@pytest.mark.workflow_fluids
def test_fields_bridge_and_fluid_bundles_invalidate_on_static_changes(
    mock_board,
    mock_asset,
    mock_field_cache,
):
    """
    Verifies FieldCache Bridge and Fluid sensor bundles invalidate across
    add/remove mutations while splash spawning preserves static_version.
    """
    player = mock_board.player()
    layer = player.state.layer
    hb = player.hitboxes[0]

    # Add isolated fluid at (5000, 5000)
    fluid = mock_asset(AssetCategories.EFFECTS.value, AssetInstances.FLUIDS.value)
    fluid.taxonomy.name = "cached-field-fluid"
    fluid.state.name = "cached-field-fluid"
    fluid.state.layer = layer
    fluid.elevation = 0
    fluid.state.source = Directions.RIGHT.value
    fluid.state.flow = 2
    fluid.state.position = Position(5000, 5000)
    fluid.state.hitboxes = [Hitbox(Position(0, 0), Dimensions(128, 128))]
    mock_board.add([fluid])

    version_before_splash = mock_board.static_version(layer)

    # 1. Without a bridge, player submerges and gains rightward fluid current
    player.elevation = 0
    player.state.mutators.triggers.falling = False
    player.state.mutators.triggers.submerged = False
    player.state.position = Position(5000 - hb.position.x + 16, 5000 - hb.position.y + 16)
    player.state.velocity = Velocity(0.0, 0.0)

    fields.update([player], mock_board, 0.016, mock_field_cache)
    assert player.state.mutators.triggers.submerged is True
    assert player.state.velocity.vx == fluid.state.flow * settings.BASE_FLOW_SPEED
    # Spawning passive splash effect does not churn static_version
    assert mock_board.static_version(layer) == version_before_splash

    # 2. Add bridge over fluid -> invalidates bridge bundle and suppresses submersion
    bridge = mock_asset(AssetCategories.CRAFTS.value, AssetInstances.BRIDGES.value)
    bridge.taxonomy.name = "cached-field-bridge"
    bridge.state.name = "cached-field-bridge"
    bridge.state.layer = layer
    bridge.elevation = 0
    bridge.state.position = Position(5000, 5000)
    mock_board.add([bridge])

    player.state.velocity = Velocity(0.0, 0.0)
    fields.update([player], mock_board, 0.016, mock_field_cache)
    assert player.state.mutators.triggers.submerged is False
    assert player.state.velocity.vx == 0.0

    # 3. Remove bridge -> rebuilds empty bridge bundle and restores fluid immersion
    mock_board.remove([bridge])
    fields.update([player], mock_board, 0.016, mock_field_cache)
    assert player.state.mutators.triggers.submerged is True
    assert player.state.velocity.vx == fluid.state.flow * settings.BASE_FLOW_SPEED


@pytest.mark.physics_fields
@pytest.mark.workflow_fluids
def test_fields_board_switch_resets_sensor_cache(
    mock_board,
    mock_configurations_schema,
    mock_equipment,
    mock_asset,
    mock_field_cache,
):
    """
    Verifies switching Board instances resets the FieldCache so fluids cached
    from Board A do not submerge entities on Board B.
    """
    player_a = mock_board.player()
    layer = player_a.state.layer
    hb = player_a.hitboxes[0]

    fluid = mock_asset(AssetCategories.EFFECTS.value, AssetInstances.FLUIDS.value)
    fluid.taxonomy.name = "board-a-fluid"
    fluid.state.name = "board-a-fluid"
    fluid.state.layer = layer
    fluid.elevation = 0
    fluid.state.source = Directions.RIGHT.value
    fluid.state.flow = 2
    fluid.state.position = Position(5000, 5000)
    fluid.state.hitboxes = [Hitbox(Position(0, 0), Dimensions(128, 128))]
    mock_board.add([fluid])

    player_a.elevation = 0
    player_a.state.mutators.triggers.falling = False
    player_a.state.mutators.triggers.submerged = False
    player_a.state.position = Position(5000 - hb.position.x + 16, 5000 - hb.position.y + 16)
    player_a.state.velocity = Velocity(0.0, 0.0)

    # Warm FieldCache on Board A
    fields.update([player_a], mock_board, 0.016, mock_field_cache)
    assert player_a.state.mutators.triggers.submerged is True

    # Build a clean Board B with no fluids at (5000, 5000)
    player_b = mock_asset(AssetCategories.SHEETS.value, AssetInstances.PLAYERS.value)
    player_b.taxonomy.name = "board-b-player"
    player_b.state.name = "board-b-player"
    player_b.state.layer = layer
    player_b.elevation = 0
    player_b.state.mutators.triggers.falling = False
    player_b.state.mutators.triggers.submerged = False
    player_b.state.position = Position(5000 - hb.position.x + 16, 5000 - hb.position.y + 16)
    player_b.state.velocity = Velocity(0.0, 0.0)

    board_b = Board(
        assets=[player_b],
        configurations=mock_configurations_schema,
        equipment=mock_equipment,
    )

    fields.update([player_b], board_b, 0.016, mock_field_cache)
    assert player_b.state.mutators.triggers.submerged is False
    assert player_b.state.velocity.vx == 0.0