"""
@domain.test
@test.unit
@app.core
@app.component
@workflow.rendering

# Ontology: Tests - tests.unit.app.game.test_screen

Unit Tests for the Screen class.
"""
# External Libraries
import pytest

# Application Libraries
from app.assets.frames import NoFrame
from app.models.menus import (
    MenuEvent,
    PauseContext
)
from app.game.screen import Screen
from app.models.state import (
    AnimationState,
    AttachmentState,
    CalendarState,
    DoorState,
    PaneState,
)
from app.static.semantics import (
    Actions,
    AssetCategories,
    AssetInstances,
    ChannelTypes,
    Cycles,
    Directions,
    ExpressionsPalette,
    LayerProjections,
    Menus,
    Seasons,
    Substrates,
    SystemPanes,
    Intentions,
)

# Cython Libraries
from libs.core.models import (
    Dimensions,
    Position,
)

# ---------------------------------------------------------------------------

pytestmark = [
    pytest.mark.app_core,
    pytest.mark.app_component,
    pytest.mark.workflow_rendering,
]

# ---------------------------------------------------------------------------


def test_screen_initialization(mock_screen):
    """Test screen canvas initialization and geometry construction mapping."""
    assert mock_screen.screensize.w == 320
    assert mock_screen.screensize.l == 240
    assert mock_screen.boardsize.w == 640
    assert mock_screen.boardsize.l == 480
    assert mock_screen.bg_canvas is not None
    assert mock_screen.fg_canvas is not None


def test_screen_camera_clamping(mock_screen):
    """Test that the camera clamps firmly to the board boundaries."""
    mock_screen.screensize = Dimensions(w=800, l=600)
    mock_screen.boardsize = Dimensions(w=1600, l=1200)

    # Focus near top-left (should clamp to 0,0)
    pos = mock_screen.camera(focus=Position(x=100, y=100), dim=Dimensions(w=32, l=32))
    assert pos.x == 0
    assert pos.y == 0

    # Focus near bottom-right (should clamp to max bounds: board - screen)
    pos = mock_screen.camera(focus=Position(x=1500, y=1100), dim=Dimensions(w=32, l=32))
    assert pos.x == 800  # 1600 - 800
    assert pos.y == 600  # 1200 - 600

    # Focus freely in the middle
    pos = mock_screen.camera(focus=Position(x=800, y=600), dim=Dimensions(w=32, l=32))
    assert pos.x == 416  # 800 + 16 - 400
    assert pos.y == 316  # 600 + 16 - 300


@pytest.mark.asset_frame
def test_frame_keys_generation(mock_board):
    """Ensure keys() methods calculate correctly for core Frame implementations."""
    obstacle = mock_board.instances(AssetInstances.OBSTACLES.value)[0]
    effect = mock_board.instances(AssetInstances.PASSIVE.value)[0]
    pixie = mock_board.instances(AssetInstances.PIXIES.value)[0]
    player = mock_board.player()

    effect.state.animation = AnimationState(
        action=Actions.WALK.value,
        direction=Directions.DOWN.value,
        frame=2,
    )
    pixie.state.animation = AnimationState(
        action=Actions.WALK.value,
        direction=Directions.DOWN.value,
        frame=2,
    )
    player.state.animation = AnimationState(
        action=Actions.THRUST.value,
        direction=Directions.UP.value,
        frame=4,
    )
    player.state.slots.equipment.armor = "leather"
    player.state.slots.equipment.utility = "lantern"
    player.state.slots.equipment.tool = "shovel"
    player.state.slots.equipment.weapon = "spear"
    player.state.slots.equipment.shield = "buckler"

    # 1. NoFrame
    assert NoFrame().keys(obstacle.id, obstacle.state) == [(obstacle.id, 0, 0)]

    # 2. SingleFrame
    assert obstacle.frame.keys(obstacle.id, obstacle.state) == [(obstacle.id, 0, 0)]

    # 3. IterableFrame
    assert effect.frame.keys(effect.id, effect.state) == [(f"{effect.id}-2", 0, 0)]

    # 4. StateFrame
    assert pixie.frame.keys(pixie.id, pixie.state) == [(f"{pixie.id}-walk-down-2", 0, 0)]

    # 5. SpriteFrame (Strict Z-index: Base -> Armor -> Utility -> [Tool | Weapon] -> Shield)
    # ATTACK renders weapon ('spear') and suppresses tool ('shovel') despite shared THRUST action
    player.state.intention = Intentions.ATTACK.value
    assert player.frame.keys(player.id, player.state) == [
        ("player-thrust-up-4", 0, 0),
        ("leather-thrust-up-4", 0, 0),
        ("lantern-thrust-up-4", 0, 0),
        ("spear-thrust-up-4", 0, 0),
        ("buckler-thrust-up-4", 0, 0),
    ]

    # MINE renders tool ('shovel') and suppresses weapon ('spear') despite shared THRUST action
    player.state.intention = Intentions.MINE.value
    assert player.frame.keys(player.id, player.state) == [
        ("player-thrust-up-4", 0, 0),
        ("leather-thrust-up-4", 0, 0),
        ("lantern-thrust-up-4", 0, 0),
        ("shovel-thrust-up-4", 0, 0),
        ("buckler-thrust-up-4", 0, 0),
    ]

    # IDLE suppresses both tool and weapon while retaining persistent gear
    player.state.intention = Intentions.IDLE.value
    assert player.frame.keys(player.id, player.state) == [
        ("player-thrust-up-4", 0, 0),
        ("leather-thrust-up-4", 0, 0),
        ("lantern-thrust-up-4", 0, 0),
        ("buckler-thrust-up-4", 0, 0),
    ]
    
