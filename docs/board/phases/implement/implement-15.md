#### Implement: Phase 15 - Constructs


##### Specification

###### Category: Constructs

- **Instance: Engines**: Receives Input, Reacts to Fields (Fluids, Gravity, Heat, Wind), Produces Output
    - [Off, Cycle-0, Cycle-1, ... , Cycle-N]
    - `energized: bool`: flipped when reacting to medium.

- **Instance: Forges**: Creates Heat, Initiates with `interact`.
    - [Off, Cycle-0, Cycle-1, ... , Cycle-N]

- **Instance: Machines**: Receives Input, Initiates with `interact`, Produces Output

- **Instance: Munitions**
    - (Direction, Frame)
    - Has a "center of mass". 
        - When `direction == left`: 
            - push up and point of contact to the left of center: `direction = up`
            - push up and point of contact to the right of center: `direction = down`
        - Similarly for other directions, so Munition is "rotated" about its center in order to aim it.
    - Interacting with Munition (intersecting with action proximity radius) spawns Projectiled indexed to Munition, conditional on Sprite inventory.