# cython: language_level=3
"""
@domain.system
@domain.logic
@app.library
@physics.space
@workflow.combat
@workflow.collisions
@workflow.fluids

# Ontology: Libraries - libs.core.physics.queries

Broad-phase and narrow-phase spatial intersection queries backed by Space grids.
"""
from libs.core.models cimport Hitbox
from libs.core.math.space cimport Space
from libs.core.math.geometry cimport (
    c_intersects,
    c_bounded,
    c_hitboxes_aabb
)


cdef inline void _insert_hitboxes(
    Space grid,
    int entity_id,
    int ax,
    int ay,
    list hitboxes
):
    """
    Inserts each active hitbox of an entity into the broad-phase Space grid,
    providing tight cell coverage for compound multi-hitbox assets.
    """
    cdef Hitbox hb
    cdef object item
    cdef int w, l

    if not hitboxes:
        return

    for item in hitboxes:
        hb = item
        w = hb.dimensions.w
        l = hb.dimensions.l
        if w > 0 and l > 0:
            grid.insert(
                entity_id,
                ax + hb.position.x,
                ay + hb.position.y,
                w,
                l
            )


# -----------------------------------------------------------------------------
# ENTITY HITBOX QUERIES (c_intersects)
# -----------------------------------------------------------------------------


cpdef list pairs(list primitive_data, Space grid):
    """
    Evaluates all-pairs hitbox intersections using C-level Space pair buffers
    and zero-allocation narrow-phase c_intersects checks.
    """
    cdef list colliding_pairs = []
    cdef int n_items = len(primitive_data)
    cdef int i, k, n_pairs, id_a, id_b
    cdef tuple data, data_a, data_b

    grid.clear()
    if n_items < 2:
        return colliding_pairs

    for i in range(n_items):
        data = primitive_data[i]
        _insert_hitboxes(grid, data[0], data[1], data[2], data[5])

    n_pairs = grid.query_pairs()
    for k in range(n_pairs):
        id_a = grid.pair_a[k]
        id_b = grid.pair_b[k]
        data_a = primitive_data[id_a]
        data_b = primitive_data[id_b]

        if c_intersects(
            data_a[1], data_a[2], data_a[5],
            data_b[1], data_b[2], data_b[5]
        ):
            colliding_pairs.append((id_a, id_b))

    return colliding_pairs


cpdef list bipartite_hitboxes(list dynamics, list statics, Space grid):
    """
    Evaluates bipartite dynamic-vs-static hitbox intersections using negative IDs
    for static bodies and non-negative IDs for dynamic bodies.
    Returns list of (dynamic_index, static_index) tuples.
    """
    cdef list colliding = []
    cdef int n_dyn = len(dynamics)
    cdef int n_stat = len(statics)
    cdef int i, k, n_pairs, dyn_idx, stat_idx
    cdef tuple d_data, s_data

    grid.clear()
    if n_dyn == 0 or n_stat == 0:
        return colliding

    for i in range(n_stat):
        s_data = statics[i]
        _insert_hitboxes(grid, -i - 1, s_data[1], s_data[2], s_data[5])

    for i in range(n_dyn):
        d_data = dynamics[i]
        _insert_hitboxes(grid, i, d_data[1], d_data[2], d_data[5])

    n_pairs = grid.query_bipartite_pairs()
    for k in range(n_pairs):
        stat_idx = -grid.pair_a[k] - 1
        dyn_idx = grid.pair_b[k]
        d_data = dynamics[dyn_idx]
        s_data = statics[stat_idx]

        if c_intersects(
            d_data[1], d_data[2], d_data[5],
            s_data[1], s_data[2], s_data[5]
        ):
            colliding.append((dyn_idx, stat_idx))

    return colliding


cpdef void populate_statics(list statics, Space grid):
    """
    Populates a persistent static Space grid with static asset primitives
    indexed by their list position 0..len(statics)-1.
    """
    cdef int i, n = len(statics)
    cdef tuple s_data

    grid.clear()
    for i in range(n):
        s_data = statics[i]
        _insert_hitboxes(grid, i, s_data[1], s_data[2], s_data[5])


