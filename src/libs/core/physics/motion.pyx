# cython: language_level=3
"""
@domain.system
@domain.logic
@app.library
@physics.motion

# Ontology: Libraries - libs.core.physics.motion

Symplectic Euler integration, surface friction decay, kinematics, and dynamics.
"""
from libc.math cimport sqrt

from libs.core.models cimport (
    Position,
    Velocity
)


cpdef void integrate(list bodies, float delta):
    """
    Executes Symplectic Euler integration over typed `(Position, Velocity)` pairs
    with native C sub-pixel truncation.
    """
    cdef int shift
    cdef Position p
    cdef Velocity v
    cdef tuple pair
    cdef object item

    for item in bodies:
        pair = item
        p = pair[0]
        v = pair[1]

        p.rx += v.vx * delta
        p.ry += v.vy * delta

        if p.rx >= 1.0 or p.rx <= -1.0:
            shift = <int>p.rx
            p.x += shift
            p.rx -= shift

        if p.ry >= 1.0 or p.ry <= -1.0:
            shift = <int>p.ry
            p.y += shift
            p.ry -= shift


cpdef void friction(Velocity vel, float fric, float delta):
    """
    Decays velocity vector magnitudes linearly using environment tile friction.
    """
    cdef float dv = fric * delta
    cdef float vx = vel.vx
    cdef float vy = vel.vy
    cdef float vmag = sqrt((vx * vx) + (vy * vy))

    if vmag <= 0.0:
        return

    if dv >= vmag:
        vel.vx = 0.0
        vel.vy = 0.0
        return

    vel.vx -= (vx / vmag) * dv
    vel.vy -= (vy / vmag) * dv


cpdef void kinematics(Velocity vel, float ix, float iy, float speed):
    """
    Snaps inactive axes to zero and applies strictly normalized target velocities.
    """
    cdef float mag

    if ix != 0.0 and iy == 0.0:
        vel.vy = 0.0
    if iy != 0.0 and ix == 0.0:
        vel.vx = 0.0

    if ix == 0.0 and iy == 0.0:
        vel.vx = 0.0
        vel.vy = 0.0
        return

    mag = sqrt((ix * ix) + (iy * iy))
    vel.vx = (ix / mag) * speed
    vel.vy = (iy / mag) * speed


cpdef void dynamics(
    Velocity vel,
    float sx,
    float sy,
    float tx,
    float ty,
    float speed,
    float impulse,
    float delta
):
    """
    Calculates dynamic acceleration vectors towards a target coordinate,
    clamping maximum magnitude or snapping to exact single-tick arrival bounds.
    """
    cdef float dx = tx - sx
    cdef float dy = ty - sy
    cdef float mag, vmag

    if dx == 0.0 and dy == 0.0:
        vel.vx = 0.0
        vel.vy = 0.0
        return

    mag = sqrt((dx * dx) + (dy * dy))

    if mag < speed * delta:
        vel.vx = dx / delta
        vel.vy = dy / delta
        return

    vel.vx += (dx / mag) * impulse * delta
    vel.vy += (dy / mag) * impulse * delta

    vmag = sqrt((vel.vx * vel.vx) + (vel.vy * vel.vy))
    if vmag > speed:
        vel.vx = (vel.vx / vmag) * speed
        vel.vy = (vel.vy / vmag) * speed