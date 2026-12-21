#### Refactor: Phase 11.02 - Field Cache

**Overview**

This phase pauses Phase 11 to extract static environmental sensor and elevated-substrate caching out of `src/app/game/logic/modules/motion/fields.py` into a dedicated `FieldCache` module owned by `MotionMechanics`. It eliminates module-level global cache state, removes `MaterialHitbox` type-checking, pushes hot inner-loop geometry and freefall calculations down into `libs.core.math.physics`, and simplifies `fields.py` into stateless, fail-fast resolution passes.

##### Specification

* **Dedicated Cache Module (`src/app/game/logic/modules/motion/cache.py`)**:
* `SensorBundle` (`@dataclass(slots=True)`):
    * `primitives: List[Tuple[int, int, int, int, int, int]]`: Raw `(idx, x, y, w, l, elevation)` tuples (replacing the unused `[hb]` slot with integer `elevation` for C-level filtering).
    * `lookup: List[Asset]`: 1:1 parent entity table aligned with `primitives`.
    * `meta: List[Tuple]`: Precomputed per-primitive static field scalars compiled once per `static_version`:
    * *Fluids*: `(vx, vy)` velocity vector derived from `source`, `flow`, and `settings.BASE_FLOW_SPEED`.
    * *Shorelines*: `(nx, ny, thickness)` inward normal and `TerrainIndex.thickness(properties)`.
    * *Bridges*: Empty (no per-entity scalar payload required).
    * `grid: Optional[Space]`: Persistent `Space` retained across layer invalidations (never discarded when a layer momentarily empties).
    * `built: bool = False`: Explicit build flag replacing sentinel checks over `(primitives, grid)`.
* `LayerFieldCache` (`@dataclass(slots=True)`):
    * Holds `version: int`, `bridges: SensorBundle`, `shorelines: SensorBundle`, `fluids: SensorBundle`, and `support_aabbs: Dict[int, List[Tuple[int, int, int, int]]]`.
* `FieldCache`:
    * Owned by `MotionMechanics` (`self.cache = FieldCache(cell_size=cell_size)`), tracking active `board` identity and per-layer `LayerFieldCache` entries synchronized to `board.static_version(layer)`.
    * Exposes `bridges(board, layer)`, `shorelines(board, layer)`, `fluids(board, layer)`, `support(board, layer, elevation)`, `support_tiers(board, layer, max_elevation)`, and `clear()`.
    * Resolves `Struts` walkability via `MaterialIndex.is_obstacle(craft.state.blueprint)` and multi-tier `Geography` walkable surfaces via `geo.properties.decks` (removing `MaterialHitbox` and `HitboxSchema.surface()` coupling).
* **Cython Push-Downs (`src/libs/core/math/physics.pyx`)**:
    * **Elevation-Filtered Bounds Query (`query_bounds`)**: Extend `query_bounds(list assets, list targets, Space static_grid, list asset_elevs=None)` so that when `asset_elevs` is supplied, C compares `a_elev != t_data[5]` before calling `c_bounded` or appending to `matches` (backward-compatible with existing 3-argument callers).
    * **Substrate Support Test (`supported`)**: `cpdef bint supported(int ax, int ay, int aw, int al, list hitboxes, list support_aabbs)` evaluates all active entity hitboxes against `support_aabbs` in C via `c_bounded` (or direct half-open AABB overlap against `(ax, ay, aw, al)` when `hitboxes` is empty).
    * **Freefall Tier Stepping (`step_freefall`)**: Executes vertical velocity clamping ($v_y \leftarrow \min(v_{\text{term}}, v_y + g \Delta t)$), integer displacement projection ($\Delta y_{\text{step}} = \lfloor r_y + v_y \Delta t \rfloor$), and the multi-tier plane-crossing loop ($E \to E - 1$ per `TIER_DROP_DISTANCE` with C-level `supported` checks against `support_map`), returning `(new_elevation, new_descension, still_falling, landed)`.
    * **Landing Overlap Ejection (`eject`)**: `cpdef bint eject(Position pos, list mover_hbs, list statics, int max_iters=4)` resolves newly landed overlaps against static `(ox, oy, ow, ol, obs_hbs)` tuples in C using `_hitboxes_aabb` broad rejection and direct axial separation (zeroing `pos.rx`/`pos.ry` on the resolved axis), eliminating Python's 4-pass `geometry.intersections` + `physics.collide` loop and intermediate pair-list allocations.
