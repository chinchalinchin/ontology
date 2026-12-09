#### Implement: Phase 11 - Geology

**Overview**

This phase inducts `Biomes` into application semantics, expands the `Geography` category into four distinct Asset Instances (`shorelines`, `strata`, `landscapes`, `formations`), retires legacy `objects.obstacles`, and introduces `Environator` for procedural world, elevation, and landform generation via the Main Menu "New Game" workflow.

`Strata` and `Landscapes` index their atlases over `(Row: Biomes, Column: Seasons)`, whereas `Formations` index over `MaterialGenera.GEOLOGICS` (`limestone`, `feldspar`, `granite`, `marble`). Multi-tier landforms (`ledges`, `shelves`, `mesas`, `formation-ridge`, `formation-plateau`) integrate with the $60^\circ$ orthographic Gravity and Elevation systems, while `holes` introduce hydrological Fluid sinks excluded from Sprite pathfinding.

##### Specification

* **Biomes (`Biomes` Enum)**:
    * Canonical set: `cave`, `desert`, `highland`, `marsh`, `temperate`, `tropic`, `tundra` (`cave` excluded from overworld procedural generation pending Underground support).
    * Macro-elevation strata:
        * **Ground Level ($G$)**: `desert`, `marsh`
        * **Surface Level ($S$)**: `tropic`, `temperate`
        * **Mountain Level ($M$)**: `tundra`, `highland`
    * Expected mean elevation ordering: $\bar{E}(\text{desert}) \le \bar{E}(\text{marsh}) \le \bar{E}(\text{tropic}) \le \bar{E}(\text{temperate}) \le \bar{E}(\text{tundra}) \le \bar{E}(\text{highland})$
* **Geography Taxonomy & Atlas Partitioning**:
    * **`strata`** (`AssetInstances.STRATA`, `Substrates.STANDARD = 0`, Atlas `(Row: Biomes, Column: Seasons)`):
        * `ledges` ($96 \times 64$): Unidirectional elevation connector; southern baseline at $E$, northern upper exit at $E + 1$, with central vertical ascent ($\Delta E = \pm 1$) and flanking tier-$E$ obstacle walls.
        * `shelves` ($96 \times 96$): Self-contained platform; base obstruction at $E$ ($m = 0$), walkable surface at $E + 1$.  
        * `mesas` ($96 \times 160$): Self-contained platform; base obstruction at $E$ ($m = 0$), walkable surface at $E + 2$.
* **`landscapes`** (`AssetInstances.LANDSCAPES`, `Substrates.SURFACES = -2`, Atlas `(Row: Biomes, Column: Seasons)`):
    * `mounds` ($96 \times 96$): Non-obstacle walkable terrain feature ($\Delta E = 0$, $m = -1$).
    * `holes` ($96 \times 96$): Hydrological sink (`sink: true`). Terminates intersecting `Fluid` streams without pooling or bifurcating; excluded from Sprite RRT pathfinding.
* **`formations`** (`AssetInstances.FORMATIONS`, `Substrates.STANDARD = 0`, Atlas `(Column: Geologics)` per asset):
    * *Obstacle Family* ($m = 0$, no elevated deck; replaces `objects.obstacles`): `formation-basement`, `formation-bed`, `formation-boulder`, `formation-butte`, `formation-crag`.
    * *Elevated Family* ($m = 0$ base obstruction, walkable upper deck): `formation-ridge` ($E + 1$), `formation-plateau` ($E + 2$).
* **`shorelines`** (`AssetInstances.SHORELINES`, `Substrates.SURFACES = -2`, Atlas `(Row: Directions, Column: Seasons)`):
    * Add `bank-tundra` for biome completeness; defer 3-slice cap/multiplicand edge rendering to `Phase 09.10: Shoreline Edges`.
    * **World Partitioning (`Environator`)**:
        * Configurable world sizes selected from Main Menu "New Game":
            * `small`: $1280 \times 1280$ ($40 \times 40$ tiles)
        * `medium`: $3200 \times 3200$ ($100 \times 100$ tiles)
        * `large`: $9600 \times 9600$ ($300 \times 300$ tiles; gated on `Phase 02.08: World Chunks`)
    * Macro-layout arranged as a $5 \times 3$ latitudinal biome grid (`[highland, tundra, marsh]`, `[temperate x 3]`, `[tropic, desert, tropic]`, `[temperate x 3]`, `[highland, tundra, marsh]`).
* **Relational Binding (`StrataIndex`)**:
    * Binds `tile_id: str` ($\text{Tile}_{\text{Environ}} \to \text{Strata}$) without a `fluid` key.
    * Encodes relative formation weights $W = (w_{\text{spires}}, w_{\text{mesas}}, w_{\text{buttes}})$ satisfying $P(\text{spires}) > P(\text{mesas}) > P(\text{buttes})$.
* **Procedural Elevation & Nucleation Laws**:
    * Let $E(\mathbf{x}) \in \mathbb{Z}_{\ge 0}$ denote the discrete elevation of the `Environ` tile at coordinate $\mathbf{x}$.
    * **Border Discontinuity Law**: Wherever adjacent `Environ` regions exhibit $\Delta E = |E(\mathbf{x}_1) - E(\mathbf{x}_2)| \gt 0$, cliff/transition synthesis occurs deterministically ($P(\text{generation}) = 1$), inserting `ledges` on valid south-facing $\Delta E = 1$ interfaces and blocking vertical faces elsewhere.
    * **Elevation-Proportional Nucleation Law**: Across interior non-occluded coordinates, the nucleation probability for `Strata`, `Formations`, and `Landscapes` increases monotonically with elevation $E(\mathbf{x})$ (bounded below by `desert` and above by `highland`) and is reinforced near biome faultlines $\mathcal{F}$:

    $$
    \mathcal{P}(\mathbf{x}) = \text{clamp}\!\left(p_{\text{base}}(b(\mathbf{x}), E(\mathbf{x})) + \big(1 - p_{\text{base}}(b(\mathbf{x}), E(\mathbf{x}))\big)\,\mathcal{P}_{\text{fault}}(\mathbf{x}),\; 0,\; 1\right)
    $$

    where $p_{\text{base}}$ scales proportionally with $E(\mathbf{x})$ and $\mathcal{P}_{\text{fault}}(\mathbf{x}) = 1 - \prod_{k \in \mathcal{F}} \left(1 - p_0 \exp(-d_k(\mathbf{x}) / \sigma)\right)$.

##### Architectural Analysis I

###### 1. State & Property Generalization (`Shorelines` vs. `Strata`)

In `Crafts`, `CraftProperties` and `CraftState` unified disparate structural atlases through `Blueprints` (rows) and `Material` (columns). `Geography` exhibits an isomorphic structure:

* **Columns**: Both `Shorelines` and `Strata` index their horizontal atlas axis by `Seasons` (`spring`, `summer`, `autumn`, `winter`).
* **Rows**: `Shorelines` index their vertical atlas axis by `Directions` (`up`, `left`, `down`, `right`), whereas `Strata` index their vertical axis by `Formations` (`mesas`, `spires`, `buttes`).

To avoid ad-hoc proliferation of unrelated state fields while honoring semantic distinction:

* Define a shared base `GeographyState(AssetState)` in `src/app/models/state/assets/geography.py` containing `position: Optional[Position]`, `season: Seasons`, `hitboxes: List[Hitbox]`, and `_keys: Optional[List[Tuple[str, int, int]]]`.
* `ShorelineState(GeographyState)` declares `orientation: Directions` and `length: int`.
* `StrataState(GeographyState)` declares `formation: Formations` and `delta: int = 1` (used by `buttes` and `mesas` for elevation offset resolution).
* In `GeographyProperties` (`src/app/models/properties/assets.py`), widen `hitboxes` from `Optional[List[Hitbox]]` to mirrored polymorphic formation mappings:
```python
hitboxes: Optional[Union[Dict[str, List[Hitbox]], List[Hitbox]]] = field(default_factory=list)
probabilities: Optional[Dict[str, float]] = None

```


This allows `Shorelines` to retain `hitboxes: null` (synthesized dynamically via `thickness`) while `Strata` YAML property files can declare explicit per-formation relative hitboxes (`mesas`, `spires`, `buttes`) and optional per-asset formation probability overrides.

###### 2. Systems Affected

Because `Strata` introduce static $m = 0$ obstructions, multi-elevation surfaces ($E + 1$), and incline transitions ($\Delta E = \pm 1$) into `Geography`, the following systems **not** present in the current context window will be impacted:

| System / Module | Address | Impact & Required Modification |
| --- | --- | --- |
| **Semantics** | `src/app/static/semantics.py` | Add `STRATA = "strata"` to `AssetInstances` and `Relations`; add `Formations(Enum)` (`MESAS`, `SPIRES`, `BUTTES`); add `FORMATION = "formation"` to `FrameTypes` and `HitboxTypes`. |
| **Property & State Schemas** | `src/app/game/logic/relations/materials.py` | Register `strata` under `Substrates.STANDARD (0)`. If defaulted to `Substrates.SURFACES (-2)` like `shorelines`, Sprites at elevation $E$ would render *on top of* `spires` and `mesas` regardless of `ground_y`. |
| **Spawnable Group & Cradle** | `src/app/models/groups.py`, `src/app/services/generators/game/cradle.py` | Add `strata: Dict[str, GeographyProperties]` to `SpawnableGroup`. Add `Cradle.spawn_strata(...)` to instantiate `Strata` assets using `recipes.geography.strata` and `Substrates.STANDARD`. |
| **Hitbox ECS Component** | `src/app/assets/hitboxes/geography.py` *(or `hitboxes.py`)* | Implement `FormationHitbox(HitboxSchema)`. Must emit `[E]` for `spires` and `[E, E + 1]` for `mesas` and `buttes` in `elevations()`, and return tier-appropriate footprints in `get(properties, state, elevation)`. |
| **Board Queries & Caches** | `src/app/game/board/core.py`, `src/app/game/board/caches.py` | Expose `board.strata(layer=None)`. Ensure `board.weights(layer, elevation)` and `board.obstacles(layer, elevation)` include `geography.strata` ($m = 0$) so `CollisionMechanics`, `NavigationMechanics` (RRT), and `Actuator` (fluid raycasting) recognize `Strata` as static obstacles. |
| **Collision & Incline Physics** | `src/app/game/logic/mechanics/spatial/collision.py`, `src/app/game/logic/mechanics/core/motion.py` | Update Phase 0 incline traversal (`_traverse_stairs`) in `CollisionMechanics` to also evaluate `strata` with `state.formation == Formations.BUTTES.value` along the `DOWN` approach vector ($v_y < 0 \implies E + 1$, $v_y > 0 \implies E - 1$). Ensure gravity/support checks in `MotionMechanics` recognize `mesas` and `buttes` at $E + 1$ as valid supporting surfaces. |
| **Season Mechanics** | `src/app/game/logic/mechanics/world/season.py` | When `SeasonEvent` triggers, iterate `board.strata()` alongside `board.shorelines()` to update `state.season = board.calendar.season` and invalidate `state._keys = None`. |
| **Hydration Pipeline (`Migrator` & `Builder`)** | `src/app/services/orchestration/migrator.py`, `src/app/services/orchestration/builder.py` | Compile `StrataIndex` in `Builder`. In `Migrator`, invoke `Cartographer.generate_strata(layer, board, strata_index)` during Phase 2 hydration. |

###### 3. Hydration Execution Order Invariant

In `Migrator`, procedural generation ordering across `Tiles`, `Strata`, `Perimeter`, and `Fluids` is strictly constrained by causal dependencies:

1. **`Tiles` Hydration**: Populates `board.caches.tilemap[layer][ENVIRON]`.
2. **`Cartographer.generate_strata`**: Extracts faultlines from `Environ` tiles, checks initial static `Objects`/`Crafts` occlusions, and adds `Strata` ($m = 0$) to the `Board`.
3. **`Perimeter.generate`**: Extracts `Tiles`, `Objects`, `Crafts`, and newly spawned `Strata` (`mesas` and `buttes` at $E + 1$, static obstructions at $E$) to build tier boundary hulls.
4. **`Actuator.propagate` & `Cartographer.generate` (Shorelines)**: Raycasts `Fluids` against `board.obstacles` and `board.weights`. Because `Strata` are already on the `Board` with $m = 0$, fluid streams striking a `spire`, `mesa`, or `butte` will automatically truncate, form annular pools around the geological formation, bifurcate, and synthesize `Shorelines` along the resulting water contour.

##### User Review I

**Context**

The following Environ Tiles have been pulled from the LPC database and atlased over Seasons. These Environs will form the core **Biomes** of the Board, and they will be formally inducted into the Application semantics as a fundamental part of the engine, i.e. Geography atlasing will index over Biomes, when possible.

- **Biomes** (Environ Tiles): `cave`, `desert`, `highland`, `marsh`, `temperate`, `tropic`, `tundra`
- **Geography**: `formations`, `landscapes`, `shorelines`, `strata`

Below is an accounting and classification of what is available, and a description of what "differentia" and "modalities" can be extracted from the Asset files. This should not be interpretted to mean the categorization of the Asset files is finalized, or that further refinement of the Atlases and functionality will not occur. What follows is merely draft notes.

###### Instance: Strata

- `ledges`: 
    - Two tier surface with a vertical Ascent in its center allowing Sprites to traverse elevations.
    - Frame Dimensions (Single Cell): 96x64
    - Atlas: (Row: Biomes, Column: Seasons)
    - Unidirectional, i.e. can only face one direction.
- `shelves`
    - Frame Dimensions (Single Cell): 96x96 
    - Atlas (Row: Biomes, Column: Seasons)
    - If state.elevation = n, then elevated surface = n + 1
- `mesas`
    - Frame Dimensions (Single Cell): 96x160
    - Atlas: (Row: Biomes, Column: Seasons)
    - If state.elevation = n, then elevated surface = n + 2 

###### Instance: Landscapes

- `mounds`:
    - Frame Dimensions: (Single Cell): 96x96
    - Atlas: (Row: Biomes, Column: Seasons)
    - Walkable Surface, i.e. does not qualify as Obstacle. Has no elevation differential.