def test_screen_draw_culling_and_sorting(mock_screen, mock_board, mock_render):
    """
    Test that Screen.draw correctly culls out-of-bounds assets and sorts visible
    assets by the 4-key Painter's Algorithm (elevation, substrate, ground_y, priority).
    """
    mock_screen.screensize = Dimensions(w=800, l=600)
    mock_screen.boardsize = Dimensions(w=1600, l=1200)

    crate = mock_board.instances(AssetInstances.CRATES.value)[0]
    obstacle_culled = mock_board.instances(AssetInstances.OBSTACLES.value)[0]
    obstacle_fore = mock_board.instances(AssetInstances.OBSTACLES.value)[1]

    # Asset 1: Inside camera view (cam is 0,0 to 800,600), l=32 -> ground_y=132
    crate.state.elevation = 0
    crate.state.position = Position(x=100, y=100)

    # Asset 2: Outside camera view (culled)
    obstacle_culled.state.elevation = 0
    obstacle_culled.state.position = Position(x=1000, y=1000)

    # Asset 3: Inside view, renders on top of Asset 1 (l=56 -> ground_y=176)
    obstacle_fore.state.elevation = 0
    obstacle_fore.state.position = Position(x=100, y=120)

    assets = [obstacle_fore, obstacle_culled, crate]
    mock_screen.draw(assets, focus=Position(x=0, y=0), dim=Dimensions(w=32, l=32))

    rendered_assets = mock_render.render.call_args[0][2]
    assert len(rendered_assets) == 2

    # crate (y=100) drawn before obstacle_fore (y=120)
    assert rendered_assets[0][5] == 100
    assert rendered_assets[0][6] == 100
    assert rendered_assets[1][5] == 100
    assert rendered_assets[1][6] == 120


def test_screen_camera_centering_sub_viewport(mock_screen):
    """
    Ensure layers smaller than the viewport center correctly using negative camera offsets.
    """
    mock_screen.screensize = Dimensions(w=480, l=480)
    mock_screen.boardsize = Dimensions(w=128, l=192)

    pos = mock_screen.camera(focus=Position(x=64, y=96), dim=Dimensions(w=32, l=32))
    assert pos.x == -176  # -((480 - 128) // 2)
    assert pos.y == -144  # -((480 - 192) // 2)


def test_screen_camera_asymmetric_centering(mock_screen):
    """
    Ensure camera centers axes that are smaller than the viewport while clamping larger axes.
    """
    mock_screen.screensize = Dimensions(w=480, l=480)
    mock_screen.boardsize = Dimensions(w=200, l=1000)

    pos = mock_screen.camera(focus=Position(x=100, y=800), dim=Dimensions(w=32, l=32))
    assert pos.x == -140  # -((480 - 200) // 2)
    assert pos.y == 520   # min(800 + 16 - 240, 1000 - 480)


def test_screen_boardsize_preservation_and_canvas_allocation(mock_screen, mock_render):
    """
    Ensure Screen retains unpadded board dimensions while allocating canvas textures to viewport bounds.
    """
    mock_render.canvas.reset_mock()

    mock_screen.rebake(
        tiles=[],
        boardsize=Dimensions(w=128, l=192),
        calendar=CalendarState(),
        screensize=Dimensions(w=480, l=480),
    )

    assert mock_screen.boardsize.w == 128
    assert mock_screen.boardsize.l == 192
    mock_render.canvas.assert_any_call(480, 480, opaque=True)
    mock_render.canvas.assert_any_call(480, 480)


