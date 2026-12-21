

#### Implement: Phase 11 - Geology

**Overview**

This phase inducts `Biomes` into application semantics, expands the `Geography` category into four distinct Asset Instances (`shorelines`, `strata`, `landscapes`, `formations`), retires legacy `objects.obstacles`, replaces `ShorelineIndex` with a unified `TerrainIndex`, and introduces `Environator` alongside a standalone `Designer` service for procedural world generation.

`Strata` and `Landscapes` index their atlases over `(Row: Biomes, Column: Seasons)`, whereas `Formations` index over `MaterialGenera.GEOLOGICS` (`limestone`, `feldspar`, `granite`, `marble`). Multi-tier landforms (`ledges`, `shelves`, `mesas`, `ridges`, `plateaus`) integrate with the $60^\circ$ orthographic Gravity and Elevation systems, while `holes` introduce hydrological Fluid sinks excluded from Sprite pathfinding. `Designer` hydrates new procedural worlds directly onto the `Board` via a parallel `NewEvent` / `NewController` workflow, leaving `Migrator` and `LoadController` strictly responsible for loading existing world state files.

##### Specification

* **Biomes (`Biomes` Enum)**:
    * Canonical set: `cave`, `desert`, `highland`, `marsh`, `temperate`, `tropic`, `tundra` (`cave` excluded from overworld procedural generation pending Underground support).
    * Macro-elevation strata:
        * **Ground Level ($G$)**: `desert`, `marsh`
        * **Surface Level ($S$)**: `tropic`, `temperate`
        * **Mountain Level ($M$)**: `tundra`, `highland`
    * Expected mean elevation ordering: $\bar{E}(\text{desert}) \le \bar{E}(\text{marsh}) \le \bar{E}(\text{tropic}) \le \bar{E}(\text{temperate}) \le \bar{E}(\text{tundra}) \le \bar{E}(\text{highland})$.
* **Geography Taxonomy, Families & Atlas Partitioning**:
    * **`shorelines`** (`AssetInstances.SHORELINES`, `Substrates.SURFACES = -2`, Atlas `(Row: Directions, Column: Seasons)`):
        * *Banks* (`Families.BANKS`, `mass: -1`): `bank-cave`, `bank-desert`, `bank-highland`, `bank-marsh`, `bank-temperate`, `bank-tropic`, `bank-tundra`.
    * **`landscapes`** (`AssetInstances.LANDSCAPES`, `Substrates.SURFACES = -2`, Atlas `(Row: Biomes, Column: Seasons)`):
        * *Surfaces* (`Families.SURFACES`, `mass: -1`): `mounds` ($96 \times 96$), walkable terrain feature with no elevation differential.
        * *Sinks* (`Families.SINKS`, `mass: 0`): `holes` ($96 \times 96$), hydrological sink terminating intersecting `Fluid` streams without pooling or bifurcating; blocks ground movers and RRT pathfinding while allowing `Projectiles` to pass over.
    * **`formations`** (`AssetInstances.FORMATIONS`, `Substrates.STANDARD = 0`, Atlas `(Row: 0, Column: Geologics)` via `ObjectFrame` and `material: { genus: geologics }`):
        * *Obstacles* (`Families.OBSTACLES`, `mass: 0`, no elevated deck; replaces `objects.obstacles`): `basements`, `beds`, `boulders`, `buttes`, `crags`, `stones`, `tors`.
        * *Rostrums* (`Families.ROSTRUMS`, `mass: 0` base/mid-cliff obstruction, walkable summit deck): `ridges` ($96 \times 96$, $E + 1$), `plateaus` ($96 \times 160$, $E + 2$).
    * **`strata`** (`AssetInstances.STRATA`, `Substrates.STANDARD = 0`, Atlas `(Row: Biomes, Column: Seasons)`):
        * *Differentials* (`Families.DIFFERENTIALS`, `mass: 0` flanking walls, walkable central ascent tread): `ledges` ($96 \times 64$), unidirectional north ascent bridging tier $E$ (south) to $E + 1$ (north).
        * *Platforms* (`Families.PLATFORMS`, `mass: 0` base/mid-cliff obstruction, walkable summit deck): `shelves` ($96 \times 96$, $E + 1$), `mesas` ($96 \times 160$, $E + 2$).
* **Categorical `GeographyProperties` & Derived Semantics**:
    * Consolidate `GeographyProperties` around `family: Enumerated[Families]`, `relations: Optional[GeographyRelations]`, `material: Optional[Material]`, `mass: int`, and tiered `hitboxes: Optional[Union[Dict[int, List[Hitbox]], List[Hitbox]]]`.
    * `GeographyRelations` declares a unified `environ: Optional[List[Enumerated[Biomes]]] = None` (singleton list for 1-to-1 `banks`; multi-biome list or `None` for unrestricted overworld `strata`/`formations`/`landscapes`), alongside `fluid: Optional[str]`, `elevation_min: Optional[int]`, `elevation_max: Optional[int]`, and `moisture_min: Optional[float]`.
    * Derived semantics:
        * `thickness` (`banks`): Derived from static `properties.hitboxes` (`min(hb.dimensions.w, hb.dimensions.l)` on a canonical strip hitbox).
        * `delta` (`platforms`, `rostrums`, `differentials`): Derived from `max(properties.hitboxes.keys())` where tier `0` is base obstruction, intermediate keys `0 < k < delta` are cliff-face obstructions, and tier `delta` is the walkable summit deck or ascent tread.
        * `sink` and `ascent` behaviors: Dispatched directly from `properties.family` (`SINKS`, `DIFFERENTIALS`).
* **World Partitioning (`Environator`)**:
    * Hardcode world size to `medium` ($3200 \times 3200$, $100 \times 100$ unit tiles at $32 \times 32$) for Phase 11; defer `small`/`large` sizing and Main Menu world-size selection UI to a future refactor (`large` gated on `Phase 02.08: World Chunks`).
    * Macro-layout arranged as a $5 \times 3$ latitudinal biome grid with column widths `[33, 34, 33]` and row heights `20`: `([highland, tundra, marsh], [temperate x 3], [tropic, desert, tropic], [temperate x 3], [highland, tundra, marsh])`.
* **Procedural Elevation & Nucleation Laws**:
    * Let $E(\mathbf{x}) \in \mathbb{Z}_{\ge 0}$ denote the discrete elevation of the `Environ` tile at coordinate $\mathbf{x}$.
* **Border Discontinuity Law**: 
    * Wherever adjacent `Environ` regions exhibit $\Delta E = |E(\mathbf{x}_1) - E(\mathbf{x}_2)| \gt 0$, cliff/transition synthesis occurs deterministically ($P(\text{generation}) = 1$), inserting `ledges` on valid south-facing $\Delta E = 1$ interfaces and blocking vertical faces elsewhere.
* **Elevation-Proportional Nucleation Law**: 
    * Across interior non-occluded coordinates, nucleation probability for `Strata`, `Formations`, and `Landscapes` scales monotonically with $E(\mathbf{x})$ (bounded below by `desert` and above by `highland`) and is reinforced near biome faultlines $\mathcal{F}$:
    
    $$
    \mathcal{P}(\mathbf{x}) = \text{clamp}\!\left(p_{\text{base}}(b(\mathbf{x}), E(\mathbf{x})) + \big(1 - p_{\text{base}}(b(\mathbf{x}), E(\mathbf{x}))\big)\,\mathcal{P}_{\text{fault}}(\mathbf{x}),\; 0,\; 1\right)
    $$


    where $p_{\text{base}}$ scales proportionally with $E(\mathbf{x})$ and $\mathcal{P}_{\text{fault}}(\mathbf{x}) = 1 - \prod_{k \in \mathcal{F}} \left(1 - p_0 \exp(-d_k(\mathbf{x}) / \sigma)\right)$.
* **`TerrainIndex` & Geologic Generation Laws (Initialization Only)**:
    * Absorb `ShorelineIndex` into a unified `TerrainIndex` (`Relations.TERRAIN`) compiled via `TerrainIndex.from_properties(shorelines, strata, formations, landscapes)`.
* **Material-Level (`Geologics`) Eligibility Rules**:
    * `limestone`: Eligible where `board.moisture(layer, x, y) >= theta_limestone`.
    * `feldspar`: Eligible in `marsh` and `tropic` Biomes.
    * `granite`: Eligible in `tundra` and `highland` Biomes.
    * `marble`: Eligible in `tropic` and `desert` Biomes within radius $R_{\text{marble}}$ of a placed `limestone` Formation.
* **Asset-Level (`Formations`) Eligibility Rules**:
    * *Alluvial Obstacles* (`basements`, `boulders`, `stones`): $E = 0$ and `moisture > 0`.
    * *Cave Obstacles* (`beds`, `tors`): `environ: [cave]` (excluded from overworld generation).
    * *Mountain Obstacles*: `buttes` ($E \gt 1$), `crags` ($E \gt 3$).
    * *Rostrums* (`plateaus`, `ridges`): Follow the same elevation-proportional and faultline nucleation rules as `mesas` and `shelves`, with `Geologics` material resolved from the rules above.
* **Parallel Hydration Architecture (`Migrator` vs. `Designer`)**:
    * **`Migrator`** (`board.migrator`): Driven by `StateEvent` $\to$ `StateEventHandler` $\to$ `LoadController`. Loads pre-existing state files via `Loader.load_state` and hydrates them onto `Board`.
    * **`Designer`** (`board.designer`): Driven by `NewEvent` $\to$ `NewEventHandler` $\to$ `NewController`. Time-sliced generator that directly hydrates a brand-new procedural `Board` (tiles, strata, landscapes, springs, fluids, perimeters, moisture field, formations, shorelines) and injects the `Player` Asset onto a valid dry spawn tile. Zero dependency on `Migrator` or `Loader`.
* **Multi-Elevation Fluid Fall**:
    * When a `Fluid` raycast at tier $E$ reaches an `Environ` tile drop ($E_{\text{next}} \lt E$), truncate the upper corridor at the cliff edge and discharge a managed derived continuation `Fluid` at `elevation = E_next` (preserving `flow`, offsetting downstream drop coordinates by $(E - E_{\text{next}}) \cdot \text{TIER\_DROP\_DISTANCE}$ on vertical drops). Defer LPC waterfall overlays to a later refactor.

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

- We've lost the StrataIndex. This is still required even though Strata and Shelves have subsumed the relationship into their Frame atlas; They still have dependencies that need to be available to mechanics not captured in their Asset deployment, although it should probably be a more general "TerrainIndex", i.e. the ShorelineIndex should be "absorbed" into a higher level relation. The "from_properties" needs to have arguments for all the Geography instances, e.g. `from_properties(shoreline_properties, strata_properties, formation_properies)`. Then it needs to be determined what relations need to be extracted from the properties.
- Hardcode World Size to Medium for this phase. Defer new menu workflow to new refactor.
- Need a relation to bridge the generation of Geologic Geography (Formations) with Seasonal Geography (Strata, Landscapes). Strata and Landscapes are explicitly bound to their Environ Tile, but it is not yet clear how Geologics will factor into the formulae. More below.
- Detailed Geography specs with hitboxes defined now available. `priorty` may be incorrect.
- It is not exactly clear how `ledges` should have their hitboxes specified. Ledges have a close similarity to Stairs.
- I believe adding elevation to Tiles will have ripple effects on Fluid, as now Fluid will be traversing elevations as well as the visual plane. There are waterfall effects in the LPC database I intend to incorporate when Fluid changes elevations, but for now simply having the Fluid flow "fall" down the elevations will work.

**Proposal: Geologic Generation**

Note, because Fluid flow is potentially variable due to environmental interactions, these principles only apply during initialization.

- Biome Geology Principles:
    1. Limestone: Only forms within a certain radius of `water` Fluid.
        - Actually, use the Moisture Flux stored on the Board as proxy for this to prevent excessive distance calculations.
    2. Feldspar: Only forms in `marsh` and `tropic` Biomes.
    3. Granite: Only forms in `tundra` and `highland` Biomes.
    4. Marble: Only forms in `tropic` and `desert`, when Limestone is present in adjacent tiles, up to some radius. 
- Formation Geolgy Principles:
    - Obstacles
        - Alluvial Formations: `basements`, `boulders`, `stones`
            - Only forms in the "alluvial plain": elevation = 0, next to fluid. 
        - Cave Formations: `beds`, `tors`: 
            - Only forms in `caves`
        - Mountain Formations: `crags`, `buttes`
            - Only forms on high elevation tiles. 
                - `crags`: elevation > 3
                - `buttes`: elevaiton > 1
                - i.e. the structures get smaller the higher you go. 
    - Rostrums:
        - Surface Formations: `plateaus`, `ridges`:
            - Should have similar formation principles to `mesas` and `shelves`, since these Assets are the geologic analogues of the Biomic Assets in the Strata Instance.