- `holes`:
    - Frame Dimensions (Single Cell): 96x96
    - Atlas: (Row: Biomes, Column: Seasons)
    - Needs a new designation seperate from `is_weight` or `is_obstacle`. Should be excluded from Sprite path finding, but should act as a "sink" for Fluid, meaning Holes terminate all Fluid flow.
    
###### Instance: Formations

Recall Geologics = (limestone, feldspar, granite, marble). All Assets in this (Category, Instance) have their Frames indexed across the Geologics partition.

- Obstacle Family: Formations with no walkable surfaces.
    - Assets:
        - `formation-basement`: Frame Dimensions (Single Cell): 55x32
        - `formation-bed`: Frame Dimensions (Single Cell): 138x104
        - `formation-boulder`: Frame Dimensions (Single Cell): 59x54
        - `formation-butte`: Frame Dimensions (Single Cell): 64x61
        - `formation-crag`: Frame Dimensions (Single Cell): 50x64
        - `formation-stone`: Frame Dimensions (Single Cell): 29x24
        - `formation-tors`: Frame Dimensions (Single Cell): 61x79
- Elevated Family: Elevated, walkable surface with lower tier obstacle hitbox. 
    - Assets:
        - `formation-plateau`:
            - Frame Dimensions (Single Cell): 96x160 
            - Elevation Surface = Baseline Elevation + 2
        - `formation-ridge`: 
            - Frame Dimensions (Single Cell): 96x96
            - Elevation Surface = Baseline Elevation + 1

The Atlases *could* be collapsed in (Row: Formations, Columns: Geologics), but would result in lots of empty space as the Assets are vastly different sizes.

###### Instance: Shorelines

Already implemented, but enumerating for completeness. Also needs a little refactor, described below.

- Bank Family: 
    - Assets:
        - `bank-cave`
        - `bank-desert`
        - `bank-highland`
        - `bank-marsh`
        - `bank-temperate`
        - `bank-tropic`
        - `bank-tundra`
    - Atlas: (Row: Directions, Column: Seasons)
    - Already handled by Actuator.
    - Note: Assets implicitly related to Biome.

The current implementation of Shorelines does not handle edges, even though the Asset files themselves accomodate edging. 

**Atlas**

Each cell (Direction, Season) is divided into thirds along its cardinal axis (horizontal or vertical). The first third of the cell is the starting cap. The second third of the cell is a multiplicand, to be used for extending the Shoreline to an arbitary size. The third cell is the ending cap. 

Current implementation naively indexes the Shoreline frame without taking into account the finer partitioning of its atlas into multiplicands and caps.

###### Service: Environator

**Notes**

- formation-ridge, formation-plateau, mesas and shelves are meant to be "Platforms", i.e. surfaces Sprites get to by jumping or falling. Jumping is not yet implemented in Sprite Actions, so this method of ingress onto the surface cannot occur currently. However, implemetation should proceed with knowledge that jumping will eventually be introduced.

Currently all Assets are specified individually in the state file, e.g. Resources, Objects, Crafts, etc. are manually written out in the YAML file.Current procedural generation does the following: After Fluid sources are specified in state file, Fluid flows are generated by Actuator. Then the Cartographer creates shorelines where fluid assets meet environ tiles.

Introducing elevation that is procedurally generated complicates things and needs to be fully mapped out before implementation. Main issue is how elevation interacts between the rendering system and three different Asset classe, Geography, Tiles and Fluids.

- Currently Tiles are treated as if `elevation = 0`, always. However, Ledges require connections to Environ Tiles from the north and south. If Ledges are to transition Sprite Elevation, Tiles need to be deployable on arbitrary elevations.
- Tile Elevation boundaries have to be treated with care to prevent Sprites and Objects moving "underneath" them. Tile Elevations need to be enclosed by hitboxes that prevent elevated traversal, except in the case of Ledges.
- Generation should be aware of contradictory topologies and always generate consistent geographies/geometries. 

Mesas, Shelves, Mounds, Patches, etc. are relatively isolated, insofar they are "self-contained" assets that do not require "connections" to other assets at their elevated tiers; they only need to deploy their baselines onto an Environ Tile. Ledges seem to be major complication, as it will require procedural generation to take over the handling of Environ Tiles. 

However, if Procedural Generation takes over Tile handling, then the current State file spec will generate inconsistencies, e.g. doors being deployed inside of strata, and other things that come with a state file that is unaware of what geography will be generated beforehand

This will eventually need to occur anyway, however losing the ability to test Assets on the fly is undesirable. Probably what needs to happen: Main Menu should use "New Game" to generate fresh, procedurally generated worlds that do not have any prior Assets deployed them. "Load Game" should load the game state. So, really, this won't result in the loss of fast prototyping. It will just further refine the main workflow. Need to be careful not to overwrite the prototype world, `data/state/world-01` (although it is backed up in version control).

**Concept: Worlds**

- World Size: (small (1280x1280), medium (3200x3200), large (9600x9600)) 
    - Allow user to select the world size when "New Game" is selected.

The World is divided into a (3x3) grid of Biomes/Environs:

| biome | biome | biome|
| - | - | - |
| highland | tundra | marsh |
| temperate | temperate | temperate |
| tropic | desert | tropic |
| temperate | temperate | temperate |
| highland | tundra | marsh |

Environ Tile multiples are calculated to fit the grid and world size. Note the world size is dependent on tile size, e.g. current sizes assume Tiles are 32x32. Which is fine for now. Will need to keep generality in mind, though, insofar that tiles could potentially be different sizes. Complicate procedural generation considerably if things don't "fit" together.

###### Logic: Procedural Generation

- **NOTE**: Caves are excluded from the current considerations, as they will require the concept of Underground.

Attempt to formulate the principles of Procedural Generation (not to be taken as gospel, although there is a subtle and irrevocable dependency on the asset file and perspective angle of the LPC spec that can only be understood by examining vertical dimensions of the Asset file and perceiving the 60 degree perspective angle).

**Definitions**

- Ground Level (G): Desert, Marsh
- Surface Level (S): Tropic, Temperate
- Mountain Level (M): Tundra, Highland

**Process Specs: Generation**

1. World is divided into Biomes. Biomes have elevation transitions where they meet that must be satisfied when the internal elevation of the Biome is calculated (i.e. the Environ Tiles contained *in* the boundaries of the Biome). Elevations must always preserve the relative ordering of Biomes (Ground, Surface, Mountain), i.e. elevations taken from Ground Biomes must, on average, be less than elevations take from Surface or Mountain (*on average* being an important clause allowing local variation).
2. When Biomes meets and their elevations are not equal, this necessarily and naturally forms conditions for Strata and Formation generation, i.e. under these conditions P(generation) = 1

**Principles: Biomes**

- Assumptions:
    - Highlands have the highest probability of generating Formations and Strata.
    - Highlands have the highest elevation.
    - Deserts have the lowest probability of generating Formations and Strata.
    - Deserts have the lowest elevation.

These principles together mean Highland and Deserts act as the boundaries for the gradient of the probability distribution that emanates from the Faultlines. More succinctly, these assumptions can be condensed,

