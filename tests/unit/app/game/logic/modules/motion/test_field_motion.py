"""
@domain.test
@test.unit
@app.module
@physics.fields
@workflow.fluids

# Ontology: Tests - tests.unit.app.game.logic.modules.motion.test_field_motion

Unit tests for environmental field resolution passes in motion.fields.
"""
# External Libraries
import pytest

# Application Libraries
import app.static.settings as settings
from app.game.logic.modules.motion import fields
from app.game.logic.modules.motion.cache import SHORELINE_NORMALS
from app.game.logic.relations import TerrainIndex
from app.services.generators.game import Cartographer
from app.static.semantics import (
    AssetCategories,
    AssetInstances,
    Directions,
)

# Cython Libraries
from libs.core.models import (
    Dimensions,
    Hitbox,
    Position,
    Velocity,
    Multiple
)

# -----------------------------------------------------

pytestmark = [
    pytest.mark.app_module,
    pytest.mark.physics_fields,
    pytest.mark.workflow_fluids,
]

# -----------------------------------------------------


def test_raft_passively_drifts_in_fluid(make_board, mock_asset, mock_field_cache):
    tile = mock_asset(
        AssetCategories.TILES.value,
        AssetInstances.ENVIRON.value,
        layer="0",
        position=Position(0, 0),
        multiple=Multiple(10, 10),
    )
    fluid = mock_asset(
        AssetCategories.EFFECTS.value,
        AssetInstances.FLUIDS.value,
        layer="0",
        position=Position(64, 0),
        source=Directions.DOWN.value,
        flow=2,
    )
    raft = mock_asset(
        AssetCategories.OBJECTS.value,
        AssetInstances.RAFTS.value,
        layer="0",
        position=Position(64, 64),
    )
    board = make_board([tile, fluid, raft], propagate=True)

    fields.update([raft], board, 0.016, mock_field_cache)

    assert raft.state.velocity.vx == 0.0
    assert raft.state.velocity.vy == fluid.state.flow * settings.BASE_FLOW_SPEED


def test_raft_halts_when_outside_fluid(mock_board, mock_field_cache):
    """
    Verify raft halts to zero velocity when not intersecting any fluid.
    """
    raft = mock_board.instances(AssetInstances.RAFTS.value)[0]
    raft.state.position = Position(x=300, y=300)
    raft.state.velocity = Velocity(vx=10.0, vy=10.0)

    fields.update([raft], mock_board, 0.016, mock_field_cache)

    assert raft.state.velocity.vx == 0.0
    assert raft.state.velocity.vy == 0.0


def test_raft_halts_when_layer_has_no_fluids(mock_board, mock_field_cache):
    """
    Verify raft velocity resets to zero when all layer fluids are removed.
    """
    fluids = list(mock_board.instances(AssetInstances.FLUIDS.value))
    mock_board.remove(fluids)

    raft = mock_board.instances(AssetInstances.RAFTS.value)[0]
    raft.state.velocity = Velocity(vx=15.0, vy=25.0)

    fields.update([raft], mock_board, 0.016, mock_field_cache)

    assert raft.state.velocity.vx == 0.0
    assert raft.state.velocity.vy == 0.0


def test_surface_interception_passenger_on_raft(mock_board, mock_field_cache):
    """
    Verify passenger on a raft inherits raft drift and suppresses submersion.
    """
    raft = mock_board.instances(AssetInstances.RAFTS.value)[0]
    fluid = mock_board.instances(AssetInstances.FLUIDS.value)[0]

    fluid.state.length = 100
    fluid.state.hitboxes = [Hitbox(Position(0, 0), Dimensions(32, 100))]

    raft.state.position = Position(x=70, y=50)
    rhb = raft.hitboxes[0]

    player = mock_board.player()
    phb = player.hitboxes[0]
    player.state.position = Position(
        x=raft.state.position.x + rhb.position.x - phb.position.x,
        y=raft.state.position.y + rhb.position.y - phb.position.y,
    )
    player.state.velocity = Velocity(vx=5.0, vy=0.0)
    player.state.mutators.triggers.submerged = True

    expected_vy = fluid.state.flow * settings.BASE_FLOW_SPEED
    fields.update([raft, player], mock_board, 0.016, mock_field_cache)

    assert player.state.velocity.vx == 5.0
    assert player.state.velocity.vy == expected_vy
    assert player.state.mutators.triggers.submerged is False