@pytest.mark.workflow_fluids
def test_screen_draw_submerge_channel_splitting(mock_screen, mock_board, mock_render):
    """
    Test that Screen.draw splits texture passes into upper unmodulated and
    lower aquatic-modulated slices when ChannelTypes.SUBMERGE is active.
    """
    mock_screen.screensize = Dimensions(w=800, l=600)
    mock_screen.boardsize = Dimensions(w=1600, l=1200)

    player = mock_board.player()
    player.state.position = Position(x=100, y=100)
    player.state.slots.equipment.armor = None
    player.state.slots.equipment.weapon = None
    player.state.slots.equipment.shield = None
    player.state.slots.equipment.tool = None
    player.state.slots.equipment.utility = None
    player.state.mutators.triggers.submerged = True

    channels = player.frame.channels(player.id, player.state, player.properties)
    submerge_payload = next(
        payload for c_type, payload in channels if c_type == ChannelTypes.SUBMERGE.value
    )
    split_y, r, g, b, a = submerge_payload
    rem_l = player.dimensions.l - split_y

    mock_screen.draw([player], focus=Position(x=0, y=0), dim=Dimensions(w=32, l=32))

    active_assets = mock_render.render.call_args[0][2]
    assert len(active_assets) == 2

    # Upper slice: normal modulation
    upper = active_assets[0]
    assert upper[4] == split_y
    assert upper[6] == 100
    assert upper[8] == split_y
    assert upper[9:] == (255, 255, 255, 255)

    # Lower slice: aquatic modulation
    lower = active_assets[1]
    assert lower[2] == upper[2] + split_y
    assert lower[4] == rem_l
    assert lower[6] == 100 + split_y
    assert lower[8] == rem_l
    assert lower[9:] == (r, g, b, a)


def test_screen_draw_tint_channel_dispatch(mock_screen, mock_board, mock_render):
    """
    Verify Screen.draw forwards ChannelTypes.TINT payloads (such as Door OUT projections)
    to render.channel.
    """
    doors = mock_board.instances(AssetInstances.DOORS.value)
    if not doors:
        pytest.skip("No Door assets present in testbed.")

    door = doors[0]
    door.state.position = Position(x=64, y=64)
    door.state.projection = LayerProjections.OUT.value

    mock_render.channel.reset_mock()
    mock_screen.draw([door], focus=Position(x=0, y=0), dim=Dimensions(w=32, l=32))

    channels = door.frame.channels(door.id, door.state, door.properties)
    if any(c_type == ChannelTypes.TINT.value for c_type, _ in channels):
        assert mock_render.channel.called


def test_screen_assemble_tint_channel_deduplication_and_culling(mock_screen, mock_board):
    """
    Verify Screen._assemble culls off-screen TINT channel operations and emits
    TINT channel payloads once per asset rather than duplicating per frame key (Bug B034).
    """
    crate = mock_board.instances(AssetInstances.CRATES.value)[0]
    orig_state = crate.state
    orig_keys_fn = crate.frame.keys

    crate.state = DoorState(
        id=crate.id,
        name=crate.name,
        layer="0",
        position=Position(x=2000, y=2000),
        material=orig_state.material,
        outlayer="0",
        out=Position(x=0, y=0),
        projection=LayerProjections.OUT.value,
    )
    base_key = orig_keys_fn(crate.id, crate.state)[0][0]
    crate.frame.keys = lambda _id, _state: [(base_key, 0, 0) for _ in range(3)]

    try:
        # 1. Off-screen asset: both active_assets and active_channels must be culled
        active_assets, active_channels = mock_screen._assemble(
            [crate],
            Position(x=0, y=0),
            Dimensions(w=480, l=480),
        )
        assert active_assets == []
        assert active_channels == []

        # 2. On-screen 3-key asset: 3 active_assets emitted, but only 1 TINT channel
        crate.state.position = Position(x=64, y=64)
        active_assets, active_channels = mock_screen._assemble(
            [crate],
            Position(x=0, y=0),
            Dimensions(w=480, l=480),
        )
        assert len(active_assets) == 3
        assert len(active_channels) == 1
    finally:
        crate.frame.keys = orig_keys_fn
        crate.state = orig_state