1. *Probability Law of Elevation*: The probability of Strata and Formation generation at a given Environ Tile is directly proportional to the Environ's elevation.
2. *Biome Elevation Ordering*: The relative elevations of Biomes should tend towards the sequence { desert, marsh, tropic, temperate, tundra, highland }.

**Principles: Landscapes**

1. Landscapes do not alter elevation, but elevation increases the probability of their generation.

**Principles: Strata**

1. Shelves and Mesas have no dependencies and can be deployed without consideration at *any* elevation.
2. If a Ledge's south end (baseline) is deployed at elevation z, it's north end must be elevation z + 1.
3. If a Mesa's south end touches elevation z, then its elevated surface must span z + 2.
3. If a Shelf's south end touches elevation z, then its elevated surface must span z + 1.




##### Architectural Analysis II

###### 1. Scope Decomposition (Phase 11 vs. Adjacent Phases)

| Concept from User Review I | Recommendation | Architectural Justification |
| --- | --- | --- |
| **Biomes, `Strata`, `Landscapes`, `Formations`, retiring `objects.obstacles**` | **Keep in Phase 11** | Core geological taxonomy, multi-tier hitboxes, hydrological sinks, and procedural landform generation. Resolves `@TODO(11)` on `objects.obstacles`. |
| **Multi-Elevation `Environ` Tiles & `Ledges**` | **Keep in Phase 11 (Dedicated Milestone)** | Required for `ledges` to bridge adjacent elevation tiers. Demands explicit updates to `Screen`, `Cache.cached_tilemap`, `Perimeter`, and `MotionMechanics` substrate support. |
| **`Environator` & "New Game" World Generation** | **Keep in Phase 11 (Small/Medium only; gate Large on Phase 02.08)** | Preserves `data/state/world-01` and `world-testbed` for prototyping while introducing procedural worlds via Main Menu. |
| **`Shorelines` Edge Capping (1/3 cap, 1/3 multiplicand, 1/3 cap)** | **Defer to Phase 09.10 (`Shoreline Edges`)** | Already tracked on the Task Board. In Phase 11, only add the missing `bank-tundra` configuration so all 7 biomes resolve cleanly. |
| **`Parcels` (Shovel Tilling)** | **Defer to a new Phase (Ecology / Tilling)** | Depends on `InteractionMechanics`, `mine` + `shovel` Equipment checks, and Resource Lifespan planting. Structurally closer to `Objects` or `Resources` than `Geography`, because player-dug parcels are intentional and must persist in save files. |
| **`Spheroid` (World Wrapping)** | **Defer to Phase 03.06 (`Perimeter Containment`) or a dedicated Refactor** | Wrapping dynamic entities seamlessly across seams touches `Screen.camera`, `render.render` quadrant tiling, periodic broad-phase spatial hashing, RRT pathfinding across seams, and `Perimeter` exemption at $E = 0$. |

###### 2. Critical Architectural Conflicts & Ambiguities

**A. $60^\circ$ Perspective Drop (`55 px`) vs. LPC Vertical Grid (`64 px`) and Northern Freefall**

* **Vertical Discrepancy**: `MotionMechanics` computes one unit elevation drop as $\Delta y_{\text{elevation}} = \lfloor 32 \tan(60^\circ) \rfloor = 55\text{ px}$. The curated LPC `Strata` assets step by $64\text{ px}$ per tier (`ledges`: $96 \times 64$; `shelves`: $96 \times 96 = 32 + 64$; `mesas`: $96 \times 160 = 32 + 128$). Stepping south off a `mesa` ($E + 2$) drops $2 \times 55 = 110\text{ px}$, leaving a dynamic body $18\text{ px}$ short of clearing a $128\text{ px}$ cliff face—landing it *inside* the tier-$E$ obstacle footprint.
* **Northern-Edge Freefall Trap**: Because orthographic gravity displaces $+y$ (southward on screen) during freefall, an entity stepping off the **northern** edge of an elevated `shelf`, `mesa`, `formation-plateau`, or elevated `Environ` tile falls $55\text{ px}$ southward—depositing it at $E - 1$ directly *underneath* the elevated footprint.
* **Design Resolution Required**:
    1. Either calibrate the tier-$E$ base obstacle footprint to terminate at or above the landing line ($y_{\text{deck\_bottom}} + \Delta E \cdot 55\text{ px}$), or decouple visual height from walkable deck/cliff hitboxes in `GeographyProperties`.
    2. For northern edges of elevated platforms and tiles, either enclose the northern flank with a boundary barrier at tier $E_{\text{top}}$ (preventing walk-off to the north) or reserve north-edge descent for explicit `falling` exit offsets.

**B. Multi-Elevation `Environ` Tiles Break Flat `bg_canvas` Rendering**

* Currently, `Board.renderables()` filters out `AssetCategories.TILES`, and `Screen._prerender()` bakes all `Environ` tiles onto a single flat `bg_canvas` rendered unconditionally beneath all entities.
* If `Environ` tiles deploy at $E \ge 1$ to connect across `ledges`, a flat `bg_canvas` cannot obey the Painter's Algorithm sort key `(elevation, substrate, ground, priority)`—a Sprite at $E = 0$ walking south of an $E = 1$ cliff would draw *over* the elevated tile, or a Sprite at $E = 1$ would lack proper depth interleaving.

* **Two Architectural Options**:

1. **Tiered Background Baking (Recommended for performance)**: Keep $E = 0$ `Environ` tiles baked on `bg_canvas`, while `Environ` tiles at $E \gt 0$ are emitted as renderables at `(E, Substrates.ENVIRON, ground, priority)` (or baked into per-tier canvases composited in elevation order).
2. **Substrate Support & Cliff Containment**: `MotionMechanics` (`fields.update`) currently checks $E \gt 0$ substrate support only against `Bridges`, `Stairs`, and non-obstacle `Struts`. It must be extended to recognize `Environ` tiles at $E$, `Strata` (`shelves`, `mesas`, `ledges`), and elevated `Formations` (`formation-ridge`, `formation-plateau`). Likewise, `Perimeter.extract` must include `Environ` tiles at their actual `tile.elevation` rather than hardcoding `elevation == 0`, and tier-$E$ cliff-face walls must prevent $E = 0$ entities from walking underneath $E = 1$ tiles except through `ledges`.


**C. `Holes` Require a First-Class Hydrological Sink & Navigation Predicate**

* `User Review I` specifies that `holes` must be excluded from Sprite pathfinding while terminating all Fluid flow as a sink, distinct from `is_weight` and `is_obstacle`.
* **In `Actuator**`: Currently, striking any static `Asset` ($m = 0$) triggers `_partition_pool` and `_propagate_branches`. `Actuator.propagate` and `_propagate_branches` must check a sink predicate (`is_sink`) on `struck_obstacle`: when true, truncate `stream_length` at the hole, emit **no annular pool**, and emit **no child branches**.
* **In `NavigationMechanics` & `CollisionMechanics**`: `Cache.get_obstacles()` feeds RRT planning. Including `holes` (or querying a union of obstacles + sinks) keeps Sprites from pathing across them. Clarify physical interaction for non-pathfinding motion: if `holes` have `mass = -1` (excluded from `is_weight`), Projectiles fly over them cleanly, but Players and sliding Crates will walk/slide straight over them unless `CollisionMechanics` or `Perimeter` enforces a pit boundary (or triggers a fall/hazard reaction).

