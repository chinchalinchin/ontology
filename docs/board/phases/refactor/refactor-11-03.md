#### Refactor: Phase 11.03 - Cython Physics Modularization

**Overview**

`src/libs/core/math/physics.pyx` (~670 lines across 17 `cpdef` entrypoints) conflates five orthogonal domains into a single monolithic Cython extension: spatial environment querying, narrow-phase collision resolution, kinematic/dynamic motion integration, elevation gravity, and local RVO steering. It also contains redundant wrapper aliases (`boundaries`, `environment`), duplicated RVO loop logic, inconsistent static separation math (`collide` vs. `constrain`), and Python duck-typing (`getattr`/`isinstance`) inside Cython hot loops.

This phase retires monolithic `libs.core.math.physics` and breaks it into five focused Cython modules under a dedicated `libs.core.physics` package (`queries`, `collisions`, `motion`, `gravity`, `navigation`), promotes shared hitbox AABB computation into `libs.core.math.geometry.pxd`, removes dead aliases and duck-typing shims, and updates all `app.*` call sites, build scripts, and unit tests.

##### Specification

* **Target Package Layout (`src/libs/core/physics/`)**:
* **`libs.core.physics.queries`** *(Spatial & Environment Querying — the buried 5th module)*:
    * Owns all `Space`-backed broad-phase + narrow-phase intersection probes (zero position/velocity mutation) and private `_insert_hitboxes`.
        * *Entity Hitbox Queries (`c_intersects`)*:
            * `pairs(primitive_data, grid)` *(replaces `collisions`)*
            * `bipartite_hitboxes(dynamics, statics, grid)` *(replaces `bipartite_collisions`)*
            * `populate_statics(statics, grid)`
            * `query_statics(dynamics, statics, static_grid)`
        * *Environment / AABB Bound Queries (`c_bounded`)*:
            * `bipartite_bounds(assets, targets, grid)` *(replaces `bipartite`, `boundaries`, and `environment`)*
            * `populate_bounds(targets, grid)`
            * `query_bounds(assets, targets, static_grid, asset_elevs=None)`
* **`libs.core.physics.collisions`** *(Narrow-Phase Collision Resolution)*:
    * Owns impulse transfer, boundary clamping, and static depenetration via a shared `cdef inline` minimum-translation-vector helper:
        * `collide(pos1, hb1, vel1, m1, is_kinematic1, pos2, hb2, vel2, m2, is_kinematic2)` — inverse-mass separation and 1D elastic momentum transfer:

        $$
        v_{1f} = \frac{v_1(m_1 - m_2) + 2m_2 v_2}{m_1 + m_2}, \qquad v_{2f} = \frac{v_2(m_2 - m_1) + 2m_1 v_1}{m_1 + m_2}
        $$

        * `constrain(pos, hb, vel, is_kinematic, b_x, b_y, b_w, b_l)` — infinite-mass boundary separation (aligned with `max(1, <int>overlap)` and sub-pixel carry clearing on the resolved axis).
        * `eject(pos, mover_hbs, statics, max_iters=4)` — iterative static overlap ejection for landing resolution and spawn depenetration.
* **`libs.core.physics.motion`** *(Kinematics, Friction & Integration)*:
    * `integrate(bodies, delta)` — Symplectic Euler integration over typed `(Position, Velocity)` pairs (removing `getattr(asset.state, 'velocity', None)` duck-typing against `Asset`).
    * `friction(vel, fric, delta)` — linear tile friction decay.
    * `kinematics(vel, ix, iy, speed)` — axis-snapped normalized input velocity.
    * `dynamics(vel, sx, sy, tx, ty, speed, impulse, delta)` — accelerated steering with clamping and single-tick arrival snapping.
* **`libs.core.physics.gravity`** *(Elevation Support & Orthographic Freefall)*:
    * `supported(ax, ay, aw, al, hitboxes, support_aabbs)` — tier-$E$ substrate overlap test via `c_bounded` and half-open AABB fallback.
    * `step_freefall(pos, vel, elevation, descension, aw, al, hitboxes, support_map, gravity, terminal_v, tier_drop, delta)` — $+Y$ gravitational integration and discrete $E \to E - 1$ tier stepping per $\Delta y_{\text{elevation}} = \text{TIER\_DROP\_DISTANCE}$.
