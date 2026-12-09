#### Implement: Phase 11 - Geology

**Overview**

This proposal introduces `Strata` as a new procedural `AssetInstance` under the `Geography` category (`geography.strata`). While `Shorelines` represent 1D directional margins synthesized deterministically at the interface of `Environ` Tiles and `Fluid` Effects, `Strata` represent unidirectional, multi-elevation 2.5D geological formations (`mesas`, `spires`, `buttes`) bound strictly to `Environ` Tiles. During Board hydration, `Cartographer` identifies interior "faultlines" where adjacent `Environ` Tile deployments meet, constructs a spatial probability field localized along those faultlines, and probabilistically samples and spawns `Strata` formations via `StrataIndex` and `Cradle`.

##### Specification

* **Taxonomy**:
    * `category`: `AssetCategories.GEOGRAPHY` (`"geography"`)
    * `instance`: `AssetInstances.STRATA` (`"strata"`)
    * `substrate`: `Substrates.STANDARD` (`0`) — unlike `Shorelines` (`Substrates.SURFACES = -2`), `Strata` are upright volumetric formations that must Y-sort (`ground_y`) coplanarly with `Sprites`, `Objects`, and `Crafts`.
* **Relational Binding (`StrataIndex`)**:
    * Binds `tile_id: str` ($\text{Tile}_{\text{Environ}} \to \text{Strata}$) without a `fluid` key.
    * Encodes relative formation weights $W = (w_{\text{spires}}, w_{\text{mesas}}, w_{\text{buttes}})$ satisfying $P(\text{spires}) > P(\text{mesas}) > P(\text{buttes})$.
* **Atlas Partitioning `(Row: Formation, Column: Season)`**:
    * **Columns (`Seasons`)**: `spring` ($0$), `summer` ($1$), `autumn` ($2$), `winter` ($3$).
    * **Rows (`Formations`)**:
        1. `mesas` (Row $0$): Elevated plateau. Obstructs dynamic entities at its deployed elevation $E$ ($m = 0$) and projects a walkable support surface at elevation $E + 1$ for entities descending from $\ge E + 1$ or traversing horizontally at $E + 1$.
        2. `spires` (Row $1$): Vertical monolith. Obstructs dynamic entities at its deployed elevation $E$ ($m = 0$) with no walkable upper surface at $E + 1$.
        3. `buttes` (Row $2$): Inclined plateau. Obstructs dynamic entities along its `UP`, `LEFT`, and `RIGHT` flanks at deployed elevation $E$, exposes a walkable incline outlet on its `DOWN` (southern) edge that transitions dynamic entities between $E$ and $E + 1$ ($\Delta E = \pm 1$), and provides a walkable surface at $E + 1$.
* **Procedural Faultline Synthesis (`Cartographer`)**:
    * **Faultline Extraction**: Where two `Environ` Tile regions $T_i, T_j$ share an interior border segment $\mathcal{F}_{ij}$, a faultline segment $\mathbf{s}_k = (\mathbf{a}_k, \mathbf{b}_k)$ is established.
    * **Spatial Probability Field**: Faultline segments act as line sources generating an exponentially screened spatial probability density $\mathcal{P}(\mathbf{x}) \in [0, 1]$ across the layer:

    $$
    \mathcal{P}(\mathbf{x}) = 1 - \prod_{k \in \text{Faultlines}} \left(1 - p_0 \exp\left(-\frac{d_k(\mathbf{x})}{\sigma_{\text{strata}}}\right)\right)
    $$

    where $d_k(\mathbf{x})$ is the minimum Euclidean distance from candidate coordinate $\mathbf{x}$ to faultline segment $\mathbf{s}_k$, $p_0 \in (0, 1]$ is the peak faultline nucleation probability, and $\sigma_{\text{strata}}$ is the transverse decay length.
