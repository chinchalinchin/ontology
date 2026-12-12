# Ontology Docs: Assets

This document serves to specify the Asset architecture and provide key definitions for [Application](./00-overview.md#application) terminology.

!!! note "Definition"
    An Asset is an image file.

!!! note "Liberated Pixel Cup"
    [LPC](https://lpc.opengameart.org/) Assets are bundled with the [Application](./00-overview.md#application) by default.

## Assets: Overview 

The Asset directory (and all subdirectories) contains Asset Image Files (`*.png`) and Asset Property indices (`*.yaml`). The [initialization and hydration phases](./12-architecture.md#specification-initialization) of the [Application](./00-overview.md#application) read in these files recursively. 

The Property indices are used to index each Asset file into the [Registry](./00-overview.md#library-registry). Each image file that appears in the Asset directories must be configured in a YAML file to get indexed and injected into the [Application](./00-overview.md#application). The Property indices in the `*.yaml` files must conform to the [Asset Property schema](./appendices/01-schemas.md#model-properties) of the respective Asset Category it is indexing. 

!!! important "Schema Merge"
    All `*.yaml` files in the Asset directories are merged into a single schema, so every key must be unique. If two image files have the same name, one of them will be overwritten during [Registry indexing](./00-overview.md#library-registry).

### Overview: Concepts

#### Concept: Identity

**IDs & Names**

IDs are used to map Asset Files to images loaded into the [Registry](./00-overview.md#library-registry), to ensure each Asset is only loaded into the memory once, no matter how many times it is rendered on [Screen](./00-overview.md#component-screen). In other words, IDs uniquely identify a physical Asset File, but not rendered entities.

Names are used to uniquely identify a specific Instance of the Asset file. A single Asset ID may have multiple Names. A Name corresponds to a particular deployment of an Asset onto the [Board](./00-overview.md#component-board). 

In short, a Name identifies an Asset's deployment. A ID is what binds a deployed Asset to its image file.

#### Concept: Mutability

**Properties & State**

*Properties* are static and never changed by [Mechanics](./05-mechanics.md). Properties determine the immutable characteristics of Assets, e.g. their Dimensions and Hitboxes. They are loaded side-by-side with the Asset files in the `/src/assets/**` directory. All Assets have, at bare minumum, a Dimension property, specifying the width and length of their image file, and a Priority property, that specifies the [statically configured sort key](./12-architecture.md#rendering-sort) for their relative rendering order. Dimension is a Cartesian coordinate (tuple), whereas Priority is an integer.

*State* is dynamic and can be changed by [Mechanics](./05-mechanics.md). State determines the mutable characteristics of an Asset, e.g. the current Position of an Asset, the current Animation, etc. All Assets have: *Position* State, given as a Cartesian coordinate (tuple); a Layer, given as a categorical variable; an Elevation, representing their Z-axis, given as an integer; an Anchor, used to augment the [perspective-based render sorting](./12-architecture.md#rendering-sort), given as an integer.

!!! @TODO(08-04)
    Mutators are polymorphic. Because of this, they have attributes that are not utilized by every Asset that is instantiated. They are one of the core ambiguities in the entire Asset model. They are mainly utilized by Sprites to signal their States have internally reached certain conditions, e.g. `vision` is triggered when the Sprite is in sight of its Goal. 

    They also contain general Asset fields, like `submerged`, that is triggered when an Asset is immersed in a Fluid stream. 

    Mutators likely need to be another component, like Frame or Animation, that is injected into the Asset. Then different implementations of Mutators need to be registered to each Asset. 

In addition, all Assets have a `mutators` attribute that is used to augment the core behavior of the Asset during [Screen rendering](./00-overview.md#component-screen) and [Mechanics evaluation](./05-mechanics.md).

**Model: Mutators**

* `parameters`: 
    * `action: bool`: Radius of interaction.
    * `vision: bool`: Radius of perception.
* `triggers`: 
    * `animated: bool`: Flag governing animation progression.
    * `dead: bool`: Flag indicating death.
    * `submerged: bool`: Flag governing aquatic Frame modulation.

**Base Model: AssetProperties**

* `dimensions: Dimensions`: Asset Frame dimensions.
* `priority: int`: Static ordinal render sort key. 

All Asset Properties inherit fields from this model.

**Base Model: AssetState**

* `layer: str`: Board Layer key.
* `elevation: int`: The Z-axis of the Asset.
* `anchor: int`: Offset for ground perspective render sort-key.
* `mutators: Mutators`: General behavioral flags for rendering and logic.

All Asset States inherit fields from this model.

#### Concept: Animacy

**Frames & Animations**

* **Frame (`index` and `keys`)**: A Frame binds an Asset's raw image file to a discrete *Frame space*. `Frame.index(id, properties)` uses Asset Properties to partition the image file into named crop regions in the [Registry](./00-overview.md#library-registry). `Frame.keys(id, state)` is the inverse projection at runtime: it maps the Asset's current Asset State directly to the active crop key(s) in that Frame space.
* **Animation (`animate`)**: An Animation exists **if and only if** a non-instantaneous, time-stepped transition across Frame space must be mediated by Asset Properties:
  * In [Effects](#category-effects), temporal progression is governed by `frequency` (`delay`, `amount`, `cooldown`, `persist`).
  * In [Sheets](#category-sheets), temporal progression is governed by `actions` (`count`, `delay`).

Frame Space is a representation of the different dispositions assumed by Asset Categories; Frames in a Sprite Sheet represent Actions, Frames in a Resource represent Lifespan Stages, Frames in an Effect represent Periodicity, etc. These differences are manifested in the atlasing strategy used by Asset Frame. This atlased space is described by the particular configuration of an Asset's Properties, and furthermore, to exist on the [Board](./00-overview.md#component-board), an Asset must have a strategy for associating its State with a particular Frame described by its Properties.

An *Animation* represents a strategy for navigating the Frame space over time. Animations project the internal State changes in an Asset onto a particular trajectory through its Frame space. When an Asset implements an Animation, this is accompanied by its State possessing an `animation` State field. The purpose of this field is to mutate over time and thus describe the trajectory of the Asset through its Frame space.

$$
\text{Frame.index}: \text{Properties} \to \text{Atlas}
$$

$$
\text{Frame.keys}: \text{State} \to \text{Keys}
$$

$$
\text{Animation.animate}: \text{State} \times \text{Properties} \to \text{State}
$$

If an Asset's visual representation changes instantaneously as a direct function of its domain State without temporal mediation by Properties (e.g., `switch` on [Gates](#object-gates) and [Plates](#object-plates), `stage` on [Resources](#category-resources), `status` on [Buttons](./06-widgets.md#buttons), or `reading / unit` on [Meters](./06-widgets.md#meters)), the Asset **does not** implement an Animation or carry an `animation` State. Its Frame implementation projects the domain State directly.

**Model: AnimationState**

* `action`: Action key of Animation.
* `direction`: Direction key of Animation.
* `frame`: Frame index of Animation.
* `tick`: Engine tick accumulator. Used to control the speed of the Animation.

#### Concept: Physicality

Many Asset Categories have a Mass Property. Only Assets with Mass can participate in collisions and other kinematic events. In other words, an Asset's Mass determines its behavior within the physics of the [Application](./00-overview.md#application).
 
* $m > 0$: **Dynamic Body**. Participates in momentum calculations.
* $m = 0$: **Static Body**. Treated as having infinite mass ($m \to \infty$) in physical models. Its Velocity is unaffected by collisions, but its immobility forces dynamic Assets to resolve overlap.
* $m = -1$: **Sensor**. [The Engine](./00-overview.md#component-engine) detects the collisions for logical conditions, but ignores it entirely during collision resolution.

See [SpatialMechanics](./05-mechanics.md#mechanics-spatial) for more information.

#### Concept: Appearance

**Rendering**

[Rendering](./12-architecture.md#rendering-sort) evaluates spatial geometry using the Painter's Algorithm. The sort is based on elevation, intra-elevation substrate plane, ground perspective, and coplanar priority, known respectively as Elevation, Substrate, Perspective and Priority,

$$
\text{sort_key}(A) = \Big(A.\text{elevation},\; A.\text{substrate},\; \text{ground}(A),\; A.\text{properties.priority}\Big)
$$

1. **Primary Key (`A.elevation` $\in \mathbb{Z}_{\ge 0}$)**: Discrete topological tier (`0`, `1`, `2`, ...).
2. **Secondary Key (`A.substrate` $\in \mathbb{Z}_{\le 0}$)**: Intra-elevation rendering plane within macro-elevation $E$.
3. **Tertiary Key (`ground(A)` $\in \mathbb{Z}$)**: Continuous geometric perspective: $\text{ground(A)} = \text{int}(A.\text{state.position.y} + A.\text{dimensions.l} + A.\text{state.anchor})$.
4. **Quaternary Key (`A.properties.priority` $\in \mathbb{Z}$)**: Coplanar tie-breaker declared on Asset Properties.

See [Rendering documentation](./12-architecture.md#rendering-sort) for more information.

**Substrates**

Certain Assets have a dedicated Substrate to preserve the fidelity of their [rendering order](./12-architecture.md#rendering-sort). These values are hydrated onto the Asset directly via the [MaterialIndex](./appendices/01-schemas.md#configuration-materials) during [hydration](./12-architecture.md#phase-2-hydration).

--8<-- "static/md/asset-substrates.md"

Because `substrate` is an independent secondary component of the rendering sort key `(elevation, substrate, ground, priority)`, Assets rendered on negative intra-elevation substrates (such as [Bridges](#craft-bridges) on `substrate = -1` or [Shorelines](#category-geography) on `substrate = -2`) retain their true topological `elevation` ($E \ge 0$) for spatial queries and collision partitioning.

#### Concept: Materiality

Many Assets have their Frame space defined over a Material partition. Material affects the color palette of an Asset and has other consequences in the [Economy](./11-emergence.md#economy).

The *Material Space* is further subdivded into non-overlapping Genera,

--8<-- "static/md/material-genera.md"

Each Genera refers to a range of Material Values. An Asset with the modality of Material declares a Genera in its Properties and then binds to a Material Value in its State. In other words, if an Asset indexes its Frame space over Material through its Properties, then its Asset State must specify which Material it should instantiate when deployed.

Chromatics, being a discrete shade of color, requires a Host Material, to accept its payload. 

See [Material documentation](./03-compositions.md#material) for more information.

**Model: Material**

* `genus: MaterialGenera`: Partition of Material Space.
* `host: Optional[Union[Ceramics, Organics]]`: Host Material for Chromatic Genera.

### Overview: Hierarchy

While Assets are instantiated by injecting a common root class with component behaviors (see [next section](#asset-architecture)), the Assets which result from the Entity-Component-System (ECS) injection still conform to a strict hierarchy of Categories and Instances. The Property and State [schemas](./appendices/01-schemas.md) encode Asset Categories and Instances into their top-level keys.

!!! note "Abstraction"
    The Asset Hierarchy can be thought of as a data abstraction governing the Asset schemas, which in turn drive the ECS instantiation. 

!!! note "Metaphysics"
    An analogy may be drawn from the Asset Hierarchy to Edward Zalta's Metaphysics: Properties *encode* an Asset, State *exemplifies* an Asset. 

```mermaid
--8<-- "static/mmd/asset-hierarchy.mmd"
```

#### Hierarchy: Category

Asset *Categories* form the top layer of the hierarchy. Each Asset Category is defined by its static Properties; an Asset's Category determines what type of Properties it will parse from the Property files and inject into its deployment. 

Each Category is differentiated by its purpose and place in the semantics of the Engine.

* Tiles: Environmental. These Assets form the background of the [Board](./00-overview.md#component-board). Their collective State is used to manage the background processes that occur each [Engine Loop](./00-overview.md#component-engine).
* Object: Functional. These Assets perform functions and alter their States when acted upon by an outside force. In other words, Objects receive *input* and produce *output*.
* Effects: Periodic. These Assets undergo continuous changes in their State according to fundamental Frequencies.
* Geography: Procedural. These Assets are generated via physical principles embodied by the [World Mechanics](./05-mechanics.md#mechanics-world).
* Resources: Biological. These Assets undergo Lifecycles and have reactive States that change as the result of the environment.
* Crafts: Structural. These Assets provide the foundation and topology of the [Board](./00-overview.md#component-board).
* Sheets: Intentional. These Assets perform Actions and engage Intentionally with the [Board](./00-overview.md#component-board).
* Widgets: Logical. These Assets display metadata about the world to the User.

--8<-- "static/md/asset-categories.md"

#### Hierarchy: Instance

Each Category has Instances. Asset *Instances* form the bottom of the Asset Hierarchy. Each Asset Instance is defined by its dynamic nature; an Asset's Instance determines what type of State it will parse from the State files and inject into its deployment. 

Each Instance is differentiated by its State, HitboxSchema, Frame and Animation.

--8<-- "static/md/asset-instances.md"

#### Hierarchy: Taxonomy

An Asset's order in the Asset Hierarchy is encoded into its Taxonomy. These attributes exist on every Asset instantiated within the game. A Taxonomy is neither a State, a Configuration or a Property. Taxonomy represents the full, unambiguous identity of a deployed Asset,

* `id: str`: Uniquely identifies the Asset file. It must match a file found in the `src/assets/**` directory.
* `name: str`: Uniquely identifies the physical deployment of the Asset. Every Asset Instance deployed onto a Board has a unique `name`.
* `category: str`: Determines what Property model is employed by the Asset. The Category must be configured by a `src/assets/<category>/**/*.yaml` Property index file.
* `instance: str`: Determines what State model is employed by the Asset. An Asset's State is hydrated from the `data/state/<board>/**/*.yaml` directory.

(Category, Instance) collectively map to the components (Frame, Animation, Hitbox, Properties, State) injected into an Asset class during the [Application initialization](./12-architecture.md#specification-initialization). More specifically, Category maps to properties ($\text{category} \to \text{properties}$), and Instance maps the remaining components ($\text{instance} \to (\text{frame}, \text{animation}, text{hitbox}, \text{state})$).

The State and Property model of an Asset can be calculated (and *is* calculated in this way, during [Application Initialization](./12-architecture.md#specification-initialization) via Pydantic) from its (Category, Instance)-node, but (Animation, Frame, Hitbox) are independent of the node in the Asset Hierarchy. These components must be specified through a [Recipe](./appendices/01-schemas.md#configuration-recipes).

### Overview: Architecture

Every rendered entity in the [Application](./00-overview.md#application) is an instance of the unified Asset class. The distinction between a [Tile](#category-tiles), an [Object](#category-objects), or a [Sheet](#category-sheets) is determined entirely by the data models and components injected into them. Behaviors are decoupled from Assets and managed entirely by *Mechanic* classes that iterate over the [Board's](./00-overview.md#component-board) Assets. See [Mechanics documentation](./05-mechanics.md) for more information.

The formula for an Asset, i.e. the list of components which go into a particular Asset Instance, is specified in its [Recipe Configuration File](./appendices/01-schemas.md#configuration-recipes). The components of each Assets are enumerated below,

1. **Model: Properties** A model defining immutable data.
2. **Model: State** A model defining mutable data.
3. **Behavior: Animation** Stateless strategy injected into the Asset.
    * `animate(state, properties)`: Interface for applying Animation logic to the Asset State.
4. **Behavior: Frame:** A static schema calculation used by the Registry to determine the correct Asset Frame keys. 
    * `index(id: str, properties: AssetProperties) -> Dict[str, Tuple[int, int, int, int]]`: Interface for indexing Asset Frames in Registry.
    * `keys(id: str, state: AssetState) -> List[Tuple[str, int, int]]`: Interface for retrieving Asset Frame keys from the Registry.
    * `eras(id: str, calendar: CalendarState) -> List[Tuple[str, int, int]]`: Interface for Assets whose Frame key depends on an external State, i.e. an [Environ Tile](#tile-environ) depending on the [Board Season](./09-ecology.md#principle-seasonality).
    * `channels(id: str, state: AssetState, properties: AssetProperties) -> List[Tuple]`: Interface for rendering Frame channels.
5. **Behavior: Hitbox:** Stateless strategy for resolving Asset Hitboxes from the Asset's internal data structure.
    * `elevations(properties: AssetProperties, state: AssetState) -> List[int]`: Interface for the Elevation in which the Asset Hitboxes participate.
    * `get(properties: AssetProperties, state: AssetState, elevation: int) -> List[Hitbox]`: Interface for active Hitboxes at the requested Elevation.

!!! note "Stacks and Offsets"
    An Asset can be a single logical entity composed of multiple superimposed rendered textures, i.e. [Sheets](#category-sheets), therefore a Frame component returns a `List[(str, int, int)]` rather than a single `str`. The tuple `(int, int)` controls how much the Frame is offset from its origin (mainly used in [Expressions](#expressions) to pin a [Cursor Expressions](#cursors) to the relative Position of a Sprite).

## Assets: Categories

### Category: Tiles

* Property File: `/src/assets/tiles/**/*.yaml`

Tiles are static Assets that form the environmental foundation of the game. 

**Behavior: Multliplication**

When a Tile is drawn, it is rendered as a `multiple` of the unit Tile, usings the Dimensions configured in the Asset directory to expand the multiplied area.

**Behavior: Friction**

Tiles have coefficients of friction. These coefficient are used by [MotionMechanics](./05-mechanics.md#mechanics-spatial) to determine the rate of Velocity decay for Frictive Assets traversing their area.

**Properties: TileProperties(AssetProperties)**

* `friction: float`
* `periods: int`

**Animation: None**

N/A

**Hitbox: StaticHitbox**

* `get(properties, state, frame): returns properties.hitboxes`

**State: MultiplerState(AssetState)**

* `multiple: Multiple`

#### Tile: Environ

A Environ Tile represents the environment. They participate in climatic events and macro-level state changes in the [Ecology](./09-ecology.md).

**Behavior: Rendering**

Tiles have the lowest terrain Substrate; They are always rendered underneath the other Assets in the Hierarchy.

Moreover, they are not included in the core [rendering loop](./12-architecture.md#rendering-sort); Instead, they are prerendered once and drawn from cache. See [Rendering documentation](./12-architecture.md#specification-graphics) for more information.

**Behavior: Seasonality**

Environ Tiles undergo Frame changes based on the accumulation of time on the [Board](./00-overview.md#component-board). In other words, Environ Tiles have the unique property of having their Frame depend on an external State, rather than internal State. All rendering of Environ Tiles occurs through the `Frame.eras()` interface to account for this external dependency.

For this reason, Environ Tiles leverage a SeasonalFrame and event-driven reconstruction triggered as the [Board](./00-overview.md#component-board) undergoes Seasons. See [Ecology documentation](./09-ecology.md) for more information.

[Board Time](./09-ecology.md#principle-seasonality) is divided into 4 Seasons, where each Season has 3 Cycles and each Cycle has 3 Periods. The `periods` property of Tile determines how many Frames a Tile has per Board Cycle. For example, if `periods = 1`, then the Environ displays the same Frame for the entirety of a Cycle. 
 
**Semantics: Seasons**

* `spring`, `summer`, `autumn`, `winter`

**Atlas: (Row: Season, Column: (Cycle, Period))**

* columns: `^(?:onset|peak|decline)-[0-3]$`
* rows: `^(?:spring|summer|autumn|winter)`

#### Tile: Canopy

Canopy Tiles are hardcoded to always render on on top of all of other Assets, regardless of their `elevation` or `priority`. 

!!! important "Widget Exception"
    The *single* exception to this rule is Widgets. Canopy Tiles are a [World](./05-mechanics.md#mechanics-world) Asset, and thus their render order is superseded by Widgets.

**Frame: SingleFrame**

* `keys(id, state): returns [ (id, 0, 0) ]`
* `index(id, properties): returns { id: (0, 0, properties.dimension.w, properties.dimensions.l) }`

### Category: Objects

* Property File: `/src/assets/objects/**/*.yaml`

Objects are Assets that encapsulate interaction and reaction. Objects participate in [CollisionMechanics](./05-mechanics.md#spatial-mechanic-collisionmechanics) and may undergo instantaneous changes of their state due to environmental factors. However, Objects do not implement an Animation; All changes of an Object's Frame are handled through the mutation of State attributes. 

**Field: Count**

Objects have different States. `count` enumerates the number of possible States into which an Object may enter.

* *Unary Objects (`count = 1`)*: Crates, Doors, Signs 
* *Binary Objects (`count = 2`)*: Chests, Gates, Plates

**Atlas: (row: Count, column: Materials)**

* columns: `^(?:ceramics|chromatics|geologics|metallics|organics)`
* row: `^[0-9]`

**Properties: ObjectProperties(AssetProperties)**

* `hitboxes: List[Hitbox]` 
* `count: int = 1`
* `mass: int`
* `materials: Materials`

**State: ObjectState(AssetState)**

* `position: Position`
* `material: Union[Ceramics, Chromatics, Geologics, Metallics, Organics]` 

All Objects extend this base Model.

**Frame: ObjectFrame**

* `index(id, properties): returns { "{id}-{i}": (i * properties.dimension.w, 0, properties.dimensions.w, properties.dimension.l )} for i in enumerate(properties.materials)`
* `keys(id, state): returns "{id}-{state.material}"`

**Animation: None**

N/A

#### Object: Chests

*Chests* are Objects with a binary State whose Frame can be changed by the Player or Sprite entering the `interact` [Intention](./04-intentions.md) while in the immediate proximity of the Chest. When `switch == true`, the Chest is *on* (open). When `switch == false`, the Chest is *off* (closed).

A Chest is *reusable* through the `interact` [Intention](./04-intentions.md), meaning [Inventory](./02-sprites.md#inventory) can be taken out of and also placed into a Chest. The `content` state field manages the current contents of the Chest through a list of Inventory keys.

When interacting with a Chest, the [Player](./02-sprites.md#player) is shown the [Chest Menu](./06-widgets.md#menu-data), allowing them to exchange the contents of their Inventory with the contents of the Chest. A Sprite may also enter into an `interact` Intention with a Chest through its [Intention Transition Matrix](./04-intentions.md#transition-matrix). This interaction is managed through a dedicated Sprite [Mechanic](05-mechanics.md)

**State: ContainerState**

* `switch: bool`
* `content: List[str]`

**Hitbox: StaticHitbox**

* `get(properties, state, elevation, frame): returns properties.hitboxes`

**Frame: BinaryFrame**

* `index(id, properties): returns { "{id}-{i}-{j}": (j * properties.dimension.w, i * properties.dimensions.l, properties.dimensions.w, properties.dimension.l )} for i,j in product(properties.count, properties.material)`
* `keys(id, state): returns "{id}-{state.material}-{Switches.ON}" if state.switch else {id}-{state.material}-{Switches.OFF}"`

#### Object: Crates

Crates are Objects who State can be altered by collisions. When acted upon by an external force, momentum is transferred to the Crate and it acquires velocity. See [CollisionMechanics](./05-mechanics.md#spatial-mechanic-collisionmechanics) for more information on game physics.

**State: MotiveState**

* `velocity: Velocity`

**Hitbox: StaticHitbox**

* `get(properties, state, elevation, frame): returns properties.hitboxes`

#### Object: Doors

Doors are Objects that alter a Sprite's `layer`. When a Sprite interacts (`state.intention = 'interact'`) with the hitbox of a Door, the `sprite.state.layer` is changed to the `door.state.outlayer` and `sprite.state.position` is changed to the `door.state.out` Position.

**Behavior: Projection**

During hydration, each Door automatically projects a reciprocal shadow footprint onto its `state.outlayer` at `state.out`, rendered on a dedicated Substrate (`substrate = -1`) with a Frame Channel used to filter its appearance.

**State: DoorState**

* `outlayer: str`
* `out: Position`
* `projection: LayerProjection`

**Hitbox: LayeredHitbox**

- `elevations(properties, state): returns [max(0, state.elevation or 0)]`
* `get(properties, state, elevation, frame): returns properties.hitboxes[state.layer] if LayerProjection.IN.value else properties.hitboxes[state.outlayer]`

#### Object: Gates

Gates are Objects with a binary state linked to Plates. When a Gate is on (open), it does not have hitboxes and dynamic Assets can pass freely through its area. When a Gate is off (closed), its hitboxes prevent dynamic Assets from passing through its area.

Gates do not switch their states of their own accord. A Plate automatically updates the `state.switched` of its linked Gate, so when the Plate is on, the Gate is on, and when the Plate is off, the Gate is off.

**Semantics: Switches**

* `on`: The Gate is open.
* `off`: The Gate is closed.

**State: SwitchState**

* `link: str`
* `switch: bool`

**Hitbox: SwitchHitbox**

* `get(properties, state, elevation, frame): returns [] if state.switch else properties.hitboxes`

**Frame: BinaryFrame**

* `index(id, properties): returns { "{id}-{i}-{j}": (j * properties.dimension.w, i * properties.dimensions.l, properties.dimensions.w, properties.dimension.l )} for i,j in product(properties.count, properties.material)`
* `keys(id, state): returns "{id}-{state.material}-{Switches.ON.value}" if state.switch else {id}-{state.material}-{Switches.OFF.value}"`

#### Object: Obstacles

!!! @TODO(11)
    Obstacles need moved to Geography and inducted into procedural generation. This entire section is subject to radical change post Phase 11.
    
Obstacles are immutable, inanimate Objects. They are meant to encapsulate natural obstructions such as rocks, outcroppings and other barriers.

**Frame: SingleFrame**

* `keys(id, state): returns [ (id, 0, 0) ]`
* `index(id, properties): returns { id: (0, 0, properties.dimensions.w, properties.dimensions.l) }`

**Hitbox: StaticHitbox**

* `get(properties, state, elevation, frame): returns properties.hitboxes`

#### Object: Plates

Plates are Objects with a binary state. Furthermore, that state can be instantaneously altered by collision, e.g. when a Sprite enters its hitbox. When a collision occurs, a Plate will flip its `switch`. When activated, a Plate in turn notifies the state of its `link`-keyed Gate to change.

!!! note "Plate Sensors"
    Plates must have their `mass` property configured to be `-1`, to exclude them from the collision resolution while keeping the collision detection active, i.e. Plates do not move due to collisions, but register when other Assets are intersecting them. Plates are considered *Sensors*. See [CollisionMechanics](./05-mechanics.md#mechanics-spatial) for more information.

**State: SwitchState**

* `switch: bool`

**Hitbox: StaticHitbox**

* `get(properties, state, elevation, frame): returns properties.hitboxes`

**Frame: BinaryFrame**

* `index(id, properties): returns { "{id}-{i}-{j}": (j * properties.dimension.w, i * properties.dimensions.l, properties.dimensions.w, properties.dimension.l )} for i,j in product(properties.count, properties.material)`
* `keys(id, state): returns "{id}-{state.material}-{Switches.ON.value}" if state.switch else {id}-{state.material}-{Switches.OFF.value}"`

#### Object: Rafts

!!! @TODO(09-08)
    Rafts need inducted into the Materiality framework **and** they need to orient themselves (rotate) to the direction of Fluid flow.

Rafts are kinematics Objects that allow other Assets to traverse [Fluid](#effect-fluids) streams without entering the `submerged` state or being swept away individually. Rafts do not obstruct [Fluid flow](#effect-fluids), meaning they still acquire velocity in the [Fluid stream](#effect-fluids).

* When deployed in a Fluid corridor, a Raft drifts along the Fluid's `source` vector at a speed proportional to `flow`.
* Characters boarding a Raft have their `mutators.triggers.submerged` mutator suppressed.
* While aboard, locomotion is evaluated relative to the Raft's area: $\vec{v}_{\text{world}} = \vec{v}_{\text{locomotion}} + \vec{v}_{\text{raft}}$

**State: MotiveState**

* `velocity: Velocity`

**Hitbox: StaticHitbox**

* `get(properties, state, elevation, frame): returns properties.hitboxes`

#### Object: Signs

Signs are linguistic Objects whose `content` is transmitted into a [Text Menu](./06-widgets.md#menu-data) when a Player enters into the `interact` [Intention](./04-intentions.md) with them.

Signs utilize `persona` and `lexicon` keys to grab the appropriate content from the [Library](./08-narratives.md#library)

**State: DialogueState**

* `persona: str`
* `lexicon: str`

!!! @TODO(10-05)
    Add linkage between Sign lexicon key and Resource SeasonMechanics.

**Hitbox: StaticHitbox**

* `get(properties, state, elevation, frame): returns properties.hitboxes`

### Category: Crafts

* Property File: `/src/assets/crafts/**/*.yaml`

Crafts are Assets instantiated through [Mechanics](./05-mechanics.md) or utilized in [Compositions](./03-compositions.md). They encapsulate structures and topologies on the [Board](./00-overview.md#component-board). Crafts are used to establish boundaries, impose perimeters and stamp decals onto the [Screen](./00-overview.md#screen).

Many Crafts are inherently bound to the process of [Composition](./03-compositions.md). Several specifications (Struts, Decor) are covered in more detail in the [Composition documentation](./03-compositions.md#asset-specifications)

Craft Asset files are organized into a (Blueprint, Material) atlas, where each row denotes a different structural schematic (Blueprint) and columns denote an aesthetic quantity (Material) used to bind the [crafting, economic and resource Mechanics](./05-mechanics.md#world) into a unified system. 

**Behavior: Property***

Crafts introduce the notion of *ownership*. Each Craft possesses an `owner`. An `owner` is a key that references the `name` of a [Sprite](./02-sprites.md).

**Model: Blueprint**

Just as the Material space is partitioned into Genera, the *Blueprint Space* is furthered subdivded into non-overlapping partitions of Schema.

--8<-- "static/md/blueprint-schema.md"

**Atlas: (row: Blueprints, column: Materials)**

* columns: `^(?:ceramics|chromatics|geologics|metallics|organics)`
* rows: `^[?:buildings|corridors|columns|decor|directions|enclosures|orientations|inclines]`

**Properties: CraftProperties(AssetProperties)**

* `mass: int = 0`
* `material: Optional[Material] = None`
* `blueprints: Optional[BlueprintSchemas] = None` 
* `hitboxes: Optional[Dict[str, List[Hitbox]]] = None`

**State: CraftState(AssetState)**

* `position: Position`
* `material: Union[Ceramics, Chromatics, Geologics, Metallics, Organics]` 
* `blueprint: Union[Buildings, Corridors, Columns, Directions, Enclosures, Inclines, Orientations]`
* `multiple: Multiple`

All Crafts inherit fields from this State model.

**Frame: MaterialFrame**

* `keys(id, state): returns [ (f"{id}-{state.blueprint}-{state.material}", 0, 0) ]`
* `index(id, properties): returns { f"{id}-{i}-{j}: (i * properties.dimensions.w, j * properties.dimensions.l, properties.dimension.w, properties.dimensions.l) } for i, j in product(partition(properties.blueprints), partition(properties.materials))`

**Hitbox: MaterialHitbox**

* `get(properties, state, elevation, frame): returns properties.hitboxes[state.blueprint]`

#### Craft: Bridges

Bridges are Crafts that elevate dynamic Assets over [Fluid](#effect-fluids) streams and [Shoreline](#category-geography) margins without passing through the `submerged` mutator.

**Behavior: Field Suppression**

To achieve the functionality of suppressing [Fluids fields](#effect-fluids), broadly speaking, the following occurs,

* Bridges are registered as Sensors ($m = -1$). Therefore, they do not participate in momentum transfer or collisions.
* Bridges are excluded from the [Boards Physics Queries](./00-overview.md#component-board), allowing [Mechanics](./05-mechanics.md) to pathfind across river crossings.
* In [MotionMechanics](./05-mechanics.md#motionmechanics), intersecting a Bridge marks the Asset as being on a surface:
  * [Fluid](#effect-fluids) immersion and current velocity drift are suppressed ($\vec{v}_{\text{drift}} = \vec{0}$).
  * [Shoreline](#category-geography) step-down nudges, ledge constraints, and splash particle emissions are bypassed.
  * `mutators.triggers.submerged` is cleared to `False`.

**Behavior: Rendering**

Bridges belong to a dedicated [Substrate](#concept-appearance), `substrate = -1`. This guarantees that Bridge areas render above [Environ Tiles](#tile-environ), [Fluids](#effect-fluids), and [Shorelines](#category-geography), while allowing dynamic Assets crossing their area to render above the Bridge via their baseline footprint ($y + l$) and [the Painter's Algorithm](./12-architecture.md#rendering-sort).

#### Craft: Stairs

Stairs are Crafts that transition the elevation of dynamic Assets. 

**Behavior: Elevation**

The direction of the elevation transition calculation is dependent on the direction of the transitioning Asset's velocity,

* `stairs.state.blueprint == Directions.RIGHT and asset.state.velocity.vx < 0: asset.state.elevation += stairs.state.delta`
*  `stairs.state.blueprint == Directions.RIGHT  and asset.state.velocity.vx > 0: asset.state.elevation -= stairs.state.delta`
* `stairs.state.blueprint == Directions.LEFT and asset.state.velocity.vx < 0: asset.state.elevation -= stairs.state.delta`
* `stairs.state.blueprint == Directions.LEFT and asset.state.velocity.vx > 0: asset.state.elevation += stairs.state.delta`
* `stairs.state.blueprint == Directions.DOWN and asset.state.velocity.vy < 0: asset.state.elevation += stairs.state.delta`
* `stairs.state.blueprint == DIRECTION.DOWN and asset.state.velocity.vy > 0: asset.state.elevation -= stairs.state.delta`

**State: StairState**

* `delta: int = 1`

### Category: Cursors

* Property File: `/src/assets/cursors/**/*.yaml`

Cursors are Assets that bind to other Asset States.

**Properties: CursorProperties(AssetProperties)**

* `frames: List[str]`
* `rotation: int = 90`: $\Delta\theta \in (0, 360]$ dividing $360^\circ$ into $N = 360 // \text{rotation}$ Frames.
* `weapons: List[WeaponPalette]`
* `hitboxes: List[Hitbox]`

!!! @TODO(03-05) "Cursor Redundancy"
    Expressions utilize `frames` to index their Frame atlas. Projectils utilize `weapons` to index their Frame atlas. Both fields are Lists of strings. There appears to be a potential for simplification and solidification of the Cursor properties, i.e. these fields should be merged into a common Cursor `indices` property, to prevent verbosity and property sprawl/polymorphism.

#### Cursor: Expressions

Expressions are "Phantom States" used as visual decorators. Unlike most Assets, Expressions are not instantiated as physical entities on the [Board](./00-overview.md#component-board). Instead, their spatial offsets and Frame keys are calculated dynamically by the [Cradle](./00-overview.md#component-board) and embedded directly into a [Sprite's State](./02-sprites.md). When the [Sprite](./02-sprites.md#psyche) is rendered, the SpriteFrame reads this embedded data and superimposes the Expression onto its Frame.

**Required: Expressions**

Due to the nature of Expressions as representations of a Sprite's internal state, there exists a hard dependency between Expression image files and their properties and the possible Expression frame enumerations. Each file name must exist and the following frames must be indexed by the Expression property index,

* speech: `agreement`, `anger`, `confusion`, `disagreement`, `loquacity`, `surprise`, `drowsy`
* buffs: `doused`, `poisoned`, `frozen`, `regenerating`, `defended`, `quickened`, `impeded`, `ignited`, `strengthened`, `weakened`, `enraged`, `petrified`, `snoozed`, `shocked`
* commands: `inform`, `persuade`, `confuse`, `reprimand`, `calm`, `engage`, `follow`, `stay`, `create`, `comfort` 
* terms: `target`, `love`, `wealth`, `chemical`, `resource`, `town`, `material`

**Animation: None**

N/A

**Frame: IndexFrame**

* `keys(id, state): returns [ (id, 0, 0) ]` *(Note: Bypassed during active rendering; SpriteFrame handles the dynamic offset injection).*
* `index(id, properties): returns { "{id}-{properties.frames[i]}": (i * properties.dimension.w, 0, properties.dimension.w, properties.dimensions.l) }`

**"Phantom" State: AttachmentState(AssetState)**

* `icon: str`
* `offset: Position`
* `ttl: int`: Number of game ticks for which the Expression is present.

**Hitbox: None**

N/A

#### Cursor: Projectiles

Projectiles are spawned on the `release` Frame of ranged [Equipment](./02-sprites.md#equipment) with an initial coordinate, quantized launch angle, and scalar speed, following a linear trajectory until impacting an obstacle or target hitbox or exceeding their range. Projectiles will either impact a hitbox or trigger [garbage-collection](./05-mechanics.md#core-mechanic-removemechanics) and be removed from the [Board](./00-overview.md#component-board).

Projectiles are dependent on the [Weapon](./02-sprites.md#sheet-equipment) which is used to spawn them. This [Relation](./05-mechanics.md#dependencies) is compiled from Cursor Properties into the [ProjectileIndex](./05-mechanics.md#dependency-relations) and injected into [CombatMechanics](./05-mechanics.md#spatial-mechanic-combatmechanics).

**Behavior: Rotational**

A Projectile Asset file contains a single Frame oriented at $\theta = 0^\circ$. This Frame rotated about its center in increments of $\Delta\theta$ (where $360 \bmod \Delta\theta = 0$):

$$
--8< -- "static/tex/formulae/formula-004-projectile-hitbox-rotation.tex"
$$

**Animation: None**

N/A

**Frame: ProjectileFrame**

* `keys(id, state): returns [ (f"{id}-{state.angle}", 0, 0) ]`
* `index(id, properties): returns { f"{id}-{k * properties.rotation}": (k * properties.dimensions.w, 0, properties.dimensions.w, properties.dimensions.l) for k in range(360 // properties.rotation) }`

**State: MotorState(AssetState)**

* `position: Position`
* `initial: Position`
* `velocity: Velocity`
* `angle: int`
* `speed: int`
* `owner: str`

**Hitbox: RotatedHitbox**

Projects each Hitbox $(x_0, y_0, w_0, l_0)$ in `properties.hitboxes` around the frame center $(c_x, c_y) = (W / 2, L / 2)$ by $\Delta\theta = \text{state.angle}$:

$$
--8< -- "static/tex/formulae/formula-005-projectile-hitbox-rotation.tex"
$$

### Category: Effects

* Property File: `/src/assets/effects/**/*.yaml`

Effects are periodic Assets used to encapsulate environmental factors, hazards, pickups, and interactive mechanisms. 

Most Effects iterate over a single row of frames using IterableFrame and advance via FrequencyAnimation. The only thing that differentiates each instance of an Effect is its State model (excepting [Fluid](#effect-fluids) which plays an instrumental role in [Ecology](./09-ecology.md)).

**Behavior: Periodicity**

Rather than implementing separate Animation classes to handle Effect animations (which would lead to a combinatorial explosion with the composition of Animation and State implementations necessary to span the space of possible Effects instances, e.g. HarzardContinuousAnimation, HazardPeriodicAnimation, HazardTemporaryAnimation would have the same functional purpose of being a Hazard but different logic handling their Animation), Effects have Frequencies that determines how their Animation is handled.

In other words, the State Model determines the function of the Effect, but the Frequency determines the Animation update strategy.

```mermaid
--8<-- "static/mmd/models-effect.mmd"
```

**Semantics: Frequencies**

*  `continuous`, `periodic`, `temporary`

**Model: Frequency**

* `type: Frequencies`
* `delay: int` (tick pacing between frames)
* `amount: int` (tick interval for periodic resets)
* `persist: bool` (whether temporary effects persist on their final frame)
* `cooldown: int`: (ticks before becoming active after animation)

**Atlas: (column: count)**

* columns: `^(?:[0-9])`

**Animation: FrequencyAnimation**

* `if properties.frequency.type == Frequencies.TEMPORARY: if animation.state.frame < properties.count: animation.state.frame += 1`
* `if properties.frequency.type == Frequencies.CONTINUOUS: if animation.state.frame >= properties.count: animation.state.frame = 0`
* `if properties.frequency.type == Frequencies.PERIODIC: if animation.state.frame > properties.frequency.amount: animation.state.frame = 0 `

**Frame: IterableFrame**

* `keys(id, state): returns [ ("{id}-{state.animation.frame}", 0, 0) ]`
* `index(id, properties): returns { "{id}-{i}": (i * w, 0, w, l) for i in range(properties.count) }`

**Properties: EffectProperties(AssetProperties)**

* `dimensions: Dimensions`
* `count: int`
* `mass: int`
* `hitboxes: List[Hitbox]`
* `frequency: Frequency`

**State: EffectState(AssetState)**

* `animation: AnimationState`

All Effect States inherit fields from this State model.

#### Effect: Passive

Passive Effects are inanimate, immutable Assets that do not participate in collision resolution or interactions. They serve to encapsulate static Assets that nonetheless undergo animations: torches, water ripples, falling leaves.

**Required: Passive**

Due to dependencies on other Assets and Mechanics, the following Passive Effects are required to exist at runtime,

- `splash`: Animation for "submerged" Assets moving through [Fluid](#effect-fluids) fields.

**Hitbox: None**

N/A

#### Effect: Hazards

Hazard Effects deal damage to intersecting Assets (e.g., lava, floor spikes, poison gas clouds).

**Semantics: Reactions**

* `bounce`: TODO
* `hinder`: TODO

**Model: Damage**

* `amount: int`
* `duration: int`
* `reaction: Reactions`

**State: HazardState**

* `damage: Damage`

**Hitbox: StaticHibox**

* `get(properties, state, elevation, frame): returns properties.hitboxes`

#### Effect: Collectables

Collectables are Effects that transfer loot keys into a Sprite's or Player's inventory upon collision (e.g., dropped coins, potions).

**Model: Lot**

* `inventory: Inventories`
* `item: str`
* `quantity: int`

**State: CollectableState**

* `lot: Lot`

**Hitbox: StaticHibox**

* `get(properties, state, elevation, frame): returns properties.hitboxes`

#### Effect: Reactables

Reactables Effects react to the [Intentional](./04-intentions.md) states of [Sprites](./02-sprites.md).

**State: ReactableState**

* `intention: str`

**Hitbox: StaticHibox**

* `get(properties, state, elevation, frame): returns properties.hitboxes`

#### Effect: Fluids

Fluids are directional Effects that project along a `source` Direction until obstructed by an obstruction (which includes, but is not limited to [Obstacles](#obstacles)). Once obstructed, Fluids form Pools around the obstruction and bifuricate into secondary streams.

Fluids play a vital role in Seasons and Ecology. They are covered in more detail in the [Ecology documentation](./09-ecology.md#instance-fluids).

**State: FluidState**

* `source: Directions`
* `flow: int`
* `length: int`
* `pool: Optional[Pool]`
* `branches: List[Branch]`
* `hitboxes: List[Hitbox]`
* `dirty: bool = True`
* `derived: bool = True`

**Hitbox: DynamicHitbox**

* `get(properties, state, elevation, frame): returns state.hitboxes`

### Category: Geography

* Property File: `/src/assets/geography/**/*.yaml`

Geography Assets represent procedural landforms generated during [World](./09-world.md) synthesis and environmental simulation. Geography is divided into four Instances, grouped internally by functional Families:

* **Shorelines** (`banks`): Margins generated along Fluid contours. Render on Substrate $-2$.
* **Landscapes** (`surfaces`, `sinks`): Ground-plane terrain features rendered on Substrate $-2$. Surfaces are walkable; Sinks terminate intersecting Fluid streams and exclude Sprite navigation while allowing Projectiles to pass overhead.
* **Formations** (`obstacles`, `rostrums`): Geologic landforms indexed over Geologic Materials on Substrate $0$. Obstacles block movement at their base Elevation; Rostrums provide a walkable summit deck at Elevation $E + \Delta E$.
* **Strata** (`platforms`, `differentials`): Biome-bound landforms indexed over Biomes and Seasons on Substrate $0$. Platforms provide a walkable summit deck at $E + \Delta E$; Differentials bridge adjacent Elevations along a central ascent channel.

See [World documentation](./09-world.md) for more information.

**Behavior: Rendering**

Shorelines belong to a dedicated Substrate, `substrate = -2`, to guarantee the correct ordering.

**Atlas: (row: Direction, column: Season)**

* columns: `^(?:[spring|summer|autumn|winter])`
* rows: `^(?:[up|left|down|right])`

**Properties: GeographyProperties(AssetProperties)**

* `family`: Functional Family governing Hitbox resolution and mechanical behavior.
* `relations`: Optional relational constraints binding the Asset to Biomes, Fluids, Elevation bounds, and Moisture thresholds.
* `material`: Optional Material Genus for Material-indexed Formations.
* `mass: int`: Physical mass class ($0$ for solid obstructions and sinks; $-1$ for walkable surfaces and banks).
* `hitboxes`: Static Hitbox list for single-tier Assets, or a mapping from relative Elevation offset $k \in \{0, \dots, \Delta E\}$ to Hitboxes for multi-tier Assets. Offsets $k \lt \Delta E$ form solid obstructions; offset $k = \Delta E$ defines the walkable summit deck or ascent tread.

**Hitbox: DynamicHitbox**

* `get(properties, state, elevation, frame): returns state.hitboxes`

### Category: Resources

* Property File: `/src/assets/resources/**/*.yaml`

Resources are biological Assets deployed onto the Board that progress through discrete life stages, dependent on [Seasonal and Temporal](./05-mechanics.md#world) factors. 

**Behavior: Ecological**

Resources form the core of [SeasonMechanics](./05-mechanics.md#seasonmechanics) and possess many unique interactions across Asset classes. They are covered in more detail in the [World documentation](./09-world.md#category-resources)

**Semantics: Loot**

A Resource contains a `loot` key. When Resources are mined through the `mine` [Intention](./04-intentions.md), they are converted into [Collectables](#effect-collectables). The `loot` key from the Resource is passed to the Collectable via the [Cradle](./00-overview.md#component-board) when it is instantiated as a byproduct of `mine`.

**Properties: ResourceProperties(AssetProperties)**

* `hitboxes: List[Hitbox]`
* `mass: int = 0`
* `loot: str`: Inventory loot key dropped upon harvest or mining.
* `lifespan: Lifespans`: Biological or geological progression category (`annual`, `perennial`, `centennial`).

**Frame: StageFrame**

* `keys(id, state): returns [ (f"{id}-{state.stage}", 0, 0) ]`
* `index(id, properties): returns { f"{id}-{stage}": (i * properties.dimensions.w, 0, properties.dimensions.w, properties.dimensions.l) for i, stage in enumerate(properties.lifespan) }`

**Hitbox: StageHitbox**

* `get(properties, state, frame): returns properties[state.stage].hitboxes`

**Animation: None**

Resources do not cycle through animations. Their appearance updates when [SeasonMechanics](./05-mechanics.md#seasonmechanics) transitions their Stage.

### Category: Sheets

* Property File: `/src/assets/sheets/**/*.yaml`

*Sheets* are intentional Assets whose Frames are organized into Actions and Directions. Sheets form the core Asset of the [Engine Loop](./00-overview.md#component-engine); they are used to encapsulate character entities, such as the Player and Non-Playable Sprites. Most of the [Application](./00-overview.md#application) is scaffolding for the complex interactions and calculations that occur when Sheet Assets interact with each other and their environment.

**Semantics: Directions**

* Directions: `up`, `left`, `down`, `right`

Direction is part of the Animation State.

**Semantics: Actions**

* Action: `cast`, `thrust`, `walk`, `slash`, `shoot`, `die`

Action is part of the Animation State. An Action implicitly contains a Direction, i.e. an Action cannot be specified without an accompanying Direction(s). 

**Field: Count**

* Count: `0, 1, 2 , ... , n(Action)`

Where `n(Action)` is the number of Frames per Action. 

**Atlas: (row: (Action, Direction), column: Count)**

A Sheet Asset is partitioned along the axes of *Direction*, *Action* and *Count*. Each cell is identified by a tuple (Direction, Action), and then divided horizontally into contiguous horizontal Frames of amount (Count). 

!!! important "Sheet Altas Strictness"
    For Sheets, it is assumed coordinates of an image in the Asset file are *completely determined* by Action, Direction and Frame. It is assumed Actions form contiguous rows partitioned by Direction, and Frames are organized in horizontal cells of equal length. This specification is enforced on the application level.

!!! note "LPC Specification"
    While an arbitrary Action Set can be defined in `/src/data/configurations/assets/actions/main.yaml`, the documentation will often assume the LPC (Liberated Pixel Cup) specification when discussing Action, Direction and Frame, without loss of generality. The values for these fields in the LPC Spec are enumerated below,

    The Frames per Action for the LPC Spec are given below,

    - `cast`: Count = 7
    - `thrust`: Count = 8
    - `walk`: Count = 9
    - `slash`: Count = 6
    - `shoot`: Count = 13
    - `die`: Count = 6

    Two important points regarding the LPC and worth drawing attention to are given below,

    1. `die` is only associated with a single row in the LPC specification, i.e. it is a "Directionless" State. By default, the Engine labels it with an `up` direction.
    2. The `thrust` Action plays double-duty for `spear` and `shovel`. The `spear` is a Weapon, whereas the `shovel` is a Tool. With LPC Assets, the Animations of these pieces of Equipment are governed by the `thrust` Action State. In other words, different types of Equipment do not necessarily map to different Action States. The Engine accounts for this by treating the Equipment Group of Assets as "stateless" and inherently bound to the State of a Sprite Sheet Asset. See [Equipment documentation](./02-sprites.md#equipment) for more information.

!!! note "Sheet Rows"
    The row indexing starts at 0.

**Model: Action**

This snippet from the [Schemas](./appendices/01-schemas.md#configuration-actions) shows the general structure of an Action,

```yaml
<action-key>:
    count: <count>
    delay: <delay>
    directions:
        <direction-key>:
            row: <row>
```

* `<action-key>: str` - Ranges over `cast, thrust, walk, slash, shoot, die` (LPC)
* `<direction-key> : str` -  Ranges over  `up, left, down, right` (LPC)
* `count: int` - is the number of frames in the Action row grouping. 
* `delay`: (*Optional*) Number of Engine ticks to accumulate before a frame update. Used to control the speed of the animation. Defaults to 1. 

**Configuration: ActionSets**

Many Sheet Assets reuse the same Action specification. Common Action specifications are configured and indexed in the Action Configuration file. These configurations are referred to as *ActionSets*. Each Sheet may specify an ActionSet in its Property index file to use in the construction of its Frame space. See [Action Configuration Schema](./appendices/01-schemas.md#configuration-actions) for more details. 

**Model: Stack**

A Stack is a list of Sheet Asset IDs to superimpose over one another to form the resultant Sheet displayed on the [Screen](./00-overview.md#component-screen). A Sheet Stack is drawn in the order it is specified, i.e. the first entry has the lowest Z coordinate, with each subsequent entry being stacked on top.

For example, the `src/assets/sheets/sprites/features/hair-blonde-bangs.png` might be stacked on top of `src/assets/sheets/sprites/skins/male-ivory-human.png` to create a new Sheet asset used in the game. This Sprite stack is assembled in the [Registry](./00-overview.md#library-registry) using the `stack` property during the [Application Initialization](./12-architecture.md#specification-initialization). The assembled `stack` is saved as a Sheet Asset, using the `<sheet-id>` as the Asset key. In other words, once assembled, Stacks are effectively new "virtualized" Assets.

!!! note "Sheet Stacks"
    It is assumed all Sheets in a Stack conform to the same (Action, Direction) row mapping.

**Properties: SheetProperties**

* `dimensions: Dimensions`
* `stack: List[str]`
* `hitboxes: List[Hitbox]`
* `actions: Actions`
* `mass: int`

**Hitbox: StaticHitbox**

* `get(properties, state, frame): returns properties.hitboxes`

**Models: Sheets**

All Sheet Instances inherit and extend the basic SheetState, building in sequence of a hierarchy of complexity.

* SheetState(AssetState): Base Sheet Model.
* CharacterState(SheetState): Adds Intentionality to Sheet State.
* SpriteState(CharacterState): Adds autonomous [Cognition](./05-mechanics.md#intentional-mechanic-cognitionmechanics) and [Navigation](./05-mechanics.md#intentional-mechanic-navigationmechanics) to CharacterState.

#### Sheet: Pixies

!!! @TODO(10-03)
    The whole concept of Pixies needs re-evaluated from the ground up before implementation. It is still uncertain how Pixie intentionality will differ from Sprite intentionality. 

Pixies are low-level Sheet Assets excluded from [Intentional Mechanics](./05-mechanics.md#mechanics-intentional). They possess simple States for modelling environmental flora and fauna.

**Animation: StateAnimation**

* `state.animation.frame += 1`
* `if state.animation.frame >= properties.actions[state.animation.action].count: state.animation.frame = 0`

**Frame: StateFrame**

* `keys(id, state): returns [ ("{id}-{state.animation.action}-{state,animation.direction}-{state.animation.frame}", 0, 0) ]`
* `index(id, properties): returns { "{id}-{properties.actions.*}-{properties.actions.*.directions.*}-{properties.actions.*.count}": (0, 0, properties.dimension.w, properties.dimensions.l) }`

**Models: SheetState(AssetState)**

* `position: Position`
* `velocity: Velocity`
* `animation: AnimationState`
    * `action: Actions`
    * `direction: Directions`
    * `frame: int`

#### Sheet: Sprites

Sprites are Sheets over multiple rows of frames, where each row may have a variable number of frames. Sprite have a diverse palette of Animation Actions. They are meant to encapsulate the core game entities, e.g. the player, NPCs, and enemies.

Sprite States are covered in more detail in the [Sprites documentation](./02-sprites.md).

#### Sheet: Equipment 

* Equipment: Weapons, Utilities, Tools, Armor, Shields

Equipment is a group of Asset Instances within the Category of Sheets (known as the Equipment Instance Group). They are closely tied to Sprites Animations. Equipment Assets are rendered on top of a Sprite when those pieces of Equipment are active in the Sprite's Inventory. Because of this relationship between the Assets,  i.e. Equipment rendering being dependent on Sprite state, Equipment does not possess its own State, Frame or Animation implementation. Equipment only has Properties.

Equipment is covered in more detail in the [Sprites documentation](./02-sprites.md#equipment).

**Hitbox: AttackHitbox**

An Attackbox is a component of Equipment mapped to a Sprite's canonical `<action>-<direction>-<frame>` Frame key. It resolves the Hitbox governing Combat dynamically during [CombatMechanics](./05-mechanics.md#spatial-mechanic-collisionmechanics).

* `elevations(properties, state): returns [max(0, state.elevation if state.elevation is not None else 0)]`
* `get(properties, state, elevation)`: TODO

### Category: Widgets

Widgets are used to constructs Menus. They are not a part of the core [Engine](./00-overview.md#component-engine) loop and have special [Mechanics](./05-mechanics.md) that govern their lifecycle.  

Widgets are covered in the [Widget documentation](./06-widgets.md).

### Category: Fonts

!!! @TODO(13)
    Consider removing Fonts from the Asset hierarchy and treating them like a *Medium*, to be introduced in Phase 13.

Fonts are stateless Assets initialized at [runtime](./12-architecture.md#specification-initialization). Rather than being deployed onto the Board, Fonts are loaded into the [Registry](./00-overview.md#library-registry) and utilized by the [Screen](./00-overview.md#screen) to rasterize text canvases for Widgets and dialogue modals.

See [Fonts documentation](./12-architecture.md#rendering-typography) for more information.