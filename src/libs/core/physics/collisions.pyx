# cython: language_level=3
"""
@domain.system
@domain.logic
@app.library
@workflow.collisions

# Ontology: Libraries - libs.core.physics.collisions

Narrow-phase collision resolution, boundary clamping, and static depenetration.
"""
from libs.core.models cimport (
    Position,
    Hitbox,
    Velocity
)
from libs.core.math.geometry cimport c_hitboxes_aabb


cdef inline int _separate_aabb(
    Position pos,
    Hitbox hb,
    int bx,
    int by,
    int bw,
    int bl
):
    """
    Resolves overlap between a dynamic hitbox and an immovable world-space AABB
    along the minimum penetration axis with a 1-pixel minimum shift, clearing
    stale sub-pixel carry on the resolved axis.
    Returns 0 if non-overlapping, 1 if separated along X, or 2 if separated along Y.
    """
    cdef float cx_a = pos.x + hb.position.x + hb.dimensions.w / 2.0
    cdef float cy_a = pos.y + hb.position.y + hb.dimensions.l / 2.0
    cdef float cx_b = bx + bw / 2.0
    cdef float cy_b = by + bl / 2.0

    cdef float dx = cx_b - cx_a
    cdef float dy = cy_b - cy_a
    if dx == 0.0 and dy == 0.0:
        dx = 1.0

    cdef float overlap_x = (hb.dimensions.w / 2.0 + bw / 2.0) - abs(dx)
    cdef float overlap_y = (hb.dimensions.l / 2.0 + bl / 2.0) - abs(dy)
    if overlap_x <= 0.0 or overlap_y <= 0.0:
        return 0

    cdef int shift
    if overlap_x < overlap_y:
        shift = <int>overlap_x
        if shift < 1:
            shift = 1
        if dx > 0.0:
            pos.x -= shift
        else:
            pos.x += shift
        pos.rx = 0.0
        return 1

    shift = <int>overlap_y
    if shift < 1:
        shift = 1
    if dy > 0.0:
        pos.y -= shift
    else:
        pos.y += shift
    pos.ry = 0.0
    return 2


cpdef void collide(
    Position pos1, Hitbox hb1, Velocity vel1, float m1, bint is_kinematic1,
    Position pos2, Hitbox hb2, Velocity vel2, float m2, bint is_kinematic2
):
    """
    Resolves spatial overlap via inverse-mass separation and applies 1D elastic
    momentum transfer along the collision normal only when bodies are approaching.
    """
    cdef float cx_a = pos1.x + hb1.position.x + hb1.dimensions.w / 2.0
    cdef float cy_a = pos1.y + hb1.position.y + hb1.dimensions.l / 2.0
    cdef float cx_b = pos2.x + hb2.position.x + hb2.dimensions.w / 2.0
    cdef float cy_b = pos2.y + hb2.position.y + hb2.dimensions.l / 2.0

    cdef float dx = cx_b - cx_a
    cdef float dy = cy_b - cy_a

    if dx == 0.0 and dy == 0.0:
        dx = 1.0

    cdef float overlap_x = (hb1.dimensions.w / 2.0 + hb2.dimensions.w / 2.0) - abs(dx)
    cdef float overlap_y = (hb1.dimensions.l / 2.0 + hb2.dimensions.l / 2.0) - abs(dy)

    if overlap_x <= 0.0 or overlap_y <= 0.0:
        return

    cdef float inv_m1 = 1.0 / m1 if m1 > 0.0 else 0.0
    cdef float inv_m2 = 1.0 / m2 if m2 > 0.0 else 0.0
    cdef float inv_total = inv_m1 + inv_m2

    if inv_total <= 0.0:
        return

    cdef float p1 = inv_m1 / inv_total
    cdef float p2 = inv_m2 / inv_total
    cdef int total_shift, ishift_1, ishift_2
    cdef float normal, v1, v2, v_rel, v1f, v2f

    if overlap_x < overlap_y:
        total_shift = <int>overlap_x
        if total_shift < 1:
            total_shift = 1
        if p1 <= p2:
            ishift_1 = <int>(total_shift * p1)
            ishift_2 = total_shift - ishift_1
        else:
            ishift_2 = <int>(total_shift * p2)
            ishift_1 = total_shift - ishift_2

        if dx > 0.0:
            normal = 1.0
            pos1.x -= ishift_1
            pos2.x += ishift_2
        else:
            normal = -1.0
            pos1.x += ishift_1
            pos2.x -= ishift_2

        if ishift_1 > 0:
            pos1.rx = 0.0
        if ishift_2 > 0:
            pos2.rx = 0.0

        v1 = vel1.vx if (vel1 is not None and m1 > 0.0) else 0.0
        v2 = vel2.vx if (vel2 is not None and m2 > 0.0) else 0.0
        v_rel = (v2 - v1) * normal
        if v_rel >= 0.0:
            return

        if m1 == 0.0:
            if vel2 is not None and not is_kinematic2:
                vel2.vx = -v2
        elif m2 == 0.0:
            if vel1 is not None and not is_kinematic1:
                vel1.vx = -v1
        else:
            v1f = (v1 * (m1 - m2) + 2.0 * m2 * v2) / (m1 + m2)
            v2f = (v2 * (m2 - m1) + 2.0 * m1 * v1) / (m1 + m2)

            if vel1 is not None and not is_kinematic1:
                vel1.vx = v1f
            if vel2 is not None and not is_kinematic2:
                vel2.vx = v2f
    else:
        total_shift = <int>overlap_y
        if total_shift < 1:
            total_shift = 1
        if p1 <= p2:
            ishift_1 = <int>(total_shift * p1)
            ishift_2 = total_shift - ishift_1
        else:
            ishift_2 = <int>(total_shift * p2)
            ishift_1 = total_shift - ishift_2

        if dy > 0.0:
            normal = 1.0
            pos1.y -= ishift_1
            pos2.y += ishift_2
        else:
            normal = -1.0
            pos1.y += ishift_1
            pos2.y -= ishift_2

        if ishift_1 > 0:
            pos1.ry = 0.0
        if ishift_2 > 0:
            pos2.ry = 0.0

        v1 = vel1.vy if (vel1 is not None and m1 > 0.0) else 0.0
        v2 = vel2.vy if (vel2 is not None and m2 > 0.0) else 0.0
        v_rel = (v2 - v1) * normal
        if v_rel >= 0.0:
            return

        if m1 == 0.0:
            if vel2 is not None and not is_kinematic2:
                vel2.vy = -v2
        elif m2 == 0.0:
            if vel1 is not None and not is_kinematic1:
                vel1.vy = -v1
        else:
            v1f = (v1 * (m1 - m2) + 2.0 * m2 * v2) / (m1 + m2)
            v2f = (v2 * (m2 - m1) + 2.0 * m1 * v1) / (m1 + m2)

            if vel1 is not None and not is_kinematic1:
                vel1.vy = v1f
            if vel2 is not None and not is_kinematic2:
                vel2.vy = v2f


