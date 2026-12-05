#### Implement: Phase 12 - Chemistry

**Overview**

TODO

##### Specification

**Semantics: Chemicals**

- Chemicals: Oil, Potion, Elixir, Tonic

**Semantics: Labs**

- Ware (Partition: Chemicals): 
    - Beaker, Boiler, Cylinder, Flask, Funnel
- Containers (Partition: Chemicals): 
    - Bottle, Vial, Tube 
- Connectors: 
    - Pipes (Partition: Orientations)
    - Joints (Partition: Directions)
- Converters (SingleFrame): 
    - Condenser, Spout, Decanter
- Sensors (SingleFrame): 
    - Thermometer
- Ballasts: 
    - Clamp (Partition: Left, Right)
    - Rod (Partition: Left, Right)
    - Stand (SingleFrame)
    - Rack (SingleFrame)
    - Cage (SingleFrame)
    - Bench (SingleFrame)

**Definitions**

- `~`: Anchor
- `->`: Connection

###### Chemistry Stage: Processes

- Extraction
    - Principle: Gravity
    - Parts: Funnel, Clamp, Rod, Flask
    - Schema: Funnel ~ Clamp ~ Rod -> Flask
    - Output: Flask
- Distillation
    - Principle: Heat
    - Parts: Boiler, Clamp, Rod, Decanter, Condenser, Flask, Thermometer
    - Schema: Thermometer -> Boiler ~ Clamp ~ Rod -> Decanter -> Condenser -> Flask
    - Output: Flask
- Reflux
    - Principle: Heat
    - Parts: Rack, Boiler, Condenser, Thermometer
    - Schema: Thermometer -> Boiler ~ Rack -> Condenser
    - Output: Boiler
- Sublimation 
    - Principle: Heat
    - Parts: Rack, Flask
    - Schema: Rack ~ Flask 
    - Output: Flask

###### Chemistry Stage: Measurment

- Transference:
    - Input: Flask || Boiler
    - Parts: Clamp, Rod, Spout
    - Schema: Clamp, Rod, Spout, Cylinder
    - Ouput: Cylinder

###### Chemistry Stage: Production

- Allocation
    - Input: Cylinder
    - Parts: Bench, Flask, Tube, Spout, Clamp, Rod
    - Schema: Bench ~ Tube -> Spout ~ Clamp ~ Rod
    - Output: Tubes
- Distribution
    - Input: Cylinder
    - Parts: Clamp, Rod, Spout, Boiler, Bench, Bottle
    - Schema: Bench ~ Bottle -> Spout ~ Clamp ~ Rod
    - Output: Bottles
- Division:
    - Input: Cylinder
    - Parts: Cage, Vial, Spout, Clamp, Rod
    - Schema: Cage ~ Vial -> Spout ~ Clamp ~ Rod
    - Output: Vials

##### Architectural Analysis 

TODO

##### Goals

TODO

##### Tasks

TODO