These seem like the exact relations that should be captured in the TerrainIndex.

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

##### Architectural Analysis III

###### 1. Resolving the Hydrology–Geology Initialization Order

Because `limestone` and alluvial `Formations` (`basements`, `boulders`, `stones`) query `MoistureField`, while `Fluids` must respect elevated `Environ` tiles, `Strata`, and `holes` (`sinks`), procedural initialization requires a **two-stage geological pipeline**:

```mermaid
flowchart LR
    A[Environator: Biome Grid & Multi-Tier Tiles] --> B[Cartographer Pass 1: Strata & Landscapes]
    B --> C[Perimeter Pass 1 & Actuator Pass 1: Multi-Tier Fluid Flow + MoistureField]
    C --> D[Cartographer Pass 2A: Non-Marble Formations]
    D --> E[Cartographer Pass 2B: Marble Formations near Limestone]
    E --> F[Perimeter Pass 2, Actuator Pass 2 & Cartographer Pass 3: Shorelines]
```

1. **Pass 1 (Macro-Terrain & Sinks)**: `Environator` emits multi-elevation `Environ` tiles; `Cartographer` places mandatory `ledges` along $\Delta E = 1$ south-facing interfaces plus `shelves`, `mesas`, `mounds`, and `holes`.
2. **Hydrology Baseline**: `Perimeter.generate` builds tier hulls; `Actuator` propagates `Fluids` across multi-elevation drops and terminates on `sinks`, compiling the layer's `MoistureField`.
3. **Pass 2 (Geologic Formations)**: Excluding active water corridors (`not board.fluid(...)`), `Cartographer` queries `TerrainIndex` against `(biome, elevation, moisture)` to place `limestone`/`feldspar`/`granite` formations first, then resolves `marble` formations within $R_{\text{marble}}$ of placed `limestone` in `tropic`/`desert`.
4. **Finalization**: Rebuild `Perimeter`, re-validate `Actuator` if any static formation encroaches on a corridor, and run `Cartographer` shoreline contour synthesis via `TerrainIndex`.

###### 2. Collision vs. Support Separation for Multi-Tier Geography

In `CollisionMechanics.update` (Phase 2B), every hitbox returned by `asset.hitbox.get(props, state, elevation)` for a static asset ($m = 0$) is treated as a **solid collision obstacle**. If `ElevationHitbox.get()` returned the summit deck hitbox at $E + \Delta E$, entities standing on a `shelf`, `mesa`, `ridge`, or `plateau` would be immediately ejected by Phase 2B.

To prevent this without breaking the `HitboxSchema` contract:

* **Tiered Hitbox Keys (`properties.hitboxes: Dict[int, List[Hitbox]]`)** represent **relative elevation offsets** (`0` = base tier $E$, `1` = $E + 1$, `2` = $E + 2$):
    * `shelves`, `ridges` ($\Delta E = 1$): Key `0` = solid base obstruction; Key `1` = walkable deck footprint.
    * `mesas`, `plateaus` ($\Delta E = 2$): Key `0` = solid base obstruction; Key `1` = mid-cliff solid obstruction (blocks $E + 1$ entities from clipping through the cliff face); Key `2` = walkable deck footprint.
* **Role Split**:
    * `ElevationHitbox.get(props, state, elevation)`: Returns solid collision footprints for base/intermediate tiers (`elevation < E + delta`), and returns **`[]`** at the summit tier (`elevation == E + delta`).
    * `fields._extract_tier_support_aabbs` & `Perimeter.extract`: Read the summit key (`delta = max(props.hitboxes)`) directly for walkable substrate support at `E + delta` (mirroring how `fields.py` treats non-obstacle `Struts` and `Stairs`).

###### 3. `Ledges` (`family: differentials`) Hitbox & Traversal Alignment

`ledges` ($96 \times 64$, $\Delta E = 1$, unidirectional north ascent) reuse the exact same `Dict[int, List[Hitbox]]` schema and `CollisionMechanics._traverse_stairs` hysteresis (`STAIR_ASCENT_HIGH = 0.85`, `STAIR_DESCENT_HIGH = 0.90`):

* **Key `0` (Tier $E$ solid collision)**: Left and right flanking cliff walls (e.g., `x: [0, 32)` and `x: [64, 96)`), leaving the central vertical channel open for entry from the south.
* **Key `1` (Tier $E + 1$ ascent tread & support)**: Single central tread hitbox spanning the ascent channel (e.g., `x: [32, 64), y: [0, 64)`).
* **Consumer Wiring**:
    * `CollisionMechanics` Phase 0 queries `Crafts.STAIRS` **and** `Geography.STRATA` where `family == Families.DIFFERENTIALS`, reading Key `1` as the tread bounds with implicit direction `Directions.UP` and `delta = 1`.
    * `CollisionMechanics` Phase 2B collides tier-$E$ movers against Key `0` flanking walls and returns `[]` at tier $E + 1$.
    * `fields._extract_tier_support_aabbs` reads Key `1` at tier $E + 1$ so entities remain supported throughout ascent and descent without triggering gravity freefall.

###### 4. `GeographyProperties` Categorical Model & `priority` Calibration

* **Schema**:

```python
@dataclass(slots=True)
class GeographyRelations:
    environ: Optional[Enumerated[Biomes]] = None
    fluid: Optional[str] = None
    biomes: Optional[List[Enumerated[Biomes]]] = None
    elevation_min: Optional[int] = None
    elevation_max: Optional[int] = None
    moisture_min: Optional[float] = None
    geologics: Optional[List[Enumerated[Geologics]]] = None

@dataclass(slots=True)
class GeographyProperties(AssetProperties):
    family: Enumerated[Families] = Families.BANKS
    relations: Optional[GeographyRelations] = None
    mass: int = -1
    hitboxes: Optional[Union[
        Dict[int, List[Hitbox]],
        List[Hitbox]
    ]] = field(default_factory=list)
```

* **Priority & Substrate Audit (`app/assets/geography/main.yaml`)**:
    * `shorelines` (`banks`): `substrate: -2`, `priority: -2`. Declare a single canonical strip hitbox (e.g., `pos(0, 0), dim(96, 16)`) so `thickness` resolves via `min(hb.w, hb.l) = 16` in `Cartographer` and `fields.py`.
    * `landscapes` (`surfaces`, `sinks`): Assign `landscapes: -2` in `materials/main.yaml` and set `priority: 0` (currently `priority: 1`). On substrate `-2`, `mounds` and `holes` render above `Environ` (`-4`) and `Fluids` (`-3`) and strictly beneath coplanar `Sprites` (`0`).
    * `formations` & `strata`: Assign `substrate: 0` (standard) and set `priority: 0` (currently `priority: 1`) so Y-sorting (`ground_y`) governs overlap with `Sprites` without artificially forcing rocks over characters sharing an identical `ground_y`.
    * `holes` (`mass: 0`) & Projectiles: Update `ProjectileMechanics` to ignore `family == Families.SINKS` so arrows pass over pits while ground movers (`Players`, `Sprites`, `Crates`) are blocked by Phase 2B collisions and RRT navigation.

###### 5. Multi-Elevation Fluid Immersion & Cache Isolation

* Add `elevation: int = 0` to `Branch` (`src/app/models/state/assets/effects.py`).
* Update `fields.py` (`_get_fluids_bundle`, `_update_rafts`, and Section 3 Fluid Immersion) to gate fluid intersections by matching elevation (`asset.elevation == fluid_segment_elevation`), preventing an entity on $E = 0$ from being swept by an elevated river at $E \gt 0$.

##### User Review III

- `biomes` and `environ` on GeographyProperties seem redundant. Why not just make `environ` a list? I suppose the issue is Shorelines map one-to-one with Environs, whereas Strata and Formations have a one-to-many relationship with Environs.
- There's a lot of logic about to be added to the Migrator. Seems like there should be app.services.orchestration wrapper exclusively for orchestrating the procedural generation pipeline. Let's call it the "Designer".

##### Architectural Analysis IV

###### 1. Resolving `User Review III`: Unified `environ` List & Material vs. Asset Relations

Replacing separate `environ` (scalar) and `biomes` (list) fields with a single `environ: Optional[List[Enumerated[Biomes]]] = None` on `GeographyRelations` eliminates schema redundancy without losing 1-to-1 expressiveness:

* **`shorelines` (`banks`)** declare a 1-element list (e.g., `environ: [temperate]`). `TerrainIndex.from_properties()` iterates `for env in (props.relations.environ or ())` to register `(env, props.relations.fluid) -> shoreline_id`.
* **`formations`, `strata`, and `landscapes**` declare either an explicit biome subset (e.g., `environ: [cave]` on `beds` and `tors`) or `None` (eligible across all non-cave overworld biomes).

Two related schema adjustments follow directly from checking `src/assets/geography/main.yaml` and `ObjectFrame`:

1. **Restore `material: Optional[Material] = None` on `GeographyProperties**`: `Architectural Analysis III` omitted `material` from its `GeographyProperties` snippet, and `src/assets/geography/main.yaml` currently omits it on all nine `formations`. Because `formations` reuse `ObjectFrame` to index columns over `MaterialGenera.GEOLOGICS`, `GeographyProperties` must carry `material: Optional[Material] = None` and each formation must declare `material: { genus: geologics }`.
2. **Keep `Geologics` Eligibility at the Index Level**: Unlike `elevation_min` or `environ: [cave]` (which vary per formation asset), the four `Geologics` rules (`limestone`, `feldspar`, `granite`, `marble`) apply uniformly across all nine `formations`. Storing `geologics` eligibility tables directly in `TerrainIndex` (parameterized by `LIMESTONE_MOISTURE_THRESHOLD` and `MARBLE_LIMESTONE_RADIUS` in `app.static.settings`) avoids duplicating identical biome/moisture predicates across nine YAML entries.

```python
@dataclass(slots=True)
class GeographyRelations:
    environ: Optional[List[Enumerated[Biomes]]] = None
    fluid: Optional[str] = None
    elevation_min: Optional[int] = None
    elevation_max: Optional[int] = None
    moisture_min: Optional[float] = None

@dataclass(slots=True)
class GeographyProperties(AssetProperties):
    family: Enumerated[Families] = Families.BANKS
    relations: Optional[GeographyRelations] = None
    material: Optional[Material] = None
    mass: int = -1
    hitboxes: Optional[Union[
        Dict[int, List[Hitbox]],
        List[Hitbox]
    ]] = field(default_factory=list)

```

###### 2. Introducing `Designer` (`app.services.orchestration.designer`)

Extracting procedural pipeline orchestration out of `Migrator` into `Designer` keeps `Migrator` responsible solely for time-sliced YAML deserialization, `Decomposer` unpacking, and `AssetFactory` hydration, while `Designer` owns the topological synthesis DAG across `Environator`, `Cartographer`, `Perimeter`, and `Actuator`:

```mermaid
flowchart LR
    M[Migrator] -->|Load Static / Save| DH[Designer.hydrate]
    M -->|New Procedural World| DD[Designer.design]

    subgraph Designer.hydrate
        H1[Perimeter.generate] --> H2[Actuator.pump + MoistureField]
    end

    subgraph Designer.design
        D1[Environator: Biome Grid, Elevation & Coalesced Tiles]
        D1 --> D2[Cartographer Pass 1: Ledges, Strata & Landscapes]
        D2 --> D3[Environator: Seed Fluid Springs]
        D3 --> D4[Perimeter Pass 1 & Actuator Pass 1 + MoistureField]
        D4 --> D5[Cartographer Pass 2A: Non-Marble Formations]
        D5 --> D6[Cartographer Pass 2B: Marble near Limestone]
        D6 --> D7[Perimeter Pass 2, Actuator Refresh & Shorelines]
    end

```

* **Time-Sliced Delegation**: Both `Designer.design(...)` and `Designer.hydrate(...)` expose generator methods that yield between stages so `Migrator.step(budget_ms=16)` continues to drive Loading Menu progress meters without stalling the frame loop.
* **Dependency Ownership**: `Builder.build_board()` injects `TerrainIndex` and `Board` into `Designer` and passes `Designer` into `Migrator`, removing `Perimeter` and `Actuator` imports from `Migrator`.

###### 3. Architectural Gaps Identified Against Codebase Ground Truth

Auditing the Phase 11 specification against `src/app/` and `src/assets/geography/main.yaml` surfaced five concrete issues that must be resolved prior to implementation:

**A. Hydrology Bootstrap in Fresh Procedural Worlds (Missing Fluid Springs)**

