"""
@domain.test
@test.unit
@app.library
@workflow.rendering

# Ontology: Tests - tests.unit.libs.graphics.test_render

Live headless unit tests for the Cython SDL2 render library.
"""
# Standard Libraries
import struct

# External Libraries
import pytest

# Application Libraries
from app.models.state import AttachmentState
from app.static.semantics import (
    AssetCategories,
    AssetInstances,
    ChannelTypes,
    Directions,
    ExpressionsPalette,
    Fonts,
)

# Cython Libraries
from libs.core.models import (
    Dimensions,
    Position,
)
from libs.graphics.registry import TexturePtr
import libs.graphics.render as render

# ---------------------------------------------------------------------------

pytestmark = [
    pytest.mark.app_library,
    pytest.mark.workflow_rendering,
]

# ---------------------------------------------------------------------------


def test_render_sysinfo_headless(headless_registry):
    """
    Verify sysinfo reports populated software renderer metadata under headless SDL.
    """
    info = render.sysinfo()

    assert info["renderer_name"] != "Unknown"
    assert info["accelerated"] is False
    assert isinstance(info["max_texture_width"], int)
    assert isinstance(info["max_texture_height"], int)


def test_render_canvas_clear_and_destroy_lifecycle(headless_registry):
    """
    Verify VRAM render target allocation (transparent and opaque), clearing,
    and idempotent destruction.
    """
    transparent = render.canvas(64, 48, opaque=False)
    opaque = render.canvas(32, 32, opaque=True)

    try:
        assert isinstance(transparent, TexturePtr)
        assert (transparent.w, transparent.l) == (64, 48)
        assert isinstance(opaque, TexturePtr)
        assert (opaque.w, opaque.l) == (32, 32)

        render.clear(transparent)
        render.clear()
    finally:
        render.destroy(transparent)
        # Double-destroy and None must be safe no-ops
        render.destroy(transparent)
        render.destroy(None)
        render.destroy(opaque)


def test_render_compose_and_construct(headless_registry, mock_asset):
    """
    Verify live texture compositing (compose) and multiplied tile baking (construct).
    """
    tile = mock_asset(
        AssetCategories.TILES.value,
        AssetInstances.ENVIRON.value,
        id="temperate",
    )
    frame_key = tile.frame.keys(tile.id, tile.state)[0][0]
    tex, sx, sy, sw, sl = headless_registry.image(frame_key)

    composed = render.compose(tex, [tex])
    target = render.canvas(sw * 2, sl * 2)

    try:
        assert isinstance(composed, TexturePtr)
        assert (composed.w, composed.l) == (tex.w, tex.l)

        render.construct(
            target,
            [(tex, sx, sy, sw, sl, 0, 0, sw, sl, 2, 2)],
            clear_target=True,
        )
        render.construct(
            target,
            [(tex, sx, sy, sw, sl, 0, 0, sw, sl, 1, 1)],
            clear_target=False,
        )
        # Null target must return safely
        render.construct(None, [])
    finally:
        render.destroy(composed)
        render.destroy(target)


