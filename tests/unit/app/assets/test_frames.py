"""
@domain.test
@test.unit
@app.asset
@asset.frame
@workflow.rendering

# Ontology: Test - tests.unit.app.assets.test_frames

Unit tests for Asset Frame implementations.
"""
# External Libraries
import pytest

# Application Libraries
from app.assets.frames import (
    CardinalFrame,
    IconFrame,
    NoFrame,
    DirectedFrame,
    OrientedFrame,
    SingleFrame,
    MaterialFrame,
    BinaryFrame,
    ObjectFrame,
    MeterFrame,
    TraversalFrame,
    PaneFrame,
)
from app.models.state import (
    AttachmentState,
    CalendarState,
    ContainerState,
    CraftState,
    DoorState,
    Equipment,
    IconState,
    Pool,
    ShorelineState,
)
from app.static.semantics import (
    Actions,
    Alignments,
    AnnualStages,
    AssetCategories,
    AssetInstances,
    CentennialStages,
    ChannelTypes,
    Cycles,
    Directions,
    ExpressionsPalette,
    Gauges,
    Intentions,
    LayerProjections,
    Lifespans,
    Orientations,
    PerennialStages,
    Seasons,
    Statuses,
    Switches,
)
from app.static.settings import SEPARATOR

# Cython Libraries
from libs.core.models import (
    Dimensions,
    Hitbox,
    Position,
    Multiple
)

# -------------------------------------------------------------

pytestmark = [
    pytest.mark.app_asset,
    pytest.mark.asset_frame,
    pytest.mark.workflow_rendering,
]

# -------------------------------------------------------------

@pytest.mark.app_core
def test_no_frame(mock_asset):
    crate = mock_asset(
        AssetCategories.OBJECTS.value,
        AssetInstances.CRATES.value,
    )
    frame = NoFrame()
    assert frame.keys(crate.id, crate.state) == [(crate.id, 0, 0)]
    assert frame.index(crate.id, crate.properties) == {crate.id: (0, 0, 0, 0)}


@pytest.mark.app_core
def test_single_frame(mock_asset):
    crate = mock_asset(
        AssetCategories.OBJECTS.value,
        AssetInstances.CRATES.value,
    )
    frame = SingleFrame()
    w, l = crate.dimensions.w, crate.dimensions.l
    assert frame.keys(crate.id, crate.state) == [(crate.id, 0, 0)]
    assert frame.index(crate.id, crate.properties) == {crate.id: (0, 0, w, l)}


@pytest.mark.app_core
def test_oriented_frame(mock_properties):
    frame = OrientedFrame()
    props = mock_properties(
        AssetCategories.OBJECTS.value,
        AssetInstances.CRATES.value,
    )
    w, l = props.dimensions.w, props.dimensions.l
    crops = frame.index("beam", props)

    for i, orientation in enumerate(Orientations):
        assert crops[f"beam{SEPARATOR}{orientation.value}"] == (i * w, 0, w, l)

    state = ShorelineState(id="beam", orientation=Orientations.HORIZONTAL.value)
    assert frame.keys("beam", state) == [
        (f"beam{SEPARATOR}{Orientations.HORIZONTAL.value}", 0, 0)
    ]


@pytest.mark.app_core
def test_directed_frame(mock_properties):
    frame = DirectedFrame()
    props = mock_properties(
        AssetCategories.OBJECTS.value,
        AssetInstances.CRATES.value,
    )
    w, l = props.dimensions.w, props.dimensions.l
    crops = frame.index("arrow", props)

    for i, direction in enumerate(Directions):
        assert crops[f"arrow{SEPARATOR}{direction.value}"] == (i * w, 0, w, l)


@pytest.mark.category_objects
def test_object_frame(mock_asset):
    crate = mock_asset(
        AssetCategories.OBJECTS.value,
        AssetInstances.CRATES.value,
    )
    assert crate.frame.keys(crate.id, crate.state) == [
        (f"{crate.id}-{crate.state.material}", 0, 0)
    ]
    assert (
        0, 0, crate.dimensions.w, crate.dimensions.l
    ) in crate.frame.index(crate.id, crate.properties).values()


@pytest.mark.category_objects
def test_object_frame_door_out_projection_channels(mock_properties):
    frame = ObjectFrame()
    props = mock_properties(
        AssetCategories.OBJECTS.value,
        AssetInstances.CRATES.value,
    )
    w, l = props.dimensions.w, props.dimensions.l

    in_state = DoorState(
        id="door",
        outlayer="0",
        out=Position(0, 0),
        projection=LayerProjections.IN.value,
    )
    assert frame.channels("door", in_state, props) == []

    out_state = DoorState(
        id="door",
        outlayer="0",
        out=Position(0, 0),
        projection=LayerProjections.OUT.value,
    )
    assert frame.channels("door", out_state, props) == [
        (ChannelTypes.TINT.value, (0, 0, w, l, 0, 0, 0, 110))
    ]


@pytest.mark.category_objects
def test_binary_frame(mock_properties, mock_material_index):
    frame = BinaryFrame()
    props = mock_properties(
        AssetCategories.OBJECTS.value,
        AssetInstances.CHESTS.value,
    )
    w, l = props.dimensions.w, props.dimensions.l
    materials = mock_material_index.materials(props.material.genus)
    crops = frame.index("chest", props)

    for r_idx in range(props.count):
        for c_idx, mat in enumerate(materials):
            key = f"chest{SEPARATOR}{mat}{SEPARATOR}{r_idx}"
            assert crops[key] == (c_idx * w, r_idx * l, w, l)

    mat = materials[0]
    closed_state = ContainerState(id="chest", material=mat, switch=False, content=[])
    open_state = ContainerState(id="chest", material=mat, switch=True, content=[])

    assert frame.keys("chest", closed_state) == [
        (f"chest{SEPARATOR}{mat}{SEPARATOR}{Switches.OFF.value}", 0, 0)
    ]
    assert frame.keys("chest", open_state) == [
        (f"chest{SEPARATOR}{mat}{SEPARATOR}{Switches.ON.value}", 0, 0)
    ]