* **Formation Sampling**: 
    At each accepted non-occluded candidate coordinate $\mathbf{x}$, the underlying `Environ` tile $T(\mathbf{x})$ is queried via `board.tile(layer, x)`, resolved through `StrataIndex` to a `strata_id` and categorical distribution $P(\text{Formation} \mid \text{strata\_id})$, and instantiated via `board.cradle.spawn_strata(...)`.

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

**Tasks**

1. Collisions and Elevation logic have changed considerably since this Phase was added to the backlog. The whole workflow needs a reappraisal and re-evaluation to bring it in line with the current Application architecture.
2. After an extensive review of the LPC Asset database and color-remapping, Environ Tile Assets have been finalized and Geography Assets have been curated or otherwise synthesized. This will require an adjustment of the specification and atlas schemas, and consequently the tasking and goals of this Phase.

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
    - Needs a new designation seperate from `is_weight` or `is_obstacle`. Should be excluded from Sprite path finding, but should act as a "sink" for fluid, meaning Holes terminate all Fluid flow.
    
###### Instance: Formations

Recall Geologics = (limestone, feldspar, granite, marble). All Assets in this (Category, Instance) have their Frames indexed across the Geologics partition.

- Obstacle Family: Formations with no walkable surfaces.
    - Assets:
        - `formation-basement`: Frame Dimensions (Single Cell): TODO
        - `formation-bed`: Frame Dimensions (Single Cell): TODO
        - `formation-boulder`: Frame Dimensions (Single Cell): TODO
        - `formation-butte`: Frame Dimensions (Single Cell): TODO
        - `formation-crag`: Frame Dimensions (Single Cell): TODO
- Elevated Family: Elevated, walkable surface with lower tier obstacle hitbox. 
    - Assets:
        - `formation-plateau`: Elevation Surface = Baseline Elevation + 2
        - `formation-ridge`: Elevation Surface = Baseline Elevation + 1

The Atlases *could* be collapsed in (Row: Formations, Columns: Geologics), but would result in lots of empty space as the Assets are vastly different sizes.

###### Instance: Parcels (Geography? Object?)

- Shovel Family: Assets that react to Shovel.
    - Assets:
        - `parcel-cave`:
        - `parcel-desert`:
        - `parcel-highland`
        - `parcel-marsh`
        - `parcel-temperate`
        - `parcel-tropic`
        - `parcel-desert`

An Asset embedded in an Environ Tile that reacts to Sprite `mine` by creating a "indent" in the Tile to create a spot for "planting" Resources. In other words, when Sprite `mines` an Environ Tile with a `shovel` Equipment, it creates a Parcel at the point of contact between `shovel` and `tile`, provided area is not already occupied with a Parcel.

This will either need to be an extension of the Environ Tile, or an Object unto itself. It's reactivity to Sprite intentions makes it ill suited for Geography, although it *does* possess a relation to Environ Tiles, making it an edge case that skirts both categories at once. Will need to further consider how to handle this and whether or not should be the subject matter of this phase or a future refactor.

Either way, probably a phase unto itself, as it requires several systems that are unrelated to the proceeedings, i.e. Resource Lifespan Executors and InteractionMechanics.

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

###### Concept: Spheroid

Perimeters are currently generated at the edge of the Tile extent, to prevent the Sprites from exiting the Board. Instead of this approach, the Engine should treat the world as a Sphere, i.e. travelling in one direction long enough eventually puts Sprites up where they started.

However, only dynamic Assets like Sprites and Crates should have this ability, i.e. Fluids should terminate the physical boundary to prevent an infinite recursion of Fluid flow wrapping the world.

##### Goals

###### Goal: Semantic, Property, and State Schema Expansion

Define `Formations` in `app.static.semantics`, generalize `GeographyProperties` to support per-formation hitboxes and probability weights, and establish `GeographyState` and `StrataState` in `app.models.state.assets.geography`.