* **Stateless `fields.py` Pipeline**:
    * `update(assets, board, delta, cache=None, grid=None)` defaults to an ephemeral `FieldCache` when `cache is None` (preserving backward compatibility for standalone unit calls without global state).
    * Extracts `asset_primitives` and `asset_elevs` once per layer, reusing them directly when `on_surface_indices` is empty or filtering existing tuples without calling `asset.primitive()` twice.
    * Short-circuits empty `fluid_matches` before allocating flow accumulators, and consolidates duplicate splash creation into `_spawn_splash(board, layer, asset)`.

##### Architectural Analysis I

###### 1. Ownership & Data Flow

Extracting `FieldCache` aligns `MotionMechanics` with the explicit ownership already established for `self.grid`: `MotionMechanics` owns all stateful caches and scratch grids, `FieldCache` owns `Board.static_version`-synchronized static indices, `fields.py` remains stateless orchestration logic, and `libs.core.math.physics` remains strictly decoupled from `app.*` domain models.

```mermaid
flowchart LR
    MM[MotionMechanics] -->|owns| FC[FieldCache]
    MM -->|owns scratch Space| SG[Space: Dynamic Rafts]
    MM -->|calls| FL[fields.update]

    FC -->|invalidates on| BV[Board.static_version]
    FC -->|queries| MI[MaterialIndex & TerrainIndex]
    FC -->|populates| SB[SensorBundle: Space + primitives + meta]

    FL -->|reads| FC
    FL -->|calls| CY[libs.core.math.physics]

    subgraph Cython: physics.pyx
        CY --> QB[query_bounds with elev gate]
        CY --> SUP[supported]
        CY --> FF[step_freefall]
        CY --> EJ[eject]
    end
```

###### 2. Defects & Smells Resolved in `fields.py`

1. **Module-Level Mutable Globals**: `_CACHED_BOARD_REF` and `_LAYER_CACHES` leak state across test cases and Engine lifecycles, requiring manual `fields.clear_cache()` hooks. Moving cache ownership onto `MotionMechanics.cache` eliminates global state completely.
2. **Fragile Sentinel Overloading & Dead Branch**: `_get_bridges_bundle`, `_get_shorelines_bundle`, and `_get_fluids_bundle` overload `primitives == []` + `grid is None` to distinguish "unbuilt with recycled `Space`" from "built and empty". When a layer's sensor count drops to zero, replacing the bundle with `_SensorBundle([], [], None)` discards the recycled `Space` allocation. Additionally, `_get_bridges_bundle` contains an unreachable `if bundle is not None and bundle.lookup: return bundle` branch absent from the sibling getters. An explicit `built: bool` flag resolves both issues.
3. **Hitbox Type-Checking Violation**: `_extract_tier_support_aabbs` imports `MaterialHitbox` and branches on `isinstance(craft.hitbox, MaterialHitbox)` despite `MaterialHitbox.is_obstacle` delegating directly to `MaterialIndex.is_obstacle`. Querying `MaterialIndex` unconditionally removes the hitbox import and duck/type-checking branch.
4. **Unused Payload & Redundant Per-Tick Work**:
    * `_extract_compound_sensor_primitives` packs `[hb]` into index 5 of every target tuple, which neither `physics.populate_bounds` nor `physics.query_bounds` reads. Replacing index 5 with integer `elevation` costs zero extra tuple slots and enables C-level elevation rejection.
    * `fields.update` calls `a.primitive()` twice per immersible entity per tick (`asset_primitives` and `immersible_primitives`) and unconditionally allocates `fluid_flows = {orig_idx: (0.0, 0.0) ...}` before checking whether `fluid_matches` is non-empty.
    * `_direction_vector`, `_shoreline_normal`, `flow * BASE_FLOW_SPEED`, and `TerrainIndex.thickness` are recomputed per match every tick despite being invariant within a `static_version`.
    * `SPLASH` spawning is duplicated verbatim in the Shoreline and Fluid sections.

