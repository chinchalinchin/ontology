#### Refactor: Phase 07.07 - Chromatization

**Notes**

- Introduce `clothing` field on Sprite State.
- Differeniate the core components of Sheets (skin, features), from its secondary components (clothing).
    - Only core components should be stacked during initialization. Secondary components should be rendered at runtime, based on the Sprite State.
- Create new grouping of Sheet, akin to Equipment (i.e. implicitly bound to Sprite State), for Clothing.
- Integrate new Sheet partitioning into Crafting (Tailor) system.
- Introduce mechanics for combining the base dimension of Chromatics (white, red, blue, green, yellow) to create secondary, tertiary and quaternary colors for Tailoring.

**Overview**

TODO

##### Specification

###### Properties: Clothing Group

```yaml
sheets:
    <clothing-group-member>:
        <clothing-id>:
            dimensions: *lpc
            hitboxes: null
            actions: lpc-full
            gender: < male | female | androgyne >
            stack: [ <clothing-stack> ]
```

- All Sheets will have a gender, going forward. (Sprites, Pixies, Equipment, etc.)
- Clothing Group Members: accessories, capes, dresses, headwear, jackets, overalls, pants, scarves, shirts, shoes 

###### Model: Clothing

```yaml
state:
    clothing:
        pants: <pants>
        shirt: <shirt>
        dress: <dress>
        overall: <overall>        
        jacket: <jacket>
        scarf: <scarf>
        cape: <cape>
        accessories: [ <accessory> ]
        headwear: <headwear>
```

- Multiple accessories can be worn. All other types of clothing can only be worn one at a time.
- The order of the fields in the example is the order in which they need to be rendered.

###### Mechanics: Chromatics

1. unary colors (white, red, blue, green, yellow): The primary Chromatics.
2. secondary colors (orange, purple): Constructed from 1:1 mixess.
    - orange = yellow + red
    - purple = red + blue
3. tertiary (black, brown): Construted from 1:1:1 mixes
    - black = red + blue + green
    - brown = blue + green + yellow
4. quaternary (gray): Constructed from 1:1:1:1 mixes
    - gray = red + blue + green + white

##### Mechanics: Tailoring

1. raiments: specialized clothing, one-offs
2. garments: hierarchical clothing, defined over partitions

- Females are constrained to wear clothing that filters by `gender = female`. Similary for Males, with `gender = male`. Certain clothing, e.g. `glasses`, specifies `androgyne`, which can be worn by either gender.