def test_screen_sort_elevation_precedence(mock_screen, mock_board):
    """
    Verify Cythonized render sorting enforces primary elevation tier ordering:
    higher elevation assets sort after lower elevation assets regardless of
    lower ground_y values.
    """
    crate = mock_board.instances(AssetInstances.CRATES.value)[0]
    tree = mock_board.instances(AssetInstances.TREES.value)[0]

    # tree: elevation=1, smaller ground_y
    tree_y = 10
    tree.state.elevation = 1
    tree.state.position = Position(x=120, y=tree_y)
    tree.state.anchor = 0
    tree.state.mutators.triggers.submerged = False
    tree.properties.priority = 0

    # crate: elevation=0, strictly larger ground_y than tree
    crate_y = tree_y + tree.dimensions.l + 50
    crate.state.elevation = 0
    crate.state.position = Position(x=10, y=crate_y)
    crate.state.anchor = 0
    crate.state.mutators.triggers.submerged = False
    crate.properties.priority = 0

    bounds = Dimensions(
        w=max(480, tree.state.position.x + tree.dimensions.w + 50),
        l=max(480, crate_y + crate.dimensions.l + 50),
    )

    active_assets, _ = mock_screen._assemble(
        [tree, crate],
        Position(x=0, y=0),
        bounds,
    )

    assert len(active_assets) == 2
    assert (active_assets[0][5], active_assets[0][6]) == (
        crate.state.position.x,
        crate.state.position.y,
    )
    assert (active_assets[1][5], active_assets[1][6]) == (
        tree.state.position.x,
        tree.state.position.y,
    )


def test_screen_sort_ground_perspective_and_anchor(mock_screen, mock_board):
    """
    Verify Cythonized render sorting evaluates tertiary ground perspective
    (y + l + anchor) ahead of quaternary priority, and that anchor shifts
    flip relative draw order.
    """
    crate = mock_board.instances(AssetInstances.CRATES.value)[0]
    tree = mock_board.instances(AssetInstances.TREES.value)[0]

    base_ground_y = max(crate.dimensions.l, tree.dimensions.l) + 50

    crate.state.elevation = 0
    crate.state.position = Position(x=10, y=base_ground_y - crate.dimensions.l - 5)
    crate.state.anchor = 0
    crate.state.mutators.triggers.submerged = False
    crate.properties.priority = 10

    tree.state.elevation = 0
    tree.state.position = Position(x=120, y=base_ground_y - tree.dimensions.l)
    tree.state.anchor = 0
    tree.state.mutators.triggers.submerged = False
    tree.properties.priority = 0

    bounds = Dimensions(
        w=max(480, tree.state.position.x + tree.dimensions.w + 50),
        l=max(480, base_ground_y + 50),
    )

    # 1. Baseline: crate ground_y (base - 5) < tree ground_y (base),
    #    so crate draws first despite higher priority=10.
    active_assets, _ = mock_screen._assemble(
        [tree, crate],
        Position(x=0, y=0),
        bounds,
    )
    assert len(active_assets) == 2
    assert (active_assets[0][5], active_assets[0][6]) == (
        crate.state.position.x,
        crate.state.position.y,
    )
    assert (active_assets[1][5], active_assets[1][6]) == (
        tree.state.position.x,
        tree.state.position.y,
    )

    # 2. Positive anchor shifts crate ground_y past tree (base + 15 > base),
    #    reversing the draw order.
    crate.state.anchor = 20
    active_assets, _ = mock_screen._assemble(
        [crate, tree],
        Position(x=0, y=0),
        bounds,
    )
    assert len(active_assets) == 2
    assert (active_assets[0][5], active_assets[0][6]) == (
        tree.state.position.x,
        tree.state.position.y,
    )
    assert (active_assets[1][5], active_assets[1][6]) == (
        crate.state.position.x,
        crate.state.position.y,
    )


def test_screen_sort_coplanar_priority_tie_breaker(mock_screen, mock_board):
    """
    Verify Cythonized render sorting uses properties.priority to resolve
    tie-breakers between coplanar assets sharing identical elevation,
    substrate, and ground contact baselines.
    """
    crate = mock_board.instances(AssetInstances.CRATES.value)[0]
    tree = mock_board.instances(AssetInstances.TREES.value)[0]

    target_ground_y = max(crate.dimensions.l, tree.dimensions.l) + 50

    crate.state.elevation = 0
    crate.state.position = Position(x=10, y=target_ground_y - crate.dimensions.l)
    crate.state.anchor = 0
    crate.state.mutators.triggers.submerged = False
    crate.properties.priority = 1

    tree.state.elevation = 0
    tree.state.position = Position(x=120, y=target_ground_y - tree.dimensions.l)
    tree.state.anchor = 0
    tree.state.mutators.triggers.submerged = False
    tree.properties.priority = 0

    bounds = Dimensions(
        w=max(480, tree.state.position.x + tree.dimensions.w + 50),
        l=max(480, target_ground_y + 50),
    )

    active_assets, _ = mock_screen._assemble(
        [crate, tree],
        Position(x=0, y=0),
        bounds,
    )

    assert len(active_assets) == 2
    assert (active_assets[0][5], active_assets[0][6]) == (
        tree.state.position.x,
        tree.state.position.y,
    )
    assert (active_assets[1][5], active_assets[1][6]) == (
        crate.state.position.x,
        crate.state.position.y,
    )