###### 3. Cython Push-Down Boundary Evaluation

| Computation | Target Layer | Rationale |
| --- | --- | --- |
| **Elevation gating in `query_bounds**` | **Cython (`physics.pyx`)** | Avoids running `c_bounded` and allocating Python `(a_idx, t_idx)` tuples for cross-elevation overlaps as multi-tier Phase 11 worlds scale. One `Space` per sensor type per layer avoids multiplying C bucket memory across elevation tiers. |
| **Substrate support check (`supported`)** | **Cython (`physics.pyx`)** | Collapses Python's per-hitbox loop calling `geometry.occluded` into one C call reusing `c_bounded`. |
| **Freefall kinematics & tier descent (`step_freefall`)** | **Cython (`physics.pyx`)** | Keeps gravity clamping, sub-pixel carry projection, and multi-tier crossing in C using `Position`, `Velocity`, `Hitbox`, and raw `support_map` dicts. For `StaticHitbox` movers (`Players`, `Sprites`, `Crates`), relative `hitboxes` are invariant across tiers and resolved once prior to the C call. |
| **Landing overlap ejection (`eject`)** | **Cython (`physics.pyx`)** | Eliminates up to 4 Python passes over `board.statics`, intermediate `(hb_a, hb_b)` list allocations from `geometry.intersections`, and per-pair Python-to-C `collide` calls. |
| **Fluid flow application, shoreline nudges & splash spawning** | **Python (`fields.py`)** | Shoreline crossings and splash spawns are sparse and require `Board`/`Cradle` calls; fluid flow accumulation operates on small active match counts once `FieldCache` precomputes `(vx, vy)` and empty `fluid_matches` short-circuits. Keeping these in Python avoids coupling `libs.core.math` to `AssetInstances` or `Board`. |

###### 4. Task Board & Phase 11 Alignment (Decisions Needed Before Implementation)

1. **Task Board Numbering Collision**: `docs/board/index.md` already lists `Phase 11.01: Parcels` (`./phases/refactor/refactor-11-01.md`). Before committing the backlog entry, confirm whether to renumber `Parcels` to `Phase 11.02` (keeping `Field Cache` as `Phase 11.01`) or place `Field Cache` under `Phase 03.08` (alongside `Phase 03.07: Collision Optimization`) or `Phase 11.02`.
2. **Sequencing with Phase 11 Task 4 (`decks` vs. `surface()`)**: In the current workspace, `src/app/assets/base.py` still declares `@abstractmethod def surface(...)`, `src/app/assets/hitboxes/core.py` has already removed `surface()`, and `fields.py` still calls `geo.hitbox.surface(...)`. `FieldCache.support()` should read `geo.properties.decks` directly (aligning with Phase 11 Task 4 Subtask 1–2) rather than retaining `surface()`. Confirm whether Phase 11 Task 4 Subtasks 1–2 will complete first or if `FieldCache` should target `properties.decks` immediately.
3. **`MaterialIndex` Dependency Wiring**: `FieldCache` requires `MaterialIndex.is_obstacle(...)` for `Struts` walkability. Confirm preference between instantiating the `MaterialIndex()` singleton inside `FieldCache.__init__` (zero `mechanics/main.yaml` changes) versus declaring `materials` under `motion` in `src/data/configurations/engine/mechanics/main.yaml` and forwarding `self.relations[Relations.MATERIALS]` from `MotionMechanics`.
4. **Landing Ejection Coverage Note (`predicates.is_weight`)**: `_resolve_landing_overlap` (and `physics.eject`) queries `board.statics(layer, elevation)`, which currently excludes `AssetCategories.GEOGRAPHY` in `src/app/game/logic/predicates.py` (`is_weight`). Flagged here for visibility—resolving `Geography` participation in `is_weight` remains scoped to Phase 11, not Phase 11.01.