**D. Biome Grid Geometry (`5x3` vs. `3x3`) & `9600x9600` GPU Texture Limit**

* **Grid Dimension Mismatch**: `User Review I` refers to a `(3x3)` grid, but the provided table defines a **`5x3` latitudinal band grid** (`highland | tundra | marsh` at both poles, `temperate` mid-latitudes, `tropic | desert | tropic` equator). The `5x3` band structure is superior for future `Spheroid` wrapping because North and South edges share identical biomes.
* **Tile Divisibility**: Assuming $32 \times 32$ tiles:
    * `small` ($1280 \times 1280$): $40 \times 40$ tiles ($40 / 5 = 8$ exact rows, but $40 / 3 = 13.\overline{3}$).
    * `medium` ($3200 \times 3200$): $100 \times 100$ tiles ($100 / 5 = 20$ exact rows, $100 / 3 = 33.\overline{3}$).
    * `large` ($9600 \times 9600$): $300 \times 300$ tiles ($300 / 5 = 60$ and $300 / 3 = 100$ exact).
* For 3 columns on non-divisible widths, `Environator` must distribute remainder tiles deterministically (e.g., `[13, 14, 13]` and `[33, 34, 33]`), or align world sizes to multiples of $\text{lcm}(3, 5) \times 32 = 480\text{ px}$ (e.g., $1440$, $3360$, $9600$).
* **VRAM & `GL_MAX_TEXTURE_SIZE` Blocker**: `Screen` allocates full-board `bg_canvas` and `fg_canvas` GPU textures. At $9600 \times 9600$, two RGBA textures consume $\approx 737\text{ MB}$ of VRAM and exceed the `8192` px hardware texture limit on many GPUs, causing silent null textures. **Gate `large` world selection on `Phase 02.08: World Chunks**`.

**E. Save Persistence (`Board.serialize`) for Procedural Geography**

* `Board.serialize()` (`src/app/game/board/core.py`) currently skips all `AssetCategories.GEOGRAPHY`. That works when `Geography` contains only `Shorelines` (re-derived dynamically by `FluidMechanics`).
* Once `Environator` generates probabilistic `Strata`, `Formations`, and `Landscapes`, skipping all `Geography` on save means reloading a saved world either loses all landforms or forces re-generation.
* **Resolution**: Change `Board.serialize()` to skip only `AssetInstances.SHORELINES` (derived from `Fluids`) rather than all of `AssetCategories.GEOGRAPHY`, so generated landforms persist verbatim in save files (and support future mutation/mining).

**F. Unresolved Spec Inputs Needed Before Implementation**

1. **Biome Atlas Row Order**: Confirm whether `(Row: Biomes, Column: Seasons)` sheets follow alphabetical order (`cave, desert, highland, marsh, temperate, tropic, tundra`) or elevation order (`desert, marsh, tropic, temperate, tundra, highland` + `cave`).
2. **Formation Frame Dimensions**: Provide pixel `(w, l)` dimensions and per-asset hitboxes for `formation-basement`, `formation-bed`, `formation-boulder`, `formation-butte`, `formation-crag`, `formation-plateau`, and `formation-ridge`.
3. **Hole Kinetic Policy**: Confirm whether Players/Crates are blocked at Hole edges (impassable pit boundary while Projectiles pass over) or fall into them.

###### Outline

**1. Pipeline Separation: `Environator` vs. `Cartographer` vs. `Actuator`**

Procedural synthesis naturally separates into three stateless services executed in strict topological order during world creation / hydration:

```mermaid
flowchart LR
    A[MainMenu: New Game] --> B[Environator: Biome Grid & Elevation Field]
    B --> C[Environator: Multi-Tier Environ Tiles]
    C --> D[Cartographer: Strata, Formations & Landscapes]
    D --> E[Perimeter: Tiered Boundaries & Cliff Hulls]
    E --> F[Actuator: Fluid Raycasting & Sink Termination]
    F --> G[Cartographer: Shoreline Contours]

```

1. **`Environator`** owns macro-geography: partitioning world dimensions into the $5 \times 3$ `Biomes` grid, computing a consistent discrete elevation field $E(x, y)$ honoring $G \le S \le M$ ordering, and emitting `Environ` tile deployments at arbitrary $E \ge 0$.
2. **`Cartographer`** owns meso-geography:
    * **Pre-Fluid Pass**: Synthesizing mandatory `ledges` / cliff faces along $\Delta E \neq 0$ tile transitions and probabilistically placing `Strata` (`shelves`, `mesas`), `Formations`, and `Landscapes` (`mounds`, `holes`) according to elevation and faultline probability fields.
    * **Post-Fluid Pass** (existing): Synthesizing `Shorelines` along water contours produced by `Actuator`.
3. **`Actuator`** evaluates `Fluid` propagation against static bodies ($m = 0$) and terminates streams cleanly on `Landscapes` marked as hydrological sinks (`holes`) without creating pools or branches.

**2. Unified Geography Schema & Frame Strategies**

Unlike `Architectural Analysis I` (which assumed one `FormationFrame`), the curated assets map cleanly onto **three** orthogonal Frame strategies already idiomatic to the Engine:

* **`CardinalFrame`** *(existing)*: `(Row: Directions, Column: Seasons)` for `shorelines`.
* **`BiomeFrame`** *(new)*: `(Row: Biomes, Column: Seasons)` for `strata` (`ledges`, `shelves`, `mesas`) and `landscapes` (`mounds`, `holes`). Seasonal synchronization in `SeasonMechanics` updates `state.season` and invalidates `state._keys` uniformly across all `GeographyState` instances carrying a `season` field.
* **`ObjectFrame`** *(reused)*: `(Row: 0, Column: Geologics)` for `formations`. Each `formation-*` asset declares `material: { genus: geologics }` in `GeographyProperties` and binds `material: Enumerated[Geologics]` on `FormationState`. No redundant frame class is required.

Hitbox resolution splits cleanly into two stateless `HitboxSchema` strategies:

* **`DynamicHitbox`** *(existing)*: Used by `shorelines` (and `mounds` / `holes` when configured with static/empty footprints).
* **`ElevationHitbox`** *(new)*: Used by `strata` and `formations`. Reads `properties.delta` (`0`, `1`, or `2`) and `properties.hitboxes` (keyed by tier offset or base/deck roles) to return:
    * `elevations(props, state)`: `[E]` when `delta == 0`; `[E, E + delta]` when `delta > 0`.   
    * `get(props, state, elevation)`: Tier-$E$ obstruction footprint (3-sided with southern ascent opening for `ledges`; solid base for `shelves`, `mesas`, and `formations`) and Tier-$(E + \Delta E)$ walkable deck footprint for elevated surfaces.

**3. Affected Subsystems & Invariants**

