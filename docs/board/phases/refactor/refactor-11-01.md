#### Refactor: Phase 11.01 - Parcels

##### Specification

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