def test_direct_immersion_in_fluid_adds_velocity_and_spawns_splash(
    mock_board,
    mock_field_cache,
):
    """
    Verify un-rafted entity entering fluid acquires current velocity,
    sets submerged=True, and generates a splash asset on the board layer.
    """
    Cartographer.purge("0", mock_board)

    fluid = mock_board.instances(AssetInstances.FLUIDS.value)[0]
    fluid.state.length = 150
    fluid.state.hitboxes = [Hitbox(Position(0, 0), Dimensions(32, 150))]

    player = mock_board.player()
    phb = player.hitboxes[0]
    player.state.position = Position(
        x=fluid.state.position.x - phb.position.x + 8,
        y=50,
    )
    voluntary_vy = 10.0
    player.state.velocity = Velocity(vx=0.0, vy=voluntary_vy)
    player.state.mutators.triggers.submerged = False

    initial_passives = len(mock_board.instances(AssetInstances.PASSIVE.value, "0"))
    expected_vy = voluntary_vy + (fluid.state.flow * settings.BASE_FLOW_SPEED)

    fields.update([player], mock_board, 0.016, mock_field_cache)

    assert player.state.velocity.vx == 0.0
    assert player.state.velocity.vy == expected_vy
    assert player.state.mutators.triggers.submerged is True

    passives = mock_board.instances(AssetInstances.PASSIVE.value, "0")
    assert len(passives) == initial_passives + 1
    assert passives[-1].state.position.x == player.state.position.x
    assert passives[-1].state.position.y == player.state.position.y + (player.dimensions.l // 2)


def test_entity_leaving_fluid_clears_submersion(mock_board, mock_field_cache):
    """
    Verify entity leaving fluid corridor clears submerged trigger.
    """
    player = mock_board.player()
    player.state.position = Position(x=300, y=300)
    player.state.velocity = Velocity(vx=0.0, vy=0.0)
    player.state.mutators.triggers.submerged = True

    fields.update([player], mock_board, 0.016, mock_field_cache)

    assert player.state.mutators.triggers.submerged is False


def test_lateral_fluid_flow_left(mock_board, mock_field_cache):
    """
    Verify lateral leftward fluid flow correctly imparts negative X velocity.
    """
    Cartographer.purge("0", mock_board)

    fluid = mock_board.instances(AssetInstances.FLUIDS.value)[0]
    fluid.state.position = Position(x=250, y=100)
    fluid.state.source = Directions.LEFT.value
    fluid.state.flow = 1
    fluid.state.length = 150
    fluid.state.hitboxes = [Hitbox(Position(-150, 0), Dimensions(150, 32))]

    player = mock_board.player()
    phb = player.hitboxes[0]
    player.state.position = Position(
        x=150 - phb.position.x,
        y=108 - phb.position.y,
    )
    player.state.velocity = Velocity(vx=0.0, vy=0.0)
    player.state.mutators.triggers.submerged = False

    expected_vx = -(fluid.state.flow * settings.BASE_FLOW_SPEED)
    fields.update([player], mock_board, 0.016, mock_field_cache)

    assert player.state.velocity.vx == expected_vx
    assert player.state.velocity.vy == 0.0
    assert player.state.mutators.triggers.submerged is True


def test_projectiles_bypass_field_forces(mock_board, mock_asset, mock_field_cache):
    """
    Verify ballistic projectiles ignore environmental fluid fields.
    """
    projectile = mock_asset(
        AssetCategories.CURSORS.value,
        AssetInstances.PROJECTILES.value,
    )
    fluid = mock_board.instances(AssetInstances.FLUIDS.value)[0]
    fluid.state.length = 100
    fluid.state.hitboxes = [Hitbox(Position(0, 0), Dimensions(32, 100))]

    mock_board.add([projectile])
    init_vx = projectile.state.velocity.vx
    init_vy = projectile.state.velocity.vy

    fields.update([projectile], mock_board, 0.016, mock_field_cache)

    assert projectile.state.velocity.vx == init_vx
    assert projectile.state.velocity.vy == init_vy


def test_fields_shoreline_entry_nudge_and_submerge(mock_board, mock_field_cache):
    """
    Verify crossing shoreline into water applies orthogonal step-down displacement
    accounting for TerrainIndex.thickness and half asset width, toggles submerged=True,
    and spawns splash particles.
    """
    shoreline = mock_board.shorelines("0")[0]
    other_shores = [s for s in mock_board.shorelines("0") if s is not shoreline]
    mock_board.remove(other_shores)

    shoreline.state.orientation = Directions.LEFT.value
    shoreline.state.position = Position(x=300, y=300)
    shoreline.state.hitboxes = [Hitbox(Position(0, 0), Dimensions(64, 64))]

    player = mock_board.player()
    player.state.position = Position(x=300, y=300)
    player.state.velocity = Velocity(vx=4.0, vy=0.0)
    player.state.mutators.triggers.submerged = False

    initial_passives = len(mock_board.instances(AssetInstances.PASSIVE.value, "0"))

    fields.update([player], mock_board, 0.016, mock_field_cache)

    expected_step = TerrainIndex.thickness(shoreline.properties) + (player.dimensions.w // 2)
    assert player.state.position.x == 300 + expected_step
    assert player.state.position.y == 300
    assert player.state.mutators.triggers.submerged is True

    passives = mock_board.instances(AssetInstances.PASSIVE.value, "0")
    assert len(passives) == initial_passives + 1
    assert passives[-1].state.position.x == 300 + expected_step
    assert passives[-1].state.position.y == 300 + (player.dimensions.l // 2)


def test_surface_interception_bridge_deck_crossings(mock_board, mock_field_cache):
    """
    Verify entities traversing a bridge deck suppress submersion, bypass fluid current
    drift, and do not emit splash particles.
    """
    mock_fluid = mock_board.instances(AssetInstances.FLUIDS.value)[0]
    mock_fluid.state.length = 150
    mock_fluid.state.hitboxes = [Hitbox(Position(0, 0), Dimensions(32, 150))]

    mock_bridge = mock_board.bridges("0")[0]
    mock_bridge.state.position = Position(x=50, y=50)

    player = mock_board.player()
    player.state.position = Position(x=50, y=50)
    player.state.velocity = Velocity(vx=4.0, vy=0.0)
    player.state.mutators.triggers.submerged = True

    initial_passives = len(mock_board.instances(AssetInstances.PASSIVE.value, "0"))

    fields.update([player], mock_board, 0.016, mock_field_cache)

    assert player.state.velocity.vx == 4.0
    assert player.state.velocity.vy == 0.0
    assert player.state.mutators.triggers.submerged is False
    assert len(mock_board.instances(AssetInstances.PASSIVE.value, "0")) == initial_passives


def test_surface_interception_bridge_preempts_shoreline(mock_board, mock_field_cache):
    """
    Verify bridge deck surface interception evaluates before shoreline edge crossing,
    suppressing orthogonal drop nudges and splash triggers.
    """
    bridge = mock_board.bridges("0")[0]
    bridge.state.position = Position(x=300, y=300)

    shoreline = mock_board.shorelines("0")[0]
    shoreline.state.orientation = Directions.LEFT.value
    shoreline.state.position = Position(x=300, y=300)
    shoreline.state.hitboxes = [Hitbox(Position(0, 0), Dimensions(64, 64))]

    player = mock_board.player()
    player.state.position = Position(x=300, y=300)
    player.state.velocity = Velocity(vx=4.0, vy=0.0)
    player.state.mutators.triggers.submerged = False

    fields.update([player], mock_board, 0.016, mock_field_cache)

    assert player.state.position.x == 300
    assert player.state.position.y == 300
    assert player.state.mutators.triggers.submerged is False


@pytest.mark.parametrize(
    "orientation,vx,vy",
    [
        (Directions.LEFT.value, 4.0, 0.0),
        (Directions.RIGHT.value, -4.0, 0.0),
        (Directions.UP.value, 0.0, 4.0),
        (Directions.DOWN.value, 0.0, -4.0),
    ],
)
def test_fields_shoreline_entry_nudge_cardinal_axes(
    mock_board,
    mock_field_cache,
    orientation,
    vx,
    vy,
):
    """
    Verify orthogonal displacement applies TerrainIndex.thickness + half-dimension
    across all cardinal entry normals (w // 2 for horizontal, l // 2 for vertical).
    """
    init_x, init_y = 300, 300
    shoreline = mock_board.shorelines("0")[0]
    other_shores = [s for s in mock_board.shorelines("0") if s is not shoreline]
    mock_board.remove(other_shores)

    shoreline.state.orientation = orientation
    shoreline.state.position = Position(x=init_x, y=init_y)
    shoreline.state.hitboxes = [Hitbox(Position(0, 0), Dimensions(64, 64))]

    player = mock_board.player()
    player.state.position = Position(x=init_x, y=init_y)
    player.state.velocity = Velocity(vx=vx, vy=vy)
    player.state.mutators.triggers.submerged = False

    nx, ny = SHORELINE_NORMALS[orientation]
    thickness = TerrainIndex.thickness(shoreline.properties)
    expected_x = init_x + int(nx * (thickness + (player.dimensions.w // 2)))
    expected_y = init_y + int(ny * (thickness + (player.dimensions.l // 2)))

    fields.update([player], mock_board, 0.016, mock_field_cache)

    assert player.state.position.x == expected_x
    assert player.state.position.y == expected_y
    assert player.state.mutators.triggers.submerged is True


def test_fields_bipartite_heterogeneous_resolution(mock_board, mock_field_cache):
    """
    Verify fields.update resolves multiple entities across bridges, rafts,
    and direct fluid immersion in a single frame update.
    """
    Cartographer.purge("0", mock_board)

    fluid = mock_board.instances(AssetInstances.FLUIDS.value)[0]
    fw = fluid.properties.dimensions.w
    fluid.state.length = 500
    fluid.state.hitboxes = [Hitbox(Position(0, 0), Dimensions(fw, 500))]
    expected_vy = fluid.state.flow * settings.BASE_FLOW_SPEED

    # 1. Bridge deck spans over upstream corridor at (50, 20)
    bridge = mock_board.bridges("0")[0]
    bridge.state.position = Position(x=50, y=20)

    player = mock_board.player()
    player.state.position = Position(x=50, y=20)
    player.state.velocity = Velocity(vx=5.0, vy=0.0)
    player.state.mutators.triggers.submerged = False

    # 2. Raft floats downstream at (70, 250), well clear of bridge footprint
    raft = mock_board.instances(AssetInstances.RAFTS.value)[0]
    raft.state.position = Position(x=70, y=250)
    rhb = raft.hitboxes[0]

    sprite = mock_board.instances(AssetInstances.SPRITES.value)[0]
    shb = sprite.hitboxes[0]
    sprite.state.layer = "0"
    sprite.state.position = Position(
        x=raft.state.position.x + rhb.position.x - shb.position.x,
        y=raft.state.position.y + rhb.position.y - shb.position.y,
    )
    sprite.state.velocity = Velocity(vx=0.0, vy=0.0)
    sprite.state.mutators.triggers.submerged = False

    # 3. Crate immersed directly in downstream fluid channel at (70, 400)
    crate = mock_board.instances(AssetInstances.CRATES.value)[0]
    crate.state.position = Position(x=70, y=400)
    crate.state.velocity = Velocity(vx=0.0, vy=0.0)
    crate.state.mutators.triggers.submerged = False

    fields.update([raft, player, crate, sprite], mock_board, 0.016, mock_field_cache)

    assert player.state.velocity.vx == 5.0
    assert player.state.velocity.vy == 0.0
    assert player.state.mutators.triggers.submerged is False

    assert crate.state.velocity.vy == expected_vy
    assert crate.state.mutators.triggers.submerged is True

    assert sprite.state.velocity.vy == expected_vy
    assert sprite.state.mutators.triggers.submerged is False