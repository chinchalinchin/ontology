"""
@domain.test
@test.unit
@app.library
@physics.motion

# Ontology: Tests - tests.unit.libs.core.physics.test_motion

Unit tests for the Cython Physics Motion Integration Library.
"""
# External Libraries
import pytest

# Cython Libraries
from libs.core.models import (
    Position,
    Velocity,
)
import libs.core.physics.motion as motion

# -----------------------------------------------------

pytestmark = [
    pytest.mark.app_library,
    pytest.mark.physics_motion,
]

# ----------------------------------------------------------------------------------------
# SYMPLECTIC EULER INTEGRATION TESTS
# ----------------------------------------------------------------------------------------


def test_motion_integrate_typed_pairs():
    pos1 = Position(0, 0)
    vel1 = Velocity(10.0, -10.0)
    pos2 = Position(50, -20)
    vel2 = Velocity(-4.0, 8.0)
    delta = 0.5

    motion.integrate([(pos1, vel1), (pos2, vel2)], delta)

    assert pos1.x == int(vel1.vx * delta)
    assert pos1.y == int(vel1.vy * delta)
    assert pos1.rx == 0.0
    assert pos1.ry == 0.0

    assert pos2.x == 50 + int(vel2.vx * delta)
    assert pos2.y == -20 + int(vel2.vy * delta)
    assert pos2.rx == 0.0
    assert pos2.ry == 0.0


def test_motion_integrate_empty_bodies():
    motion.integrate([], 0.016)


def test_motion_integrate_subpixel_accumulation():
    start_x, start_y = 10, 20
    pos = Position(start_x, start_y)
    vel = Velocity(1.0, -1.0)

    motion.integrate([(pos, vel)], 0.4)
    assert pos.x == start_x
    assert pos.y == start_y
    assert pytest.approx(pos.rx, rel=1e-5) == 0.4
    assert pytest.approx(pos.ry, rel=1e-5) == -0.4

    motion.integrate([(pos, vel)], 0.8)
    assert pos.x == start_x + 1
    assert pos.y == start_y - 1
    assert pytest.approx(pos.rx, rel=1e-5) == 0.2
    assert pytest.approx(pos.ry, rel=1e-5) == -0.2


# ----------------------------------------------------------------------------------------
# FRICTION, KINEMATICS & DYNAMICS TESTS
# ----------------------------------------------------------------------------------------


def test_motion_friction_decay_zero_and_clamp():
    vel = Velocity(30.0, 40.0)  # magnitude = 50.0
    fric, delta = 20.0, 0.5     # dv = 10.0 -> magnitude = 40.0
    scale = (50.0 - fric * delta) / 50.0

    motion.friction(vel, fric, delta)
    assert pytest.approx(vel.vx, rel=1e-5) == 30.0 * scale
    assert pytest.approx(vel.vy, rel=1e-5) == 40.0 * scale

    # Zero friction leaves velocity unchanged
    vx_before, vy_before = vel.vx, vel.vy
    motion.friction(vel, 0.0, 1.0)
    assert vel.vx == vx_before
    assert vel.vy == vy_before

    # High friction clamps cleanly to 0.0 without negative overshoot
    motion.friction(vel, 500.0, 1.0)
    assert vel.vx == 0.0
    assert vel.vy == 0.0

    # Zero velocity remains 0.0
    motion.friction(vel, 10.0, 0.5)
    assert vel.vx == 0.0
    assert vel.vy == 0.0


def test_motion_kinematics_cardinal_diagonal_and_zero():
    vel = Velocity(12.0, 34.0)
    speed = 100.0

    # Horizontal-only input zeroes vy and sets vx to speed
    motion.kinematics(vel, 1.0, 0.0, speed)
    assert pytest.approx(vel.vx, rel=1e-5) == speed
    assert vel.vy == 0.0

    # Vertical-only input zeroes vx and sets vy to -speed
    motion.kinematics(vel, 0.0, -1.0, speed)
    assert vel.vx == 0.0
    assert pytest.approx(vel.vy, rel=1e-5) == -speed

    # Diagonal input normalizes vector magnitude to speed
    diag_speed = 50.0
    motion.kinematics(vel, 3.0, 4.0, diag_speed)
    assert pytest.approx(vel.vx, rel=1e-5) == (3.0 / 5.0) * diag_speed
    assert pytest.approx(vel.vy, rel=1e-5) == (4.0 / 5.0) * diag_speed

    # Zero input zeroes velocity
    motion.kinematics(vel, 0.0, 0.0, speed)
    assert vel.vx == 0.0
    assert vel.vy == 0.0


def test_motion_dynamics_acceleration_clamp_and_arrival():
    vel = Velocity(0.0, 0.0)
    speed, impulse, delta = 40.0, 50.0, 0.5

    # Accelerate toward (100, 0): vx = impulse * delta
    motion.dynamics(vel, 0.0, 0.0, 100.0, 0.0, speed, impulse, delta)
    assert pytest.approx(vel.vx, rel=1e-5) == impulse * delta
    assert vel.vy == 0.0

    # Second tick clamps magnitude to speed
    motion.dynamics(vel, 0.0, 0.0, 100.0, 0.0, speed, impulse, delta)
    assert pytest.approx(vel.vx, rel=1e-5) == speed

    # Single-tick arrival snap when distance < speed * delta
    remaining = 5.0
    motion.dynamics(vel, 100.0 - remaining, 0.0, 100.0, 0.0, speed, impulse, delta)
    assert pytest.approx(vel.vx, rel=1e-5) == remaining / delta

    # Coincident target zeroes velocity
    motion.dynamics(vel, 100.0, 0.0, 100.0, 0.0, speed, impulse, delta)
    assert vel.vx == 0.0
    assert vel.vy == 0.0