##### Goals

###### Goal: Decoupled FieldCache Module & MotionMechanics Ownership

* Move all versioned static sensor bundles (`bridges`, `shorelines`, `fluids`) and elevated substrate AABB caches out of `fields.py` into `src/app/game/logic/modules/motion/cache.py`.
* Replace module-level globals and fragile `grid is None` sentinels with explicit `built: bool` flags and instance ownership on `MotionMechanics`.
* Precompute invariant per-sensor metadata (`(vx, vy)` for fluids, `(nx, ny, thickness)` for shorelines) and embed integer `elevation` in target primitives once per `static_version`.
* Eliminate `MaterialHitbox` type-checking in favor of `MaterialIndex.is_obstacle`.

###### Goal: Cython Push-Down for Tiered Queries, Freefall & Ejection

* Extend `physics.query_bounds` with optional C-level elevation filtering (`asset_elevs`).
* Implement `physics.supported`, `physics.step_freefall`, and `physics.eject` in `src/libs/core/math/physics.pyx` (and declarations in `.pxd` if present) with zero `app.*` coupling and zero inner-loop Python allocations.

###### Goal: Simplified Stateless Fields Pipeline

* Refactor `src/app/game/logic/modules/motion/fields.py` into focused, fail-fast pass helpers accepting an explicit `FieldCache`.
* Eliminate duplicate `asset.primitive()` extraction, unconditional `fluid_flows` dictionary allocation on empty match sets, and duplicated `SPLASH` spawning code.

###### Goal: Regression & Unit Test Verification

* Verify `FieldCache` invalidation, `Space` reuse across empty/non-empty transitions, Cython freefall/support/ejection parity, and full `MotionMechanics` field behavior under `pytest`.

##### Tasks

**1. Task: Cython Primitives in `libs.core.math.physics`**

*Objective*: Push elevation-filtered bounds probing, substrate support tests, freefall tier stepping, and landing overlap ejection down into `src/libs/core/math/physics.pyx`.

* [x] Subtask: Update `query_bounds(list assets, list targets, Space static_grid, list asset_elevs=None)` in `src/libs/core/math/physics.pyx` to reject cross-elevation targets (`a_elev != t_data[5]`) in C before calling `c_bounded` when `asset_elevs` is provided.
* [x] Subtask: Implement `cpdef bint supported(int ax, int ay, int aw, int al, list hitboxes, list support_aabbs)` in `src/libs/core/math/physics.pyx` using `c_bounded` and half-open AABB fallback.
* [x] Subtask: Implement `cpdef tuple step_freefall(Position pos, Velocity vel, int elevation, float descension, int aw, int al, list hitboxes, dict support_map, float gravity, float terminal_v, int tier_drop, float delta)` in `src/libs/core/math/physics.pyx` handling gravitational acceleration clamping, integer vertical stepping, and multi-tier support landing checks.
* [x] Subtask: Implement `cpdef bint eject(Position pos, list mover_hbs, list statics, int max_iters=4)` in `src/libs/core/math/physics.pyx` with `_hitboxes_aabb` broad-phase rejection and a C-level static-body separation helper (`max(1, <int>overlap)` and sub-pixel carry clearing on the resolved axis).
* [x] Subtask: Update any corresponding Cython declarations (`.pxd`) and rebuild Cython extensions cleanly.