@pytest.mark.category_crafts
def test_material_frame(mock_properties, mock_material_index):
    frame = MaterialFrame()
    props = mock_properties(
        AssetCategories.CRAFTS.value,
        AssetInstances.STRUTS.value,
    )
    w, l = props.dimensions.w, props.dimensions.l
    rows = mock_material_index.blueprints(props.blueprints)
    cols = mock_material_index.materials(props.material.genus)
    crops = frame.index("strut", props)

    for r_idx, bp in enumerate(rows):
        for c_idx, mat in enumerate(cols):
            assert crops[f"strut{SEPARATOR}{bp}{SEPARATOR}{mat}"] == (
                c_idx * w,
                r_idx * l,
                w,
                l,
            )

    state = CraftState(id="strut", blueprint=rows[0], material=cols[0])
    assert frame.keys("strut", state) == [
        (f"strut{SEPARATOR}{rows[0]}{SEPARATOR}{cols[0]}", 0, 0)
    ]


@pytest.mark.category_effects
def test_iterable_frame(mock_asset):
    effect = mock_asset(
        AssetCategories.EFFECTS.value,
        AssetInstances.PASSIVE.value,
    )
    effect.state.animation.frame = 1

    expected_key = f"{effect.id}{SEPARATOR}1"
    assert effect.frame.keys(effect.id, effect.state) == [(expected_key, 0, 0)]

    w, l = effect.dimensions.w, effect.dimensions.l
    index = effect.frame.index(effect.id, effect.properties)
    assert index == {
        f"{effect.id}{SEPARATOR}{i}": (i * w, 0, w, l)
        for i in range(effect.properties.count)
    }


@pytest.mark.category_sheets
def test_state_frame(mock_asset):
    pixie = mock_asset(
        AssetCategories.SHEETS.value,
        AssetInstances.PIXIES.value,
    )
    pixie.state.animation.action = Actions.WALK.value
    pixie.state.animation.direction = Directions.DOWN.value
    pixie.state.animation.frame = 2

    expected_key = f"{pixie.id}{SEPARATOR}walk{SEPARATOR}down{SEPARATOR}2"
    assert pixie.frame.keys(pixie.id, pixie.state) == [(expected_key, 0, 0)]

    crops = pixie.frame.index(pixie.id, pixie.properties)
    row = (
        pixie.properties.actions[Actions.WALK.value]
        .directions[Directions.DOWN.value]
        .row
    )
    w, l = pixie.dimensions.w, pixie.dimensions.l
    assert crops[f"{pixie.id}{SEPARATOR}walk{SEPARATOR}down{SEPARATOR}0"] == (
        0,
        row * l,
        w,
        l,
    )
    assert crops[f"{pixie.id}{SEPARATOR}walk{SEPARATOR}down{SEPARATOR}1"] == (
        w,
        row * l,
        w,
        l,
    )


@pytest.mark.category_sheets
def test_sprite_frame(mock_asset):
    sprite = mock_asset(
        AssetCategories.SHEETS.value,
        AssetInstances.SPRITES.value,
    )
    sprite.state.intention = Intentions.ATTACK.value
    sprite.state.animation.action = Actions.SLASH.value
    sprite.state.animation.direction = Directions.LEFT.value
    sprite.state.animation.frame = 3
    sprite.state.slots.equipment = Equipment(
        armor="leather",
        utility="lantern",
        tool="pickaxe",
        weapon="sword",
        shield="buckler",
    )
    sprite.state.psyche.expression = AttachmentState(
        id="bubble",
        layer="0",
        icon="loquacity",
        offset=Position(x=10, y=-10),
        ttl=100,
    )

    keys = sprite.frame.keys(sprite.id, sprite.state)

    assert keys[0] == (f"{sprite.id}{SEPARATOR}slash{SEPARATOR}left{SEPARATOR}3", 0, 0)
    assert keys[1] == (f"leather{SEPARATOR}slash{SEPARATOR}left{SEPARATOR}3", 0, 0)
    assert keys[2] == (f"lantern{SEPARATOR}slash{SEPARATOR}left{SEPARATOR}3", 0, 0)
    assert keys[3] == (f"sword{SEPARATOR}slash{SEPARATOR}left{SEPARATOR}3", 0, 0)
    assert keys[4] == (f"buckler{SEPARATOR}slash{SEPARATOR}left{SEPARATOR}3", 0, 0)

    expr_key = f"{ExpressionsPalette.SPEECH.value}{SEPARATOR}loquacity"
    assert keys[5] == (expr_key, 10, -10)

@pytest.mark.category_sheets
@pytest.mark.modality_intention
def test_sprite_frame_no_equipment(mock_asset):
    """
    Ensure SpriteFrame handles sprites with empty or None equipment inventories cleanly.
    """
    sprite = mock_asset(
        AssetCategories.SHEETS.value,
        AssetInstances.SPRITES.value,
    )
    sprite.state.animation.action = Actions.WALK.value
    sprite.state.animation.direction = Directions.DOWN.value
    sprite.state.animation.frame = 0
    sprite.state.slots.equipment.armor = None
    sprite.state.slots.equipment.tool = None
    sprite.state.slots.equipment.shield = None
    sprite.state.slots.equipment.weapon = None
    sprite.state.slots.equipment.weapon = None
    sprite.state.psyche.expression = None

    keys = sprite.frame.keys(sprite.id, sprite.state)
    assert keys == [(f"{sprite.id}{SEPARATOR}walk{SEPARATOR}down{SEPARATOR}0", 0, 0)]