* `Cartographer` Pass 2 relies on `MoistureField` (`limestone` requires `moisture >= theta_limestone`; alluvial `basements`/`boulders`/`stones` require `E == 0` and `moisture > 0`; `marble` requires nearby `limestone`).
* In a fresh procedural world with no pre-authored YAML state, `board.instances(AssetInstances.FLUIDS)` is initially empty—meaning `MoistureField` evaluates to `0.0` everywhere and zero `limestone`, `marble`, alluvial formations, or `shorelines` can generate.
* **Resolution**: Add a deterministic spring-seeding stage to `Environator` (invoked by `Designer.design` between Pass 1 `Strata`/`Landscapes` and Stage 3 `Actuator`) that places a bounded count of `water` emitters on elevated `highland`/`tundra` slopes and `marsh` basins directed down-gradient.

**B. Elevated `Environ` Tiles Break `render.assemble` Unless `SeasonalFrame.keys` Is Self-Contained**

* `Screen._prerender()` currently renders `Environ` tiles via `tile.frame.eras(tile.id, tile.properties, calendar)` and passes `tile.state.multiple` `(nx, ny)` directly into `render.construct`.
* Moving $E \gt 0$ `Environ` tiles into `Board.renderables()` routes them through `Screen._assemble` (`render.assemble`), which calls `asset.frame.keys(asset.id, asset.state)` with **no** `calendar` parameter and **no** `(nx, ny)` tiling loop.
* **Resolution**:
1. Add cached calendar fields (or `era` key) and `_keys: Optional[List[Tuple[str, int, int]]] = None` to `MultiplierState` so `SeasonalFrame.keys(id, state)` emits memoized `(frame_key, ix * w, iy * l)` offsets across `(nx, ny)`—mirroring `CardinalFrame.keys` and `BiomeFrame.keys`—and invalidate `_keys` in `SeasonEventHandler` alongside `shorelines`/`strata`/`landscapes`.
2. Have `Environator` coalesce contiguous same-`(biome, elevation)` cells into rectangular `Multiple(nx, ny)` tiles rather than spawning $10{,}000$ unit $1 \times 1$ `Environ` assets for a `medium` ($100 \times 100$) world.



**C. Tier-0 Perimeter Containment Blocks `Ledge` Ascent Unless Tread Footprint Is Carved**

* Excluding $E \gt 0$ `Environ` tiles from `Perimeter.extract(board, layer, elevation=0)` automatically generates tier-0 cliff walls around elevated plateaus—preventing tier-0 entities from walking underneath them.
* However, that same contour wall will seal the southern mouth of any `ledge` sitting on the $E = 0 / E = 1$ border, blocking a Sprite at $E = 0$ from stepping far enough into the ascent channel to cross `STAIR_ASCENT_HIGH` in Phase 0.
* **Resolution**: In `Perimeter.extract(board, layer, elevation)`, union the Key `1` ascent tread of `DIFFERENTIALS` (`ledges`) into the walkable footprint of **both** `base_e` and `base_e + 1`. `geometry.contours` then carves a passable channel through the tier-0 cliff perimeter while the `ledge`'s Key `0` flanking walls seal its left and right edges.

**D. Multi-Elevation Fluid Drop Sorting & Per-Tier Shoreline Sweeps**

* A single `Fluid` Asset sorts under a single primary key `asset.elevation`. If `Actuator` models a downward elevation drop as a `Branch(elevation=E_next)` inside the parent `Fluid` at `elevation = E`, `FluidFrame` will draw the lower-tier stream at `(E, -3, ...)`—**on top of** all Sprites, Formations, and Trees standing at `E_next`.
* Furthermore, `Cartographer.generate` currently merges all layer water rectangles into one `elevation = 0` sweep and calls `_detect_flank_occlusions(..., elevation=0)` and `asset.hitboxes` (which ignores elevation arguments on multi-tier assets).
* **Recommended Resolution**:
1. When `Actuator` encounters an `Environ` tile drop ($E_{\text{next}} \lt E$), truncate the upper corridor and emit a managed, non-serialized continuation `Fluid` Asset at `elevation = E_next` (via `Cradle`, purged before re-propagation), rather than storing cross-tier `Branch` segments under the upper-tier `Fluid`. This preserves Painter's Algorithm sorting `(elevation, -3, ground, priority)` with zero Cython `render.assemble` changes, gives `fields.py` exact per-fluid `elevation` gating, and lets `Cartographer.generate` partition water sweeps cleanly by `elevation`.
2. Update `Actuator._collect_obstacles` and `Cartographer._detect_flank_occlusions` to query `asset.hitbox.get(asset.properties, asset.state, elevation)` instead of `asset.hitboxes`, so mid-cliff tiers (e.g., `mesas`/`plateaus` Key `1`) accurately obstruct elevated fluids and shoreline flanks.

**E. Data & Hitbox Defects in `src/assets/geography/main.yaml`**

Auditing the drafted `src/assets/geography/main.yaml` against engine physics revealed six concrete discrepancies to fix in Task 1:

| Asset / Section | Current YAML State | Issue & Required Correction |
| --- | --- | --- |
| **Formation IDs** | 9 bare plurals (`basements`, `beds`, `boulders`, `buttes`, `crags`, `stones`, `tors`, `plateaus`, `ridges`) | Spec/Tasks still reference 7 `formation-*` names. Standardize Spec, Tasks, and PNG files on the 9 YAML IDs. |
| **Formation `material**` | Omitted on all 9 formations | Required by `ObjectFrame`. Add `material: { genus: geologics }` to all `formations`. |
| **`mesas` & `plateaus` ($\Delta E = 2$)** | Only keys `0` and `1` defined; `mesas` Key `1` duplicates Key `0` (`y: 74`) | Deriving `delta = max(hitboxes)` yields `1` instead of `2`, and `mesas` has no summit deck. Define keys `0` (base solid), `1` (mid-cliff solid), and `2` (upper summit deck). |
| **`shelves` & `ridges` Key `0**` | 4 hollow perimeter strips (`2px`–`4px` thick) | At $200\text{ px/s}$ ($\sim 3.3\text{ px/tick}$), fast bodies/projectiles can tunnel into the hollow base and get trapped. Replace Key `0` with a single solid AABB. |
| **`buttes` dimensions** | `64x91` (`hitbox y: 25, l: 60`) vs. `User Review I` `64x61` | Verify actual `.png` height before finalizing `dimensions.l` so `ObjectFrame.index` does not crop out of bounds. |
| **`ledges`, `shorelines`, `priority`, `substrates**` | `ledges` dims/hitboxes empty; `shorelines` use top-level `environ`/`fluid`/`thickness`; `priority: 1` on landforms; `landscapes` missing from `materials/main.yaml` | Populate `ledges` (`96x64`, Key `0` flanking walls, Key `1` central tread); move `environ: [<biome>]` and `fluid` under `relations` and replace `thickness` with `pos(0, 0), dim(96, 16)` strip hitbox on `banks`; normalize `priority: 0`; add `landscapes: -2` to `materials/main.yaml`. |

##### User Review IV

It seems like systems are being unnecessarily coupled. Let's back up.

1. Migrator - Loads state files. 
    - Called when user selected "Load Game"
2. Designer - Creates state files. Technically, state schemas. They don't become state files until serialized by the board.
    - Called when user selects "New Game"

I don't think the Designer should be called inside the Migrator. Seems like an unnecessary dependency. Separate the duties. The Migrator should be in charge of loading pre-existing worlds from file. The Designer should create *new* ones. 

- Note: at some point, I intend to introduce a character creation Wizard when user clicks new game, so Designer can run in the background during this process. Not directly relevant to current tasking, but should be kept in the back of the mind.

Once the Designer yields up a new World, it should inject the Player. Keep everything as clean as possible. I don't want a mess of spaghetti.

##### Architectural Analysis V

###### 1. Strict Separation of Duties (`Migrator` $\perp$ `Designer`)

`User Review IV` correctly flags the `Migrator` $\to$ `Designer` dependency proposed in `Architectural Analysis IV` as unnecessary coupling. Separating world **creation** from state **loading** yields two completely independent services sharing only the existing `StateSchema` data model:

```mermaid
flowchart LR
    subgraph Load Game
        LG[Load Game] --> L[Loader: YAML -> StateSchema]
        L --> M[Migrator: StateSchema -> Board]
    end

    subgraph New Game
        NG[New Game] --> D[Designer: Scratch Board Synthesis -> StateSchema]
        W[Future: Character Creation Wizard] -.->|Optional PlayerState| P[Designer: Inject PlayerState]
        D --> P
        P -.->|StateSchema via StateEvent| M
    end

```

* **`Migrator` (`app.services.orchestration.migrator`)**: Unchanged in core responsibility. Imports nothing from `Designer`, `Environator`, or `Cartographer`. When given a state key (`target: str`), it calls `Loader.load_state(target)` to obtain a `StateSchema`; when given an in-memory `StateSchema` directly (from `StateEvent`), it skips disk I/O and runs the exact same time-sliced `Decomposer` + `AssetFactory` + `Perimeter.generate` + `Actuator.pump` hydration loop.
* **`Designer` (`app.services.orchestration.designer`)**: Imports nothing from `Migrator`. Produces a complete, self-contained `StateSchema` ready for either immediate hydration or serialization. It does not mutate the live `engine.board` at any point during synthesis.

###### 2. Why `Designer` Uses a Disposable Scratch `Board`

A subtle constraint exists in Pass 2 of procedural generation: `Cartographer.generate_formations` queries `MoistureField` (for `limestone` and alluvial obstacles) and active `Fluid` corridors (to avoid spawning rocks inside rivers). Both `Actuator.propagate` and `Perimeter.generate` read from a `Board` instance.

Rather than duplicating spatial hash grids and raycasting outside `Board`—or mutating the live `engine.board` prematurely—`Designer` instantiates a lightweight, ephemeral **scratch `Board**` (`Board([], configurations, equipment)` with `cradle` attached) scoped strictly to the design run:

1. **Stage 1 (`Environator`)**: Generates the $5 \times 3$ biome grid, elevation field $E(x, y)$, and coalesced `Environ` tiles onto the scratch `Board`.
2. **Stage 2 (`Cartographer` Pass 1)**: Places deterministic south-facing `ledges` on $\Delta E = 1$ borders and probabilistic `shelves`, `mesas`, `mounds`, and `holes` onto the scratch `Board`.
3. **Stage 3 (`Environator` Springs + Hydrology)**: Seeds down-gradient `water` emitters, runs `Perimeter.generate` and `Actuator.pump` to populate active `Fluid` geometry and `MoistureField`.
4. **Stage 4 (`Cartographer` Pass 2A & 2B)**: Queries `TerrainIndex` against `(biome, elevation, moisture)` to place non-marble `Formations`, then resolves `marble` `Formations` within $R_{\text{marble}}$ of placed `limestone` in `tropic`/`desert`.
5. **Stage 5 (Extraction & Player Injection)**:
* Selects a valid, dry, non-occluded spawn coordinate on the scratch `Board` (see Section 3).
* Packs the persistent states (`tiles.environ`, `geography.strata`, `geography.landscapes`, `geography.formations`, root non-derived `effects.fluids`, `calendar`, and the injected `sheets.players`) into a pure `StateSchema`.
* Calls `scratch_board.clear()` and drops the reference, leaving zero residual state.



**Background Compatibility with Future Character Creation Wizard**:
Because `Designer` exposes a time-sliced `step(budget_ms=16)` interface operating exclusively on its private scratch `Board`, a future Character Creation Wizard can tick `designer.step()` during idle menu frames while `engine.board` stays untouched (`loaded == False`). If the user cancels out of the Wizard, discarding the scratch `Board` requires zero rollback logic on `engine.board`. Once the user confirms their character, `Designer.inject_player(schema, player_state)` drops the customized `PlayerState` into the ready `StateSchema` immediately.

###### 3. Player Injection Invariant (`Designer.inject_player`)

To guarantee every freshly generated world starts playable without spawning the Player inside a cliff, river, boulder, or pit:

1. **Search Order**: Spiral outward from the center of the middle `temperate` band (`x = 1600, y = 1600` on `medium`), stepping on tile centers (`32 px` grid).
2. **Validity Predicate**: A candidate tile center `(x, y)` is valid if and only if:
* An `Environ` tile exists at `(x, y)` (preferring `elevation == 0`, falling back to any tier if needed).
* `not scratch_board.fluid(layer, pos)` (dry ground, outside stream corridors, pools, and branches).
* The Player's hitbox placed at `(x, y)` does not overlap any static `Strata`, `Formations`, or `Sinks` (`holes`) hitbox at `tile.elevation`.


3. **Injection**: If a custom `PlayerState` is supplied (future Wizard path), clone/update its `layer`, `position`, and `elevation`; otherwise construct a default `PlayerState` from a canonical template, then insert into `schema.sheets.players`.

###### 4. No Duplication on Hydration (`StateSchema` Extraction vs. `Board.serialize`)