* **`libs.core.physics.navigation`** *(Local Steering & Reciprocal Velocity Obstacles)*:
    * `aim(pos, target, speed)` — preferred velocity vector toward target.
    * `avoid(agent, vel, neighbors, delta)` — RVO local avoidance over typed primitive tuples `(x, y, vx, vy, r, is_kinematic)`, backed by a single C-level `_is_clear` helper evaluating:

    $$
    \vec{v}_{\text{rel}} = \begin{cases} \vec{v}_{\text{cand}} - \vec{v}_j & \text{if neighbor } j \text{ is kinematic (full VO)} \\ 2\vec{v}_{\text{cand}} - (\vec{v}_i + \vec{v}_j) & \text{otherwise (reciprocal VO)} \end{cases}
    $$
* **Shared C-Level Primitives (`src/libs/core/math/geometry.pxd` / `geometry.pyx`)**:
    * Promote `_hitboxes_aabb` to `cdef bint c_hitboxes_aabb(int ax, int ay, list hitboxes, int* out_x, int* out_y, int* out_w, int* out_l)` in `geometry.pxd` so `queries.pyx` and `collisions.pyx` `cimport` it with zero code duplication.

##### Architectural Analysis I

###### 1. Dependency Topology

Separating pure geometric/spatial math (`libs.core.math`) from physical simulation and spatial queries (`libs.core.physics`) establishes a strict one-way Cython `cimport` DAG with zero circular dependencies and preserves `space.pyx` as a domain-agnostic integer-AABB spatial hash:

```mermaid
flowchart TB
    MOD[libs.core.models]

    subgraph libs.core.math
        GEO[geometry: c_intersects, c_bounded, c_hitboxes_aabb]
        SPC[space: Space]
        PTH[paths: rrt]
    end

    subgraph libs.core.physics
        QRY[queries: pairs, bipartite_*, populate_*, query_*]
        COL[collisions: collide, constrain, eject]
        MOT[motion: integrate, friction, kinematics, dynamics]
        GRV[gravity: supported, step_freefall]
        NAV[navigation: aim, avoid]
    end

    MOD --> GEO
    GEO --> PTH
    MOD --> QRY
    GEO --> QRY
    SPC --> QRY
    MOD --> COL
    GEO --> COL
    MOD --> MOT
    MOD --> GRV
    GEO --> GRV
    MOD --> NAV

```

###### 2. Code Smells & Defects Eliminated by the Split

1. **Buried Spatial Query Layer**: Half of `physics.pyx` (`collisions`, `bipartite_collisions`, `populate_statics`, `query_statics`, `populate_bounds`, `query_bounds`, `bipartite`, `boundaries`, `environment`) performs zero physics—it is consumed by non-physical systems (`CombatMechanics`, `InteractionMechanics`, `SwitchMechanics`, `FieldCache`, `fields.py`). Isolating it into `libs.core.physics.queries` decouples spatial probing from collision dynamics.
2. **Dead Wrapper Aliases**: `boundaries` and `environment` are 1-line pass-throughs to `bipartite`. Removing both and naming hitbox-vs-hitbox (`pairs`, `bipartite_hitboxes`) distinctly from hitbox-vs-AABB (`bipartite_bounds`) eliminates interface ambiguity.
3. **Duck-Typing Inside Cython Hot Loops**:
    * `integrate(list assets, float delta)` reaches into high-level `Asset` objects via `getattr(asset.state, 'velocity', None)`, coupling Cython to `app.assets` internals. Passing typed `(Position, Velocity)` tuples removes duck-typing and Python attribute lookup overhead.
    * `avoid(...)` branches on `isinstance(asset, tuple)` and `isinstance(n, tuple)` inside a 96-sample candidate search ($12 \text{ angles} \times 2 \text{ sides} \times 4 \text{ speeds} \times N \text{ neighbors}$). Pre-unpacking typed neighbor tuples once into a C `struct` buffer and evaluating a `cdef inline bint _is_clear(...) noexcept nogil` helper removes both ~45 lines of duplicated VO math and all Python object access inside the inner search loop.