@pytest.mark.workflow_projectiles
@pytest.mark.parametrize("rotation", [45, 90, 180, 360])
def test_render_rotate_synthesizes_strip_dimensions(headless_registry, rotation: int):
    """
    Verify render.rotate synthesizes a horizontal strip of width (360 // rotation) * w
    preserving canonical cell height.
    """
    base = render.canvas(16, 16, opaque=True)
    strip = None
    try:
        strip = render.rotate(base, rotation)
        assert isinstance(strip, TexturePtr)
        assert strip.w == (360 // rotation) * base.w
        assert strip.l == base.l
    finally:
        render.destroy(strip)
        render.destroy(base)


@pytest.mark.workflow_projectiles
@pytest.mark.parametrize("bad_rotation", [0, -90, 70, 400])
def test_render_rotate_invalid_step_raises(headless_registry, bad_rotation: int):
    """
    Verify non-divisor or out-of-range rotation steps raise ValueError.
    """
    base = render.canvas(16, 16, opaque=True)
    try:
        with pytest.raises(ValueError, match="Rotation step must evenly divide 360"):
            render.rotate(base, bad_rotation)
    finally:
        render.destroy(base)


@pytest.mark.workflow_projectiles
def test_render_rotate_uninitialized_texture_raises(headless_registry):
    """
    Verify render.rotate rejects None and previously destroyed TexturePtrs.
    """
    with pytest.raises(RuntimeError, match="Invalid or uninitialized base texture"):
        render.rotate(None, 90)

    dead = render.canvas(16, 16)
    render.destroy(dead)
    with pytest.raises(RuntimeError, match="Invalid or uninitialized base texture"):
        render.rotate(dead, 90)


@pytest.mark.workflow_typography
def test_render_measure_and_write_typography(headless_registry):
    """
    Verify live TTF text measurement and wrapped glyph rasterization onto a target canvas.
    """
    assert render.measure("Ontology", None) == (0, 0)

    font = headless_registry.font(Fonts.DIALOGUE.value)
    assert font is not None

    w, h = render.measure("Ontology", font)
    assert w > 0
    assert h > 0

    target = render.canvas(200, 80)
    try:
        with pytest.raises(RuntimeError, match="Invalid or uninitialized font"):
            render.write((target, 0, 0, 200, 80, 0, 0, 200, 80), "Error", None)

        # Standard wrapped write and empty-string no-op
        render.write(
            (target, 0, 0, 200, 80, 0, 0, 200, 80),
            "Simulation and emergence.",
            font,
        )
        render.write(
            (target, 0, 0, 200, 80, 0, 0, 200, 80),
            "",
            font,
        )
    finally:
        render.destroy(target)


@pytest.mark.workflow_fluids
def test_render_world_pipeline_channel_overlay_and_save(
    headless_registry,
    mock_board,
    tmp_path,
):
    """
    Verify end-to-end live software rendering across background, normal and
    aquatic-modulated assets, foreground, tint channels, dim/superimpose, and PNG export.
    """
    crate = mock_board.instances(AssetInstances.CRATES.value)[0]
    crate.state.position = Position(x=16, y=16)
    crate.state.mutators.triggers.submerged = False

    player = mock_board.player()
    player.state.position = Position(x=48, y=32)
    player.state.mutators.triggers.submerged = True

    bounds = Dimensions(w=128, l=128)
    active_assets, _ = render.assemble(
        [crate, player],
        headless_registry,
        Position(x=0, y=0),
        bounds,
    )
    assert len(active_assets) >= 3  # crate + split upper/lower submerged player slices

    bg = render.canvas(128, 128, opaque=True)
    fg = render.canvas(128, 128, opaque=False)
    target = render.canvas(128, 128, opaque=True)
    out_file = tmp_path / "rendered.png"

    try:
        # Render to custom target with both normal and color/alpha-modulated assets
        render.render(bg, fg, active_assets, 0, 0, 128, 128, target=target)
        render.channel(
            [(ChannelTypes.TINT.value, 10, 10, 32, 32, 0, 0, 0, 110)],
            0,
            0,
            target=target,
        )

        # Render onto default headless backbuffer with negative centering offsets + UI overlays
        render.render(bg, fg, active_assets, -16, -16, 128, 128)
        render.dim(0, 0, 0, 120)
        render.superimpose([(bg, 0, 0, 32, 32, 0, 0, 32, 32)])
        render.present()

        # Export custom target and verify valid PNG header + IHDR dimensions
        render.save(str(out_file), 128, 128, target=target)
        raw = out_file.read_bytes()
        assert raw[:8] == b"\x89PNG\r\n\x1a\n"
        width, height = struct.unpack(">II", raw[16:24])
        assert (width, height) == (128, 128)
    finally:
        render.destroy(bg)
        render.destroy(fg)
        render.destroy(target)


def test_assemble_elevation_none_normalized_to_zero(headless_registry, mock_board):
    """
    Verify assemble() normalizes state.elevation=None to tier 0, sorting ahead
    of elevation=1 even when ground_y is larger.
    """
    crate = mock_board.instances(AssetInstances.CRATES.value)[0]
    tree = mock_board.instances(AssetInstances.TREES.value)[0]

    tree.state.elevation = 1
    tree.state.position = Position(x=120, y=10)
    tree.state.anchor = 0
    tree.state.mutators.triggers.submerged = False
    tree.properties.priority = 0

    crate_y = 10 + tree.dimensions.l + 40
    crate.state.elevation = None
    crate.state.position = Position(x=10, y=crate_y)
    crate.state.anchor = 0
    crate.state.mutators.triggers.submerged = False
    crate.properties.priority = 0

    bounds = Dimensions(
        w=max(480, 120 + tree.dimensions.w + 50),
        l=max(480, crate_y + crate.dimensions.l + 50),
    )

    active_assets, _ = render.assemble(
        [tree, crate],
        headless_registry,
        Position(x=0, y=0),
        bounds,
    )

    assert len(active_assets) == 2
    assert (active_assets[0][5], active_assets[0][6]) == (10, crate_y)
    assert (active_assets[1][5], active_assets[1][6]) == (120, 10)


def test_assemble_stability_preserves_insertion_order(headless_registry, mock_board):
    """
    Verify coplanar assets with identical (elevation, substrate, ground_y, priority)
    preserve deterministic input order via the C-loop index tie-breaker.
    """
    crate = mock_board.instances(AssetInstances.CRATES.value)[0]
    tree = mock_board.instances(AssetInstances.TREES.value)[0]

    target_ground_y = max(crate.dimensions.l, tree.dimensions.l) + 50
    for asset, x_pos in ((crate, 10), (tree, 120)):
        asset.state.elevation = 0
        asset.state.position = Position(x=x_pos, y=target_ground_y - asset.dimensions.l)
        asset.state.anchor = 0
        asset.state.mutators.triggers.submerged = False
        asset.properties.priority = 0

    bounds = Dimensions(
        w=max(480, 120 + tree.dimensions.w + 50),
        l=max(480, target_ground_y + 50),
    )

    forward, _ = render.assemble([crate, tree], headless_registry, Position(0, 0), bounds)
    reverse, _ = render.assemble([tree, crate], headless_registry, Position(0, 0), bounds)

    assert [a[5] for a in forward] == [10, 120]
    assert [a[5] for a in reverse] == [120, 10]


@pytest.mark.workflow_fluids
def test_assemble_fluid_bypasses_broad_phase_culling(headless_registry, mock_board):
    """
    Verify Fluids bypass broad-phase culling so streams originating outside the
    64px cull margin still emit narrow-phase visible tiles entering the viewport.
    """
    fluid = mock_board.instances(AssetInstances.FLUIDS.value)[0]
    tile_l = fluid.dimensions.l

    # Origin sits far above the viewport (well outside pov.y - 64)
    origin_y = -tile_l * 6
    fluid.state.position = Position(x=64, y=origin_y)
    fluid.state.animation.frame = 0
    fluid.state.source = Directions.DOWN.value
    # Extend 8 tiles down so 2 tiles enter [0, 480]
    fluid.state.length = tile_l * 8
    fluid.state.pool = None
    fluid.state.branches = []
    fluid.state.mutators.triggers.submerged = False
    fluid.state._keys.clear()

    active_assets, _ = render.assemble(
        [fluid],
        headless_registry,
        Position(x=0, y=0),
        Dimensions(w=480, l=480),
    )

    # Tiles at y=0 and y=tile_l are inside viewport (plus boundary-touching y=-tile_l since dy+sl >= 0)
    emitted_ys = [entry[6] for entry in active_assets]
    assert 0 in emitted_ys
    assert tile_l in emitted_ys
    assert origin_y not in emitted_ys


def test_assemble_cull_margin_retains_offset_expression_in_viewport(
    headless_registry,
    mock_board,
):
    """
    Verify broad-phase _CULL_MARGIN keeps an off-screen sprite whose offset
    expression projects back into the visible viewport while narrow-phase culls
    the off-screen body frame.
    """
    sprite = mock_board.instances(AssetInstances.SPRITES.value)[0]
    bounds = Dimensions(w=480, l=480)

    # Body origin lies 10px below viewport bottom (within 64px broad-phase margin)
    sprite.state.position = Position(x=100, y=bounds.l + 10)
    sprite.state.mutators.triggers.submerged = False
    sprite.state.slots.equipment.armor = None
    sprite.state.slots.equipment.utility = None
    sprite.state.slots.equipment.tool = None
    sprite.state.slots.equipment.weapon = None
    sprite.state.slots.equipment.shield = None
    sprite.state.psyche.expression = AttachmentState(
        id=ExpressionsPalette.BUBBLES.value,
        layer="0",
        icon="loquacity",
        offset=Position(x=0, y=-40),
        ttl=30,
    )

    active_assets, _ = render.assemble(
        [sprite],
        headless_registry,
        Position(x=0, y=0),
        bounds,
    )

    # Body frame (dy=490 > 480) is culled; offset expression (dy=450 <= 480) is emitted
    assert len(active_assets) == 1
    assert (active_assets[0][5], active_assets[0][6]) == (100, bounds.l - 30)


def test_assemble_skips_unindexed_frame_keys(headless_registry, mock_board):
    """
    Verify assemble() gracefully skips assets whose resolved frame key is
    missing from the Registry.
    """
    crate = mock_board.instances(AssetInstances.CRATES.value)[0]
    crate.state.position = Position(x=32, y=32)
    crate.state.material = "nonexistent-material"
    crate.state.mutators.triggers.submerged = False

    active_assets, active_channels = render.assemble(
        [crate],
        headless_registry,
        Position(x=0, y=0),
        Dimensions(w=480, l=480),
    )

    assert active_assets == []
    assert active_channels == []