Both `Board.serialize()` (disk persistence) and `Designer._extract_schema()` (in-memory `StateSchema` assembly) skip the exact same transient/derived entities:

* Skip `AssetInstances.SHORELINES` (re-derived from `Fluids` on load).
* Skip derived elevation-drop `Fluid` continuations (`fluid.state.derived == True`), persisting only root emitters so `Actuator.pump` reconstructs the full waterfall cascade deterministically on hydration.
* Persist procedural `strata`, `formations`, and `landscapes` verbatim so reloading a saved procedural world reproduces the exact terrain without re-running `Designer`.

##### User Review V

Hmm. Something seems off. Why would the Designer clear the Board after hydrating it? The end result of the Designer should be fully hydrated Board.

Workflow:

- MainController:
    - User selects either NewGame or LoadGame.
- Load Workflow:
    - StateEvent
    - LoadController
- New Worfklow
    - NewEvent (let's say)
    - NewController
- MenuMechanics loops over Controller.update

##### Architectural Analysis VI

###### 1. Parallel Menu & Hydration Flows (`Load` vs. `New`)

Modeling `Designer` as a peer to `Migrator`—both directly hydrating `Board` under `board.loaded == False`—mirrors the existing `MainController` / `EventHandler` / `MenuController` design with zero cross-coupling:

```mermaid
flowchart LR
    MC[MainController] -->|Selections.LOAD| SE[StateEvent]
    MC -->|Selections.NEW| NE[NewEvent]

    subgraph Load Workflow
        SE --> SH[StateEventHandler]
        SH --> LC[LoadController]
        LC -->|step + prewarm| MIG[board.migrator]
        MIG --> B1[Hydrated Board]
        LC -->|rebake screens + loaded=True| TE1[TerminalEvent]
    end

    subgraph New Workflow
        NE --> NH[NewEventHandler]
        NH --> NC[NewController]
        NC -->|step + prewarm| DES[board.designer]
        DES --> B2[Hydrated Board + Player]
        NC -->|rebake screens + loaded=True| TE2[TerminalEvent]
    end

```

1. **Direct `Board` Hydration (Zero Double-Work)**:
    * `Designer` takes `board`, `terrain_index`, and `properties` (injected in `Builder.build_board()` alongside `Migrator`, attached via `board.set_designer(designer)`).
    * `Designer.step(budget_ms=16)` advances a time-sliced generator directly against `self.board`:
1. `Environator` spawns coalesced multi-tier `Environ` tiles onto `board`.
2. `Cartographer` Pass 1 spawns `ledges`, `shelves`, `mesas`, `mounds`, and `holes` onto `board`.
3. `Environator` seeds down-gradient `water` springs onto `board`.
4. `Perimeter.generate` + `Actuator.pump` build tier hulls, multi-tier fluid geometry, and `MoistureField`.
5. `Cartographer` Pass 2A & 2B spawn non-marble `Formations` and then `marble` near `limestone` onto `board`.
6. Final pass refreshes `Perimeter.generate`, `Actuator.pump`, and `Cartographer.generate` (`Shorelines`).
7. `Designer.inject_player()` locates a dry, unobstructed `Environ` tile (spiraling outward from the central `temperate` band) and spawns the `Player` Asset onto `board` via `Cradle`.
    * When `Designer.step()` returns `True`, `board` is immediately live, complete, and ready for `Screen` canvas rebaking—no scratch board, no intermediate `StateSchema`, and no `Migrator` handoff.
    * `Board.serialize()` persists the procedurally generated world to disk only when the user actually saves.
2. **Future Character Creation Wizard Compatibility**:
    * Because `Engine._render()` and `Engine._play()` already gate world execution on `board.loaded` (which stays `False` until `NewController` finishes), `NewController.update()` can step `board.designer.step(budget_ms=16)` in the background during any future Character Creation Wizard without freezing UI traversal.
    * `Designer` stops before `inject_player` if player configuration is pending (or accepts an optional `PlayerState` once the user confirms the Wizard), and if the user cancels out of "New Game" while `not board.loaded`, `NewController.close()` calls `board.clear()` and `board.designer.reset()` to leave a clean slate.
3. **Eliminating Screen-Rebake Duplication Between `LoadController` and `NewController**`:
    * Look at `LoadController.update()` (`src/app/game/menus/controllers/load.py`): stepping the hydrator and prewarming `registry` is 6 lines; salvaging/rebaking/destroying `Screen` VRAM canvases and flipping `board.loaded = True` + `TerminalEvent()` is ~30 lines.
    * Extract a small shared helper (e.g. a shared `finalize_screens(board, context)` utility or lightweight `HydrationController(MenuController)` base) so `LoadController` and `NewController` share the exact VRAM salvage/destruction logic while keeping their controllers cleanly separated.
4. **Progress Meter Binding**:
    * `Designer` exposes the same `current: int` and `maximum: int` fields as `Migrator`, allowing the `Menus.NEW` loading screen (reusing the `Menus.LOAD` layout or a thin `new.yaml` binding to `board.designer`) to drive progress meters identically to `LoadController`.
5. **Minimal Touchpoints on Existing Code**:
    * `Migrator`: **Zero** architectural changes to `Migrator` (only ensuring `Actuator.pump` skips derived drop continuations during hydration).
    * `MainController.select`: `Selections.NEW` emits `NewEvent()`, while `Selections.LOAD` continues emitting `StateEvent(id=settings.NEW_BOARD)` so `world-01` prototyping remains intact.
    * `Engine.__init__`: Registers `NewEvent: NewEventHandler()` in `self.handlers`.

##### User Review VI

These properties on GeographyProperties are going to need explaining:

```
 `elevation_min`, `elevation_max`, `moisture_min`
```

I don't believe the first two are required. Nor are they "relations". They can be derived from the hitboxes. The last is needed for alluvial formations. However, that seems more like a property of the Material itself, not the Formation, e.g. in reality the formation of limestone around alluival plains is not dependent on the structure of formation; that's a reversal of the causal chain. it is because limestone has certain properties that is predisposed to exist in formations around alluvial plains. So, what I am saying is, it seems like this should be a configuration in the MaterialIndex. However, I am not sure how this will alter the tasking. I suppose the Designer will need to be injected with the MaterialIndex.

##### Architectural Analysis VII

`elevation_min`, `elevation_max`, and `moisture_min` were introduced to encode the formation spawn rules from `User Review II` (`basements`/`boulders`/`stones` at $E = 0$ near fluid; `buttes` at $E \gt 1$; `crags` at $E \gt 3$). You are right that none of the three are cross-asset relations, and moving material genesis into `MaterialIndex` fixes the causal direction cleanly.

###### A. `elevation_min` & `elevation_max` vs. Hitbox Derivation

There are two separate elevation concepts in Phase 11:

1. **Structural height ($\Delta E$)** on multi-tier assets (`shelves`, `mesas`, `ridges`, `plateaus`, `ledges`): Derived directly from `max(properties.hitboxes.keys())`.
2. **Spawn elevation band ($E$)** on single-tier obstacles (`List[Hitbox]`, $\Delta E = 0$): Hitboxes carry no elevation tier keys, and hitbox area alone cannot separate all seven obstacle formations globally—alluvial `stones` ($16 \times 15 = 240\text{ px}^2$ at $E = 0$) and `basements` ($52 \times 11 = 572\text{ px}^2$ at $E = 0$) are smaller than mountain `crags` ($31 \times 36 = 1116\text{ px}^2$ at $E \gt 3$) and `buttes` ($49 \times 60 = 2940\text{ px}^2$ at $E \gt 1$).

However, **once `GeographyRelations` partitions obstacles by cross-asset relation**, hitbox area *does* handle the remaining elevation ordering without `elevation_min` / `elevation_max`:

| Formation Group | `GeographyRelations` | Spawn Rule |
| --- | --- | --- |
| **Cave** (`beds`, `tors`) | `environ: [cave]` | Excluded from overworld generation. |
| **Alluvial** (`basements`, `boulders`, `stones`) | `fluid: water` | Ground tier ($E = 0$) where `moisture > 0`. |
| **Upland / Mountain** (`buttes`, `crags`) | `null` | Elevated tiles ($E \gt 0$), ranked/weighted inversely by **hitbox area** (`buttes` $2940\text{ px}^2$ favored at lower elevated tiers; `crags` $1116\text{ px}^2$ favored at higher tiers). |

`GeographyRelations` collapses back to pure foreign keys:

```python
@dataclass(slots=True)
class GeographyRelations:
    environ: Optional[List[Enumerated[Biomes]]] = None
    fluid: Optional[str] = None

```

###### B. Moving Genesis Rules to `MaterialIndex` (Morphology vs. Composition)

Separating **Formation shape** from **Geologic material** aligns the data model with the physical causal chain:

* **`TerrainIndex`** answers *which shape can form here* using `family`, `relations` (`environ`, `fluid`), and hitbox-derived size/tier.
* **`MaterialIndex`** answers *which Geologic material forms here* using genesis constraints declared on `MaterialsConfiguration`.

In `src/app/models/configurations/assets/materials.py`, `BlueprintSpace.partitions` already maps each key to a structured `BlueprintPartition(delta, substrate, obstacle)`. Promoting `MaterialSpace.partitions` from bare `float` weights to an analogous `MaterialPartition` keeps the configuration schema symmetric:

```python
@dataclass(slots=True, frozen=True)
class MaterialPartition:
    weight: float = 1.0
    biomes: Tuple[Enumerated[Biomes], ...] = ()
    moisture: Optional[float] = None
    adjacent: Optional[Enumerated[Geologics]] = None

```

In `src/data/configurations/assets/materials/main.yaml`:

```yaml
    geologics:
      partitions:
        limestone: { weight: 3.0, moisture: 0.25 }
        feldspar:  { weight: 3.5, biomes: [marsh, tropic] }
        granite:   { weight: 4.5, biomes: [tundra, highland] }
        marble:    { weight: 6.0, biomes: [tropic, desert], adjacent: limestone }

```

`MaterialIndex.material_weight()` simply reads `spec.weight` (preserving backward compatibility with `Materializer`), while a new query—e.g. `MaterialIndex.geologics(biome, moisture, adjacent_present=())`—evaluates eligibility directly from `materials/main.yaml` instead of hardcoding geologic rules in `TerrainIndex` or `settings.py`.

###### Summary

Injecting `MaterialIndex` into `Designer` mirrors `Migrator.__init__(board, properties, configurations, decomposer, materials)` in `Builder.build_board()`, so no new plumbing is required. `Designer` passes `self.terrain` and `self.materials` into stateless `Cartographer.generate_formations(...)`.

##### Goals

###### Goal: Biome Semantics, Unified Relations & Generalized Geography Schemas

* Induct `Biomes`, `Families`, `Relations.TERRAIN`, and the four `Geography` instances (`shorelines`, `strata`, `landscapes`, `formations`) into application semantics; retire `objects.obstacles`.
* Generalize `GeographyProperties` (`family`, `relations` with unified `environ: Optional[List[Enumerated[Biomes]]]`, `material`, `mass`, tiered `hitboxes`) and `GeographyState` subclasses (`ShorelineState`, `StrataState`, `LandscapeState`, `FormationState`).
* Replace `ShorelineIndex` with unified `TerrainIndex` (`Relations.TERRAIN`) compiled from all four `Geography` property tables, encapsulating shoreline resolution plus material-level (`Geologics`) and asset-level (`Formations`) eligibility queries.

###### Goal: Biome-Seasonal, Multi-Tier & Elevated-Tile ECS Components

* Implement `BiomeFrame` for `(Row: Biomes, Column: Seasons)` atlases with memoized `state._keys`, reuse `ObjectFrame` for `Geologics`-indexed `Formations`, and extend `SeasonalFrame.keys` + `MultiplierState` so elevated ($E \gt 0$) `Environ` tiles render through standard Painter's Algorithm sorting.
* Implement `ElevationHitbox` with solid-vs-deck separation (`get()` returns base/intermediate solid tiers for `elevation < E + delta` and `[]` at summit `E + delta`, with a dedicated helper exposing summit/tread footprints for `fields.py`, `CollisionMechanics`, and `Perimeter`).

###### Goal: Multi-Elevation Tiles, Ledge Ascent, Hydrological Sinks & Fluid Falls

* Support arbitrary `elevation >= 0` on `Environ` tiles across `Screen`, `Board`, `Perimeter` (including carved tier-0 `ledge` doorway footprints), and `MotionMechanics` substrate support.
* Generalize `CollisionMechanics` Phase 0 incline traversal for `Families.DIFFERENTIALS` (`ledges`), update `ProjectileMechanics` to pass over `Families.SINKS` (`holes`), and update `Cache.get_obstacles()` so RRT routes around `strata`, `formations`, and `holes` while ignoring `mounds`.
* Update `Actuator` for zero-pool sink termination on `holes` and multi-elevation `Fluid` drops (spawning managed derived lower-tier continuation `Fluid` assets), and update `Cartographer` and `fields.py` for elevation-partitioned shorelines and fluid immersion.

###### Goal: Standalone Procedural World Synthesis (`Environator`, `Cartographer`, `Designer`)

* Implement `Environator` hardcoded to `medium` ($3200 \times 3200$, $5 \times 3$ latitudinal biome grid with column widths `[33, 34, 33]`), coalesced multi-tier `Environ` tiles honoring $G \le S \le M$ mean elevation ordering, and down-gradient `water` spring seeding.
* Extend `Cartographer` with two-stage geological synthesis: Pass 1 (`ledges` on south-facing $\Delta E = 1$ borders, plus elevation/faultline-weighted `shelves`, `mesas`, `mounds`, `holes`) and Pass 2 (post-`MoistureField` non-marble `Formations`, followed by `marble` within $R_{\text{marble}}$ of placed `limestone` in `tropic`/`desert`).
* Implement `Designer` in `app.services.orchestration.designer` as a standalone time-sliced `Board` hydrator (`step(budget_ms=16)`, `current`, `maximum`, `inject_player(...)`, `reset()`) with zero dependency on `Migrator`.

###### Goal: Parallel "New Game" Workflow & Save Persistence

* Wire the parallel `NewEvent` $\to$ `NewEventHandler` $\to$ `NewController` pipeline from `MainController` (`Selections.NEW`) while keeping `Selections.LOAD` on `StateEvent` $\to$ `LoadController` (`world-01` untouched).
* Update `Board.serialize()` to persist procedural `strata`, `formations`, and `landscapes` while skipping derived `shorelines` and derived drop `Fluid` continuations.

##### Clarifications

1. **Northern-Edge Freefall Trap (Unresolved from Architectural Analysis II)**

* Orthographic freefall (`fields.py`, `_update_gravity`) displaces $+55\text{ px}$ southward per tier drop (`TIER_DROP_DISTANCE`).
* Stepping off the **northern** edge of a `shelf`, `mesa`, `ridge`, `plateau`, or elevated `Environ` tile drops the entity southward directly *inside* the tier-$E$ base obstacle footprint (e.g., stepping north off `plateaus` at `y = 3` drops $+110\text{ px}$ to `y = 113`, inside key `0` at `y = 85..139`).

* [x] *Clarification*: Landing resolution should eject entities past the obstruction.


2. **Multi-Elevation `Fluid` Edge Cases (`src/assets/effects/fluids/main.yaml`, `actuator.py`)**

* **Partial-width drops**: `water` has `dimensions: { w: 96, l: 32 }` (3 unit tiles wide). If a downward stream straddles two tile elevations across its `96px` width, should the drop trigger on the first lower tile, only when the full cross-section drops, or split?

* [x] *Clarification*: The drop should trigger on the first lower tile.

* **Uphill steps ($E_{\text{next}} > E$)**: Does a `Fluid` hitting a higher `Environ` tile truncate cleanly like a map boundary (no pool) or behave like a static obstacle (annular pool + bifurcation)?

* [x] *Clarification* Ideally, it should behave like a static obstacle. Note: this means the Fluid stream should naturally resolve around the *Elevation* through the process of bifurcation. 

3. **Phase 1 Perimeter Contradiction at $E > 0$ (`src/app/game/logic/mechanics/spatial/collision.py`)**

* `CollisionMechanics.update` restricts Phase 1 boundary constraints strictly to `if elevation == 0:` so entities can walk off interior elevated ledges into freefall.
* This creates two failures once `Environ` tiles exist at $E \ge 1$:
    * **Outer map edges**: The $5 \times 3$ biome grid places `highland` and `tundra` (the highest elevations) along the outer perimeter of the map. An entity on $E \ge 1$ at the map edge has no Phase 1 containment and can walk off the world bounds into negative/out-of-bounds coordinates.
    * **Walking under $E \ge 2$ cliffs**: An entity at $E = 1$ has no Phase 1 perimeter blocking it from walking underneath adjacent $E = 2$ `Environ` tiles.


* [x] *Clarification*: The outermap edges is not a pressing problem since one of the first points of order after this Phase will be turning the World map into a Spheriod. The `cliffs` Asset introduced below should resolve the second point.

3. **Spatial Hash Single-Slot Assumption (`src/app/game/board/modules/cache.py`)**

* `Cache.cached_tilemap[layer][instance][(cx, cy)]` stores one `Asset` per `(cx, cy)` cell and `board.tile(layer, position)` accepts no `elevation`. If `settings.TILE_HASH_SIZE` (not in view) exceeds `32px`—or if tiles at different elevations ever share a cell—later tiles silently overwrite earlier ones.

* [x] *Clarification*: `TILE_HASH_SIZE` is 32px, so this won't be issue for now, but it is a good thing to mark future refactor. Ideal is three dimensional cell, but this may have implications with respect to sparsity.

###### Realignment

**Border Discontinuity Synthesis & `Ledge` Footprint Alignment**
    
* The spec mandates $P(\text{generation}) = 1$ along $\Delta E > 0$ tile interfaces—inserting `ledges` (`96x64`, 3 tiles wide $\times$ 2 tiles tall) on south-facing $\Delta E = 1$ borders and *"blocking vertical faces elsewhere"*.
* *Clarify*:
    * Does a `96x64` `ledge` sit entirely on tier $E$ tiles flush against tier $E + 1$, or overlap `32px` onto tier $E + 1$ and `32px` onto tier $E$?
    * What blocks non-ledge $\Delta E > 0$ faces (e.g., east/west/north borders or $\Delta E \ge 2$ drops)—invisible perimeter hulls/colliders only, or placed `Strata`/`Formations` assets? (No dedicated cliff-wall asset exists in `src/assets/geography/main.yaml`.)

**Clarification**

There is an Asset in the LPC database for this exact purpose that I have not yet codified. Let's change that. However, its Frame is a bit complicated.

- `cliffs`: Strata
    - Atlas: (Row: Biome, Column: Seasons) 
    - Dimensions of Single Frame: 64x96

The Asset is engineered to perfectly align with the footprint (vertical position + vertical dimension) of the `ledges` Asset, i.e. where the `ledge` transitions to its elevated surface is the pixel where `cliff` transitions to its elevated surface. However, the elevated surface dimensions do not perfectly align, because the top half of the Asset is designed to be multiplied.

(0, 64, 64, 32) is the Elevation 0 `cliffs` facade.

(0, 0, 64, 64) is the Elevation 1 `cliffs` surface, as an expandable surface.

Each hemisphere of dimensions (32, 64) or (64, 32) along the edges of the Elevation 1 surface can be treated as a unit for multiplication.

The Expansion logic of the upper elevation surface hemisphere is identical to the expansion multiplier logic already utilized by Column Crafts, except expanded along its cardinal axis (e.g. horizontal or vertical).

##### Architectural Analysis VIII

###### 1. Geometry & `cliffs`–`ledges` Alignment

Inducting `cliffs` (`64x96`, `(Row: Biomes, Column: Seasons)`) under `Geography.STRATA` resolves both open questions from Border Discontinuity Synthesis:

* **Elevation Seam Alignment**: With equal bottom edges ($y_{\text{bottom}}$), the `cliffs` Elevation $E$ facade `(0, 64, 64, 32)` spans $[y_{\text{bottom}} - 32, y_{\text{bottom}})$, placing the tier transition line at $y_{\text{rim}} = y_{\text{bottom}} - 32$:
* **`cliffs` (`64x96`)**: Local $y \in [64, 96)$ is the tier-$E$ vertical facade; local $y \in [0, 64)$ is the tier-$(E + 1)$ expandable surface partitioned into four cardinal hemispheres:
* `north`: `(0, 0, 64, 32)` (expands horizontally)
* `south`: `(0, 32, 64, 32)` (expands horizontally, paired directly above `facade`)
* `west`: `(0, 0, 32, 64)` (expands vertically)
* `east`: `(32, 0, 32, 64)` (expands vertically)


* **`ledges` (`96x64`)**: Local $y \in [32, 64)$ is the tier-$E$ cliff face and central ascent ramp (flush with `cliffs` facade); local $y \in [0, 32)$ is the tier-$(E + 1)$ upper lip (flush with `cliffs` `south` hemisphere).


* **Grid Footprint**: On a $32 \times 32$ tile grid, an elevated $E + 1$ plateau spanning tile rows $[r_{\text{top}}, r_{\text{bot}})$ places its `cliffs` upper rims on the plateau's perimeter tile rows/columns (`r_top`, `r_bot - 1`, `c_left`, `c_right - 1`), and projects the south `facade` onto the tier-$E$ row immediately south (`r_bot`). A `ledge` spliced into a south-facing border occupies 3 columns ($96\text{ px}$) across rows `r_bot - 1` (tier $E + 1$ lip) and `r_bot` (tier $E$ face/ascent).
* **South Freefall Clearance**: Stepping south off a `cliffs` south rim drops `TIER_DROP_DISTANCE = 55 px` southward—clearing the `32 px` facade with `23 px` to spare, avoiding the self-trapping defect seen on $64\text{ px}$-per-tier `mesas`/`shelves`.

###### 2. Cardinal Hemisphere Expansion vs. `ExpansionMultiplier`

`ExpansionMultiplier` (`app.game.logic.modules.multipliers.expansion`) expands a `Column` Craft into discrete `[crown, shaft * n, base]` Assets because `Crafts` are static `Compositions` unpacked by `Decomposer` where `bases` and `crowns` require distinct `MaterialIndex` obstacle flags and anchored Y-sorting.

For procedural `cliffs`, exploding every plateau perimeter on a $100 \times 100$ board into individual unit `Asset` instances via `Decomposer` introduces unnecessary entity and spatial-hash overhead. Instead, mirror the **same 3-part `[start_cap, shaft * n, end_cap]` expansion geometry inside `BiomeFrame**` (analogous to `CardinalFrame` for `Shorelines`), keeping one coalesced `Asset` per contiguous contour edge:

* **Quarter-Half-Quarter Slicing (`16 + 32 + 16 = 64 px`)**: Partitioning each hemisphere's `64 px` expansion axis into a `16 px` start cap, a `32 px` repeatable interior shaft, and a `16 px` end cap yields exact unit-tile multiples for any edge length $L = 32(n + 1)\text{ px}$ ($n \ge 0$):
* `n = 0` ($32\text{ px}$): `start_cap (16) + end_cap (16)`
* `n = 1` ($64\text{ px}$): `start_cap (16) + shaft (32) + end_cap (16)` (reproduces the unexpanded cell verbatim)
* `n > 1`: inserts $n$ `32 px` shafts between the caps.


* **Corner Composition**: On rectangular or orthogonal plateaus, horizontal rims (`north`, `south`) own the outer corner tiles (`start_cap`/`end_cap`) while interior vertical runs (`west`, `east`) tile cleanly along intermediate rows, avoiding double-blended corner caps.
* **Immutable Properties, Derived Hitboxes**: `StrataState` carries optional `part` (e.g., `CliffParts`: `north`, `south`, `east`, `west`, `facade`) and `Multiple` alongside `biome` and `season`. Both `BiomeFrame.keys` and `ElevatedHitbox` project tiled frames and stretched AABBs deterministically from `(properties.dimensions, properties.hitboxes, state.part, state.length)`, avoiding duplicated serialized hitboxes on save.
    * `StrataState` uses `multiple: Optional[Multiple] = None` for camera culling purposes`:
        * Horizontal `cliffs` (`north`, `south`, `facade`) set `Multiple(nx=N, ny=1)`
        * Vertical `cliffs` (`west`, `east`) set `Multiple(nx=1, ny=N)`
        * Non-cliff `Strata` (`ledges`, `shelves`, `mesas`) keep `multiple = None`.


###### 3. Split-Tier Rendering & Substrate Invariant

Because the Painter's Algorithm sorts by `(elevation, substrate, ground, priority)`, a single `cliffs` Asset cannot draw both its tier-$E$ facade and tier-$(E + 1)$ rim under one `(elevation, substrate)` pair without breaking occlusion:

* At `elevation = E`, elevated `Environ` tiles at `(E + 1, -4)` paint **over** the `cliffs` upper rim `(0, 0, 64, 64)`.
* At `elevation = E + 1`, the `cliffs` facade `(0, 64, 64, 32)` paints **over** a tier-$E$ Sprite standing south of the cliff wall.

**Resolution (Two Deployed Roles per South Edge)**:

| `cliffs` Part | Deployed `elevation` | `substrate` | Solid Collision Tier | Rendering & Physics Effect |
| --- | --- | --- | --- | --- |
| **`facade`** (south wall) | `E` | `0` (`STANDARD`) | Tier `E` (offset `0`) | Y-sorts cleanly with tier-$E$ Sprites (`ground = y + 32`); $E + 1$ Sprites always draw above; blocks tier-$E$ movers and fluids from walking/flowing under the plateau. |
| **`north` / `south` / `east` / `west**` (upper rims) | `E + 1` | `-2` (`SURFACES`) | Tier `E` (offset `-1`); `[]` at `E + 1` (except optional `north` rim barrier) | Draws above $E + 1$ `Environ` tiles (`-4`) and below $E + 1$ Sprites (`0`); overhangs tier-$E$ entities; prevents tier-$E$ entities from walking under east/west/north edges. |

* **Save/Load Parity**: Resolve `cliffs` part substrates through `MaterialIndex.substrate(instance, part=...)` (matching the existing `STRUTS` + `blueprint` and `DOORS` + `projection` pattern) so `Migrator` hydrates saved procedural `cliffs` onto the exact same substrates as `Cradle.spawn_strata`.
* **Aligned `ledges` Rendering**: Because `ledges`'s top `32 px` also overlaps row `r_bot - 1` (tier $E + 1$ `Environ` tiles at `(E + 1, -4)`), deploy or render `ledges` on `substrate = -1` (mirroring `Stairs`) at `E + 1`, or verify that `Environator` does not render an $E + 1$ tile over the `ledge` lip.

###### 4. Resolving Perimeter & Multi-Tier Interactions

* **Interior Under-Cliff Containment**: Giving `cliffs` facades (offset `0` at tier `E`) and east/west/north rims (offset `-1` at tier `E`) solid `mass = 0` hitboxes resolves the Phase 1 `elevation == 0` perimeter gap for interior cliffs across all tiers ($E \ge 0$): a Sprite at $E = 1$ is physically blocked from walking underneath an $E = 2$ plateau by that plateau's `cliffs` colliders.
* **Outer Map Bounds at $E \ge 1$**: Phase 1 still needs outer-boundary clamping for entities on elevated `Environ` tiles touching the world edge (e.g., `highland`/`tundra` polar borders), separate from interior drop-off rims.
* **Hydrology Interaction**:
* Tier-$E$ `Fluids` striking a `cliffs` facade or under-cliff rim treat it as a standard `mass = 0` static obstacle (pooling and bifurcating around the base).
* Tier-$(E + 1)$ `Fluids` flowing south across a `south` rim encounter `E_next < E`, truncate at the rim, and discharge a managed derived continuation `Fluid` at tier `E` past the `32 px` facade.



###### 5. Ambiguities Requiring Verification Before Task 3–4

1. **Pixel Cut Lines on `cliffs.png**`: Confirm that the rounded corners on the `(0, 0, 64, 64)` upper surface and `(0, 64, 64, 32)` facade fit within `16 px` end caps (validating the `16 + 32 + 16` tile-aligned split), or specify the exact cap/shaft pixel widths.

**Clarification**: This is true. Asset is aligned to `16 + 32 + 16` along each multiplication hemisphere.

2. **Maximum Inter-Tile Step ($\Delta E$)**: Confirm whether `Environator` enforces unit elevation steps ($|E(\mathbf{x}_1) - E(\mathbf{x}_2)| \le 1$, terracing multi-tier climbs so every border is a single `32 px` cliff facade) or allows sheer $\Delta E \ge 2$ drops (requiring vertically stacked `facade` segments).

**Clarification**: Unit steps, to start. The Engine may eventually accomodate larger drops, but they will not occur with the same probability.

3. **Northern Rim Barrier Policy**: Confirm whether `cliffs` `north` rims should emit a thin top-tier collision strip at tier $E + 1$ to prevent the $+55\text{ px}$ southward freefall trap, or leave north rims open for future jumping/falling mechanics.

**Clarification** Emit the strip to prevent southward freefall trap.




##### Realignment

Following completion of Tasks 1–3 and a pre-Task-4 architectural audit, three structural realignments were adopted to eliminate `HitboxSchema` type-checking leaks, dummy negative-tier YAML keys, and cross-tier collision hacks before procedural synthesis begins:

1. **Dedicated `decks` Field on `GeographyProperties**`: Walkable summit decks (`shelves`, `mesas`, `ridges`, `plateaus`) and ascent treads (`ledges`) are separated out of solid `properties.hitboxes` into an explicit `decks: Optional[Dict[int, List[Hitbox]]] = None` field, removing `surface()` from `HitboxSchema` and all `isinstance(..., ElevatedHitbox)` checks across `fields.py` and `perimeter.py`.
2. **Promotion of `cliffs` to `AssetInstances.EMBANKMENTS**`: `cliffs` is promoted out of `AssetInstances.STRATA` into its own `Geography` Asset Instance wired to `DynamicHitbox` (`recipes.geography.embankments`) with mutable `EmbankmentState.hitboxes`. `EmbankmentHitbox` is removed, and `cliffs` properties revert to faithful sprite-sheet geometry (`facade` `(0, 64, 64, 32)` and expandable upper surface `(0, 0, 64, 64)`).
3. **Uphill vs. Drop-Off Perimeter Partitioning**: `Perimeter.generate` classifies tier-$E$ contour edges by adjacent terrain elevation so `CollisionMechanics` Phase 1 enforces **uphill containment walls** ($E_{\text{adj}} \gt E$) across **all** elevations $E \ge 0$ while leaving **drop-off edges** ($E_{\text{adj}} \lt E$) open for freefall. This resolves $E \ge 1$ under-cliff entry on east, west, and north faces without requiring cross-tier `-1` hitboxes on `cliffs` rims.

*(Additional code-review findings—splitting oversized modules `fields.py`, `cartographer.py`, `actuator.py`, `cradle.py`, and `collision.py`, replacing inline string literals, and caching Phase 0 inclines—are deferred to a post-Phase-11 refactor to keep this phase scoped.)*

##### Architectural Analysis IX

###### 1. Separating Solid Colliders (`hitboxes`) from Walkable Surfaces (`decks`)

Storing walkable summit decks inside `properties.hitboxes[delta]` created a semantic contradiction: `CollisionMechanics` Phase 2B treats every box returned by `asset.hitbox.get(...)` on an $m = 0$ asset as an immovable solid wall, forcing `ElevatedHitbox.get()` to suppress key `delta` while exposing a backdoor `surface()` method that `fields.py`, `perimeter.py`, and `collision.py` had to access via `isinstance(..., ElevatedHitbox)`.

Splitting walkable surfaces into an explicit `decks` property resolves the conflation cleanly:

```python
@dataclass(slots=True)
class GeographyProperties(AssetProperties):
    family: Enumerated[Families] = Families.BANKS
    relations: Optional[Relationship] = None
    material: Optional[Material] = None
    mass: int = -1
    hitboxes: Optional[Union[Dict[int, List[Hitbox]], List[Hitbox]]] = field(default_factory=list)
    decks: Optional[Dict[int, List[Hitbox]]] = None

```

* **`properties.hitboxes`** contains **only** solid collision geometry:
* `shelves`, `ridges`, `ledges`: key `0` (base / flanking walls).
* `mesas`, `plateaus`: keys `0` (base) and `1` (mid-cliff face).


* **`properties.decks`** contains **only** walkable top surfaces / ascent treads keyed by relative elevation offset $\Delta E$:
* `shelves`, `ridges`, `ledges`: key `1`.
* `mesas`, `plateaus`: key `2`.


* **Derived `delta**`: `TerrainIndex.delta(properties)` derives $\Delta E$ from `max(properties.decks.keys())` when `properties.decks` is present (and `0` otherwise).
* **Simplified `ElevatedHitbox**`: Removes `_is_surface_tiered`, `surface()`, and all `GeographyProperties` / `Families` branching. Every key present in `properties.hitboxes` is unambiguously a solid collider returned by `get()` and `elevations()`.
* **Consumer Wiring**: `fields._extract_tier_support_aabbs`, `Perimeter.extract` / `generate`, and `CollisionMechanics._stair_hitboxes` read `geo.properties.decks.get(elevation - base_e)` directly via the typed `GeographyProperties` model with zero `HitboxSchema` type-checking.

###### 2. Promoting `cliffs` to `AssetInstances.EMBANKMENTS` with `DynamicHitbox`

Sharing `AssetInstances.STRATA` between static-hitbox landforms (`shelves`, `mesas`, `ledges`) and dynamically stretched cliff runs (`cliffs`) broke the recipe-per-instance rule (`(Category, Instance) -> (Frame, Animation, Hitbox, State)`) and forced `EmbankmentHitbox` to store synthetic `(-1, 0)` template dimensions in YAML.

Promoting `cliffs` into `AssetInstances.EMBANKMENTS` restores strict ECS symmetry with `shorelines` and `fluids`:

* **Recipe (`src/data/configurations/assets/recipes/main.yaml`)**: `geography.embankments` maps to `frame: biome`, `animation: none`, `hitbox: dynamic` (`DynamicHitbox`). `EmbankmentHitbox` is deleted.
* **State (`EmbankmentState(GeographyState)`)**: Holds `biome`, `season`, `part: Optional[Enumerated[Cliffs]]`, `multiple: Optional[Multiple]`, and `hitboxes: List[Hitbox] = field(default_factory=list)`. Because `state.hitboxes` defaults to an empty list rather than `None`, `DynamicHitbox.get()` never falls back to `dict`-typed `properties.hitboxes`. `part` and `multiple` are removed from `StrataState`.
* **Faithful Asset Properties (`src/assets/geography/main.yaml`)**: Under `geography.embankments.cliffs`, `hitboxes` declares the actual `64x96` sprite-sheet partitions without synthetic `-1` keys or hardcoded dimension divisors:
* `hitboxes[0]`: `(0, 64, 64, 32)` — tier-0 `facade` source region.
* `decks[1]` *(or `hitboxes[1]`)*: `(0, 0, 64, 64)` — tier-1 expandable upper surface region.


* **Dynamic Hitbox Construction (at Spawn Time)**: `Cartographer` / `Cradle.spawn_embankment` derives stretched `state.hitboxes` from `properties.hitboxes[0]` and `state.multiple` when deploying each embankment segment:
* `Cliffs.FACADE` (deployed at `E`, `substrate = 0`): Single stretched solid AABB `(0, 0, nx * unit_w, facade_l)` blocking tier-$E$ movers and fluids.
* `Cliffs.NORTH` (deployed at `E + 1`, `substrate = -2`): Top-edge barrier strip blocking northward walk-off into the $+55\text{ px}$ southward freefall trap.
* `Cliffs.SOUTH`, `Cliffs.EAST`, `Cliffs.WEST` (deployed at `E + 1`, `substrate = -2`): `state.hitboxes = []` (purely visual overhang rims; under-cliff blocking is handled by Perimeter).


* **Save/Load Parity**: Because stretched `hitboxes` live on `EmbankmentState` and `MaterialIndex.substrate` resolves `AssetInstances.EMBANKMENTS` by `part` (`FACADE -> 0`, rims `-> -2`), serialized procedural worlds reload identically via `Migrator`.

###### 3. Uphill vs. Drop-Off Perimeter Classification (`Perimeter` & `CollisionMechanics`)

Once `cliffs` rims use `DynamicHitbox` (emitting hitboxes only at their deployed tier $E + 1$), `east`, `west`, and `north` rims no longer emit cross-tier colliders at tier $E$. Restricting `CollisionMechanics` Phase 1 solely to `elevation == 0` would allow an entity at $E = 1$ to walk underneath an adjacent $E = 2$ plateau.

Separating **uphill containment walls** from **drop-off edges** inside `Perimeter` solves under-cliff blocking across all elevations $E \ge 0$ without breaking freefall:

* **Edge Classification in `Perimeter.generate**`: For each contour edge `(x, y, w, l, orientation)` extracted from tier $E$'s walkable footprint union, probe the adjacent `Environ` tile immediately outside the edge along its outward normal:
* **Tier `0` (`E == 0`)**: Every contour edge is a **solid containment boundary** (world edges and $E_{\text{adj}} \gt 0$ uphill cliffs; carved `ledge` treads are already unioned into tier `0`, leaving ascent mouths open).
* **Elevated Tiers (`E > 0`)**:
* If the outward probe hits an `Environ` tile with $E_{\text{adj}} \gt E$ (an uphill cliff rising above tier $E$), classify the edge as a **solid containment boundary**.
* If the outward probe hits $E_{\text{adj}} \lt E$ or void (an interior cliff edge or outer map edge pending the Spheroid refactor), classify the edge as a **drop-off edge** and **exclude** it from solid containment boundaries.




* **CollisionMechanics Phase 1**: Remove the `if elevation == 0:` guard and enforce `board.perimeters[layer][elevation]` uniformly across **all** active dynamic elevations $E \ge 0$ (updating `_perimeter_cache` key from `layer` to `(layer, elevation)`). Entities at $E = 1$ are blocked from walking under $E = 2$ plateaus on every face while still stepping freely off $E = 1 \to 0$ drop-offs into `fields.py` freefall.
* **Hydrology Synergy (`Actuator` & `Cartographer`)**: Because `board.perimeters[layer][E]` at $E \gt 0$ contains only solid uphill walls (not drop-off rims), elevated `Fluid` raycasts at $E \gt 0$ will no longer prematurely truncate on a drop-off perimeter before `_detect_elevation_drop` detects $E_{\text{next}} \lt E$. Uphill transitions ($E_{\text{adj}} \gt E$) continue to pool and bifurcate against uphill `Environ` tiles, and `Actuator._detect_elevation_drop` must offset non-south (`UP`, `LEFT`, `RIGHT`) continuation origins clear of the lower tier's uphill wall.

###### 4. Pre-Task-4 Audit Fixes Folded Into Realignment

Three concrete implementation gaps surfaced during the pre-Task-4 audit are folded into the realignment task so Task 5 (Procedural World Synthesis) builds on clean ground truth:

1. **`SeasonalFrame.keys` (`tiles.py`)**: Re-enable or verify `state.multiple` `(nx, ny)` frame tiling so coalesced $E \gt 0$ `Environ` tiles spawned by `Environator` render their full footprint rather than a single $32 \times 32$ corner.
    * Clarification: `render.assemble()` already culls based on multiples.
2. **`Migrator._build_generator` (`migrator.py`)**: Pass `asset_id` and `part` into `MaterialIndex.substrate(...)` for `STRATA` and `EMBANKMENTS`, skip `derived` fluids during post-hydration `Actuator.pump`, and compile each layer's 3D `MoistureField` once per layer.
3. **`Actuator._detect_elevation_drop` (`actuator.py`)**: Ensure `UP`, `LEFT`, and `RIGHT` continuation origins clear the lower tier's uphill perimeter hull rather than spawning flush inside it.

##### Goals

###### Goal: Biome Semantics, Unified Relations & Generalized Geography Schemas

* Induct `Biomes`, `Families`, `Cliffs`, `Relations.TERRAIN`, and the five `Geography` instances (`shorelines`, `strata`, `landscapes`, `formations`, `embankments`) into application semantics; retire `objects.obstacles`.
* Generalize `GeographyProperties` (`family`, `relations` with unified `environ: Optional[List[Enumerated[Biomes]]]`, `material`, `mass`, solid `hitboxes`, and walkable `decks: Optional[Dict[int, List[Hitbox]]]`) and `GeographyState` subclasses (`ShorelineState`, `StrataState`, `LandscapeState`, `FormationState`, `EmbankmentState`).
* Replace `ShorelineIndex` with unified `TerrainIndex` (`Relations.TERRAIN`) compiled from all five `Geography` property tables, deriving `delta` from `properties.decks` and `thickness` from `properties.hitboxes`.

###### Goal: Biome-Seasonal, Multi-Tier & Embankment ECS Components

* Implement `BiomeFrame` for `(Row: Biomes, Column: Seasons)` atlases (standard single-cell `Strata`/`Landscapes` plus `16 + 32 + 16` cardinal slicing for `Embankments`), reuse `ObjectFrame` for `Geologics`-indexed `Formations`, and extend `SeasonalFrame.keys` + `MultiplierState` so elevated ($E \gt 0$) coalesced `Environ` tiles render through standard Painter's Algorithm sorting.
* Keep `ElevatedHitbox` strictly for solid multi-tier collision geometry (no `surface()` backdoor on `HitboxSchema`, no family branching), and wire `AssetInstances.EMBANKMENTS` to `DynamicHitbox` using stretched `EmbankmentState.hitboxes`.

###### Goal: Multi-Elevation Tiles, Uphill/Drop-Off Perimeters, Ledge Ascent & Hydrology

* Support arbitrary `elevation >= 0` on `Environ` tiles across `Screen`, `Board`, `Perimeter`, and `MotionMechanics` substrate support (`fields.py` reading `properties.decks` directly).
* Partition `Perimeter.generate` into solid containment boundaries (all edges at $E = 0$; uphill $E_{\text{adj}} \gt E$ edges at $E \gt 0$) versus open drop-off edges ($E_{\text{adj}} \lt E$), enforcing Phase 1 boundary constraints across all elevations $E \ge 0$ in `CollisionMechanics`.
* Generalize `CollisionMechanics` Phase 0 incline traversal for `Families.DIFFERENTIALS` (`ledges`) via `properties.decks`, update `ProjectileMechanics` to pass over `Families.SINKS` (`holes`), and update `Cache.get_obstacles()` so RRT routes around `strata`, `embankments`, `formations`, and `holes` while ignoring `mounds`.
* Update `Actuator` for zero-pool sink termination on `holes` and multi-elevation `Fluid` drops (spawning managed derived lower-tier continuation `Fluid` assets), and update `Cartographer` and `fields.py` for elevation-partitioned shorelines and fluid immersion.

###### Goal: Standalone Procedural World Synthesis (`Environator`, `Cartographer`, `Designer`)

* Implement `Environator` hardcoded to `medium` ($3200 \times 3200$, $5 \times 3$ latitudinal biome grid with column widths `[33, 34, 33]`), coalesced multi-tier `Environ` tiles honoring $G \le S \le M$ mean elevation ordering (unit step terracing $\Delta E \le 1$), and down-gradient `water` spring seeding.
* Extend `Cartographer` with two-stage geological synthesis: Pass 1 (`ledges` on south-facing $\Delta E = 1$ borders, expanded `embankments` (`cliffs`) along remaining plateau contours, plus elevation/faultline-weighted `shelves`, `mesas`, `mounds`, `holes`) and Pass 2 (post-`MoistureField` non-marble `Formations`, followed by `marble` within $R_{\text{marble}}$ of placed `limestone` in `tropic`/`desert`).
* Implement `Designer` in `app.services.orchestration.designer` as a standalone time-sliced `Board` hydrator (`step(budget_ms=16)`, `current`, `maximum`, `inject_player(...)`, `reset()`) with zero dependency on `Migrator`.

###### Goal: Parallel "New Game" Workflow & Save Persistence

* Wire the parallel `NewEvent` $\to$ `NewEventHandler` $\to$ `NewController` pipeline from `MainController` (`Selections.NEW`) while keeping `Selections.LOAD` on `StateEvent` $\to$ `LoadController` (`world-01` untouched).
* Update `Board.serialize()` to persist procedural `strata`, `embankments`, `formations`, and `landscapes` while skipping derived `shorelines` and derived drop `Fluid` continuations.

##### Tasks

**1. Task: Semantics, Properties, States, TerrainIndex, and Asset Configuration**

*Objective*: Induct `Biomes`, `Families` (including `cliffs` embankments), `Cliffs`, `TerrainIndex`, and the `Geography` instances into semantics, Pydantic schemas, recipes, materials, and asset manifests, resolving all YAML hitbox and schema discrepancies.

* [x] Subtask: Add `Biomes`, `Families` (`banks`, `surfaces`, `sinks`, `obstacles`, `rostrums`, `platforms`, `differentials`), `Relations.TERRAIN` (replacing `Relations.SHORELINES`), `AssetInstances` (`STRATA`, `LANDSCAPES`, `FORMATIONS`), `FrameRecipes.BIOME`, `HitboxRecipes.ELEVATED`, and `Menus.NEW` to `src/app/static/semantics.py`; remove `AssetInstances.OBSTACLES`.
* [x] Subtask: Add `Families.EMBANKMENTS` (for `cliffs`) and `Cliffs` (`north`, `south`, `east`, `west`, `facade`) to `src/app/static/semantics.py`.
* [x] Subtask: Refactor `GeographyProperties` in `src/app/models/properties/assets.py` to declare `family`, `relations: Optional[Relationship]` (with unified `environ: Optional[List[Enumerated[Biomes]]]`, `fluid`), `material: Optional[Material]`, `mass`, and `hitboxes: Optional[Union[Dict[int, List[Hitbox]], List[Hitbox]]]` (removing legacy top-level `environ`, `fluid`, `thickness`).
* [x] Subtask: Refactor `src/app/models/state/assets/geography.py` into base `GeographyState` with subclasses `ShorelineState`, `StrataState`, `LandscapeState`, and `FormationState`.
* [x] Subtask: Add cached seasonal era and `_keys` fields to `MultiplierState` for elevated `Environ` rendering, and add `derived: bool = False` on `FluidState` for elevation-drop continuations.
* [x] Subtask: Fix `src/data/configurations/assets/recipes/main.yaml`, update `src/data/configurations/assets/materials/main.yaml` (`landscapes: -2` substrate, `cliffs` rim/facade substrate rules, fix `clay` `density` typo), and switch `fluid` mechanic relations to `terrain` in `src/data/configurations/engine/mechanics/main.yaml`.
* [x] Subtask: Fix and finalize `src/assets/geography/main.yaml` across `shorelines`, `landscapes`, `formations`, and `strata` (including `ledges` and `cliffs`).
* [x] Subtask: Implement `TerrainIndex` in `src/app/game/logic/relations/terrain.py`, wire `Relations.TERRAIN` in `Builder.build_relations` and `FluidMechanics`, and remove `ShorelineIndex`.

**2. Task: ECS Frame, Hitbox, and Cradle Spawning Components**

*Objective*: Implement `BiomeFrame` (including cardinal `cliffs` hemisphere/facade expansion), extend `SeasonalFrame` and `ElevatedHitbox`, wire substrate resolution in `MaterialIndex`, and expose spawning interfaces on `Cradle`.

* [x] Subtask: Implement `BiomeFrame` in `src/app/assets/frames/geography.py` indexing `(Row: Biomes, Column: Seasons)` with memoized `state._keys` and `16 + 32 + 16` cardinal slicing for `Families.EMBANKMENTS`.
* [x] Subtask: Extend `SeasonalFrame.keys` so `Environ` tiles at `elevation > 0` emit memoized frame offsets without requiring `calendar` inside `render.assemble`.
* [x] Subtask: Extend `ElevatedHitbox` in `src/app/assets/hitboxes/crafts.py` for multi-tier `Geography` assets.
* [x] Subtask: Extend `MaterialIndex.substrate` to resolve `Strata` part-dependent substrates so `Cradle` and `Migrator` stay invariant across save/load.
* [x] Subtask: Register `BiomeFrame` and `ElevatedHitbox` in `AssetFactory` and add `strata`, `landscapes`, `formations`, `environ`, `fluids`, and `players` to `SpawnableGroup`.
* [x] Subtask: Implement `Cradle.spawn_strata`, `Cradle.spawn_landscape`, `Cradle.spawn_formation`, `Cradle.spawn_tile`, `Cradle.spawn_fluid`, and `Cradle.spawn_player` in `src/app/services/generators/game/cradle.py`.

**3. Task: Multi-Elevation Tiles, Physics, Rendering, and Hydrological Sinks**

*Objective*: Integrate elevated `Environ` tiles, `cliffs` embankments, `Strata`/`Formation` platforms, `ledge` ascents, `hole` sinks, 3D `MoistureField`, and multi-elevation `Fluid` falls across `Board`, `Screen`, `Perimeter`, `MotionMechanics`, `CollisionMechanics`, `ProjectileMechanics`, `Actuator`, `Cartographer`, and `SeasonEventHandler`.

* [x] Subtask: Update `Cache.index_batch()` / `Board.renderables()` so `Environ` tiles at `elevation > 0` participate in Painter's Algorithm sorting at substrate `-4` while `elevation == 0` tiles remain baked on `bg_canvas` in `Screen._prerender()`.
* [x] Subtask: Update `Cache.get_obstacles()` to include `STRATA`, `FORMATIONS`, and `LANDSCAPES` where `family == Families.SINKS` (excluding walkable `SURFACES`), update `Board.moisture` / `Board.set_moisture_field` to forward `z=elevation` to the 3D `MoistureField`, and update `Board.serialize()` to persist non-shoreline `Geography` assets while skipping `SHORELINES` and derived drop `FLUIDS`.
* [x] Subtask: Update `Perimeter.extract` and `Perimeter.generate` to extract `Environ` tiles at their actual `tile.elevation`, include `Strata`/`Formations` summit decks at `E + delta`, and union `DIFFERENTIALS` (`ledges`) treads into both `base_e` and `base_e + 1`.
* [x] Subtask: Update `fields.py` to derive shoreline drop-nudge thickness via `TerrainIndex.thickness`, include elevated `Environ` tiles and multi-tier `Geography` decks in `_extract_tier_support_aabbs`, eject landed entities past base obstructions, and gate `Bridge`, `Raft`, `Shoreline`, and `Fluid` interactions by matching `elevation`.
* [x] Subtask: Generalize `CollisionMechanics._traverse_stairs` to evaluate `Geography.STRATA` assets with `family == Families.DIFFERENTIALS`.
* [x] Subtask: Update `ProjectileMechanics` to ignore `family == Families.SINKS` so projectiles pass over `holes`.
* [x] Subtask: Update `Actuator` to query `asset.hitbox.get(..., elevation)`, terminate streams cleanly on `Families.SINKS`, spawn managed `derived=True` continuation `Fluid` assets on downward `Environ` tile drops (`next_e < elevation`), treat uphill `Environ` tiles as static obstacles, and pass `z=fluid.elevation` into 3D `MoistureField` compilation; purge stale derived continuations in `FluidMechanics`.
* [x] Subtask: Update `Cartographer` to derive bank thickness via `TerrainIndex.thickness`, partition `water_rects` and shoreline contour sweeps by `elevation`, and pass `elevation` into `_detect_flank_occlusions`, `Cradle.spawn_shoreline`, and `board.fluid`.
* [x] Subtask: Update `SeasonEventHandler` to synchronize `state.season` and invalidate `_keys` across `shorelines`, `strata`, `landscapes`, and elevated `Environ` tiles on `SeasonEvent`.

**4. Task: Geography Realignment (`Decks`, `Embankments` Instance, Uphill/Drop-Off Perimeters & Audit Fixes)**

*Objective*: Separate walkable `decks` from solid `hitboxes` on `GeographyProperties`, promote `cliffs` to `AssetInstances.EMBANKMENTS` with `DynamicHitbox`, enforce uphill-only perimeter containment at $E \gt 0$, and close pre-Task-4 audit gaps.

* [~] Subtask: Add `decks: Optional[Dict[int, List[Hitbox]]] = None` to `GeographyProperties` (`src/app/models/properties/assets/geography.py`); move summit/tread keys on `shelves`, `mesas`, `ridges`, `plateaus`, and `ledges` from `hitboxes` to `decks` in `src/assets/geography/main.yaml`.
* [~] Subtask: Remove `surface()` and all `GeographyProperties`/`Families`/`Embankment` branching from `ElevatedHitbox` (`src/app/assets/hitboxes/crafts.py`) and `HitboxSchema` (`src/app/assets/base.py`); update `TerrainIndex.delta`, `fields._extract_tier_support_aabbs`, `Perimeter.extract`/`generate`, and `CollisionMechanics._stair_hitboxes`/`_traverse_stairs` to read `properties.decks` directly (removing `isinstance(..., ElevatedHitbox)` checks).
* [x] Subtask: Promote `cliffs` to `AssetInstances.EMBANKMENTS` across `src/app/static/semantics.py`, `src/assets/geography/main.yaml` (`hitboxes[0]: (0, 64, 64, 32)` facade, `decks[1]: (0, 0, 64, 64)` upper surface), `src/data/configurations/assets/recipes/main.yaml` (`frame: biome`, `animation: none`, `hitbox: dynamic`), `src/data/configurations/assets/materials/main.yaml`, `PropertiesSchema`/`StateSchema`/`RecipeConfiguration` geography groups, and `SpawnableGroup`.
* [~] Subtask: Add `EmbankmentState(GeographyState)` (`biome`, `season`, `part`, `multiple`, `hitboxes: List[Hitbox] = field(default_factory=list)`) and remove `part`/`multiple` from `StrataState`; update `BiomeFrame`, `MaterialIndex.substrate` (`AssetInstances.EMBANKMENTS`), `TerrainIndex.from_properties` (5th table `embankments`), `Cache.get_obstacles()`, `SeasonEventHandler`, and `Cradle.spawn_embankment(...)` (computing stretched dynamic `state.hitboxes` from `properties.hitboxes[0]` and `state.multiple`).
* [ ] Subtask: Update `Perimeter.generate` to classify $E \gt 0$ contour edges by outward neighbor elevation—retaining uphill containment walls ($E_{\text{adj}} \gt E$) while excluding drop-off edges ($E_{\text{adj}} \lt E$ or void)—and update `CollisionMechanics` Phase 1 (`_perimeter_cache` keyed by `(layer, elevation)`) to enforce solid perimeters across all elevations $E \ge 0$.
* [ ] Subtask: Close pre-Task-4 audit gaps:
    - 1. [!] verify/restore `state.multiple` `(nx, ny)` tiling in `SeasonalFrame.keys` (or confirm Cython `render.assemble` handles `MultiplierState` tiling)
        - **NOTE**: `render.assemble` handles MultiplierState
    - 2. update `Migrator._build_generator` to pass `asset_id` and `part` into `MaterialIndex.substrate`, skip `derived` fluids, and compile `MoistureField` once per layer
    - 3.  verify non-south (`UP`, `LEFT`, `RIGHT`) `Actuator._detect_elevation_drop` continuation origins clear lower-tier uphill perimeters.
        - **NOTE**: this sentence makes no sense. no clue what it means.

**5. Task: Procedural World Synthesis (`Environator`, `Cartographer`, `Designer`)**

*Objective*: Build `Environator` for biome/elevation synthesis and spring seeding, extend `Cartographer` for two-stage geological generation (including deterministic `embankments` (`cliffs`) and `ledges` border synthesis), and implement `Designer` as a standalone time-sliced `Board` hydrator with Player injection and zero coupling to `Migrator`.

* [ ] Subtask: Implement `Environator` in `src/app/services/generators/game/environator.py` hardcoded to `medium` ($3200 \times 3200$, $100 \times 100$ tiles, $5 \times 3$ latitudinal biome grid with column widths `[33, 34, 33]` and row heights `20`), generating a discrete elevation field honoring $G \le S \le M$ mean ordering (terraced so $\Delta E \le 1$ across tile neighbors), coalescing contiguous `(biome, elevation)` cells into `Multiple(nx, ny)` `Environ` tiles, and exposing down-gradient `water` spring seeding.
* [ ] Subtask: Extend `Cartographer` with two-stage geological synthesis:
    1. `generate_strata_and_landscapes(layer, board, terrain_index)`:
        * Extract $\Delta E \gt 0$ contour borders of elevated `Environ` plateaus via `geometry.contours`.
        * Splice deterministic `ledges` (`96x64`) into valid south-facing $\Delta E = 1$ border runs ($\ge 96\text{ px}$ with clear north/south tiles).
        * Synthesize expanded `embankments` (`cliffs` via `Cradle.spawn_embankment`) along all remaining plateau contour edges: paired `south` rim (`E + 1`, `substrate = -2`, `hitboxes = []`) + `facade` (`E`, `substrate = 0`, stretched `state.hitboxes`) on south-facing edges, `north` rim (`E + 1`, `substrate = -2`, top-edge barrier `state.hitboxes`) on north-facing edges, and `west`/`east` rims (`E + 1`, `substrate = -2`, `hitboxes = []`) on lateral faces.
        * Place elevation- and faultline-weighted `shelves`, `mesas`, `mounds`, and `holes` in non-occluded interior coordinates (excluding `embankments` and `ledges` footprints).
    2. `generate_formations(layer, board, terrain_index, materials)`: Post-`MoistureField` pass (excluding active fluid corridors, `embankments`, and `ledges`) querying `terrain_index` for eligible formation shapes and `materials.geologics(biome, moisture, adjacent_present)` for `Geologics` material resolution (Pass 2A non-dependent materials, Pass 2B `marble` within `MARBLE_LIMESTONE_RADIUS` of placed `limestone`).
* [ ] Subtask: Implement `Designer` in `src/app/services/orchestration/designer.py` as a time-sliced `Board` hydrator (`active: bool`, `current: int`, `maximum: int`, `step(budget_ms=16)`, `reset()`, `inject_player(player_state=None)`) accepting `board`, `terrain_index`, `materials`, and `properties`, executing directly on `self.board`:
    1. `Environator` tiles $\to$ `Cartographer` Pass 1 (`embankments`, `ledges`, `shelves`, `mesas`, `mounds`, `holes`) $\to$ `Environator` springs $\to$ `Perimeter` & `Actuator` + 3D `MoistureField` $\to$ `Cartographer` Pass 2A/2B (`Formations`) $\to$ `Perimeter`, `Actuator`, and `Cartographer` (`Shorelines`) finalization.
    2. Resolves a dry, unobstructed `Environ` tile (spiraling outward from the central `temperate` band) and spawns the `Player` Asset onto `self.board` via `Cradle`.
* [ ] Subtask: Wire `Designer` independently onto `Board` (`board.set_designer(designer)`) inside `Builder.build_board()`.

**6. Task: Parallel "New Game" Event, Handler, and Controller Pipeline**

*Objective*: Expose `Designer` through a dedicated `NewEvent` $\to$ `NewEventHandler` $\to$ `NewController` path parallel to `LoadController`, keeping `world-01` intact on "Load Game" and deferring World Size selection and Character Creation UI.

* [x] Subtask: Define `NewEvent` and `NewContext` in `src/app/models/menus/` and implement `NewEventHandler` in `src/app/game/menus/handlers/` to activate `data.board.designer` and emit `MenuEvent` for `NewController`; register `NewEvent: NewEventHandler()` in `Engine.__init__`.
* [ ] Subtask: Extract shared `Screen` canvas salvage/rebake/teardown logic out of `LoadController.update` into a shared helper (or base `HydrationController`) and implement `NewController` in `src/app/game/menus/controllers/new.py` stepping `board.designer.step(budget_ms=16)` + `registry.prewarm(budget_ms=16)`, finalizing `Screen` canvases, setting `board.loaded = True`, and emitting `TerminalEvent()` (and clearing `board` / resetting `designer` in `close()` if aborted before `board.loaded`).
* [x] Subtask: Update `MainController.select` (`src/app/game/menus/controllers/main.py`) so `Selections.NEW` emits `NewEvent()` while `Selections.LOAD` continues emitting `StateEvent(id=settings.PROTOTYPE_BOARD)`; register the `Menus.NEW` menu configuration/controller binding.
* [!: Deferred to refactor phase] Subtask: Add World Size selection (`small`, `medium`; gate `large` on `Phase 02.08: World Chunks`) and a Character Creation Wizard to `NewController`, stepping `board.designer` in the background and passing the configured `PlayerState` into `designer.inject_player(...)` upon confirmation.

**7. Task: Test Fixtures & Unit Verification**

*Objective*: Verify `decks` separation, `embankments` (`cliffs`) dynamic hitboxes and cardinal slicing, uphill vs. drop-off perimeters across $E \ge 0$, sink termination, 3D `MoistureField`, elevation ordering invariants, and parallel `Designer`/`NewController` hydration in `tests/unit/`.

* [!: Dependent on User Acceptance Testing] Subtask: Replace `mock_shoreline_index` with `mock_terrain_index` across `tests/unit/fixtures/` and verify `TerrainIndex` shoreline resolution, `decks`-derived `delta`, family/relation queries (including `embankments`), and `MaterialIndex.geologics` eligibility.
* [!: Dependent on User Acceptance Testing] Subtask: Add unit tests verifying `BiomeFrame` standard and `embankments` cardinal `[start, shaft * n, end]` indexing and seasonal invalidation, elevated `SeasonalFrame.keys` tiling, `ElevatedHitbox` solid-only collision + `properties.decks` support, `DynamicHitbox` on `EmbankmentState`, uphill-vs-drop-off `Perimeter` containment at $E \ge 1$, and `CollisionMechanics` `ledge` traversal across carved tier-0 perimeters.
* [!: Dependent on User Acceptance Testing] Subtask: Add unit tests for `Actuator` sink termination on `holes` (zero pool, zero branches), `ProjectileMechanics` pass-through over `holes`, and `NavigationMechanics` path exclusion around `holes`, `embankments`, and `formations`.
* [!: Dependent on User Acceptance Testing] Subtask: Add unit tests verifying `Environator` biome grid coverage, mean elevation ordering ($G \le S \le M$), tile coalescing, `Cartographer` Pass 1 `embankments`/`ledges` border synthesis, `Designer` time-sliced direct `Board` hydration with dry non-occluded `Player` injection, `NewEventHandler`/`NewController` lifecycle (including abort cleanup), and `Board.serialize()` round-trip persistence (preserving `embankments` substrates and dynamic `hitboxes`).
* [!: Dependent on User Acceptance Testing] Subtask: Add unit tests verifying 3D `MoistureField` vertical attenuation, multi-elevation `Fluid` drop continuations in `Actuator`, per-tier shoreline synthesis in `Cartographer`, and elevation-isolated Fluid immersion in `fields.py`.