| Subsystem | Address | Required Change |
| --- | --- | --- |
| **Semantics** | `src/app/static/semantics.py` | Add `Biomes(StrEnum)`, `WorldSizes(StrEnum)`, `STRATA`, `LANDSCAPES`, `FORMATIONS` to `AssetInstances`; add `BIOME` to `FrameTypes`, `ELEVATION` to `HitboxTypes`; remove or deprecate `AssetInstances.OBSTACLES`. |
| **Models** | `src/app/models/properties/assets.py`, `src/app/models/state/assets/geography.py` | Generalize `GeographyProperties` with `delta: int = 0`, `sink: bool = False`, `ascent: bool = False`, `material: Optional[Material] = None`, and tiered `hitboxes`. Define `GeographyState`, `ShorelineState`, `StrataState`, `LandscapeState`, and `FormationState`. |
| **Board & Cache** | `src/app/game/board/core.py`, `src/app/game/board/modules/cache.py` | Update `Cache.get_obstacles()` to include static `strata`, `formations`, and `landscapes` sinks (`holes`); support multi-tier `cached_tilemap` lookups or elevation-aware `board.tile()`; update `Board.serialize()` to persist `strata`, `formations`, and `landscapes` while still skipping `shorelines`. |
| **Screen** | `src/app/game/screen.py` | Render `Environ` tiles with `elevation > 0` in the Painter's Algorithm sort pass (at substrate `-4`) rather than flattening them onto tier-0 `bg_canvas`, ensuring correct depth occlusion against lower-tier entities. |
| **Gravity & Collisions** | `src/app/game/logic/mechanics/core/motion.py`, `src/app/game/logic/mechanics/spatial/collision.py` | Extend `fields.update()` substrate support at $E > 0$ to check elevated `Environ` tiles, `Strata`, and elevated `Formations`. Generalize Phase 0 incline traversal in `CollisionMechanics` to support `ledges` (`ascent == True`) alongside `Crafts.STAIRS`. |
| **Hydrology** | `src/app/services/generators/game/actuator.py` | Include `sink` assets in `_collect_obstacles`; when raycast strikes a sink (`properties.sink == True`), truncate stream length at the sink without expanding a pool or discharging child branches. |
| **Seasons** | `src/app/game/logic/mechanics/world/seasons.py`, `src/app/game/menus/handlers.py` | Synchronize `state.season` and invalidate `_keys` across all seasonal `Geography` instances (`shorelines`, `strata`, `landscapes`) on `SeasonEvent`. |
| **Hydration & Main Menu** | `src/app/services/orchestration/migrator.py`, `src/app/game/menus/` | Route "New Game" through a World Size menu that invokes `Environator` + `Cartographer` to hydrate a fresh board without modifying `data/state/world-01`; keep "Load Game" bound to saved/static state files. |

##### User Review II

Agreed that Shoreline Edging, Parcels and World Spheroid should be deferred to later refactors. It has been made so. 

**Notes**

- We've lost the StrataIndex. This is still required even though Strata and Shelves have subsumed the relationship into their Frame atlas; They still have dependencies on the Environ Tiles in which they are embedded, although it should probably be a more general "GeologyIndex". The ShorelineIndex should be "absorbed" into a higher level relation. The "from_properties" needs to have arguments for all the Geography instances, e.g. `from_properties(shoreline_properties, strata_properties, formation_properies)`. Then it needs to be determined what relations need to be extracted from the properties.
- Hardcode World Size to Medium for this phase. Defer new menu workflow to new refactor.
- Need a relation to bridge the generation of Geologic Geography (Formations) with Seasonal Geography (Strata, Landscapes). Strata and Landscapes are explicitly bound to their Environ Tile, but it is not yet clear how Geologics will factor into the formulae.
- Detailed Geography specs with hitboxes defined now available. `priorty` may be incorrect.

**Proposal: Geologic Generation**

- Biome Principles
    1. Limestone: Only forms within a certain radius of Fluid. Note, because Fluid flow is potential variable due to environmental interactions, this principle only applies during initialization.
    2. Feldspar: Only forms in `marsh` and `tropic` Biomes.
    3. Granite: Only forms in `tundra` and `highland` Biomes.
    4. Marble: 
- Formation Principles:
    - `basements`: 
    - `beds`:
    - `boulders`:
    - `buttes`:
    - `crags`:
    - `plateaus`
    - `stone`
    - `tors`

###### Data Structures

Recall that Property models are supposed to be categorical, not instance level. Currently, Geography, as an Asset that exists essentially within relations, has many bespoke properties. Attempt to refactor property data model:

**Geography Properties**

```yaml
geography:
    <instance>:
        family: <shoreline families | landscape familes | formation families | strata families >
        relations:
            environ: <key>
            fluid: <key>
        dimensions:
            w:
            l:
        hitboxes: []
        # instance specific properties that should be abstracted somehow
        thickness: <int>
        # actually, thinking about this, it seems like Shorelines should just declare static hitboxes that defines their thickness. This seems like unnecessary bloat altogther. Except for the fact that Shoreline hitboxes are dynamically generated. I don't see why the dynamic generation couldn't referenced the static hitboxes with the semantic understanding that they are to be used to compute thickness.
```

Families: Groupings of Assets that form "functional" units.

- Shoreline Families: `banks`
- Formation Families: `rostrums`, `obstacles`
- Landscape Families: `surfaces`, `sinks`
- Strata Families: `platforms`, `differentials`

The Geography `family` determines:

1. How hitbox schemas are handled.
2. The relation schema specified under `relations`.

##### Goals

###### Goal: Biome Semantics & Generalized Geography Schemas

Establish `Biomes` and `WorldSizes` in application semantics, split `Geography` into `shorelines`, `strata`, `landscapes`, and `formations`, and formalize `GeographyProperties` and `GeographyState` subclasses. Configure `bank-tundra` and asset property entries in `src/assets/geography/main.yaml`, retiring `objects.obstacles` into `geography.formations`.

###### Goal: Biome-Seasonal & Multi-Tier ECS Components

Implement `BiomeFrame` to index `(Row: Biomes, Column: Seasons)` atlases with memoized key caching on `state._keys`, reuse `ObjectFrame` for `Geologics`-indexed `Formations`, and implement `ElevationHitbox` to resolve multi-tier participation ($[E]$ vs. $[E, E + \Delta E]$) and base/deck footprints aligned with the $60^\circ$ orthographic drop law.

###### Goal: Multi-Elevation Tiles, Ledge Ascent & Hydrological Sinks

Support arbitrary `elevation >= 0` on `Environ` tiles across `Screen` rendering, `Perimeter` extraction, and `MotionMechanics` substrate support. Generalize Phase 0 incline traversal in `CollisionMechanics` so `ledges` transition dynamic bodies between $E$ and $E + 1$, and update `Actuator` + `Cache.get_obstacles()` so `holes` act as zero-pool Fluid sinks excluded from Sprite RRT pathfinding.

###### Goal: Procedural World & Landform Synthesis (`Environator` & `Cartographer`)

Implement `Environator` to partition configurable world sizes (`small`, `medium`) into the $5 \times 3$ latitudinal `Biomes` grid and generate topologically valid elevation fields respecting $G \le S \le M$ ordering. Extend `Cartographer` to synthesize mandatory cliff/ledge transitions at $\Delta E \neq 0$ boundaries and sample `Strata`, `Formations`, and `Landscapes` along the elevation-proportional and faultline probability distribution.