```python
# src/app/static/semantics.py
class Formations( str, Enum ):
    MESAS  = "mesas"
    SPIRES = "spires"
    BUTTES = "buttes"

# src/app/models/state/assets/geography.py
@dataclass(slots=True)
class GeographyState(AssetState):
    position: Optional[Position] = None  # type: ignore
    season: Seasons = Seasons.SPRING.value
    hitboxes: List[Hitbox] = field(default_factory=list)  # type: ignore
    _keys: Optional[List[Tuple[str, int, int]]] = None


@dataclass(slots=True)
class ShorelineState(GeographyState):
    orientation: Directions = Directions.DOWN.value
    length: int = 0


@dataclass(slots=True)
class StrataState(GeographyState):
    formation: Formations = Formations.SPIRES.value
    delta: int = 1

```

###### Goal: Relational Indexing & Probability Weights (`StrataIndex`)

Implement `StrataIndex` in `src/app/game/logic/relations/strata.py` to compile `tile -> strata_id` associations and normalize relative formation probabilities (defaulting to `spires: 0.60`, `mesas: 0.30`, `buttes: 0.10` if not overridden on `GeographyProperties`).

```python
# src/app/game/logic/relations/strata.py
class StrataIndex(Singleton):
    """
    Relational index mapping Environ Tile IDs to Strata Asset IDs and
    normalized categorical probability distributions over Formations.
    """
    DEFAULT_WEIGHTS: Dict[str, float] = {
        Formations.SPIRES.value: 0.60,
        Formations.MESAS.value: 0.30,
        Formations.BUTTES.value: 0.10,
    }

    _tile_map: Dict[Tuple[str, Optional[str]], str]
    _fallback_map: Dict[str, str]
    _weights: Dict[str, Dict[str, float]]

    @classmethod
    def from_properties(cls, strata: Dict[str, GeographyProperties]) -> StrataIndex:
        index = cls()
        for strata_id, props in strata.items():
            season = getattr(props, "season", None)
            if season:
                index.register((props.tile, season), strata_id)
            index.register(props.tile, strata_id)

            raw_weights = getattr(props, "probabilities", None) or cls.DEFAULT_WEIGHTS
            total = sum(raw_weights.values()) or 1.0
            index._weights[strata_id] = {
                k: v / total for k, v in raw_weights.items()
            }
        return index

    def resolve(self, tile_id: str, season: Optional[str] = None) -> Optional[str]:
        if season is not None and (tile_id, season) in self._tile_map:
            return self._tile_map[(tile_id, season)]
        return self._fallback_map.get(tile_id)

    def sample_formation(self, strata_id: str, u: float) -> str:
        """
        Inverse-transform sampling over (spires, mesas, buttes) given uniform u in [0, 1).
        """
        dist = self._weights.get(strata_id, self.DEFAULT_WEIGHTS)
        cumulative = 0.0
        for formation, prob in dist.items():
            cumulative += prob
            if u < cumulative:
                return formation
        return Formations.SPIRES.value

```

###### Goal: ECS Frame & Multi-Tier Hitbox Components (`FormationFrame` & `FormationHitbox`)

Implement `FormationFrame` in `src/app/assets/frames/geography.py` to index the $3 \times 4$ `(Formation, Season)` atlas, and `FormationHitbox` in `src/app/assets/hitboxes/geography.py` to project multi-tier collision and surface geometry across elevations $E$ and $E + 1$.

```python
# src/app/assets/frames/geography.py
class FormationFrame(Frame):
    """
    Indexes 3 geological formation rows (mesas, spires, buttes) across 4 calendar
    season columns.
    """
    FORMATION_ROWS = {
        Formations.MESAS.value: 0,
        Formations.SPIRES.value: 1,
        Formations.BUTTES.value: 2,
    }

    def index(self, id: str, properties: GeographyProperties) -> Dict[str, Tuple[int, int, int, int]]:
        w = properties.dimensions.w
        l = properties.dimensions.l
        crops: Dict[str, Tuple[int, int, int, int]] = {}

        for col, season in enumerate(Seasons):
            base_x = col * w
            for formation, row in self.FORMATION_ROWS.items():
                base_y = row * l
                key = settings.SEPARATOR.join([id, season.value, formation])
                crops[key] = (base_x, base_y, w, l)

        return crops

    def keys(self, id: str, state: StrataState) -> List[Tuple[str, int, int]]:
        if state._keys is not None:
            return state._keys
        key = settings.SEPARATOR.join([id, state.season, state.formation])
        state._keys = [(key, 0, 0)]
        return state._keys

```