cpdef void constrain(
    Position pos,
    Hitbox hb,
    Velocity vel,
    bint is_kinematic,
    int b_x,
    int b_y,
    int b_w,
    int b_l
):
    """
    Resolves overlap between a Dynamic Body and an infinitely massive Boundary,
    inverting the normal velocity component for non-kinematic bodies.
    """
    cdef int axis = _separate_aabb(pos, hb, b_x, b_y, b_w, b_l)
    if axis == 0 or vel is None or is_kinematic:
        return

    if axis == 1:
        vel.vx = -vel.vx
    else:
        vel.vy = -vel.vy


cpdef bint eject(
    Position pos,
    list mover_hbs,
    list statics,
    int max_iters=4
):
    """
    Iteratively ejects a dynamic entity clear of immovable static obstacles.
    Each entry in `statics` is an `(ox, oy, ow, ol, obs_hbs)` tuple.
    Returns True if any overlap was resolved.
    """
    if not mover_hbs or not statics or max_iters <= 0:
        return False

    cdef bint any_ejected = False
    cdef bint pass_ejected
    cdef int it, ox, oy
    cdef int mx = 0, my = 0, mw = 0, ml = 0
    cdef int sx = 0, sy = 0, sw = 0, sl = 0
    cdef tuple obs
    cdef list obs_hbs
    cdef Hitbox hb_a, hb_b
    cdef object obs_item, a_item, b_item

    for it in range(max_iters):
        pass_ejected = False
        if not c_hitboxes_aabb(pos.x, pos.y, mover_hbs, &mx, &my, &mw, &ml):
            break

        for obs_item in statics:
            obs = obs_item
            obs_hbs = obs[4]
            if not obs_hbs:
                continue
            ox = obs[0]
            oy = obs[1]

            if not c_hitboxes_aabb(ox, oy, obs_hbs, &sx, &sy, &sw, &sl):
                continue

            if mx >= sx + sw or mx + mw <= sx or my >= sy + sl or my + ml <= sy:
                continue

            for a_item in mover_hbs:
                hb_a = a_item
                if hb_a.dimensions.w <= 0 or hb_a.dimensions.l <= 0:
                    continue
                for b_item in obs_hbs:
                    hb_b = b_item
                    if hb_b.dimensions.w <= 0 or hb_b.dimensions.l <= 0:
                        continue
                    if _separate_aabb(
                        pos,
                        hb_a,
                        ox + hb_b.position.x,
                        oy + hb_b.position.y,
                        hb_b.dimensions.w,
                        hb_b.dimensions.l
                    ) != 0:
                        pass_ejected = True
                        any_ejected = True
                        c_hitboxes_aabb(pos.x, pos.y, mover_hbs, &mx, &my, &mw, &ml)

        if not pass_ejected:
            break

    return any_ejected