@pytest.mark.category_effects
@pytest.mark.workflow_fluids
@pytest.mark.workflow_ecology
def test_fluid_frame_indexing(mock_asset):
    """
    Verify FluidFrame generates full tile keys and directional forward/reverse
    fractional slices across dimensions and animation frames.
    """
    fluid = mock_asset(
        AssetCategories.EFFECTS.value,
        AssetInstances.FLUIDS.value,
    )
    w, l = fluid.dimensions.w, fluid.dimensions.l
    crops = fluid.frame.index(fluid.id, fluid.properties)

    # 1. Base full frames
    assert crops[f"{fluid.id}{SEPARATOR}0"] == (0, 0, w, l)
    assert crops[f"{fluid.id}{SEPARATOR}1"] == (w, 0, w, l)

    # 2. Forward vertical slicing: down
    assert crops[f"{fluid.id}{SEPARATOR}0{SEPARATOR}down{SEPARATOR}10"] == (0, 0, w, 10)
    assert crops[f"{fluid.id}{SEPARATOR}0{SEPARATOR}down{SEPARATOR}slice{SEPARATOR}10"] == (0, 0, w, 10)

    # 3. Reverse vertical slicing: up (anchored at distal edge l - 10)
    assert crops[f"{fluid.id}{SEPARATOR}0{SEPARATOR}up{SEPARATOR}10"] == (0, l - 10, w, 10)
    assert crops[f"{fluid.id}{SEPARATOR}0{SEPARATOR}up{SEPARATOR}slice{SEPARATOR}10"] == (0, l - 10, w, 10)

    # 4. Forward horizontal slicing: right
    assert crops[f"{fluid.id}{SEPARATOR}0{SEPARATOR}right{SEPARATOR}10"] == (0, 0, 10, l)
    assert crops[f"{fluid.id}{SEPARATOR}0{SEPARATOR}right{SEPARATOR}slice{SEPARATOR}10"] == (0, 0, 10, l)

    # 5. Reverse horizontal slicing: left (anchored at distal edge w - 10)
    assert crops[f"{fluid.id}{SEPARATOR}0{SEPARATOR}left{SEPARATOR}10"] == (w - 10, 0, 10, l)
    assert crops[f"{fluid.id}{SEPARATOR}0{SEPARATOR}left{SEPARATOR}slice{SEPARATOR}10"] == (w - 10, 0, 10, l)


@pytest.mark.category_effects
@pytest.mark.workflow_fluids
@pytest.mark.workflow_ecology
def test_fluid_frame_keys_downward_stream(mock_asset):
    """
    Verify downward stream emits full tile keys plus fractional terminal slice.
    """
    fluid = mock_asset(
        AssetCategories.EFFECTS.value,
        AssetInstances.FLUIDS.value,
    )
    fluid.state.animation.frame = 0
    fluid.state.source = Directions.DOWN.value
    fluid.state.length = 48
    fluid.state.pool = None
    fluid.state.branches = []
    fluid.state._keys.clear()

    keys = fluid.frame.keys(fluid.id, fluid.state)

    assert len(keys) == 2
    assert keys[0] == (f"{fluid.id}{SEPARATOR}0", 0, 0)
    assert keys[1] == (f"{fluid.id}{SEPARATOR}0{SEPARATOR}down{SEPARATOR}16", 0, 32)


@pytest.mark.category_effects
@pytest.mark.workflow_fluids
@pytest.mark.workflow_ecology
def test_fluid_frame_keys_upward_stream(mock_asset):
    """
    Verify upward stream emits negative Y-coordinate offsets and reverse slice keys.
    """
    fluid = mock_asset(
        AssetCategories.EFFECTS.value,
        AssetInstances.FLUIDS.value,
    )
    fluid.state.animation.frame = 0
    fluid.state.source = Directions.UP.value
    fluid.state.length = 48
    fluid.state.pool = None
    fluid.state.branches = []
    fluid.state._keys.clear()

    keys = fluid.frame.keys(fluid.id, fluid.state)

    assert len(keys) == 2
    assert keys[0] == (f"{fluid.id}{SEPARATOR}0", 0, -32)
    assert keys[1] == (f"{fluid.id}{SEPARATOR}0{SEPARATOR}up{SEPARATOR}16", 0, -48)


@pytest.mark.category_effects
@pytest.mark.workflow_fluids
@pytest.mark.workflow_ecology
def test_fluid_frame_keys_lateral_streams(mock_asset):
    """
    Verify lateral streams emit X-axis offsets for right and left flow vectors.
    """
    fluid = mock_asset(
        AssetCategories.EFFECTS.value,
        AssetInstances.FLUIDS.value,
    )
    fluid.frame.index(fluid.id, fluid.properties)
    w = fluid.dimensions.w
    rem = 16

    fluid.state.animation.frame = 0
    fluid.state.length = w + rem
    fluid.state.pool = None
    fluid.state.branches = []

    # Right flow
    fluid.state.source = Directions.RIGHT.value
    fluid.state._keys.clear()
    keys_right = fluid.frame.keys(fluid.id, fluid.state)
    assert keys_right[0] == (f"{fluid.id}{SEPARATOR}0", 0, 0)
    assert keys_right[1] == (
        f"{fluid.id}{SEPARATOR}0{SEPARATOR}right{SEPARATOR}{rem}",
        w,
        0,
    )

    # Left flow
    fluid.state.source = Directions.LEFT.value
    fluid.state._keys.clear()
    keys_left = fluid.frame.keys(fluid.id, fluid.state)
    assert keys_left[0] == (f"{fluid.id}{SEPARATOR}0", -w, 0)
    assert keys_left[1] == (
        f"{fluid.id}{SEPARATOR}0{SEPARATOR}left{SEPARATOR}{rem}",
        -(w + rem),
        0,
    )


@pytest.mark.category_effects
@pytest.mark.workflow_fluids
@pytest.mark.workflow_ecology
def test_fluid_frame_keys_with_annular_pool(mock_asset):
    """
    Verify annular pool hitboxes translate to grid-spaced frame key offsets.
    """
    fluid = mock_asset(
        AssetCategories.EFFECTS.value,
        AssetInstances.FLUIDS.value,
    )
    fluid.frame.index(fluid.id, fluid.properties)
    w, l = fluid.dimensions.w, fluid.dimensions.l

    stream_hb = Hitbox(Position(0, 0), Dimensions(w, 2 * l))
    flank_hb = Hitbox(Position(-w, 2 * l), Dimensions(3 * w, l))

    fluid.state.animation.frame = 0
    fluid.state.source = Directions.DOWN.value
    fluid.state.length = 2 * l
    fluid.state.pool = Pool(x=38, y=2 * l, w=3 * w, l=2 * l)
    fluid.state.hitboxes = [stream_hb, flank_hb]
    fluid.state.branches = []
    fluid.state._keys.clear()

    keys = fluid.frame.keys(fluid.id, fluid.state)

    # Stream corridor (2 full vertical tiles of length l)
    assert (f"{fluid.id}{SEPARATOR}0", 0, 0) in keys
    assert (f"{fluid.id}{SEPARATOR}0", 0, l) in keys

    # Flank corridor (3 horizontal steps of width w)
    assert (f"{fluid.id}{SEPARATOR}0", -w, 2 * l) in keys
    assert (f"{fluid.id}{SEPARATOR}0", 0, 2 * l) in keys
    assert (f"{fluid.id}{SEPARATOR}0", w, 2 * l) in keys


