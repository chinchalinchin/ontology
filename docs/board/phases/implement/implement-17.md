#### Implement: Phase 17 - Forges

**Overview**

TODO

##### Specification

**Notes**

- Forges requires Fuel. Forges only accept the type of Fuel to which they are keyed.
    - Fuels: Wood, Boutane, Lard 
- When activated, Forges have a Fuel Meter. This Fuel meter is bound to the Forge's `current` and `maximum` fuel fields.
- **Forge Menu**: 
    - dock: 
        - slot(sprite.state.inventory.fuel.<forge-type>)
        - icon(digit, sprite.state.inventory.fuel.<forge-type>)  
        - slot(forge.state.fuel.current)
        - icon(digit, forge.state.fuel.current)
    - dock:
        - button(add):
        - button(remove):


**State: ForgeState**

```yaml
state:
    fuel:
        current: int
        maximum: int
```