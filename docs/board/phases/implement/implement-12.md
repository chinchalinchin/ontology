#### Implement: Phase 12 - Chemistry

**Overview**

Create a system that allows the user to experiment with configurations and find "Alchemies" that produce reactions that result in Chemicals or Products. 

Chemicals have no use in and of themselves, but can be further refined into Products.

##### Specification

**Definitions: Chemistry**

1. Chemistry: Stages for inducing chemical reactions 
    * Stage 1: Processing - Conversion of Material into Chemicals, or refinement of existing Chemicals, or conversion of Chemicals into Products. Produces a Filled Ware.
    * Stage 2: Measurement - Calculation of amount of Chemical or Product produced.
        * Substage: Recursion - At this point, Chemical output of Stage 2 may be fed back into Stage 1. Product output must move to Stage 3.
    * Stage 3: Production - Chemical is packaged into Sprite-level Containers.
2. Alchemy: A topological construct in the (Chemicals, Labs)-space that satisifies a setup schema, and can therefore induce chemical reactions in its inputs to produce an output. Certain Alchemys may require Energy from a Forge.
3. Energy: A fuel source for Chemical Reactions. Heat, Gravity, Fluid Flow.
4. Station: A specialized table with a precise, preconfigured grid of zones. Lab components are arranged on the Station to achieve Alchemies. When a valid Alchemy is built, the Sprite may `interact` with the Station to begin the Chemical reaction.

**Semantics: Chemicals**

* Oil, Potion, Tonic, Elixir

**Semantics: Labs**

1. Station (SingleFrame): The work area for rigging ballasts and erecting Alchemies.
2. Wares (Partition: Chemicals): Receptables for Chemicals. Intermediate waypoints for chemicals during Chemistry. Visually represents *Empty* versus *Filled* through Frame Atlas.
    * Boiler, Cylinder, Flask, Funnel
3. Containers (Partition: Chemicals): Items for the output of Chemistry. Part of Sprite inventory. Visually represents *Empty* versus *Filled* through Frame Atlas.
    * Bottles, Vials
4. Connectors: Components for constructing topologies between Converters and Wares. 
    * Pipes (Partition: Orientations)
    * Joints (Partition: Directions)
5. Converters (SingleFrame): Components for inducing reaction.
    * Condenser, Spout, Decanter
6. Ballasts: Component for anchoring Wares and Converters.
    * Arm (Partition: Left, Right)
7. Allocators: Components for producing Containers from Filled Wares.
    * Stand (SingleFrame): Holds a single Bottle.
    * Bench (SingleFrame): Holds three Vials.

**Atlas: Ware**

* columns: `empty`, `oil`, `potion`, `tonic`, `elixir`

**Definition: Symbols**

1. `|`: Rigged
2. `~`: Anchor
3. `-`: Connection (meditated via contiguous Connector structures)
4. `=`: Link (direct connection between Wares and Converters)

*  `|` must always follow `~`, i.e. all Anchorings must resolve to a Rig.
* `|` can be thought of parenthesis that group all terms up to the next `|`, e.g. "Funnel ~ Arm | Station = Flask | Station" denotes a setup where a Funnel is attached to a Arm, with the Arm fixed to the Station. This component links to Flask which is attached directly to the Station.

**Definition: Laboratory Setup Principles**

1. Station: All Ballasts are rigged to the Station. Some Wares rig to the Station.
2. Connetors: All Connectors connect to a Ware or Converters.
3. Ballasts: Ballasts can only anchor Waress and Converters.
4. Wares: All Wares may anchor to a Ballast. Some Wares can rig to the Station.
5. No Containers can rig to the Station with the intermediary of a Allocator.

**Hitbox: LabHitbox**

Wares and Connectors utilize hitboxes to determine whether or not they form an Alchemy, i.e. a topology that implements an Alchemy.

###### Chemistry: Station

The Station is broken up into Quadrants: Q1, Q2, Q3, Q4. Each Quadrant has Rig Zones mapped to different componets of the Lab. 

**Rig Zones**

- Arm: Rig Zone for Arm Ballast
- Basin: Rig Zone for Basins
- Bench: Rig Zone for Benches
- Ware: Rig Zone for Wares and Stand Allocators

###### Chemistry: Models

**Model: Oil**

```yaml
state:
    chromatics: <neutral | red | blue | green | yellow >
```

**Model: Potion**

```yaml
state:
```

**Model: Tonic**

```yaml
state:
```

**Model: elixir**

```yaml
state:
```

###### Chemistry: Products

* Oil Products:
    * Red Dye
    * Blue Dye
    * Green Dye
    * Yellow Dye
    * Buotane
    * Nitrate
* Potion Products:
    * Salve: Weak Health Potion
    * Poultice: Medium Health Potion 
    * Draught: Strong Health Potion
    * Tincture: Poison Potion
* Tonic Products:
    * TODO
* Elixir Products:
    * Toxin: Poison for Weapon
    * Nightshade: Serpent Summon
    * Hex: Magical Explosive

###### Chemistry: Formulae

**Oil: Sources**

* Flower
    * Partition: (red, blue, green, yellow)
    * Chemical Formula: Distillation(flower.state.color) -> Oil(chromatics=flower.state.color)

###### Chemistry: Stage - Processing

1. **Alchemy: Extraction**
    - Energy: Gravity
    - Parts: Funnel, Arm, Flask
    - Alchemy: Funnel ~ Arm | Station = Flask | Station
    - Output: Flask
2. **Alchemy: Distillation**
    - Energy: Heat
    - Parts: Boiler, Arm, Decanter, Condenser, Flask
    - Alchemy: Boiler ~ Arm | Station - Decanter - Condenser ~ Arm | Station - Flask | Station
    - Output: Flask
3. **Alchemy: Reflux**
    - Energy: Heat
    - Parts: Arm, Boiler, Condenser, Thermometer
    - Alchemy: 
        - Configuration 1: Condenser - Boiler ~ Arm | Station
    - Output: Boiler
4. **Alchemy: Sublimation** 
    - Energy: Heat
    - Parts: Arm, Stand, Boiler
    - Alchemy: Configuration 1: Boiler ~ Arm  | Station
    - Output: Boiler

###### Chemistry Stage: Measurment

1. **Graduation**:
    - Input: Flask OR Boiler
    - Energy: Gravity
    - Parts: Arm, Spout, Cylinder
    - Schema: Spout ~ Arm | Station = Cylinder | Station
    - Ouput: Cylinder

###### Chemistry Stage: Production

1. **Distribution**
    - Input: Cylinder
    - Energy: Gravity
    - Parts: Arm, Spout, Boiler, Bench, Bottle
    - Schema: Bottle ~ Stand | Station = Spout ~ Arm | Station
    - Output: Bottles
2. **Division**
    - Input: Cylinder
    - Energy: Gravity
    - Parts: Cage, Vial, Spout, Clamp, Rod
    - Schema: Vial ~ Bench | Station = Spout ~ Arm | Station
    - Output: Vials

##### Architectural Analysis 

TODO

##### Goals

TODO

##### Tasks

TODO