4. **Divergent Static Separation Math (`collide` vs. `constrain` vs. `eject`)**:
    * `collide` and `_separate_static` clamp minimum shift to `max(1, <int>overlap)` and clear `pos.rx` / `pos.ry` on the resolved axis, whereas `constrain` truncates `<int>overlap` (dropping sub-pixel penetrations) and leaves stale fractional remainders intact. Unifying static separation in `collisions.pyx` eliminates this behavioral drift.
5. **`eject` Placement (`collisions` vs. `gravity`)**:
    * Although currently invoked on gravity landings, `eject` performs pure AABB MTV static depenetration using the exact same `_separate_static` math as `collide` and `constrain`, with no dependency on gravity constants or elevation tiers. Placing `eject` in `collisions.pyx` avoids duplicating separation math across extensions and keeps it reusable for spawns, doors, and unsticking.

###### 3. Build System & Codebase Touchpoints

* **Extension Build Manifests**: Both `setup.py` and `setup.cicd.py` must replace the single `libs.core.math.physics` `Extension` entry with the five `libs.core.physics.*` extensions and add `src/libs/core/physics/__init__.py`.
* **Call Sites**:
    * `motion.py` $\to$ `physics.motion.integrate`
    * `kinematic.py`, `frictive.py`, `motive.py` $\to$ `physics.motion` + `physics.navigation`
    * `cache.py`, `fields.py` $\to$ `physics.queries`, `physics.gravity`, `physics.collisions`
    * `SpatialMechanics` (`base.py`, `collision.py`, `combat.py`, `interaction.py`, `projectile.py`, `switch.py`) $\to$ `physics.queries` + `physics.collisions`
* **Documentation**: `docs/12-architecture.md` (`Library: Math` / `Math: Physics`) should be updated post-merge to reflect `libs.core.physics.*`.

###### 4. Decisions Requiring User Alignment Before Implementation

1. **Package Path (`libs.core.physics.*` vs. `libs.core.math.*`)**: Confirm whether the five modules should live under a new sibling package `src/libs/core/physics/` (`queries`, `collisions`, `motion`, `gravity`, `navigation`) or remain flat siblings under `src/libs/core/math/`.
2. **Breaking `integrate` & `avoid` Signatures**: Confirm retiring `Asset` object acceptance in `motion.integrate` (requiring `(Position, Velocity)` tuples) and `navigation.avoid` (requiring primitive tuples only, matching `motive.py`), with zero backward-compatibility shims.
3. **`navigation.pyx` vs. `libs.core.math.paths**`: Confirm keeping global RRT (`libs.core.math.paths`) separate from local RVO steering (`libs.core.physics.navigation`) for this phase.

##### Goals

###### Goal: Clean Five-Module Cython Physics Package

* Retire `src/libs/core/math/physics.pyx` and split its responsibilities across `queries`, `collisions`, `motion`, `gravity`, and `navigation` under `src/libs/core/physics/`.
* Promote `_hitboxes_aabb` into `libs.core.math.geometry.pxd` so `queries` and `collisions` share one C-level AABB helper.

###### Goal: Eliminate Duplication, Aliases & Cython Duck-Typing

* Remove redundant `boundaries` and `environment` aliases in `queries`.
* Consolidate static separation math across `collide`, `constrain`, and `eject` in `collisions`.
* Remove `Asset` duck-typing from `motion.integrate` and `navigation.avoid`, and deduplicate the RVO clearance loop in `navigation.avoid` via a C `struct` neighbor buffer and `nogil` helper.

###### Goal: Application Rewiring & Verification

* Update `setup.py`, `setup.cicd.py`, all `app.*` mechanics/modules, and `tests/unit/libs/` to target the new modular Cython interfaces with zero regressions.

##### Tasks