```python
# src/app/assets/hitboxes/geography.py
class FormationHitbox(HitboxSchema):
    """
    Resolves elevation participation and tier-specific collision footprints
    for mesas, spires, and buttes.
    """
    def elevations(self, properties: GeographyProperties, state: StrataState) -> List[int]:
        base_e = max(0, state.elevation or 0)
        if state.formation in (Formations.MESAS.value, Formations.BUTTES.value):
            return [base_e, base_e + state.delta]
        return [base_e]

    def get(
        self,
        properties: GeographyProperties,
        state: StrataState,
        elevation: int,
        frame: Optional[Frame] = None,
    ) -> List[Hitbox]:
        base_e = max(0, state.elevation or 0)
        w = properties.dimensions.w
        l = properties.dimensions.l
        t = properties.thickness

        # Tier E + 1: Walkable surface footprint for mesas and buttes
        if elevation == base_e + state.delta:
            if state.formation in (Formations.MESAS.value, Formations.BUTTES.value):
                return [Hitbox(Position(0, 0), Dimensions(w, l))]
            return []

        if elevation != base_e:
            return []

        # Tier E: Base collision footprints
        if isinstance(properties.hitboxes, dict) and state.formation in properties.hitboxes:
            return properties.hitboxes[state.formation]

        if state.formation in (Formations.SPIRES.value, Formations.MESAS.value):
            return state.hitboxes or [Hitbox(Position(0, 0), Dimensions(w, l))]

        # Buttes at Tier E: 3-sided obstruction (UP, LEFT, RIGHT), open on DOWN for incline entry
        if state.formation == Formations.BUTTES.value:
            return state.hitboxes or [
                Hitbox(Position(0, 0), Dimensions(w, t)),          # North wall
                Hitbox(Position(0, 0), Dimensions(t, l)),          # West wall
                Hitbox(Position(w - t, 0), Dimensions(t, l)),      # East wall
            ]

        return []

```

###### Goal: Faultline Extraction & Probabilistic Generation in `Cartographer`

Extend `Cartographer` to extract interior faultlines between `Environ` tiles, evaluate the spatial probability distribution localized around faultline segments, and synthesize non-overlapping `Strata` instances.

1. **Faultline Detection (`_collect_faultlines`)**:
* Query all `AssetInstances.ENVIRON` tiles on `layer`.
* Convert each tile deployment into its world AABB $(x_1, y_1, x_2, y_2, \text{id})$.
* Extract shared interior edges where an edge of tile $A$ overlaps or abuts an edge of tile $B$ within the layer bounds (excluding the outer map perimeter).


2. **Spatial Probability Evaluation & Sampling (`generate_strata`)**:
* Partition the layer into candidate cells of size `(w, l)` matching the target `Strata` dimensions (or step grid `STEP_SIZE`).
* For each candidate coordinate $\mathbf{x} = (x, y)$, compute minimum squared distance $d_k^2(\mathbf{x})$ to all faultline segments $\mathbf{s}_k$.
* Evaluate faultline probability $\mathcal{P}(\mathbf{x}) = 1 - \prod_k \left(1 - p_0 \exp(-d_k(\mathbf{x}) / \sigma_{\text{strata}})\right)$.
* If uniform sample $u_1 < \mathcal{P}(\mathbf{x})$ and `_detect_flank_occlusions(x, y, w, l, layer, board)` is `False` (and coordinate does not overlap existing `Strata` or `Fluid` emitters):
* Resolve `tile = board.tile(layer, Position(x + w // 2, y + l // 2))` and `strata_id = strata_index.resolve(tile.id, season)`.
* Sample `formation = strata_index.sample_formation(strata_id, u_2)`.
* Spawn via `board.cradle.spawn_strata(...)`.