def test_screen_sort_substrate_hierarchy(mock_screen, mock_board):
    """
    Verify Cythonized render sorting orders assets by intra-elevation substrate
    plane underneath standard physical entities at the same elevation, while
    excluding pre-rendered Tile assets from dynamic assembly.
    """
    environ_tile = mock_board.instances(AssetInstances.ENVIRON.value)[0]
    fluid = mock_board.instances(AssetInstances.FLUIDS.value)[0]
    bridge = mock_board.instances(AssetInstances.BRIDGES.value)[0]
    crate = mock_board.instances(AssetInstances.CRATES.value)[0]

    assert environ_tile.substrate == Substrates.ENVIRON.value
    assert fluid.substrate == Substrates.FLUIDS.value
    assert bridge.substrate == Substrates.OVERLAYS.value
    assert crate.substrate == Substrates.STANDARD.value

    # Normalize fluid to a single deterministic stream tile
    fluid.state.animation.frame = 0
    fluid.state.source = Directions.DOWN.value
    fluid.state.length = fluid.dimensions.l
    fluid.state.pool = None
    fluid.state.branches = []
    fluid.state._keys.clear()

    # Invert ground_y relative to substrate so substrate strictly governs ordering:
    # crate has smallest ground_y, bridge medium, fluid largest.
    crate_y = 10
    bridge_y = crate_y + crate.dimensions.l + 40
    fluid_y = bridge_y + bridge.dimensions.l + 40

    crate.state.position = Position(x=10, y=crate_y)
    bridge.state.position = Position(x=100, y=bridge_y)
    fluid.state.position = Position(x=200, y=fluid_y)
    environ_tile.state.position = Position(x=300, y=10)

    for asset in (environ_tile, fluid, bridge, crate):
        asset.state.elevation = 0
        asset.state.anchor = 0
        asset.state.mutators.triggers.submerged = False
        asset.properties.priority = 0

    bounds = Dimensions(
        w=max(480, 300 + environ_tile.dimensions.w + 50),
        l=max(480, fluid_y + fluid.dimensions.l + 50),
    )

    active_assets, _ = mock_screen._assemble(
        [crate, bridge, fluid, environ_tile],
        Position(x=0, y=0),
        bounds,
    )

    # Environ tiles are excluded by assemble() (pre-baked onto bg_canvas)
    assert len(active_assets) == 3

    # Ordered strictly by substrate: fluid (-3) < bridge (-1) < crate (0)
    assert (active_assets[0][5], active_assets[0][6]) == (
        fluid.state.position.x,
        fluid.state.position.y,
    )
    assert (active_assets[1][5], active_assets[1][6]) == (
        bridge.state.position.x,
        bridge.state.position.y,
    )
    assert (active_assets[2][5], active_assets[2][6]) == (
        crate.state.position.x,
        crate.state.position.y,
    )


@pytest.mark.workflow_seasons
def test_screen_initialization_with_calendar(mock_board, mock_registry, mock_render):
    """
    Ensure Screen compiles initial tile canvases with the provided CalendarState.
    """
    mock_render.construct.reset_mock()

    calendar = CalendarState(
        season=Seasons.AUTUMN.value,
        cycle=Cycles.PEAK.value,
        period=1,
    )
    tile = mock_board.instances(AssetInstances.ENVIRON.value)[0]

    screen = Screen(
        screensize=Dimensions(w=480, l=480),
        boardsize=Dimensions(w=480, l=480),
        tiles=[tile],
        registry=mock_registry,
        calendar=calendar,
    )

    assert mock_render.construct.call_count == 2
    bg_canvas, back_tiles = mock_render.construct.call_args_list[0][0]
    fg_canvas, fore_tiles = mock_render.construct.call_args_list[1][0]
    assert bg_canvas is screen.bg_canvas
    assert fg_canvas is screen.fg_canvas
    assert len(back_tiles) == 1
    assert len(fore_tiles) == 0


