# cython: language_level=3
"""
@domain.system
@domain.logic
@app.library
@workflow.navigation

# Ontology: Libraries - libs.core.physics.navigation

Local steering primitives and Reciprocal Velocity Obstacles (RVO) avoidance.
"""
from libc.math cimport (
    sqrt,
    cos,
    sin,
    atan2
)
from libc.stdlib cimport (
    malloc,
    free
)

from libs.core.models cimport (
    Position,
    Velocity
)

cdef struct Neighbor:
    float x
    float y
    float vx
    float vy
    float r
    bint is_kinematic


cdef inline bint _is_clear(
    float ax,
    float ay,
    float ar,
    float pref_vx,
    float pref_vy,
    float cand_vx,
    float cand_vy,
    const Neighbor* neighbors,
    int count,
    float time_horizon
) noexcept nogil:
    """
    Evaluates whether candidate velocity `(cand_vx, cand_vy)` lies outside the
    full VO (kinematic neighbors) and reciprocal VO (motive neighbors) cones
    of all unpacked neighbors within `time_horizon`.
    """
    cdef int i
    cdef float px, py, r_comb, r_sq, dist_sq
    cdef float rel_vx, rel_vy, v_sq, dot, t_proj, d_sq
    cdef Neighbor nb

    for i in range(count):
        nb = neighbors[i]
        px = nb.x - ax
        py = nb.y - ay
        r_comb = ar + nb.r
        r_sq = r_comb * r_comb
        dist_sq = px * px + py * py

        if nb.is_kinematic:
            rel_vx = cand_vx - nb.vx
            rel_vy = cand_vy - nb.vy
        else:
            rel_vx = 2.0 * cand_vx - (pref_vx + nb.vx)
            rel_vy = 2.0 * cand_vy - (pref_vy + nb.vy)

        if dist_sq <= r_sq:
            if (rel_vx * px + rel_vy * py) > 0.0:
                return False
        else:
            v_sq = rel_vx * rel_vx + rel_vy * rel_vy
            if v_sq > 1e-6:
                dot = px * rel_vx + py * rel_vy
                if dot > 0.0:
                    t_proj = dot / v_sq
                    if t_proj <= time_horizon:
                        d_sq = dist_sq - (dot * dot) / v_sq
                        if d_sq < r_sq:
                            return False

    return True


cpdef Velocity aim(Position pos, Position target, float speed):
    """
    Calculates preferred velocity vector pointing toward target clamped to speed.
    """
    cdef float dx = target.x - pos.x
    cdef float dy = target.y - pos.y
    cdef float dist = sqrt(dx * dx + dy * dy)
    if dist == 0.0:
        return Velocity(0.0, 0.0)
    return Velocity((dx / dist) * speed, (dy / dist) * speed)


cpdef Velocity avoid(
    tuple agent,
    Velocity vel,
    list neighbors,
    float delta
):
    """
    Reciprocal Velocity Obstacles (RVO) local collision avoidance steering.

    - `agent`: Primitive tuple `(index, x, y, w, l, ...)` from `Asset.primitive()`.
    - `vel`: Preferred `Velocity`.
    - `neighbors`: List of `(cx, cy, vx, vy, radius, is_kinematic)` tuples.
    - `delta`: Frame timestep.
    """
    cdef float vx = vel.vx
    cdef float vy = vel.vy
    cdef float speed = sqrt(vx * vx + vy * vy)
    cdef int num_neighbors = len(neighbors)

    if speed == 0.0 or num_neighbors == 0:
        return Velocity(vx, vy)

    cdef float aw = <float>agent[3]
    cdef float al = <float>agent[4]
    cdef float ax = <float>agent[1] + aw / 2.0
    cdef float ay = <float>agent[2] + al / 2.0
    cdef float ar = (aw if aw > al else al) / 2.0
    cdef float time_horizon = 2.0

    # Stack buffer avoids heap allocation for typical local neighbor counts
    cdef Neighbor stack_buf[64]
    cdef Neighbor* buf = stack_buf
    cdef bint heap_alloc = False
    cdef int i
    cdef tuple n

    if num_neighbors > 64:
        buf = <Neighbor*>malloc(<size_t>num_neighbors * sizeof(Neighbor))
        if buf is NULL:
            raise MemoryError()
        heap_alloc = True

    cdef float base_angle = atan2(vy, vx)
    cdef float PI = 3.141592653589793
    cdef float best_vx = 0.0
    cdef float best_vy = 0.0
    cdef float best_penalty = 1e12
    cdef bint found_clear = False
    cdef float angle_rad, cand_angle, cand_speed, cand_vx, cand_vy
    cdef float diff_vx, diff_vy, penalty
    cdef int a_step, s_step, side_idx, side

    try:
        for i in range(num_neighbors):
            n = neighbors[i]
            buf[i].x = <float>n[0]
            buf[i].y = <float>n[1]
            buf[i].vx = <float>n[2]
            buf[i].vy = <float>n[3]
            buf[i].r = <float>n[4]
            buf[i].is_kinematic = <bint>n[5]

        # Step 1: Validate preferred velocity
        if _is_clear(ax, ay, ar, vx, vy, vx, vy, buf, num_neighbors, time_horizon):
            return Velocity(vx, vy)

        # Step 2: Sample angular/speed perturbations around preferred heading
        for a_step in range(1, 13):
            angle_rad = (a_step * 15.0) * (PI / 180.0)
            for side_idx in range(2):
                side = 1 if side_idx == 0 else -1
                cand_angle = base_angle + side * angle_rad
                for s_step in range(4):
                    cand_speed = speed * (1.0 - s_step * 0.25)
                    cand_vx = cand_speed * cos(cand_angle)
                    cand_vy = cand_speed * sin(cand_angle)

                    if not _is_clear(
                        ax, ay, ar, vx, vy, cand_vx, cand_vy,
                        buf, num_neighbors, time_horizon
                    ):
                        continue

                    diff_vx = cand_vx - vx
                    diff_vy = cand_vy - vy
                    penalty = diff_vx * diff_vx + diff_vy * diff_vy
                    if penalty < best_penalty:
                        best_penalty = penalty
                        best_vx = cand_vx
                        best_vy = cand_vy
                        found_clear = True
                        if a_step <= 3:
                            return Velocity(best_vx, best_vy)

        if found_clear:
            return Velocity(best_vx, best_vy)

        return Velocity(0.0, 0.0)
    finally:
        if heap_alloc:
            free(buf)