cpdef list query_statics(list dynamics, list statics, Space static_grid):
    """
    Probes dynamic asset primitives against a pre-populated persistent static
    Space grid without clearing or re-inserting static bodies.
    Returns list of (dynamic_index, static_index) tuples.
    """
    cdef list colliding = []
    cdef int n_dyn = len(dynamics)
    cdef int i, k, n_hits, stat_idx
    cdef int ax, ay
    cdef int bx = 0, by = 0, bw = 0, bl = 0
    cdef tuple d_data, s_data
    cdef list d_hbs

    if n_dyn == 0 or not statics or static_grid.active_count == 0:
        return colliding

    for i in range(n_dyn):
        d_data = dynamics[i]
        ax = d_data[1]
        ay = d_data[2]
        d_hbs = d_data[5]
        if not c_hitboxes_aabb(ax, ay, d_hbs, &bx, &by, &bw, &bl):
            continue

        n_hits = static_grid.probe_aabb(bx, by, bw, bl)
        for k in range(n_hits):
            stat_idx = static_grid.pair_b[k]
            s_data = statics[stat_idx]
            if c_intersects(ax, ay, d_hbs, s_data[1], s_data[2], s_data[5]):
                colliding.append((i, stat_idx))

    return colliding


# -----------------------------------------------------------------------------
# ENVIRONMENT & BOUNDING QUERIES (c_bounded)
# -----------------------------------------------------------------------------


cpdef list bipartite_bounds(list assets, list targets, Space grid):
    """
    Evaluates bipartite intersections between dynamic asset primitives
    (non-negative IDs) and raw AABB targets (negative IDs).
    Returns list of (asset_index, target_index) tuples.
    """
    cdef list matches = []
    cdef int n_assets = len(assets)
    cdef int n_targets = len(targets)
    cdef int i, k, n_pairs, asset_idx, target_idx
    cdef tuple a_data, t_data

    grid.clear()
    if n_assets == 0 or n_targets == 0:
        return matches

    for i in range(n_targets):
        t_data = targets[i]
        grid.insert(-i - 1, t_data[1], t_data[2], t_data[3], t_data[4])

    for i in range(n_assets):
        a_data = assets[i]
        _insert_hitboxes(grid, i, a_data[1], a_data[2], a_data[5])

    n_pairs = grid.query_bipartite_pairs()
    for k in range(n_pairs):
        target_idx = -grid.pair_a[k] - 1
        asset_idx = grid.pair_b[k]
        a_data = assets[asset_idx]
        t_data = targets[target_idx]

        if c_bounded(
            a_data[1], a_data[2], a_data[5],
            t_data[1], t_data[2], t_data[3], t_data[4]
        ):
            matches.append((asset_idx, target_idx))

    return matches


cpdef void populate_bounds(list targets, Space grid):
    """
    Populates a persistent Space grid with raw AABB target tuples
    (index, x, y, w, l, ...) keyed by list position 0..len(targets)-1.
    """
    cdef int i, n = len(targets)
    cdef tuple t_data

    grid.clear()
    for i in range(n):
        t_data = targets[i]
        grid.insert(i, t_data[1], t_data[2], t_data[3], t_data[4])


cpdef list query_bounds(
    list assets,
    list targets,
    Space static_grid,
    list asset_elevs=None
):
    """
    Probes dynamic asset primitives against a pre-populated persistent AABB
    target Space grid without clearing or re-inserting static targets.
    When `asset_elevs` is provided, rejects cross-elevation targets in C
    (comparing `asset_elevs[i]` against `t_data[5]`) prior to narrow-phase checks.
    Returns list of (asset_index, target_index) tuples.
    """
    cdef list matches = []
    cdef int n_assets = len(assets)
    cdef int i, k, n_hits, target_idx
    cdef int a_elev = 0, t_elev = 0
    cdef int ax, ay, bx, by, bw, bl
    cdef bint filter_elev = asset_elevs is not None
    cdef tuple a_data, t_data
    cdef list a_hbs

    if n_assets == 0 or not targets or static_grid.active_count == 0:
        return matches

    for i in range(n_assets):
        a_data = assets[i]
        ax = a_data[1]
        ay = a_data[2]
        a_hbs = a_data[5]
        if not c_hitboxes_aabb(ax, ay, a_hbs, &bx, &by, &bw, &bl):
            continue

        if filter_elev:
            a_elev = asset_elevs[i]

        n_hits = static_grid.probe_aabb(bx, by, bw, bl)
        for k in range(n_hits):
            target_idx = static_grid.pair_b[k]
            t_data = targets[target_idx]
            if filter_elev:
                t_elev = t_data[5]
                if a_elev != t_elev:
                    continue
            if c_bounded(ax, ay, a_hbs, t_data[1], t_data[2], t_data[3], t_data[4]):
                matches.append((i, target_idx))

    return matches