###### Goal: Non-Destructive "New Game" Flow & Save Persistence

Connect Main Menu "New Game" to a World Size selection flow backed by `Environator`, leaving `data/state/world-01` and `world-testbed` intact for prototyping. Update `Board.serialize()` to retain procedural `strata`, `formations`, and `landscapes` in saved states while keeping `shorelines` dynamically regenerated.

##### Tasks

**1. Task: Semantics, Properties, States, and Asset Configuration**

*Objective*: Induct `Biomes`, `WorldSizes`, and the four `Geography` instances into semantics, Pydantic schemas, recipes, materials, and asset property manifests.

* [ ] Subtask: Add `Biomes`, `WorldSizes`, and `AssetInstances` (`STRATA`, `LANDSCAPES`, `FORMATIONS`), `FrameTypes.BIOME`, and `HitboxTypes.ELEVATION` to `src/app/static/semantics.py`.
* [ ] Subtask: Generalize `GeographyProperties` in `src/app/models/properties/assets.py` with `delta`, `sink`, `ascent`, `material`, and tiered `hitboxes`, and register `strata`, `landscapes`, and `formations` on `GeographyPropertiesSchema` and `GeographyStateSchema`.
* [ ] Subtask: Refactor `src/app/models/state/assets/geography.py` into `GeographyState` with subclasses `ShorelineState`, `StrataState` (`biome`, `season`, `delta`), `LandscapeState` (`biome`, `season`), and `FormationState` (`material`).
* [ ] Subtask: Register `geography.strata`, `geography.landscapes`, and `geography.formations` in `src/data/configurations/assets/recipes/main.yaml` and substrate mappings in `src/data/configurations/assets/materials/main.yaml`.
* [ ] Subtask: Populate `src/assets/geography/main.yaml` with `bank-tundra`, `ledges`, `shelves`, `mesas`, `mounds`, `holes`, and all seven `formation-*` assets once pixel dimensions and tier hitboxes are finalized; migrate legacy `objects.obstacles` references to `geography.formations`.

**2. Task: ECS Frame, Hitbox, and Cradle Spawning Components**

*Objective*: Implement `BiomeFrame` and `ElevationHitbox`, register them in `AssetFactory`, and expose spawning interfaces on `Cradle`.

* [ ] Subtask: Implement `BiomeFrame` in `src/app/assets/frames/geography.py` indexing `(Biomes, Seasons)` with `state._keys` caching.
* [ ] Subtask: Implement `ElevationHitbox` in `src/app/assets/hitboxes/geography.py` emitting `[E]` or `[E, E + delta]` and resolving tier-specific obstacle, ascent, and walkable deck hitboxes calibrated against `TIER_DROP_DISTANCE`.
* [ ] Subtask: Register `BiomeFrame` and `ElevationHitbox` in `AssetFactory` and add `strata`, `landscapes`, and `formations` to `SpawnableGroup`.
* [ ] Subtask: Implement `Cradle.spawn_strata`, `Cradle.spawn_landscape`, `Cradle.spawn_formation`, and `Cradle.spawn_tile` in `src/app/services/generators/game/cradle.py`.

**3. Task: Multi-Elevation Tiles, Physics, Rendering, and Hydrological Sinks**

*Objective*: Integrate elevated `Environ` tiles, `Strata`/`Formation` platforms, `ledge` ascents, and `hole` Fluid sinks into `Board`, `Screen`, `Perimeter`, `MotionMechanics`, `CollisionMechanics`, `Actuator`, and `SeasonMechanics`.

* [ ] Subtask: Update `Cache.get_obstacles()` to include static `strata`, `formations`, and `sink` `landscapes`, and update `Board.serialize()` to persist non-shoreline `Geography` assets.
* [ ] Subtask: Update `Screen._prerender()` and `Board.renderables()` so `Environ` tiles at `elevation > 0` participate in Painter's Algorithm sorting at substrate `-4` while `elevation == 0` tiles remain baked on `bg_canvas`.
* [ ] Subtask: Update `Perimeter.extract` and `Perimeter.generate` to extract elevated `Environ` tiles, `Strata`, and elevated `Formations` across their active elevation tiers and enclose impassable cliff/north-edge boundaries.
* [ ] Subtask: Update `MotionMechanics` (`fields.update`) substrate support checks to recognize `Environ` tiles at $E > 0$, `Strata` decks, and elevated `Formations`.
* [ ] Subtask: Generalize `CollisionMechanics` Phase 0 incline traversal to transition dynamic bodies across `strata` assets with `ascent == True` (`ledges`) in addition to `Crafts.STAIRS`.
* [ ] Subtask: Update `Actuator._collect_obstacles`, `propagate`, and `_propagate_branches` to detect `properties.sink == True` (`holes`) and terminate Fluid flow without pooling or bifurcating.
* [ ] Subtask: Update `SeasonEvent` handling to synchronize `state.season` and invalidate `_keys` on all seasonal `Geography` instances (`shorelines`, `strata`, `landscapes`).

**4. Task: Procedural World & Landform Generation (`Environator` & `Cartographer`)**

*Objective*: Build `Environator` for biome/elevation world synthesis and extend `Cartographer` for cliff/ledge alignment and probabilistic geological placement.

* [ ] Subtask: Implement `Environator` in `src/app/services/generators/game/environator.py` supporting `small` and `medium` world sizes (with remainder-safe $5 \times 3$ biome grid partitioning) and discrete elevation field generation satisfying $G \le S \le M$ ordering.
* [ ] Subtask: Implement `Cartographer._collect_faultlines` to extract interior biome borders and elevation discontinuity segments ($\Delta E \neq 0$) across generated `Environ` tiles.
* [ ] Subtask: Implement `Cartographer.generate_geology` to enforce deterministic cliff/`ledge` placement along $\Delta E = 1$ south-facing borders and probabilistically spawn non-occluded `shelves`, `mesas`, `formations`, `mounds`, and `holes` weighted by elevation and faultline proximity.
* [ ] Subtask: Wire `Environator` and `Cartographer.generate_geology` into `Migrator` hydration strictly before `Perimeter.generate`, `Actuator.pump`, and `Cartographer.generate` (Shorelines).

**5. Task: Main Menu "New Game" Workflow Integration**

*Objective*: Expose procedural world generation through the UI without disturbing static prototype or testbed states.

* [ ] Subtask: Add a World Size selection step (`small`, `medium`; disable or gate `large` until `Phase 02.08: World Chunks`) to the Main Menu "New Game" flow.
* [ ] Subtask: Route "New Game" `StateEvent` dispatch to trigger `Environator`-backed procedural hydration in `Migrator` while keeping "Load Game" bound to serialized saves and `data/state/world-01`.

**6. Task: Test Fixtures & Unit Verification**

*Objective*: Verify multi-tier hitboxes, sink termination, elevation ordering invariants, and procedural synthesis in `tests/unit/`.

