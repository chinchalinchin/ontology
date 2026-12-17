#### Refactor: Phase 02.09 - Racialization

TODO

##### Specification

###### Model: Genetics

```yaml
state:
    age: <age>
    genetics:
        phylum: <phylum>
        race: <race>
        hair: <hair>
        facial: <facial>
```

**Components: Skin**

- Skin: torso, head

**Semanitcs: Phylum**

- phylum: human, ghoul, orc, drake, undead, beast

**Semantics: Ages**

- Ages: Baby, Child, Teen, Adult, Mature, Elderly

**Semantics: Gender**

- Genders: male, female, androgyne

**Semantics: Race**

- race: 
    - gendered races:
        - ghoul: gray, white
        - drake: blue, green
        - orc: dark, light
    - gendered, aged races:
        - human: ivory, chocolate, olive
    - androgynous races:
        - beast: boar, faun, minotaur
        - undead: zombie, skeleton

**Behavior: Skin Key Mappings**

- (phylum, race, gender, age)-> (`torso-<phylum>-<race>-<optional: gender>-<optional: age>`, `head-<phylum>-<race>-<optional: gender>-<optional: age>`)

###### Mechanics: Hair

**Hair: Head**

- Genetics: Hair Color (Non-environmental stages)
    - Growth Cycle: Base -> Mature -> Elderly
    - Baby: none
    - Child: black, blonde, brown, red
    - Adult: black, blonde, brown, red
    - Mature: gray
    - Elderly: white
- Specifics: Hair Length (Enviromental stages)
    - Base Growth: None -> Short -> Long -> Unkempt
    - Groom States: 
        - Groomed Growth: Groom State -> Base Growth: Long

**Hair: Eyebrows**

- thick, thin

**Hair: Facial**

Gated on `properties.gender == male, state.age = adult`.

- Base Growth: None -> Stubble -> Beard -> Longbeard 
- Groom States: Moustache, Chinstrap, Handlebar,
    - Groomed Growth: Groom State -> Base Growth: Stubble