**1. Task: Shared Geometry Helper & Build Scaffolding**

*Objective*: Expose `c_hitboxes_aabb` in `libs.core.math.geometry` and configure the `libs.core.physics` Cython package in build manifests.

* [x] Subtask: Move `_hitboxes_aabb` into `src/libs/core/math/geometry.pyx` as `cdef bint c_hitboxes_aabb(...)` and export it in `src/libs/core/math/geometry.pxd`.
* [x] Subtask: Create `src/libs/core/physics/__init__.py` and register `queries`, `collisions`, `motion`, `gravity`, and `navigation` extensions in `setup.py` and `setup.cicd.py` (removing `libs.core.math.physics`).

**2. Task: Extract `queries.pyx` and `collisions.pyx**`

*Objective*: Separate `Space`-backed spatial/environment probing from narrow-phase collision resolution and unify static overlap separation.

* [x] Subtask: Implement `src/libs/core/physics/queries.pyx` (and `.pxd` if needed) containing `_insert_hitboxes`, `pairs`, `bipartite_hitboxes`, `populate_statics`, `query_statics`, `bipartite_bounds`, `populate_bounds`, and `query_bounds`, dropping legacy `boundaries` and `environment` aliases.
* [x] Subtask: Implement `src/libs/core/physics/collisions.pyx` containing `collide`, `constrain`, and `eject` backed by a shared C-level static separation helper with consistent `max(1, <int>overlap)` clamping and sub-pixel carry clearing.

**3. Task: Extract `motion.pyx`, `gravity.pyx`, and `navigation.pyx**`

*Objective*: Break out integration/kinematics, orthographic freefall, and RVO steering while removing duck-typing and duplicated VO loops.

* [x] Subtask: Implement `src/libs/core/physics/motion.pyx` containing `integrate` (over typed `(Position, Velocity)` pairs), `friction`, `kinematics`, and `dynamics`.
* [x] Subtask: Implement `src/libs/core/physics/gravity.pyx` containing `_c_supported`, `supported`, and `step_freefall`.
* [x] Subtask: Implement `src/libs/core/physics/navigation.pyx` containing `aim` and `avoid`, refactoring `avoid` to unpack typed neighbor tuples once into a C `struct` array and share a single `cdef inline bint _is_clear(...) noexcept nogil` helper across preferred and candidate velocity checks.
* [x] Subtask: Delete `src/libs/core/math/physics.pyx` (and `.pxd` if present) and compile all Cython extensions cleanly.

**4. Task: Rewire Application Call Sites**

*Objective*: Migrate all `app.game.logic` mechanics and modules to import from `libs.core.physics.*` with typed inputs.

* [x] Subtask: Update `MotionMechanics` (`motion.py`) and motion submodules (`kinematic.py`, `frictive.py`, `motive.py`, `cache.py`, `fields.py`) to call `physics.motion`, `physics.navigation`, `physics.queries`, `physics.gravity`, and `physics.collisions` (extracting `(Position, Velocity)` pairs for `motion.integrate` and primitive tuples for `navigation.avoid`).
* [x] Subtask: Update `SpatialMechanics` and all spatial mechanics (`base.py`, `collision.py`, `combat.py`, `interaction.py`, `projectile.py`, `switch.py`) to call `physics.queries` and `physics.collisions`.

**5. Task: Unit Test Migration & Verification**

*Objective*: Split Cython physics unit tests to mirror the new package layout and verify zero regressions across the full test suite.

* [ ] Subtask: Split `tests/unit/libs/` physics tests into per-module suites (`test_queries.py`, `test_collisions.py`, `test_motion.py`, `test_gravity.py`, `test_navigation.py`), adding coverage for `constrain` sub-pixel carry clearing, `motion.integrate` typed pairs, and `navigation.avoid` RVO parity.
* [ ] Subtask: Run full `pytest` suite and verify all `app` and `libs` tests pass cleanly.
* [x] Subtask: Record `Phase 11.03` in `docs/board/index.md` and `docs/board/phases/refactor/refactor-11-03.md`.