###### Goal: Perimeter & Elevation Physics Integration

Update `Perimeter.extract` (`src/app/services/generators/game/perimeter.py`) so `Strata` participate in both Tier $0$ static architecture hulls and Tier $E + 1$ elevated platform contours:

```python
# src/app/services/generators/game/perimeter.py
# Inside Perimeter.extract:
# 2. Map Elevated Substrates (Platform decks, Stair inclines, and Strata mesas/buttes at E > base_e)
if elevation is not None and elevation > 0:
    strata_list = board.instances(AssetInstances.STRATA.value, layer)
    for strata in strata_list:
        base_e = strata.elevation
        if elevation > base_e and elevation in strata.hitbox.elevations(strata.properties, strata.state):
            x1 = int(strata.state.position.x)
            y1 = int(strata.state.position.y)
            rects.append((x1, y1, x1 + strata.dimensions.w, y1 + strata.dimensions.l))

```

In `CollisionMechanics._traverse_stairs`, include `strata` where `state.formation == Formations.BUTTES.value`:

* Entering through the open `DOWN` face with upward velocity ($v_y < 0$) transitions `asset.state.elevation += strata.state.delta`.
* Exiting through the `DOWN` face from $E + 1$ with downward velocity ($v_y > 0$) transitions `asset.state.elevation -= strata.state.delta`.

##### Tasks

**1. Task: Semantics, Models, and Schema Registration**

*Objective*: Induct `Strata` and `Formations` into the application's semantic enumerations, Pydantic validation schemas, and property/state dataclasses.

* [] Subtask: Add `STRATA = "strata"` to `AssetInstances` and `Relations` in `src/app/static/semantics.py`.
* [] Subtask: Add `Formations(Enum)` (`MESAS = "mesas"`, `SPIRES = "spires"`, `BUTTES = "buttes"`) and `FORMATION = "formation"` to `FrameTypes` and `HitboxTypes` in `src/app/static/semantics.py`.
* [] Subtask: Refactor `src/app/models/state/assets/geography.py` to define base `GeographyState(AssetState)`, `ShorelineState(GeographyState)`, and `StrataState(GeographyState)` with `formation: Formations` and `delta: int = 1`.
* [] Subtask: Update `GeographyProperties` in `src/app/models/properties/assets.py` to default `mass: int = 0` for `Strata` (or configure `mass: 0` in YAML), support `hitboxes: Optional[Union[Dict[str, List[Hitbox]], List[Hitbox]]]`, and add `probabilities: Optional[Dict[str, float]] = None`.
* [] Subtask: Register `strata` on `GeographyPropertiesSchema` and `GeographyStateSchema` in `src/app/models/properties/__init__.py` and `src/app/models/state/__init__.py`.

**2. Task: Relational Index, Recipes, and Asset Configuration**

*Objective*: Implement `StrataIndex` for tile-to-strata resolution and relative formation probability sampling, and configure `Strata` recipes and property files.

* [] Subtask: Create `src/app/game/logic/relations/strata.py` implementing `StrataIndex` (`from_properties`, `resolve`, `sample_formation`) and export it in `src/app/game/logic/relations/__init__.py`.
* [] Subtask: Add `geography.strata` recipe (`frame: formation`, `animation: none`, `hitbox: formation`) to `src/data/config/recipes/main.yaml`.
* [] Subtask: Map `strata` to `Substrates.STANDARD (0)` in `src/data/config/materials/main.yaml` and `MaterialIndex`.
* [] Subtask: Configure baseline `Strata` asset properties (`mass: 0`, `tile`, `dimensions`, `thickness`, `probabilities`) in `src/assets/geography/main.yaml`.

**3. Task: ECS Frame, Hitbox, and Cradle Instantiation**