* [ ] Subtask: Update `tests/unit/fixtures/` (`structures.py`, `components.py`) with `strata`, `landscapes`, and `formations` spawnables and mock properties.
* [ ] Subtask: Add unit tests verifying `BiomeFrame` indexing/seasonal invalidation, `ElevationHitbox` tier participation and landing-offset invariants, and `CollisionMechanics` `ledge` traversal.
* [ ] Subtask: Add unit tests for `Actuator` sink termination on `holes` (zero pool, zero branches) and `NavigationMechanics` path exclusion around `holes` and `formations`.
* [ ] Subtask: Add unit tests for `Environator` biome grid coverage, mean elevation ordering ($G \le S \le M$), and deterministic seeded synthesis in `Cartographer`.

---

## Documentation Drafts

##### Draft: Geography Substrate and Environ Relation Alignment

* **Page**: `docs/01-assets.md`
* **Heading**: `Category: Geography`

###### Drift

The Geography category section specifies Shoreline rendering on substrate `-3` (conflicting with the `-2` plane defined in `docs/12-architecture.md` and `materials/main.yaml`, where `-3` is reserved for Fluids) and names the Environ binding field `tile` instead of `environ`.

###### Update

Geography Assets represent structural and topographical landforms. Application services generate Geography procedurally rather than reading individual deployments from initial world State.

**Behavior: Rendering**

Shorelines render on substrate `-2`, placing them above Environ Tiles (`-4`) and Fluids (`-3`) and below Bridges (`-1`) and standard Assets (`0`).

**Atlas: (row: Direction, column: Season)**

* columns: `spring`, `summer`, `autumn`, `winter`
* rows: `up`, `left`, `down`, `right`

**Properties: GeographyProperties(AssetProperties)**

* `mass: int`
* `thickness: int`
* `hitboxes: List[Hitbox]`
* `environ: str` (Primary key)
* `fluid: Optional[str]` (Secondary key)

**Hitbox: DynamicHitbox**

* Resolves active footprints from `state.hitboxes`.

##### Draft: Shoreline State Season Field and Relation Key

* **Page**: `docs/09-ecology.md`
* **Heading**: `Geography: Shorelines`

###### Drift

`ShorelineIndex` lists `tile` instead of `environ`, and `ShorelineState` omits the `season` field synchronized during seasonal transitions.

###### Update

**Relation: ShorelineIndex**

Shorelines bridge Environ Tiles and Fluid Effects by binding secondary keys on their Properties:

$$\text{Index}[\text{environ}, \text{fluid}, \text{season}] \to \text{shoreline}$$

* `environ: str`: Identifier of the bordering Environ Tile.
* `fluid: Optional[str]`: Optional identifier of the bordering Fluid Effect.

**State: ShorelineState**

* `layer: str`
* `position: Position`
* `orientation: Directions`
* `season: Seasons`
* `length: int`
* `hitboxes: List[Hitbox]`

##### Draft: Board Physics Queries Separation

* **Page**: `docs/00-overview.md`
* **Heading**: `Component: Board`

###### Drift

The Board query interface omits dynamic/static body partitioning and optional elevation filtering now present in `Board`.

###### Update

* Physics Queries
1. `bridges(layer)`: Returns Bridge Assets on a Layer.
2. `weights(layer, elevation)`: Returns Assets with non-negative mass ($m \ge 0$) on a Layer, optionally filtered by Elevation.
3. `dynamics(layer, elevation)`: Returns movable bodies ($m \gt 0$) on a Layer, optionally filtered by Elevation.
4. `statics(layer, elevation)`: Returns immovable bodies ($m = 0$) on a Layer, indexed by Elevation.
5. `obstacles(layer, elevation)`: Returns navigational Obstacle Assets on a Layer, optionally filtered by Elevation.



---

## Bug Reports

##### Bug B-GEO-01: Missing `bank-tundra` Shoreline and Empty Dimension Anchors in Geography Properties

**STATUS**: OPEN
**SEVERITY**: MEDIUM

**Description**

`src/assets/tiles/main.yaml` defines seven `environ` biomes including `tundra`, but `src/assets/geography/main.yaml` defines `bank-*` shorelines for only six biomes, omitting `bank-tundra`. Any Fluid stream bordering a `tundra` tile fails `ShorelineIndex.resolve` and spawns no shoreline. Additionally, `themes.dimensions.mesa-grass` and `themes.dimensions.mesa-bare` declare null `w` and `l` fields that will fail Pydantic `Dimensions` validation if referenced.

**Steps to Replicate**

1. Deploy a `tundra` Environ Tile adjacent to an active `water` Fluid emitter.
2. Run `FluidMechanics` / `Cartographer.generate`.
3. Observe `ShorelineIndex.resolve("tundra", "water", season)` returning `None` and emitting no shoreline along the tundra margin.

**Proposed Remediation**

Add `bank-tundra` (`environ: tundra`, `fluid: water`) under `geography.shorelines` in `src/assets/geography/main.yaml`, and either populate concrete dimensions for the `Strata` anchors or remove unused null anchors (`mesa-grass`, `mesa-bare`).

##### Bug B-GEO-02: `Frame.eras` Base Signature Mismatch with `Screen._prerender`

**STATUS**: OPEN
**SEVERITY**: HIGH

**Description**

`Frame.eras` in `src/app/assets/base.py` declares signature `(self, id: str, calendar: CalendarState)`, while `Screen._prerender` in `src/app/game/screen.py` invokes `tile.frame.eras(tile.id, tile.properties, calendar)` with three arguments. Any Tile whose `Frame` class does not override `eras` with the 3-argument signature (e.g., `Canopy` or `Grid` tiles using `SingleFrame`) will raise a `TypeError` during screen initialization or seasonal reconstruction.

**Steps to Replicate**

1. Instantiate a `Screen` with any Tile Asset whose `Frame` inherits the default `Frame.eras` implementation from `src/app/assets/base.py`.
2. Observe `TypeError` when `Screen._prerender` calls `tile.frame.eras(tile.id, tile.properties, calendar)`.

**Proposed Remediation**

Update `Frame.eras` in `src/app/assets/base.py` to accept `(self, id: str, properties: AssetProperties, calendar: CalendarState)` and verify all overriding subclasses match this signature.

##### Bug B-GEO-03: `Cache.get_obstacles` Excludes `AssetInstances.OBSTACLES`

**STATUS**: OPEN
**SEVERITY**: MEDIUM

**Description**

`Cache.get_obstacles` in `src/app/game/board/modules/cache.py` hardcodes `(CRATES, GATES, STRUTS, SIGNS, CHESTS)` and omits `AssetInstances.OBSTACLES`. As a result, static `objects.obstacles` deployments are invisible to `board.obstacles()` queries used by `NavigationMechanics` RRT pathfinding (though they still participate in `weights`).

**Steps to Replicate**

1. Deploy an `objects.obstacles` Asset between a Sprite and its navigation Goal on the same Layer and Elevation.
2. Query `board.obstacles(layer, elevation)`.
3. Observe the obstacle Asset is absent from the returned list, causing RRT pathfinding to plan trajectories directly through it.

**Proposed Remediation**

Include `AssetInstances.OBSTACLES` until retired in Phase 11, then replace with `AssetInstances.FORMATIONS`, `AssetInstances.STRATA`, and sink `AssetInstances.LANDSCAPES` (or derive obstacle membership declaratively via `MaterialIndex` / properties rather than a hardcoded instance tuple).