**2. Task: Dedicated `FieldCache` Module**

*Objective*: Extract versioned static sensor and support caching into `src/app/game/logic/modules/motion/cache.py` without global state or hitbox type-checking.

* [x] Subtask: Create `src/app/game/logic/modules/motion/cache.py` defining `SensorBundle`, `LayerFieldCache`, and `FieldCache` with `built: bool` tracking, `Space` retention across `board.static_version(layer)` invalidations, and `board` identity reset.
* [x] Subtask: Compile 6-tuple `(idx, x, y, w, l, elevation)` sensor primitives and precomputed `meta` payloads (`(vx, vy)` for fluids, `(nx, ny, thickness)` for shorelines) inside `FieldCache.bridges`, `FieldCache.shorelines`, and `FieldCache.fluids`.
* [x] Subtask: Move elevated substrate extraction into `FieldCache.support(board, layer, elevation)` and `FieldCache.support_tiers(board, layer, max_elevation)`, replacing `isinstance(craft.hitbox, MaterialHitbox)` with `MaterialIndex.is_obstacle(craft.state.blueprint)` and reading `Geography` summit/tread footprints from `properties.decks`.
* [x] Subtask: Export `FieldCache` from `src/app/game/logic/modules/motion/__init__.py` as appropriate.

**3. Task: `MotionMechanics` Wiring & `fields.py` Simplification**

*Objective*: Transfer cache ownership to `MotionMechanics` and refactor `fields.py` into a slim, stateless module delegating geometry and freefall to Cython.

* [x] Subtask: Instantiate `self.cache = FieldCache(cell_size=cell_size)` in `MotionMechanics.__init__` (`src/app/game/logic/mechanics/core/motion.py`) and pass `cache=self.cache, grid=self.grid` into `fields.update(...)`.
* [x] Subtask: Remove `_CACHED_BOARD_REF`, `_LAYER_CACHES`, `clear_cache`, `MaterialHitbox`, `_SensorBundle`, `_LayerFieldCache`, and `_extract_tier_support_aabbs` from `src/app/game/logic/modules/motion/fields.py`.
* [x] Subtask: Rewrite `_update_gravity` and landing resolution in `fields.py` to call `physics.supported`, `physics.step_freefall`, and `physics.eject` using `cache.support_tiers(...)` and `board.statics(layer, elevation)`.
* [x] Subtask: Simplify `_update_rafts` and `fields.update` into fail-fast helpers (`_resolve_surfaces`, `_resolve_shorelines`, `_resolve_fluids`, `_spawn_splash`), extracting `(asset_primitives, asset_elevs)` once per layer, passing `asset_elevs` into `physics.query_bounds`, reading precomputed sensor `meta` from `FieldCache`, and short-circuiting empty `fluid_matches`.

**4. Task: Unit Verification & Task Board Update**

*Objective*: Validate Cython primitives, `FieldCache` lifecycle invariants, and field physics parity, and update the Task Board index.

* [x] Subtask: Add Cython unit tests in `tests/unit/libs/` covering elevation-filtered `physics.query_bounds`, `physics.supported` (with and without hitboxes), `physics.step_freefall` (single-tier landing, multi-tier fall, terminal velocity clamping), and `physics.eject` (single and chained static overlap ejection).
* [x] Subtask: Add unit tests in `tests/unit/app/` for `FieldCache` (`static_version` invalidation, `Space` retention across empty/non-empty transitions, `board` swap isolation, `Struts` walkability via `MaterialIndex`, and precomputed fluid/shoreline metadata).
* [x] Subtask: Update any existing unit tests referencing `fields.clear_cache()` to use `FieldCache` / `MotionMechanics.cache` and run the full `pytest` suite to confirm zero regressions.
* [x] Subtask: Reconcile `docs/board/index.md` numbering (`Phase 11.01` vs. `Parcels`) and record the approved Phase 11.01 file under `docs/board/phases/refactor/`.