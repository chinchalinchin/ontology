"""
@domain.test
@test.unit
@app.library
@workflow.collisions

# Ontology: Tests - tests.unit.libs.core.physics.test_collisions

Unit tests for the Cython Physics Collision Resolution Library.
"""
# External Libraries
import pytest

# Cython Libraries
from libs.core.models import (
    Dimensions,
    Hitbox,
    Position,
    Velocity,
)
import libs.core.physics.collisions as collisions

# -----------------------------------------------------

pytestmark = [
    pytest.mark.app_library,
    pytest.mark.workflow_collisions,
]

# ----------------------------------------------------------------------------------------
# NARROW-PHASE COLLIDE RESOLUTION TESTS
# ----------------------------------------------------------------------------------------


def test_collisions_collide_dynamic_x_axis():
    w, l, overlap = 32, 32, 8
    hb = Hitbox(Position(0, 0), Dimensions(w, l))
    pos1 = Position(0, 0)
    pos2 = Position(w - overlap, 0)
    v1, v2, mass = 10.0, -10.0, 5.0
    vel1 = Velocity(v1, 0.0)
    vel2 = Velocity(v2, 0.0)

    collisions.collide(pos1, hb, vel1, mass, False, pos2, hb, vel2, mass, False)

    assert pos2.x - pos1.x == w
    assert pos1.x == -(overlap // 2)
    assert pos2.x == (w - overlap) + (overlap // 2)
    assert vel1.vx == v2
    assert vel2.vx == v1


def test_collisions_collide_dynamic_y_axis():
    w, l, overlap = 32, 32, 8
    hb = Hitbox(Position(0, 0), Dimensions(w, l))
    pos1 = Position(0, l - overlap)
    pos2 = Position(0, 0)
    v1, v2, mass = -20.0, 10.0, 5.0
    vel1 = Velocity(0.0, v1)
    vel2 = Velocity(0.0, v2)

    collisions.collide(pos1, hb, vel1, mass, False, pos2, hb, vel2, mass, False)

    assert pos1.y - pos2.y == l
    assert vel1.vy == v2
    assert vel2.vy == v1


def test_collisions_collide_unequal_mass_elastic_transfer():
    w, overlap = 32, 6
    hb = Hitbox(Position(0, 0), Dimensions(w, w))
    pos1 = Position(0, 0)
    pos2 = Position(w - overlap, 0)
    m1, m2 = 10.0, 5.0
    v1, v2 = 15.0, -15.0
    vel1 = Velocity(v1, 0.0)
    vel2 = Velocity(v2, 0.0)

    expected_v1f = (v1 * (m1 - m2) + 2.0 * m2 * v2) / (m1 + m2)
    expected_v2f = (v2 * (m2 - m1) + 2.0 * m1 * v1) / (m1 + m2)

    collisions.collide(pos1, hb, vel1, m1, False, pos2, hb, vel2, m2, False)

    assert pos2.x - pos1.x == w
    assert pytest.approx(vel1.vx, rel=1e-5) == expected_v1f
    assert pytest.approx(vel2.vx, rel=1e-5) == expected_v2f


def test_collisions_collide_single_pixel_overlap():
    w = 32
    hb = Hitbox(Position(0, 0), Dimensions(w, w))
    pos1 = Position(0, 0)
    pos2 = Position(w - 1, 0)
    vel1 = Velocity(10.0, 0.0)
    vel2 = Velocity(-10.0, 0.0)

    collisions.collide(pos1, hb, vel1, 1.0, False, pos2, hb, vel2, 1.0, False)

    assert pos2.x - pos1.x == w
    assert vel1.vx == -10.0
    assert vel2.vx == 10.0


def test_collisions_collide_static_vs_dynamic_inverts_velocity():
    w, overlap = 32, 12
    hb = Hitbox(Position(0, 0), Dimensions(w, w))
    pos_static = Position(0, 0)
    pos_dyn = Position(w - overlap, 0)
    vx, vy = -15.0, 5.0
    vel_dyn = Velocity(vx, vy)

    collisions.collide(pos_static, hb, None, 0.0, False, pos_dyn, hb, vel_dyn, 5.0, False)

    assert pos_static.x == 0
    assert pos_dyn.x == w
    assert vel_dyn.vx == -vx
    assert vel_dyn.vy == vy


def test_collisions_collide_dynamic_vs_static_y_axis():
    w, overlap = 32, 12
    hb = Hitbox(Position(0, 0), Dimensions(w, w))
    pos_dyn = Position(0, 0)
    pos_static = Position(0, w - overlap)
    vx, vy = 5.0, 15.0
    vel_dyn = Velocity(vx, vy)

    collisions.collide(pos_dyn, hb, vel_dyn, 5.0, False, pos_static, hb, None, 0.0, False)

    assert pos_dyn.y == -overlap
    assert pos_static.y == w - overlap
    assert vel_dyn.vx == vx
    assert vel_dyn.vy == -vy


def test_collisions_collide_kinematic_preserves_velocity():
    w, overlap = 32, 8
    hb = Hitbox(Position(0, 0), Dimensions(w, w))
    pos_player = Position(0, 0)
    pos_crate = Position(w - overlap, 0)
    player_vx = 50.0
    vel_player = Velocity(player_vx, 0.0)
    vel_crate = Velocity(0.0, 0.0)

    collisions.collide(
        pos_player, hb, vel_player, 5.0, True,
        pos_crate, hb, vel_crate, 5.0, False,
    )

    assert pos_crate.x - pos_player.x == w
    assert vel_player.vx == player_vx
    assert vel_crate.vx == player_vx


def test_collisions_collide_coincident_centers_and_static_pair():
    hb = Hitbox(Position(0, 0), Dimensions(32, 32))
    pos1 = Position(10, 10)
    pos2 = Position(10, 10)
    vel1 = Velocity(0.0, 0.0)
    vel2 = Velocity(0.0, 0.0)

    # Static + Static is a no-op
    collisions.collide(pos1, hb, vel1, 0.0, False, pos2, hb, vel2, 0.0, False)
    assert pos1.x == 10 and pos2.x == 10

    # Dynamic coincident centers fallback separates along X
    collisions.collide(pos1, hb, vel1, 5.0, False, pos2, hb, vel2, 5.0, False)
    assert pos1.x < pos2.x


def test_collisions_collide_separating_velocities_and_subpixel_carry_reset():
    w, overlap = 32, 8
    hb = Hitbox(Position(0, 0), Dimensions(w, w))
    pos1 = Position(0, 0, rx=0.75, ry=0.40)
    pos2 = Position(w - overlap, 0, rx=-0.60, ry=0.30)
    v1, v2 = -10.0, 10.0
    vel1 = Velocity(v1, 0.0)
    vel2 = Velocity(v2, 0.0)

    collisions.collide(pos1, hb, vel1, 5.0, False, pos2, hb, vel2, 5.0, False)

    assert pos2.x - pos1.x == w
    assert pos1.rx == 0.0
    assert pos2.rx == 0.0
    assert pytest.approx(pos1.ry, rel=1e-5) == 0.40
    assert pytest.approx(pos2.ry, rel=1e-5) == 0.30
    assert vel1.vx == v1
    assert vel2.vx == v2


# ----------------------------------------------------------------------------------------
# CONSTRAIN TESTS
# ----------------------------------------------------------------------------------------


def test_collisions_constrain_x_and_y_axes_with_subpixel_carry_clearing():
    w, l = 32, 32
    hb = Hitbox(Position(0, 0), Dimensions(w, l))

    # X-axis overlap: clears rx, preserves ry, inverts vx
    overlap_x = 4
    pos_x = Position(0, 0, rx=0.85, ry=0.35)
    vel_x = Velocity(25.0, 10.0)
    collisions.constrain(pos_x, hb, vel_x, False, w - overlap_x, 0, 10, l)

    assert pos_x.x == -overlap_x
    assert pos_x.rx == 0.0
    assert pytest.approx(pos_x.ry, rel=1e-5) == 0.35
    assert vel_x.vx == -25.0
    assert vel_x.vy == 10.0

    # Y-axis overlap with kinematic entity: clears ry, preserves rx and velocity
    overlap_y = 4
    pos_y = Position(0, 10, rx=-0.45, ry=-0.70)
    vel_y = Velocity(5.0, -25.0)
    collisions.constrain(pos_y, hb, vel_y, True, 0, 0, w, 10 + overlap_y)

    assert pos_y.y == 10 + overlap_y
    assert pytest.approx(pos_y.rx, rel=1e-5) == -0.45
    assert pos_y.ry == 0.0
    assert vel_y.vx == 5.0
    assert vel_y.vy == -25.0


def test_collisions_constrain_non_overlapping_and_null_velocity():
    hb = Hitbox(Position(0, 0), Dimensions(32, 32))

    # Non-overlapping boundary is a complete no-op
    pos_clear = Position(0, 0, rx=0.5, ry=0.5)
    vel_clear = Velocity(20.0, 15.0)
    collisions.constrain(pos_clear, hb, vel_clear, False, 100, 100, 32, 32)

    assert pos_clear == Position(0, 0)
    assert pytest.approx(pos_clear.rx, rel=1e-5) == 0.5
    assert pytest.approx(pos_clear.ry, rel=1e-5) == 0.5
    assert vel_clear == Velocity(20.0, 15.0)

    # Overlapping boundary with vel=None separates cleanly and clears carry
    pos_null_vel = Position(0, 0, rx=0.9, ry=0.2)
    collisions.constrain(pos_null_vel, hb, None, False, 31, 0, 16, 32)
    assert pos_null_vel.x == -1
    assert pos_null_vel.rx == 0.0
    assert pytest.approx(pos_null_vel.ry, rel=1e-5) == 0.2


def test_collisions_constrain_coincident_center_fallback():
    hb = Hitbox(Position(0, 0), Dimensions(32, 32))
    pos = Position(10, 10, rx=0.5, ry=0.5)
    vel = Velocity(20.0, 0.0)

    collisions.constrain(pos, hb, vel, False, 10, 10, 32, 32)

    assert pos.x < 10
    assert pos.rx == 0.0
    assert vel.vx == -20.0


# ----------------------------------------------------------------------------------------
# EJECT TESTS
# ----------------------------------------------------------------------------------------


def test_collisions_eject_guards_and_non_overlapping():
    hb = Hitbox(Position(0, 0), Dimensions(32, 32))
    static_far = (200, 200, 32, 32, [hb])
    static_near = (20, 0, 32, 32, [hb])
    pos = Position(0, 0, rx=0.4, ry=0.4)

    assert collisions.eject(pos, [], [static_near]) is False
    assert collisions.eject(pos, [hb], []) is False
    assert collisions.eject(pos, [hb], [static_near], max_iters=0) is False
    assert collisions.eject(pos, [hb], [static_far]) is False
    assert pos == Position(0, 0)
    assert pytest.approx(pos.rx, rel=1e-5) == 0.4


def test_collisions_eject_single_static_and_subpixel_clear():
    w, overlap = 32, 10
    hb = Hitbox(Position(0, 0), Dimensions(w, w))
    pos = Position(0, 0, rx=0.75, ry=0.25)
    statics = [(w - overlap, 0, w, w, [hb])]

    ejected = collisions.eject(pos, [hb], statics)

    assert ejected is True
    assert pos.x == -overlap
    assert pos.y == 0
    assert pos.rx == 0.0
    assert pytest.approx(pos.ry, rel=1e-5) == 0.25


def test_collisions_eject_chained_multi_iteration_and_max_iters_cap():
    w = 32
    hb = Hitbox(Position(0, 0), Dimensions(w, w))
    # Order [static_b, static_a] forces pass 1 to eject out of static_a into static_b,
    # and pass 2 to eject vertically clear of static_b.
    static_b = (-34, 29, w, w, [hb])
    static_a = (24, 0, w, w, [hb])
    statics = [static_b, static_a]

    # Single iteration resolves static_a only
    pos_capped = Position(0, 0, rx=0.5, ry=0.5)
    assert collisions.eject(pos_capped, [hb], statics, max_iters=1) is True
    assert pos_capped == Position(-8, 0)
    assert pos_capped.rx == 0.0
    assert pytest.approx(pos_capped.ry, rel=1e-5) == 0.5

    # Default multi-iteration pass resolves clear of both obstacles
    pos_full = Position(0, 0, rx=0.5, ry=0.5)
    assert collisions.eject(pos_full, [hb], statics, max_iters=4) is True
    assert pos_full == Position(-8, -3)
    assert pos_full.rx == 0.0
    assert pos_full.ry == 0.0


def test_collisions_eject_compound_and_degenerate_hitboxes():
    hb_primary = Hitbox(Position(0, 0), Dimensions(10, 10))
    hb_secondary = Hitbox(Position(40, 0), Dimensions(20, 20))
    hb_zero = Hitbox(Position(0, 0), Dimensions(0, 10))

    obs_hb = Hitbox(Position(0, 0), Dimensions(20, 20))
    statics = [
        (0, 0, 10, 10, []),
        (0, 0, 10, 10, [hb_zero]),
        (55, 0, 20, 20, [obs_hb]),
    ]
    pos = Position(0, 0)

    assert collisions.eject(pos, [hb_zero, hb_primary, hb_secondary], statics) is True
    assert pos.x + hb_secondary.position.x + hb_secondary.dimensions.w <= 55