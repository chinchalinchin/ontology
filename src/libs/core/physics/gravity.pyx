# cython: language_level=3
"""
@domain.system
@domain.logic
@app.library
@physics.fields
@workflow.gravity

# Ontology: Libraries - libs.core.physics.gravity

Orthographic elevation substrate support checks and discrete multi-tier freefall.
"""
from libs.core.models cimport (
    Position,
    Velocity
)
from libs.core.math.geometry cimport c_bounded


cdef inline bint _c_supported(
    int ax,
    int ay,
    int aw,
    int al,
    list hitboxes,
    list support_aabbs
):
    """
    Evaluates whether an entity's active hitboxes (or fallback bounding box
    (ax, ay, aw, al) when hitboxes is empty) overlap any walkable AABB
    (sx, sy, sw, sl) in `support_aabbs`.
    """
    cdef int sx, sy, sw, sl
    cdef tuple aabb
    cdef object item

    if not support_aabbs:
        return False

    if hitboxes:
        for item in support_aabbs:
            aabb = item
            if c_bounded(ax, ay, hitboxes, aabb[0], aabb[1], aabb[2], aabb[3]):
                return True
        return False

    if aw <= 0 or al <= 0:
        return False

    for item in support_aabbs:
        aabb = item
        sx = aabb[0]
        sy = aabb[1]
        sw = aabb[2]
        sl = aabb[3]
        if ax < sx + sw and ax + aw > sx and ay < sy + sl and ay + al > sy:
            return True

    return False


cpdef bint supported(
    int ax,
    int ay,
    int aw,
    int al,
    list hitboxes,
    list support_aabbs
):
    """
    Returns True if any active hitbox (or fallback bounding box (ax, ay, aw, al))
    intersects a walkable substrate AABB in `support_aabbs`.
    """
    return _c_supported(ax, ay, aw, al, hitboxes, support_aabbs)


cpdef tuple step_freefall(
    Position pos,
    Velocity vel,
    int elevation,
    float descension,
    int aw,
    int al,
    list hitboxes,
    dict support_map,
    float gravity,
    float terminal_v,
    int tier_drop,
    float delta
):
    """
    Integrates gravitational acceleration along +Y and evaluates discrete
    elevation plane crossings (E -> E - 1 per `tier_drop`).
    Returns `(new_elevation, new_descension, still_falling, landed)`.
    """
    cdef float next_vy = vel.vy + (gravity * delta)
    if next_vy > terminal_v:
        next_vy = terminal_v
    vel.vy = next_vy

    cdef double total_ry = pos.ry + (vel.vy * delta)
    cdef int step_y = <int>total_ry
    cdef int rem_to_tier = <int>(tier_drop - descension)

    cdef int orig_y, rem_y, advanced_y
    cdef bint landed = False
    cdef list tier_aabbs

    if step_y < rem_to_tier or elevation <= 0:
        return (elevation, descension + <float>step_y, True, False)

    orig_y = pos.y
    rem_y = step_y
    advanced_y = 0

    while rem_y >= rem_to_tier and elevation > 0:
        advanced_y += rem_to_tier
        rem_y -= rem_to_tier
        pos.y = orig_y + advanced_y
        elevation -= 1

        if elevation <= 0:
            landed = True
        else:
            tier_aabbs = support_map.get(elevation)
            landed = _c_supported(pos.x, pos.y, aw, al, hitboxes, tier_aabbs)

        if landed:
            pos.ry = 0.0
            vel.vy = 0.0
            return (elevation, 0.0, False, True)

        rem_to_tier = tier_drop

    # Unsupported at intermediate plane: restore y for full motion.integrate step
    pos.y = orig_y
    return (elevation, <float>rem_y, True, False)