*Objective*: Implement the `FormationFrame` and `FormationHitbox` strategies and wire `Cradle` to spawn `Strata` instances.

* [] Subtask: Implement `FormationFrame` in `src/app/assets/frames/geography.py` to index `(Formation, Season)` crops and cache frame keys on `state._keys`.
* [] Subtask: Implement `FormationHitbox` in `src/app/assets/hitboxes/geography.py` to emit `[E, E + 1]` elevations for `mesas`/`buttes`, `[E]` for `spires`, and formation-specific collision hitboxes per tier.
* [] Subtask: Register `FormationFrame` and `FormationHitbox` in `AssetFactory` component lookup tables.
* [] Subtask: Add `strata` to `SpawnableGroup` (`src/app/models/groups.py`) and implement `Cradle.spawn_strata` in `src/app/services/generators/game/cradle.py`.

**4. Task: Faultline Extraction and Probabilistic Synthesis in `Cartographer**`

*Objective*: Expand `Cartographer` (and `libs.core.math.geometry` if needed) to detect `Environ` tile faultlines, compute localized faultline probability fields, and synthesize `Strata` formations.

* [] Subtask: Implement `Cartographer._collect_faultlines(layer, board)` to extract shared interior boundary segments between adjacent `Environ` tiles.
* [] Subtask: Implement faultline distance and screened probability evaluation $\mathcal{P}(\mathbf{x})$ in `Cartographer` (using segment distance math).
* [] Subtask: Implement `Cartographer.generate_strata(layer, board, strata_index, seed=None)` to sample non-occluded coordinates, resolve `StrataIndex` formations (`P(spires) > P(mesas) > P(buttes)`), and spawn `Strata` via `Cradle`.
* [] Subtask: Implement `Cartographer.purge_strata(layer, board)` for clean layer disposal.

**5. Task: Board, Perimeter, Physics, and Hydration Integration**

*Objective*: Connect spawned `Strata` to `Board` spatial queries, `Perimeter` contour generation, `CollisionMechanics` incline transitions, `SeasonMechanics`, and `Migrator` hydration.

* [] Subtask: Add `board.strata(layer=None)` and include `geography.strata` ($m = 0$) in `board.weights(layer, elevation)` and `board.obstacles(layer, elevation)`.
* [] Subtask: Update `Perimeter.extract` in `src/app/services/generators/game/perimeter.py` to include `mesas` and `buttes` at $E + 1$ in elevated deck contours and `Strata` at $E$ in static obstacle hulls.
* [] Subtask: Update `CollisionMechanics._traverse_stairs` and `MotionMechanics` surface support checks to handle `buttes` southern incline transitions ($\Delta E = \pm 1$) and `mesas`/`buttes` $E + 1$ surface walking.
* [] Subtask: Update `SeasonMechanics` to synchronize `state.season` and clear `state._keys` on active `Strata` upon `SeasonEvent`.
* [] Subtask: Wire `Cartographer.generate_strata` into `Migrator` Phase 2 hydration strictly after `Tiles` ingestion and prior to `Perimeter.generate` and `FluidMechanics`.

**6. Task: Test Fixture & Unit Test Suite Induction**

*Objective*: Induct `StrataIndex` and procedural `Strata` generation into `tests/unit/fixtures` and verify faultline synthesis, formation probabilities, and multi-tier hitboxes.

* [] Subtask: Add `mock_strata_index` and update `mock_relations`, `mock_spawnables`, and `mock_board` in `tests/unit/fixtures/structures.py` and `tests/unit/fixtures/components.py`.
* [] Subtask: Add a secondary `Environ` tile region (`highland`) to `src/data/state/world-testbed/tiles/tiles.yaml` so `world-testbed` naturally forms an interior faultline with `temperate`.
* [] Subtask: Add unit tests in `tests/unit/app/services/generators/game/test_cartographer.py` verifying faultline extraction, probability localization around faultlines, empirical formation ordering (`spires > mesas > buttes`), and `FormationHitbox` elevation resolution.