@pytest.mark.workflow_seasons
def test_screen_reconstruct_updates_canvases_without_reallocating(
    mock_screen,
    mock_board,
    mock_render,
):
    """
    Ensure Screen.reconstruct clears fg_canvas, queries eras(), and rebuilds canvases
    without reallocating or destroying existing TexturePtr references (Bug B013).
    """
    mock_render.canvas.reset_mock()
    mock_render.clear.reset_mock()
    mock_render.construct.reset_mock()

    updated_calendar = CalendarState(
        season=Seasons.WINTER.value,
        cycle=Cycles.DECLINE.value,
        period=2,
    )
    tile = mock_board.instances(AssetInstances.ENVIRON.value)[0]

    mock_screen.reconstruct([tile], updated_calendar)

    assert mock_render.canvas.call_count == 0
    mock_render.clear.assert_called_once_with(mock_screen.fg_canvas)
    assert mock_render.construct.call_count == 2
    _, back_tiles = mock_render.construct.call_args_list[0][0]
    assert len(back_tiles) == 1


@pytest.mark.menu_handler
def test_screen_interface_and_stamp(mock_engine, mock_screen, mock_render):
    """
    Verify Screen.interface dims and superimposes menus/overlays, and Screen.stamp
    restamps DisplayState widget canvases and writes text.
    """
    mock_engine.bus.append(
        MenuEvent(
            id=Menus.PAUSE.value,
            context=PauseContext(board=mock_engine.board),
        )
    )
    mock_engine._drain()

    assert len(mock_engine.board.menus) == 1
    pause_menu = mock_engine.board.menus[0]

    mock_render.dim.reset_mock()
    mock_render.superimpose.reset_mock()

    mock_screen.interface(
        menus=mock_engine.board.menus,
        overlays=[pause_menu],
    )

    assert mock_render.dim.called
    assert mock_render.superimpose.call_count == 2

    display_widget = next(
        (w for w in pause_menu.widgets.values() if isinstance(w.state, PaneState)),
        None,
    )
    if display_widget is not None:
        mock_render.construct.reset_mock()
        mock_render.write.reset_mock()
        mock_screen.stamp(display_widget, "Paused")
        assert mock_render.construct.called
        assert mock_render.write.called


def test_screen_export_methods_and_destroy(
    mock_screen,
    mock_board,
    mock_render,
    tmp_path,
):
    """
    Validate export_background, export_render, export_map, and explicit destroy cleanup.
    """
    bg_path = str(tmp_path / "bg.png")
    render_path = str(tmp_path / "render.png")
    map_path = str(tmp_path / "map.png")

    assets = mock_board.renderables("0")

    mock_render.save.reset_mock()
    mock_screen.export_background(bg_path)
    mock_render.save.assert_called_once_with(
        bg_path,
        mock_screen.boardsize.w,
        mock_screen.boardsize.l,
        target=mock_screen.bg_canvas,
    )

    mock_render.save.reset_mock()
    mock_screen.export_render(
        render_path,
        assets,
        focus=Position(x=0, y=0),
        fdim=Dimensions(w=32, l=32),
    )
    mock_render.save.assert_called_once_with(
        render_path,
        mock_screen.screensize.w,
        mock_screen.screensize.l,
    )

    mock_render.save.reset_mock()
    mock_render.destroy.reset_mock()
    mock_screen.export_map(map_path, assets)
    assert mock_render.save.called
    assert mock_render.destroy.called

    mock_screen.destroy()
    assert mock_screen.bg_canvas is None
    assert mock_screen.fg_canvas is None


def test_screen_export_map_tint_channel_targets_full_canvas(
    mock_screen,
    mock_board,
    mock_render,
    tmp_path,
):
    """
    Verify Screen.export_map routes ChannelTypes.TINT operations to full_target
    rather than the default viewport backbuffer (Bug B026).
    """
    crate = mock_board.instances(AssetInstances.CRATES.value)[0]
    orig_state = crate.state
    crate.state = DoorState(
        id=crate.id,
        name=crate.name,
        layer="0",
        position=Position(x=64, y=64),
        material=orig_state.material,
        outlayer="0",
        out=Position(x=0, y=0),
        projection=LayerProjections.OUT.value,
    )

    mock_render.render.reset_mock()
    mock_render.channel.reset_mock()
    mock_render.save.reset_mock()
    out_path = str(tmp_path / "map_tint.png")

    try:
        mock_screen.export_map(out_path, [crate])
        full_target = mock_render.render.call_args.kwargs.get("target")
        assert full_target is not None
        mock_render.channel.assert_called_once()
        assert mock_render.channel.call_args.kwargs.get("target") is full_target
        assert mock_render.save.call_args.kwargs.get("target") is full_target
    finally:
        crate.state = orig_state