@pytest.mark.category_sheets
@pytest.mark.workflow_fluids
@pytest.mark.workflow_ecology
def test_sprite_frame_channels_dry(mock_asset):
    """
    Verify SpriteFrame.channels returns an empty list when sprite is not submerged.
    """
    player = mock_asset(
        AssetCategories.SHEETS.value,
        AssetInstances.PLAYERS.value,
    )
    player.state.mutators.triggers.submerged = False

    directives = player.frame.channels(player.id, player.state, player.properties)
    assert directives == []


@pytest.mark.category_sheets
@pytest.mark.workflow_fluids
@pytest.mark.workflow_ecology
def test_sprite_frame_channels_submerged(mock_asset):
    """
    Verify SpriteFrame.channels emits SUBMERGE directive with half-length split
    and aquatic modulation payload when sprite is submerged.
    """
    player = mock_asset(
        AssetCategories.SHEETS.value,
        AssetInstances.PLAYERS.value,
    )
    player.state.mutators.triggers.submerged = True

    directives = player.frame.channels(player.id, player.state, player.properties)
    assert directives == [
        (
            ChannelTypes.SUBMERGE.value,
            (player.dimensions.l // 2, 40, 110, 180, 170),
        )
    ]


@pytest.mark.category_geography
@pytest.mark.workflow_geology
@pytest.mark.workflow_fluids
@pytest.mark.workflow_ecology
def test_shoreline_frame_indexing(mock_properties):
    """
    Verify CardinalFrame indexes 4 cardinal rows across 4 calendar seasons
    and forward fractional remainder slices.
    """
    frame = CardinalFrame()
    id = "temperate-banks"
    props = mock_properties(
        AssetCategories.GEOGRAPHY.value,
        AssetInstances.SHORELINES.value,
    )
    crops = frame.index(id, props)

    assert crops[f"{id}{SEPARATOR}spring{SEPARATOR}up"] == (
        0, 0, props.dimensions.w, props.dimensions.l
    )
    assert crops[f"{id}{SEPARATOR}spring{SEPARATOR}left"] == (
        0, props.dimensions.l, props.dimensions.w, props.dimensions.l
    )
    assert crops[f"{id}{SEPARATOR}spring{SEPARATOR}down"] == (
        0, 2 * props.dimensions.l, props.dimensions.w, props.dimensions.l
    )
    assert crops[f"{id}{SEPARATOR}spring{SEPARATOR}right"] == (
        0, 3 * props.dimensions.l, props.dimensions.w, props.dimensions.l
    )
    assert crops[f"{id}{SEPARATOR}summer{SEPARATOR}up"] == (
        props.dimensions.w, 0, props.dimensions.w, props.dimensions.l
    )
    assert crops[f"{id}{SEPARATOR}autumn{SEPARATOR}up"] == (
        2 * props.dimensions.w, 0, props.dimensions.w, props.dimensions.l
    )
    assert crops[f"{id}{SEPARATOR}winter{SEPARATOR}up"] == (
        3 * props.dimensions.w, 0, props.dimensions.w, props.dimensions.l
    )

    assert crops[f"{id}{SEPARATOR}spring{SEPARATOR}up{SEPARATOR}16"] == (
        0, 0, 16, props.dimensions.l
    )
    assert crops[f"{id}{SEPARATOR}spring{SEPARATOR}down{SEPARATOR}16"] == (
        0, 2 * props.dimensions.w, 16, props.dimensions.l
    )
    assert crops[f"{id}{SEPARATOR}summer{SEPARATOR}up{SEPARATOR}16"] == (
        props.dimensions.w, 0, 16, props.dimensions.l
    )

    assert crops[f"{id}{SEPARATOR}spring{SEPARATOR}left{SEPARATOR}16"] == (
        0, props.dimensions.l, props.dimensions.w, 16
    )
    assert crops[f"{id}{SEPARATOR}spring{SEPARATOR}right{SEPARATOR}16"] == (
        0, 3 * props.dimensions.l, props.dimensions.w, 16
    )
    assert crops[f"{id}{SEPARATOR}winter{SEPARATOR}right{SEPARATOR}16"] == (
        3 * props.dimensions.w, 3 * props.dimensions.l, props.dimensions.w, 16
    )


@pytest.mark.category_geography
@pytest.mark.workflow_geology
@pytest.mark.workflow_fluids
@pytest.mark.workflow_ecology
def test_shoreline_frame_keys_horizontal_full_and_slice():
    """
    Verify horizontal banks (UP/DOWN) emit full-tile keys along width and a terminal remainder.
    """
    frame = CardinalFrame(tile_w=32, tile_l=32)
    state = ShorelineState(
        id="grassy-shore",
        orientation=Directions.UP.value,
        season=Seasons.SPRING.value,
        length=80,
    )
    keys = frame.keys("grassy-shore", state)

    assert len(keys) == 3
    assert keys[0] == (f"grassy-shore{SEPARATOR}spring{SEPARATOR}up", 0, 0)
    assert keys[1] == (f"grassy-shore{SEPARATOR}spring{SEPARATOR}up", 32, 0)
    assert keys[2] == (f"grassy-shore{SEPARATOR}spring{SEPARATOR}up{SEPARATOR}16", 64, 0)


@pytest.mark.category_geography
@pytest.mark.workflow_geology
@pytest.mark.workflow_fluids
@pytest.mark.workflow_ecology
def test_shoreline_frame_keys_vertical_full_and_slice():
    """
    Verify vertical banks (LEFT/RIGHT) emit full-tile keys along length and a terminal remainder.
    """
    frame = CardinalFrame(tile_w=32, tile_l=32)
    state = ShorelineState(
        id="grassy-shore",
        orientation=Directions.LEFT.value,
        season=Seasons.SPRING.value,
        length=80,
    )
    keys = frame.keys("grassy-shore", state)

    assert len(keys) == 3
    assert keys[0] == (f"grassy-shore{SEPARATOR}spring{SEPARATOR}left", 0, 0)
    assert keys[1] == (f"grassy-shore{SEPARATOR}spring{SEPARATOR}left", 0, 32)
    assert keys[2] == (f"grassy-shore{SEPARATOR}spring{SEPARATOR}left{SEPARATOR}16", 0, 64)


@pytest.mark.category_geography
@pytest.mark.workflow_geology
@pytest.mark.workflow_fluids
@pytest.mark.workflow_ecology
def test_shoreline_frame_keys_zero_length():
    frame = CardinalFrame()
    state = ShorelineState(id="grassy-shore", length=0)
    assert frame.keys("grassy-shore", state) == []


@pytest.mark.category_geography
@pytest.mark.workflow_geology
@pytest.mark.workflow_fluids
@pytest.mark.workflow_ecology
def test_shoreline_frame_channels(mock_properties):
    """
    Verify CardinalFrame inherits universal Frame.channels behavior.
    """
    frame = CardinalFrame()
    state = ShorelineState(id="grassy-shore")
    props = mock_properties(
        AssetCategories.GEOGRAPHY.value,
        AssetInstances.SHORELINES.value,
    )

    assert frame.channels("grassy-shore", state, props) == []

    state.mutators.triggers.submerged = True
    assert frame.channels("grassy-shore", state, props) == [
        (ChannelTypes.SUBMERGE.value, (props.dimensions.l // 2, 40, 110, 180, 170))
    ]


@pytest.mark.category_tiles
@pytest.mark.workflow_seasons
def test_seasonal_frame_indexing(mock_asset):
    """Verify SeasonalFrame generates a complete 36-cell atlas index."""
    tile = mock_asset(
        AssetCategories.TILES.value,
        AssetInstances.ENVIRON.value,
        id="temperate",
    )
    crops = tile.frame.index(tile.id, tile.properties)

    assert len(crops) == 36
    assert crops[f"temperate{SEPARATOR}spring{SEPARATOR}onset{SEPARATOR}0"] == (0, 0, 32, 32)
    assert crops[f"temperate{SEPARATOR}spring{SEPARATOR}decline{SEPARATOR}2"] == (256, 0, 32, 32)
    assert crops[f"temperate{SEPARATOR}winter{SEPARATOR}decline{SEPARATOR}2"] == (256, 96, 32, 32)


@pytest.mark.category_tiles
@pytest.mark.workflow_seasons
def test_seasonal_frame_eras(mock_asset):
    """
    Verify SeasonalFrame.eras maps calendar state to the canonical frame key.
    """
    tile = mock_asset(
        AssetCategories.TILES.value,
        AssetInstances.ENVIRON.value,
        id="temperate",
    )
    calendar = CalendarState(
        season=Seasons.AUTUMN.value,
        cycle=Cycles.PEAK.value,
        period=2,
    )

    keys = tile.frame.eras(tile.id, tile.properties, calendar)
    assert keys == [(f"temperate{SEPARATOR}autumn{SEPARATOR}peak{SEPARATOR}2", 0, 0)]


@pytest.mark.category_tiles
@pytest.mark.workflow_seasons
def test_seasonal_frame_keys_fallback(mock_asset):
    """
    Verify SeasonalFrame.keys returns the default spring-onset-0 frame key.
    """
    tile = mock_asset(
        AssetCategories.TILES.value,
        AssetInstances.ENVIRON.value,
        id="temperate",
    )
    keys = tile.frame.keys(tile.id, tile.state)
    assert keys == [(f"temperate{SEPARATOR}spring{SEPARATOR}onset{SEPARATOR}0", 0, 0)]


@pytest.mark.category_resources
@pytest.mark.workflow_seasons
def test_stage_frame_indexing_annual(mock_asset):
    """Verify StageFrame dynamically indexes horizontal cells for annual crops."""
    crop = mock_asset(
        AssetCategories.RESOURCES.value,
        AssetInstances.CROPS.value,
        id="maize",
    )
    crops = crop.frame.index(crop.id, crop.properties)

    assert len(crops) == len(AnnualStages)
    for i, stage in enumerate(AnnualStages):
        key = f"maize{SEPARATOR}{stage.value}"
        assert crops[key] == (
            i * 32, 0, crop.properties.dimensions.w, crop.properties.dimensions.l
        )


@pytest.mark.category_resources
@pytest.mark.workflow_seasons
def test_stage_frame_indexing_perennial(mock_asset):
    """Verify StageFrame dynamically indexes horizontal cells for perennial trees."""
    tree = mock_asset(
        AssetCategories.RESOURCES.value,
        AssetInstances.TREES.value,
        id="deciduous",
    )
    crops = tree.frame.index(tree.id, tree.properties)

    assert len(crops) == len(PerennialStages)
    for i, stage in enumerate(PerennialStages):
        key = f"deciduous{SEPARATOR}{stage.value}"
        assert crops[key] == (i * 94, 0, 94, 137)


@pytest.mark.category_resources
@pytest.mark.workflow_seasons
def test_stage_frame_keys(mock_asset):
    """
    Verify StageFrame resolves frame keys reflexively from state.stage.
    """
    tree = mock_asset(
        AssetCategories.RESOURCES.value,
        AssetInstances.TREES.value,
        id="deciduous",
    )
    tree.state.stage = PerennialStages.ADULT.value
    keys = tree.frame.keys(tree.id, tree.state)

    assert keys == [(f"deciduous{SEPARATOR}{PerennialStages.ADULT.value}", 0, 0)]


@pytest.mark.category_widgets
def test_pane_frame_index_trisects_dimensions(mock_asset):
    pane = mock_asset(
        AssetCategories.WIDGETS.value,
        AssetInstances.PANES.value,
        id="dark-solid",
    )
    assert isinstance(pane.frame, PaneFrame)

    wc = pane.properties.dimensions.w // 3
    lc = pane.properties.dimensions.l // 3
    crops = pane.frame.index(pane.id, pane.properties)

    assert len(crops) == 9
    partitions = (
        Alignments.START.value,
        Alignments.CENTER.value,
        Alignments.END.value,
    )
    for r, v in enumerate(partitions):
        for c, h in enumerate(partitions):
            key = SEPARATOR.join([pane.id, v, h])
            assert key in crops
            assert crops[key] == (c * wc, r * lc, wc, lc)

@pytest.mark.category_widgets
@pytest.mark.parametrize(
    "nx, ny",
    [
        (0, 0),
        (1, 1),
        (2, 2),
        (3, 1),
    ],
)
def test_pane_frame_keys_projects_9_slice_grid(mock_asset, nx: int, ny: int):
    pane = mock_asset(
        AssetCategories.WIDGETS.value,
        AssetInstances.PANES.value,
        id="dark-solid",
    )
    wc = pane.properties.dimensions.w // 3
    lc = pane.properties.dimensions.l // 3

    pane.state.multiple = Multiple(nx=nx, ny=ny)
    pane.state.span = Dimensions(w=(nx + 2) * wc, l=(ny + 2) * lc)

    primitives = pane.frame.keys(pane.id, pane.state)
    assert len(primitives) == (nx + 2) * (ny + 2)

    # Corners must map to start/end combinations
    assert primitives[0] == (f"{pane.id}-start-start", 0, 0)
    assert primitives[nx + 1] == (f"{pane.id}-start-end", (nx + 1) * wc, 0)
    assert primitives[(ny + 1) * (nx + 2)] == (
        f"{pane.id}-end-start",
        0,
        (ny + 1) * lc,
    )
    assert primitives[-1] == (
        f"{pane.id}-end-end",
        (nx + 1) * wc,
        (ny + 1) * lc,
    )

    # Interior cells must map to center partitions with non-overlapping offsets
    for iy in range(1, ny + 1):
        for ix in range(1, nx + 1):
            idx = iy * (nx + 2) + ix
            assert primitives[idx] == (
                f"{pane.id}-center-center",
                ix * wc,
                iy * lc,
            )


@pytest.mark.category_widgets
def test_index_frame_indexing(mock_properties):
    frame = IconFrame()
    props = mock_properties(
        AssetCategories.CURSORS.value,
        AssetInstances.EXPRESSIONS.value,
        "speech",
    )
    w, l = props.dimensions.w, props.dimensions.l
    crops = frame.index("speech", props)

    for i, frame_name in enumerate(props.frames):
        assert crops[f"speech{SEPARATOR}{frame_name}"] == (i * w, 0, w, l)


@pytest.mark.category_widgets
def test_index_frame_suppresses_vacant_slot():
    frame = IconFrame()

    occupied_state = IconState(id="weapons", icon_function=lambda: "sword")
    assert frame.keys("weapons", occupied_state) == [(f"weapons{SEPARATOR}sword", 0, 0)]

    empty_state = IconState(id="weapons", icon_function=lambda: "")
    assert frame.keys("weapons", empty_state) == []

    none_state = IconState(id="weapons", icon_function=lambda: None)
    assert frame.keys("weapons", none_state) == []


@pytest.mark.category_widgets
def test_traversal_frame_index_and_stateless_keys(mock_asset):
    button = mock_asset(
        AssetCategories.WIDGETS.value,
        AssetInstances.BUTTONS.value,
        id="label",
    )
    assert isinstance(button.frame, TraversalFrame)

    w = button.properties.dimensions.w
    l = button.properties.dimensions.l
    crops = button.frame.index(button.id, button.properties)

    assert crops[f"{button.id}-{Statuses.IDLE.value}"] == (0, 0, w, l)
    assert crops[f"{button.id}-{Statuses.ACTIVE.value}"] == (w, 0, w, l)
    assert crops[f"{button.id}-{Statuses.SELECTED.value}"] == (2 * w, 0, w, l)
    assert crops[f"{button.id}-{Statuses.DISABLED.value}"] == (3 * w, 0, w, l)

    for status in Statuses:
        button.state.status = status.value
        assert button.frame.keys(button.id, button.state) == [
            (f"{button.id}-{status.value}", 0, 0)
        ]


@pytest.mark.category_widgets
def test_meter_frame_index_and_stateless_ratio_keys(mock_asset):
    meter = mock_asset(
        AssetCategories.WIDGETS.value,
        AssetInstances.METERS.value,
        id="health",
    )
    assert isinstance(meter.frame, MeterFrame)

    w = meter.properties.dimensions.w
    l = meter.properties.dimensions.l
    crops = meter.frame.index(meter.id, meter.properties)

    empty_key = f"{meter.id}-{Gauges.EMPTY.value}"
    assert crops[empty_key] == (0, 0, w, l)
    assert crops[f"{meter.id}-50"] == (w, 0, int(w * (50 / Gauges.FULL.value)), l)

    # Zero reading omits the second gauge tuple to avoid Registry MISS on '<id>-0'
    meter.state.reading_function = lambda: 0
    meter.state.unit_function = lambda: 100
    assert meter.frame.keys(meter.id, meter.state) == [(empty_key, 0, 0)]

    # Zero unit guards against ZeroDivisionError
    meter.state.reading_function = lambda: 50
    meter.state.unit_function = lambda: 0
    assert meter.frame.keys(meter.id, meter.state) == [(empty_key, 0, 0)]

    # Partial reading projects rounded integer percentage
    meter.state.reading_function = lambda: 75
    meter.state.unit_function = lambda: 100
    assert meter.frame.keys(meter.id, meter.state) == [
        (empty_key, 0, 0),
        (f"{meter.id}-75", 0, 0),
    ]

    # Overflow reading clamps at 100
    meter.state.reading_function = lambda: 150
    meter.state.unit_function = lambda: 100
    assert meter.frame.keys(meter.id, meter.state) == [
        (empty_key, 0, 0),
        (f"{meter.id}-100", 0, 0),
    ]


@pytest.mark.category_cursors
@pytest.mark.workflow_projectiles
def test_projectile_frame_index_cardinal_rotation(mock_asset, mock_properties):
    """Verifies 90-degree projectile strip partitioning yields 4 horizontal cells."""
    proj = mock_asset(
        AssetCategories.CURSORS.value,
        AssetInstances.PROJECTILES.value,
    )
    arrow_props = mock_properties(
        AssetCategories.CURSORS.value,
        AssetInstances.PROJECTILES.value,
        id="arrow",
    )

    crops = proj.frame.index("arrow", arrow_props)
    assert crops == {
        "arrow-0": (0, 0, 41, 41),
        "arrow-90": (41, 0, 41, 41),
        "arrow-180": (82, 0, 41, 41),
        "arrow-270": (123, 0, 41, 41),
    }


@pytest.mark.category_cursors
@pytest.mark.workflow_projectiles
def test_projectile_frame_index_octagonal_rotation(mock_asset):
    """Verifies 45-degree projectile strip partitioning yields 8 horizontal cells."""
    cannonball = mock_asset(
        AssetCategories.CURSORS.value,
        AssetInstances.PROJECTILES.value,
    )

    crops = cannonball.frame.index("cannonball", cannonball.properties)
    assert crops == {
        f"cannonball-{k * 45}": (k * 16, 0, 16, 16)
        for k in range(8)
    }


@pytest.mark.category_cursors
@pytest.mark.workflow_projectiles
def test_projectile_frame_index_defaults_none_rotation_to_90(mock_asset):
    """Verifies rotation=None defaults to a 90-degree cardinal strip."""
    proj = mock_asset(
        AssetCategories.CURSORS.value,
        AssetInstances.PROJECTILES.value,
    )
    proj.properties.rotation = None

    crops = proj.frame.index("cannonball", proj.properties)
    assert list(crops.keys()) == [
        "cannonball-0",
        "cannonball-90",
        "cannonball-180",
        "cannonball-270",
    ]

@pytest.mark.category_cursors
@pytest.mark.workflow_projectiles
@pytest.mark.parametrize("bad_rotation", [0, -45, 70, 400])
def test_projectile_frame_index_invalid_rotation_raises(mock_asset, bad_rotation: int):
    """Verifies non-divisor or out-of-range rotation steps raise ValueError."""
    proj = mock_asset(
        AssetCategories.CURSORS.value,
        AssetInstances.PROJECTILES.value,
    )
    proj.properties.rotation = bad_rotation

    with pytest.raises(ValueError, match="Invalid projectile rotation step"):
        proj.frame.index("cannonball", proj.properties)


@pytest.mark.category_cursors
@pytest.mark.workflow_projectiles
@pytest.mark.parametrize(
    "angle, expected_key",
    [
        (0, "cannonball-0"),
        (45, "cannonball-45"),
        (270, "cannonball-270"),
        (450, "cannonball-90"),
        (-90, "cannonball-270"),
    ],
)
def test_projectile_frame_keys_projects_state_angle(
    mock_asset,
    angle: int,
    expected_key: str,
):
    """Verifies MotorState.angle maps modulo 360 to its Registry frame key."""
    proj = mock_asset(
        AssetCategories.CURSORS.value,
        AssetInstances.PROJECTILES.value,
    )
    proj.state.angle = angle

    assert proj.frame.keys("cannonball", proj.state) == [(expected_key, 0, 0)]


@pytest.mark.category_cursors
@pytest.mark.workflow_projectiles
def test_projectile_frame_keys_handles_none_state(mock_asset):
    """Verifies keys() falls back to 0 degrees when state is None."""
    proj = mock_asset(
        AssetCategories.CURSORS.value,
        AssetInstances.PROJECTILES.value,
    )

    assert proj.frame.keys("cannonball", None) == [("cannonball-0", 0, 0)]

@pytest.mark.category_objects
def test_object_frame_without_material(mock_asset):
    """
    Verify ObjectFrame falls back to the unpartitioned base ID when an Object
    does not declare a Material genus or state material.
    """
    crate = mock_asset(
        AssetCategories.OBJECTS.value,
        AssetInstances.CRATES.value,
    )
    crate.properties.material = None
    crate.state.material = None
    w, l = crate.dimensions.w, crate.dimensions.l

    assert crate.frame.index(crate.id, crate.properties) == {crate.id: (0, 0, w, l)}
    assert crate.frame.keys(crate.id, crate.state) == [(crate.id, 0, 0)]


@pytest.mark.category_objects
@pytest.mark.workflow_fluids
def test_object_frame_door_out_projection_and_submerged_channels(mock_properties):
    """
    Verify ObjectFrame.channels preserves base SUBMERGE directives alongside
    Door OUT projection TINT directives.
    """
    frame = ObjectFrame()
    props = mock_properties(
        AssetCategories.OBJECTS.value,
        AssetInstances.CRATES.value,
    )
    w, l = props.dimensions.w, props.dimensions.l

    out_state = DoorState(
        id="door",
        outlayer="0",
        out=Position(0, 0),
        projection=LayerProjections.OUT.value,
    )
    out_state.mutators.triggers.submerged = True

    assert frame.channels("door", out_state, props) == [
        (ChannelTypes.SUBMERGE.value, (l // 2, 40, 110, 180, 170)),
        (ChannelTypes.TINT.value, (0, 0, w, l, 0, 0, 0, 110)),
    ]


@pytest.mark.category_objects
def test_binary_frame_without_material(mock_properties):
    """
    Verify BinaryFrame indexes horizontally by switch count and resolves keys
    without a material segment when material is None.
    """
    frame = BinaryFrame()
    props = mock_properties(
        AssetCategories.OBJECTS.value,
        AssetInstances.CHESTS.value,
    )
    props.material = None
    w, l = props.dimensions.w, props.dimensions.l

    crops = frame.index("chest", props)
    assert crops == {
        f"chest{SEPARATOR}{i}": (i * w, 0, w, l)
        for i in range(props.count)
    }

    closed = ContainerState(id="chest", material=None, switch=False, content=[])
    opened = ContainerState(id="chest", material=None, switch=True, content=[])
    assert frame.keys("chest", closed) == [(f"chest{SEPARATOR}{Switches.OFF.value}", 0, 0)]
    assert frame.keys("chest", opened) == [(f"chest{SEPARATOR}{Switches.ON.value}", 0, 0)]


@pytest.mark.category_resources
@pytest.mark.workflow_seasons
def test_stage_frame_indexing_centennial(mock_asset):
    """
    Verify StageFrame indexes all CentennialStages horizontally when lifespan is centennial.
    """
    resource = mock_asset(
        AssetCategories.RESOURCES.value,
        AssetInstances.TREES.value,
        id="deciduous",
    )
    resource.properties.lifespan = Lifespans.CENTENNIAL.value
    w, l = resource.dimensions.w, resource.dimensions.l

    crops = resource.frame.index(resource.id, resource.properties)

    assert len(crops) == len(CentennialStages)
    for i, stage in enumerate(CentennialStages):
        assert crops[f"{resource.id}{SEPARATOR}{stage.value}"] == (i * w, 0, w, l)


@pytest.mark.category_sheets
@pytest.mark.parametrize("action", [Actions.WALK.value, Actions.DIE.value])
@pytest.mark.parametrize("intention", [Intentions.ATTACK.value, Intentions.MINE.value])
def test_character_frame_suppresses_implements_on_non_implement_actions(
    mock_asset,
    action: str,
    intention: str,
):
    """
    Verify CharacterFrame suppresses both weapon and tool overlays during WALK
    and DIE actions even when intention is ATTACK or MINE, while retaining
    persistent equipment slots.
    """
    player = mock_asset(
        AssetCategories.SHEETS.value,
        AssetInstances.PLAYERS.value,
    )
    player.state.intention = intention
    player.state.animation.action = action
    player.state.animation.direction = Directions.DOWN.value
    player.state.animation.frame = 0
    player.state.slots.equipment = Equipment(
        armor="leather",
        utility="lantern",
        tool="shovel",
        weapon="spear",
        shield="buckler",
    )

    keys = player.frame.keys(player.id, player.state)
    suffix = f"{action}{SEPARATOR}{Directions.DOWN.value}{SEPARATOR}0"

    assert keys == [
        (f"{player.id}{SEPARATOR}{suffix}", 0, 0),
        (f"leather{SEPARATOR}{suffix}", 0, 0),
        (f"lantern{SEPARATOR}{suffix}", 0, 0),
        (f"buckler{SEPARATOR}{suffix}", 0, 0),
    ]


@pytest.mark.category_effects
@pytest.mark.workflow_fluids
@pytest.mark.workflow_ecology
def test_fluid_frame_keys_memoization_and_pool_fallback(mock_asset):
    """
    Verify FluidFrame.keys memoizes computed keys per animation frame index and
    falls back to direct Pool bounds when flank hitboxes are absent.
    """
    fluid = mock_asset(
        AssetCategories.EFFECTS.value,
        AssetInstances.FLUIDS.value,
    )
    fluid.frame.index(fluid.id, fluid.properties)
    w, l = fluid.dimensions.w, fluid.dimensions.l

    fluid.state.position = Position(x=100, y=100)
    fluid.state.animation.frame = 0
    fluid.state.source = Directions.DOWN.value
    fluid.state.length = 0
    fluid.state.hitboxes = []
    fluid.state.pool = Pool(x=100 - w, y=100, w=2 * w, l=l)
    fluid.state.branches = []
    fluid.state._keys.clear()

    first = fluid.frame.keys(fluid.id, fluid.state)
    second = fluid.frame.keys(fluid.id, fluid.state)

    assert second is first
    assert first == [
        (f"{fluid.id}{SEPARATOR}0", -w, 0),
        (f"{fluid.id}{SEPARATOR}0", 0, 0),
    ]


@pytest.mark.category_geography
@pytest.mark.workflow_geology
@pytest.mark.workflow_fluids
@pytest.mark.workflow_ecology
def test_shoreline_frame_keys_exact_multiple_and_memoization():
    """
    Verify CardinalFrame emits exact tile-aligned DOWN and RIGHT banks without
    fractional slices and memoizes results on state._keys.
    """
    frame = CardinalFrame(tile_w=32, tile_l=32)

    down_state = ShorelineState(
        id="grassy-shore",
        orientation=Directions.DOWN.value,
        season=Seasons.SUMMER.value,
        length=64,
    )
    first_down = frame.keys("grassy-shore", down_state)
    second_down = frame.keys("grassy-shore", down_state)
    assert second_down is first_down
    assert first_down == [
        (f"grassy-shore{SEPARATOR}summer{SEPARATOR}down", 0, 0),
        (f"grassy-shore{SEPARATOR}summer{SEPARATOR}down", 32, 0),
    ]

    right_state = ShorelineState(
        id="grassy-shore",
        orientation=Directions.RIGHT.value,
        season=Seasons.WINTER.value,
        length=64,
    )
    assert frame.keys("grassy-shore", right_state) == [
        (f"grassy-shore{SEPARATOR}winter{SEPARATOR}right", 0, 0),
        (f"grassy-shore{SEPARATOR}winter{SEPARATOR}right", 0, 32),
    ]


@pytest.mark.category_widgets
def test_icon_frame_empty_frames_failsafe(mock_properties):
    """
    Verify IconFrame.index falls back to indexing the full texture when
    properties.frames is empty.
    """
    frame = IconFrame()
    props = mock_properties(
        AssetCategories.CURSORS.value,
        AssetInstances.EXPRESSIONS.value,
        "speech",
    )
    props.frames = []
    w, l = props.dimensions.w, props.dimensions.l

    assert frame.index("speech", props) == {"speech": (0, 0, w, l)}


@pytest.mark.category_widgets
def test_meter_frame_negative_reading_clamps_to_empty(mock_asset):
    """
    Verify negative readings clamp to 0% and emit only the empty gauge backdrop.
    """
    meter = mock_asset(
        AssetCategories.WIDGETS.value,
        AssetInstances.METERS.value,
        id="health",
    )
    meter.state.reading_function = lambda: -25
    meter.state.unit_function = lambda: 100

    assert meter.frame.keys(meter.id, meter.state) == [
        (f"{meter.id}{SEPARATOR}{Gauges.EMPTY.value}", 0, 0)
    ]