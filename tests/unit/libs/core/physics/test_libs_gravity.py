"""
@domain.test
@test.unit
@app.library
@physics.fields
@workflow.gravity

# Ontology: Tests - tests.unit.libs.core.physics.test_gravity

Unit tests for the Cython Physics Elevation Gravity Library.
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
import libs.core.physics.gravity as gravity

# -----------------------------------------------------

pytestmark = [
    pytest.mark.app_library,
    pytest.mark.physics_fields,
    pytest.mark.workflow_gravity,
]

# ----------------------------------------------------------------------------------------
# SUBSTRATE SUPPORT TESTS
# ----------------------------------------------------------------------------------------


def test_gravity_supported_with_hitboxes_and_empty_substrates():
    hb = Hitbox(Position(4, 4), Dimensions(24, 24))
    support = [(20, 20, 64, 64)]

    # Empty support list is never supported
    assert gravity.supported(0, 0, 32, 32, [hb], []) is False

    # Hitbox [4, 28) x [4, 28) overlaps [20, 84) x [20, 84)
    assert gravity.supported(0, 0, 32, 32, [hb], support) is True

    # Half-open edge touching: hitbox right edge == support left edge (20) is disjoint
    assert gravity.supported(-8, 0, 32, 32, [hb], support) is False


def test_gravity_supported_fallback_aabb_and_degenerate_dimensions():
    support = [(100, 100, 32, 32)]

    # Fallback AABB [90, 122) x [90, 122) overlaps [100, 132) x [100, 132)
    assert gravity.supported(90, 90, 32, 32, [], support) is True

    # Half-open boundary touching [68, 100) vs [100, 132) is disjoint
    assert gravity.supported(68, 100, 32, 32, [], support) is False

    # Zero or negative fallback dimensions return False
    assert gravity.supported(110, 110, 0, 32, [], support) is False
    assert gravity.supported(110, 110, 32, 0, [], support) is False


# ----------------------------------------------------------------------------------------
# FREEFALL & DISCRETE TIER STEPPING TESTS
# ----------------------------------------------------------------------------------------


def test_gravity_step_freefall_sub_tier_and_terminal_velocity_clamp():
    hb = Hitbox(Position(0, 0), Dimensions(32, 32))
    g_acc, terminal_v, tier_drop, delta = 1000.0, 500.0, 55, 0.1
    vx_initial = 25.0

    # Sub-tier fall accelerates vy, preserves vx, and leaves pos.y for motion.integrate
    pos = Position(100, 100)
    vel = Velocity(vx_initial, 0.0)
    elev, desc, falling, landed = gravity.step_freefall(
        pos, vel, 2, 0.0, 32, 32, [hb], {}, g_acc, terminal_v, tier_drop, delta,
    )

    expected_vy = g_acc * delta
    expected_step = int(expected_vy * delta)
    assert (elev, falling, landed) == (2, True, False)
    assert pytest.approx(desc, rel=1e-5) == float(expected_step)
    assert pytest.approx(vel.vy, rel=1e-5) == expected_vy
    assert vel.vx == vx_initial
    assert pos.y == 100

    # Terminal velocity clamp
    vel_fast = Velocity(vx_initial, terminal_v - 20.0)
    elev_c, desc_c, falling_c, landed_c = gravity.step_freefall(
        Position(100, 100), vel_fast, 2, 0.0, 32, 32, [hb], {}, g_acc, terminal_v, tier_drop, delta,
    )

    assert pytest.approx(vel_fast.vy, rel=1e-5) == terminal_v
    assert (elev_c, falling_c, landed_c) == (2, True, False)
    assert pytest.approx(desc_c, rel=1e-5) == float(int(terminal_v * delta))


def test_gravity_step_freefall_lands_on_supported_elevated_tier():
    hb = Hitbox(Position(0, 0), Dimensions(32, 32))
    tier_drop, g_acc, terminal_v, delta = 55, 1000.0, 500.0, 0.1
    orig_y, descension = 100, 40.0
    rem_to_tier = int(tier_drop - descension)
    vx_initial = 30.0

    pos = Position(100, orig_y, rx=0.0, ry=0.5)
    vel = Velocity(vx_initial, 200.0)
    support_map = {1: [(90, orig_y + rem_to_tier, 64, 64)]}

    elev, desc, falling, landed = gravity.step_freefall(
        pos, vel, 2, descension, 32, 32, [hb], support_map, g_acc, terminal_v, tier_drop, delta,
    )

    assert (elev, desc, falling, landed) == (1, 0.0, False, True)
    assert pos.y == orig_y + rem_to_tier
    assert pos.ry == 0.0
    assert vel.vy == 0.0
    assert vel.vx == vx_initial


def test_gravity_step_freefall_continues_through_unsupported_intermediate_tier():
    hb = Hitbox(Position(0, 0), Dimensions(32, 32))
    tier_drop, g_acc, terminal_v, delta = 55, 1000.0, 500.0, 0.1
    orig_y, descension = 100, 40.0
    rem_to_tier = int(tier_drop - descension)

    pos = Position(100, orig_y, rx=0.0, ry=0.5)
    vel = Velocity(20.0, 200.0)
    expected_vy = 200.0 + g_acc * delta
    expected_step = int(0.5 + expected_vy * delta)
    support_map = {1: [(500, 500, 32, 32)]}

    elev, desc, falling, landed = gravity.step_freefall(
        pos, vel, 2, descension, 32, 32, [hb], support_map, g_acc, terminal_v, tier_drop, delta,
    )

    assert (elev, falling, landed) == (1, True, False)
    assert pytest.approx(desc, rel=1e-5) == float(expected_step - rem_to_tier)
    # Restored to orig_y so subsequent motion.integrate applies the full step once
    assert pos.y == orig_y
    assert pytest.approx(vel.vy, rel=1e-5) == expected_vy


def test_gravity_step_freefall_lands_unconditionally_at_ground_and_multi_tier():
    hb = Hitbox(Position(0, 0), Dimensions(32, 32))
    tier_drop, terminal_v = 55, 500.0

    # Single-tier drop E=1 -> E=0 lands without any support_map entry
    orig_y = 100
    descension = 45.0
    rem = int(tier_drop - descension)
    pos_1 = Position(100, orig_y)
    vel_1 = Velocity(15.0, 200.0)

    elev, desc, falling, landed = gravity.step_freefall(
        pos_1, vel_1, 1, descension, 32, 32, [hb], {}, 0.0, terminal_v, tier_drop, 0.1,
    )
    assert (elev, desc, falling, landed) == (0, 0.0, False, True)
    assert pos_1.y == orig_y + rem
    assert pos_1.ry == 0.0
    assert vel_1.vy == 0.0
    assert vel_1.vx == 15.0

    # Multi-tier single-tick drop E=2 -> E=0 clamps to exact 2 * tier_drop intercept
    pos_2 = Position(100, orig_y)
    vel_2 = Velocity(0.0, terminal_v)
    elev_m, desc_m, falling_m, landed_m = gravity.step_freefall(
        pos_2, vel_2, 2, 0.0, 32, 32, [hb], {}, 0.0, terminal_v, tier_drop, 0.25,
    )
    assert (elev_m, desc_m, falling_m, landed_m) == (0, 0.0, False, True)
    assert pos_2.y == orig_y + (2 * tier_drop)
    assert pos_2.ry == 0.0
    assert vel_2.vy == 0.0


def test_gravity_step_freefall_ground_elevation_guard():
    hb = Hitbox(Position(0, 0), Dimensions(32, 32))
    pos = Position(100, 100)
    vel = Velocity(0.0, 100.0)

    elev, desc, falling, landed = gravity.step_freefall(
        pos, vel, 0, 0.0, 32, 32, [hb], {}, 0.0, 500.0, 55, 1.0,
    )

    assert elev == 0
    assert falling is True
    assert landed is False
    assert pos.y == 100