@pytest.mark.workflow_fluids
def test_screen_export_map_submerge_channel_splitting(
    mock_screen,
    mock_board,
    mock_render,
    tmp_path,
):
    """
    Verify Screen.export_map applies ChannelTypes.SUBMERGE texture slicing
    consistent with Screen.draw (Bug B017 remediation).
    """
    player = mock_board.player()
    player.state.position = Position(x=100, y=100)
    player.state.slots.equipment.armor = None
    player.state.slots.equipment.weapon = None
    player.state.slots.equipment.shield = None
    player.state.slots.equipment.tool = None
    player.state.slots.equipment.utility = None
    player.state.mutators.triggers.submerged = True

    channels = player.frame.channels(player.id, player.state, player.properties)
    submerge_payload = next(
        payload for c_type, payload in channels if c_type == ChannelTypes.SUBMERGE.value
    )
    split_y, r, g, b, a = submerge_payload
    rem_l = player.dimensions.l - split_y

    mock_render.render.reset_mock()
    out_path = str(tmp_path / "map_submerged.png")
    mock_screen.export_map(out_path, [player])

    active_assets = mock_render.render.call_args[0][2]
    assert len(active_assets) == 2

    upper = active_assets[0]
    assert upper[4] == split_y
    assert upper[8] == split_y
    assert upper[9:] == (255, 255, 255, 255)

    lower = active_assets[1]
    assert lower[4] == rem_l
    assert lower[8] == rem_l
    assert lower[9:] == (r, g, b, a)

@pytest.mark.menu_handler
def test_screen_release_destroys_menu_pane_canvases(
    mock_screen,
    mock_menu,
    mock_render,
):
    """
    Verify Screen.bake allocates widget canvases in Registry and Screen.release
    destroys and removes them from Registry._canvases.
    """
    pause_menu = mock_menu(Menus.PAUSE.value)
    mock_screen.bake(pause_menu)

    baked_panes = [
        w.name
        for w in pause_menu.widgets.values()
        if isinstance(w.state, PaneState) and mock_screen.registry.get_canvas(w.name) is not None
    ]
    assert len(baked_panes) > 0

    mock_render.destroy.reset_mock()
    mock_screen.release(pause_menu)

    assert mock_render.destroy.called
    for name in baked_panes:
        assert mock_screen.registry.get_canvas(name) is None


@pytest.mark.menu_handler
def test_screen_stamp_transparent_pane_lifecycle_and_clearing(
    mock_screen,
    mock_asset,
    mock_render,
):
    """
    Verify Screen.stamp skips GPU allocation for unallocated empty transparent
    panes, re-stamps cleanly across page updates, and clears existing cached
    canvases when content is cleared to '' (Bug B035).
    """
    pane = mock_asset(
        AssetCategories.WIDGETS.value,
        AssetInstances.PANES.value,
        id=SystemPanes.TRANSPARENT.value,
    )
    pane.state.content = [""]
    pane.state.content_function = None

    # 1. Empty transparent container with no cached canvas skips allocation
    mock_render.construct.reset_mock()
    mock_render.write.reset_mock()
    mock_screen.stamp(pane)
    assert mock_screen.registry.get_canvas(pane.name) is None
    assert not mock_render.construct.called

    # 2. First text stamp allocates canvas, clears via construct, and writes text
    mock_screen.stamp(pane, "First Page")
    tex = mock_screen.registry.get_canvas(pane.name)
    assert tex is not None
    mock_render.construct.assert_called_once_with(tex, [])
    mock_render.write.assert_called_once()

    # 3. Re-stamping with new page clears and writes updated content
    mock_render.construct.reset_mock()
    mock_render.write.reset_mock()
    mock_screen.stamp(pane, "Second Page")
    mock_render.construct.assert_called_once_with(tex, [])
    mock_render.write.assert_called_once()

    # 4. Clearing static transparent text to '' still clears existing canvas without writing
    mock_render.construct.reset_mock()
    mock_render.write.reset_mock()
    mock_screen.stamp(pane, "")
    mock_render.construct.assert_called_once_with(tex, [])
    assert not mock_render.write.called

    # 5. Non-PaneState widget and zero-dimension pane are ignored safely
    button = mock_asset(
        AssetCategories.WIDGETS.value,
        AssetInstances.BUTTONS.value,
    )
    mock_render.construct.reset_mock()
    mock_screen.stamp(button, "Ignored")
    assert not mock_render.construct.called

    pane.state.span = Dimensions(0, 0)
    mock_screen.stamp(pane, "Zero")
    assert not mock_render.construct.called


