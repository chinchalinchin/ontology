# Ontology Docs: Overview

!!! note "Capitalization"
    Terminology is capitalized to distinguish it from its colloquial connotations.

!!! note "Angular Brackets"
    Angular brackets denote parameters.

!!! note "Orientation"
    (0,0) corresponds to the upper-left corner, with down being the positive y-direction.

!!! note "Width, Length"
    Width is a horizontal displacement, length is a vertical displacement.

!!! note "Logical Quantification
    `|` is used as a logical quantifier, e.g. `y | y + x = 3` would mean the set of `y` that lie along the line `3 - x`.

!!! note "Model vs Fields"
    In all following pages, *Model* generally means a nested data structure, whereas *Field* refers to a primitive quantity. 

## Cores

### Core: Assets

Assets are the foundation of the Engine. They are, fundamentally, a class for binding image atlases on the fileystem to entities stored on the [Board](#component-board) and shown on the [Screen](#component-screen).

All Assets have an *ID* and *Properties*. Most, but not all, Assets have *State*. 

Assets are divided into non-overlapping (Category, Instance) nodes, known as the [Asset Hierarchy](./01-assets.md#asset-hierarchy). Different Categories of Assets expand the base Properties and States in various ways. In brief, the Asset Categories are,

* [Crafts](./01-assets.md#category-crafts)
* [Cursors](./01-assets.md#category-cursors)
* [Effects](./01-assets.md#category-effects)
* [Geography](./01-assets.md#category-geography)
* [Objects](./01-assets.md#category-objects)
* [Sheets](./01-assets.md#category-sheets)
* [Acoustics](./07-acoustics.md)
* [Resources](./01-assets.md#category-resources)
* [Tiles](./01-assets.md#category-tiles)
* [Widgets](./06-widgets.md)

Assets are placed in the `/src/assets/<category>/` directory and then registered in a Asset Category index `/src/assets/<category>/**/*.yaml` file. The YAML index schema for each Asset configures its *Properties*, i.e. the static attributes that are constant and do not change as a result of gameplay. 

The `/src/assets` directory is known as the *Asset Directory*.

See [Asset Schema](./appendices/01-schemas.md#schema-properties) for more information on the Asset Property index.

### Core: State

* Location: `/src/data/state/`

An [Asset](./01-assets.md) is deployed onto a [Board](#component-board), where it acquires its State, i.e. the dynamic attributes which change as a result of [Mechanics](./05-mechanics.md). The Application ingests and stores this information in the *State Directory*.

An [Asset Category](./01-assets.md#asset-hierarchy) has a single schema for Properties that each Instance utilizes, but each individual [Asset Instance](./01-assets.md#asset-hierarchy) has a unique State, particular to its deployment. For example, a [Chest](./01-assets.md#object-chests) is configured once by its Properties (its width, length, etc.), but each instance of a [Chest](./01-assets.md#object-chests) on the [Board](#component-board) is given a unique state (its Position, Content, etc.).

### Core: Configuration

* Location: `/src/data/config`

Mechanics, Relations and other components of the [Engine](#component-engine) utilize Configuration stored in the Configuration directory:

* [Actions](./01-assets.md#category-sheets)
* [Compositions](./03-compositions.md)
* [Intentions](./04-intentions.md)
* [Library](./08-narratives.md)
* [Mappings](./02-sprites.md#devices)
* [Materials](./01-assets.md#concept-materiality)
* [Mechanics](./05-mechanics.md)
* [Menus](./06-widgets.md#configuration-menus)
* [Plots](./08-narratives.md)
* [Recipes](./01-assets.md#overview-concepts)

## Application 

The Application consists of an interconnected and interdependent system of Configurations, Services, Libraries and Components. These systems serve to interpret and operate on Asset Properties and Asset State.

See [Architecture documentation](./12-architecture.md) for more information.

### Configurations

#### Configuration: Loader

- Address: `app.static.loader`

The Loader is responsible for reading in Configurations, Properties and State files from their respective directories, and then validating them into Models via Pydantic TypeAdaptors.

#### Configuration: Semantics

* Address: `app.static.semantics`

All semantic terms utilized by the [Application](#application) are enumerated within this package. 

### Services

#### Service: Factories

*  Address: `app.services.generators.game.factories`

The AssetFactory builds [Assets](./01-assets.md) and other Components based on [Recipes](./appendices/01-schemas.md#configuration-recipes). 

The MechanicFactory builds [Mechanics](./05-mechanics.md) and injects them with the appriopriate [Executors](./05-mechanics.md#dependency-executors) and [Relations](./05-mechanics.md#dependency-relations)

#### Service: Orchestrator

* Address: `app.services.orchestration.orchestrator`

The Orchestrator is the dependency injection system. It is responsible for converting validated Models into application Components.

### Libraries

#### Library: Registry

* Address: `libs.graphics.registry`

The Registry loads in all of the Asset files while the application bootstraps. Each Asset Frame is indexed and stored in memory. 

### Components

#### Component: Board

* Address: `app.game.board`

The Board acts as the Application's in-memory "database". It holds all Assets and Configurations during the Engine Loop, and provides queryable interfaces to the Mechanics.

The State files for each Board are maintained in `/src/data/state/<board-key>/**`.

**Interface: Queries**

The Board exposes interfaces for querying the State:

* Hierarchy Queries
    1. `board.instances(key, layer)`: Returns a List of Assets on the given Layer, filtered by Instance `key`.
    2. `board.categories(key, layer)`: Returns a List of Assets on the given Layer, filtered by Category `key`.
* Physics Queries
    1. `board.bridges(layer)`: Returns a list of Bridge Assets on a given Layer.
    2. `weights(layer, elevation)`: Returns Assets with non-negative mass ($m \ge 0$) on a Layer, optionally filtered by Elevation.
    3. `dynamics(layer, elevation)`: Returns movable bodies ($m \gt 0$) on a Layer, optionally filtered by Elevation.
    4. `statics(layer, elevation)`: Returns immovable bodies ($m = 0$) on a Layer, indexed by Elevation.
    5. `obstacles(layer, elevation)`: Returns navigational Obstacle Assets on a Layer, optionally filtered by Elevation.
* Environment Queries
    1. `board.tile(layer, position, instance)`: Retrieves [Environ or Canopy Tiles](./01-assets.md#category-tiles) via spatial hash lookup.
    2. `board.shorelines(layer=None)`: Retrieves procedurally generated [Shorelines](./09-ecology.md#geography-shorelines) for a given Layer or across all Layers.
    3. `board.moisture(layer, x, y)`: Queries the [Moisture Field](./05-mechanics.md#field-fluids) potential scalar at a point, $\Phi(x, y)$.

**Interface: Predicates**

The Board exposes predicates for asserting conditions of the State.

* Environment Predicates
    1. `board.fluid(layer, position, exclude=None)`: Evaluates whether a coordinate intersects any active [Fluid](./01-assets.md#effect-fluids) stream or annular pool across the layer, with an optional entity exclusion filter.

**Service: Cradle**

* Address: `app.services.generators.game.cradle`

The Cradle instantiates (*spawns*) Assets during the course of the [Engine Loop](#component-engine).

**Service: Migrator**

* Address: `app.services.orchestration.migrator`

The Migrator asynchronously loads the Board State.

#### Component: Engine

* Package: `app.game.engine`

The Engine handles the core loop and Frame rate calculations. 

**Field: Bus**

The Bus processes asynchronous [Events](./06-widgets.md#events).

**Service: Provider**

* Address: `app.services.generators.menus.provider`

The [Provider](./06-widgets.md#service-provider) instantiates [Menus](./06-widgets.md#configuration-menus).

**Service: Binder**

* Address: `app.services.generators.menus.binder`

The [Binder](./06-widgets.md#service-binder) binds [Widget](./06-widgets.md) States to [Asset](./01-assets.md) States.

**Service: Library**

* Address: `app.services.generators.menu.library`

The [Library](./08-narratives.md#service-library) injects [Widget](./06-widgets.md) States with [Plot-dependent](./08-narratives.md#narratives-plots) content.

#### Component: Screen

* Package: `app.game.screen`

The Screen acts as a high-level container for a Cythonized SDL rendering interface.

## Concepts

### Concept: Hitboxes

Many Assets have Hitboxes. Hitboxes definitions are static and read before the execution of the [Engine](#component-engine). Hitboxes have Positions and Dimensions. 

To ensures Hitboxes remain statically configured, Hitbox Positions are always given relative to the Asset, i.e. treating the upper-left corner of the Asset Frame as the origin. Hitbox Dimensions are always absolute. The following snippet shows the Hitbox schema for an LPC Sprite Frame, with the figure directly below showing how the Hitbox translates into the physical image with a blue rectangle,

```yaml
position:
    x: 21
    y: 23
dimensions:
    w: 22
    l: 21
```

![LPC Sprite Hitboxes](static/png/hitboxes/sheet-sprite-walk-down-0.png)
/// caption
LPC Sprite Hitbox in (Walk, Down, 0) State
///

While Hitboxes are statically configured, this does not necessarily mean Hitboxes are statically accessed. See [Asset Component Architecture](./01-assets.md#asset-architecture) for more information.

### Concept: Layers

All deployed Assets have a Layer. Layers represent a "view" where the Asset is located. When the Screen renders an entire, composite Frame, it is rendering a Layer.  

Layers on the [Board](#component-board) can be traversed through [Doors](./01-assets.md#object-doors). The coordinate plane of each Layer is independent of every other. For example, a Sprite may enter a Door on one Layer at `(x_1, y_1)` and get released on another Layer at `(x_2, y_2)`. For this reason, each Layer may have different Dimensions.

Sprite interactions are constrained by their Layers. 

### Concept: Sprites

[Sprites](./02-sprites.md) are [Intentional](./04-intentions.md) [Assets](./01-assets.md). More formally, Sprite Intentions are driven through a coupled system of finite automata, logic and spatial algorithms. The data structure that drives this process is called the [Intention Transition Matrix](./04-intentions.md#transition-matrix). The processing and handling of this mechanism occupies a large part of the [Application](#application)'s internal logic.
