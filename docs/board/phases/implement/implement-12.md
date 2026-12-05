#### Implement: Phase 12 - Chemistry

**Overview**

Create a system that allows the user to experiment with configurations and find "Alchemies" that produce chemical reactions.

##### Specification

**Definitions**

- Chemistry: Stages for inducing chemical reactions - Processing, Measurement, Production
- Alchemy: A topological construct in the (Chemicals, Labs)-space that satisifies a certain schema, and can therefore induce chemical reactions in its inputs to produce an output, when energy is present.
- Energy: A source of latent energy. Heat, Gravity, Fluid Flow.

**Semantics: Chemicals**

- Chemicals: Oil, Potion, Elixir, Tonic

**Semantics: Labs**

- Station (SingleFrame): The work area for rigging ballasts and erecting Alchemies.
- Ware (Partition: Chemicals): Receptables for chemicals.
    - Beaker, Boiler, Cylinder, Flask, Funnel
- Containers (Partition: Chemicals): Sprite items.
    - Bottles, Vials, Tubes 
- Connectors: Components for constructing topologies. 
    - Pipes (Partition: Orientations)
    - Joints (Partition: Directions)
- Converters (SingleFrame): Components for inducing reaction.
    - Condenser, Spout, Decanter
- Sensors (SingleFrame): Decorative/vanity components (for nwo)
    - Thermometer
- Ballasts: Components for anchoring Wares and Containers.
    - RightArm (SingleFrame)
    - LeftArm (SingleFrame)
    - Stand (SingleFrame)
    - Rack (SingleFrame)
    - Cage (SingleFrame)
    - Bench (SingleFrame)

- Note: Ballasts would simplify by picking one direction for the arm. 

**Symbols**

- `|`: Rigged
- `~`: Anchor
- `->`: Connection

**Principles**

- Station: All Ballasts are rigged to the Station.
- Ballasts: All Connectors connect to a Ware, Container, Converter or Sensor.
- Ballasts: Ballasts only anchor Wares, Containers and Convertors.
- Wares & Containers: All Wares and Containers anchor to a Ballast.

###### Chemistry Stage: Processing

- Extraction
    - Principle: Gravity
    - Parts: Funnel, Arm, Flask
    - Alchemy: Funnel ~ Arm | Station -> Flask ~ Rack | Station
    - Output: Flask
- Distillation
    - Principle: Heat
    - Parts: Boiler, Arm, Decanter, Condenser, Flask, Thermometer
    - Alchemy: Thermometer -> Boiler ~ Arm | Station -> Decanter -> Condenser ~ Arm | Station -> Flask ~ Rack | Station
    - Output: Flask
- Reflux
    - Principle: Heat
    - Parts: Rack, Boiler, Condenser, Thermometer
    - Alchemy: Thermometer -> Boiler ~ Rack | Station -> Condenser
    - Output: Boiler
- Sublimation 
    - Principle: Heat
    - Parts: Rack, Flask
    - Alchemy: Flask ~ Rack | Station 
    - Output: Flask

###### Chemistry Stage: Measurment

- Transference:
    - Input: Flask OR Boiler
    - Parts: Arm, Spout, Cylinder
    - Schema: Spout ~ Arm | Station ->  Cylinder ~ Rack | Station
    - Ouput: Cylinder

###### Chemistry Stage: Production

- Allocation
    - Input: Cylinder
    - Parts: Bench, Flask, Tube, Spout, Arm
    - Schema: Tube ~ Bench | Station-> Spout ~ Arm | Station
    - Output: Tubes
- Distribution
    - Input: Cylinder
    - Parts: Arm, Spout, Boiler, Bench, Bottle
    - Schema: Bottle ~ Bench | Station -> Spout ~ Arm | Station
    - Output: Bottles
- Division:
    - Input: Cylinder
    - Parts: Cage, Vial, Spout, Clamp, Rod
    - Schema: Vial ~ Cage | Station -> Spout ~ Arm | Station
    - Output: Vials

##### Architectural Analysis 

TODO

##### Goals

TODO

##### Tasks

TODO