@pytest.mark.workflow_fluids
def test_screen_assemble_submerged_composite_expression_bounds(
    mock_screen,
    mock_board,
):
    """
    Verify render.assemble computes local_split = split_y - oy per composite
    frame so submerged sprites with overhead or deep-offset expressions never
    produce negative crop heights or corrupt slicing (Bug B050).
    """
    sprite = mock_board.instances(AssetInstances.SPRITES.value)[0]
    sprite.state.position = Position(x=120, y=120)
    sprite.state.slots.equipment.armor = None
    sprite.state.slots.equipment.weapon = None
    sprite.state.slots.equipment.shield = None
    sprite.state.slots.equipment.tool = None
    sprite.state.slots.equipment.utility = None
    sprite.state.mutators.triggers.submerged = True

    split_y = sprite.dimensions.l // 2
    expr_tex = mock_screen.registry.image(
        f"{ExpressionsPalette.BUBBLES.value}-loquacity"
    )
    expr_sl = expr_tex[4]

    # 1. Overhead expression (oy < 0 -> local_split >= sl): unmodulated single slice
    sprite.state.psyche.expression = AttachmentState(
        id=ExpressionsPalette.BUBBLES.value,
        layer="0",
        icon="loquacity",
        offset=Position(x=10, y=-expr_sl),
        ttl=30,
    )
    active_assets, _ = mock_screen._assemble(
        [sprite],
        Position(x=0, y=0),
        Dimensions(w=480, l=480),
    )

    # 2 slices for sprite body + 1 unmodulated slice for overhead expression
    assert len(active_assets) == 3
    assert all(entry[4] > 0 and entry[8] > 0 for entry in active_assets)
    expr_entry = active_assets[2]
    assert expr_entry[4] == expr_sl
    assert expr_entry[8] == expr_sl
    assert expr_entry[9:] == (255, 255, 255, 255)

    # 2. Below-waterline offset (oy >= split_y -> local_split <= 0): fully modulated slice
    sprite.state.psyche.expression = AttachmentState(
        id=ExpressionsPalette.BUBBLES.value,
        layer="0",
        icon="loquacity",
        offset=Position(x=10, y=split_y),
        ttl=30,
    )
    active_assets, _ = mock_screen._assemble(
        [sprite],
        Position(x=0, y=0),
        Dimensions(w=480, l=480),
    )

    assert len(active_assets) == 3
    assert all(entry[4] > 0 and entry[8] > 0 for entry in active_assets)
    submerged_expr = active_assets[2]
    assert submerged_expr[4] == expr_sl
    assert submerged_expr[8] == expr_sl
    assert submerged_expr[9:] == (40, 110, 180, 170)

@pytest.mark.workflow_seasons
def test_screen_prerender_routes_environ_and_canopy_tiles(
    mock_board,
    mock_registry,
    mock_render,
):
    """
    Verify Screen._prerender separates Environ tiles onto bg_canvas and
    Canopy tiles onto fg_canvas.
    """
    tiles = mock_board.categories(AssetCategories.TILES.value, "0")
    expected_back = sum(
        1 for t in tiles if t.taxonomy.instance == AssetInstances.ENVIRON.value
    )
    expected_fore = sum(
        1 for t in tiles if t.taxonomy.instance == AssetInstances.CANOPY.value
    )

    mock_render.construct.reset_mock()
    screen = Screen(
        screensize=Dimensions(w=320, l=240),
        boardsize=Dimensions(w=640, l=480),
        tiles=tiles,
        registry=mock_registry,
        calendar=mock_board.calendar,
    )

    try:
        _, back_tiles = mock_render.construct.call_args_list[0][0]
        _, fore_tiles = mock_render.construct.call_args_list[1][0]
        assert len(back_tiles) == expected_back
        assert len(fore_tiles) == expected_fore
    finally:
        screen.destroy()


@pytest.mark.menu_handler
@pytest.mark.workflow_typography
def test_screen_stamp_missing_font_skips_write(
    mock_screen,
    mock_asset,
    mock_render,
):
    """
    Verify Screen.stamp clears and stamps the pane backdrop but skips
    render.write cleanly when the requested font key is absent from Registry.
    """
    pane = mock_asset(
        AssetCategories.WIDGETS.value,
        AssetInstances.PANES.value,
        id="dark-solid",
    )
    pane.state.font = "nonexistent-font"

    mock_render.construct.reset_mock()
    mock_render.write.reset_mock()

    mock_screen.stamp(pane, "Unrendered text")

    assert mock_render.construct.called
    assert not mock_render.write.called