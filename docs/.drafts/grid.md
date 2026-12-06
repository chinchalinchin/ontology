#### Tile: Grid

A Grid is a special Tile reserved for use in the [Editor Menu](./06-widgets.md#menu-data). It is used as an overlay in the Editor, to create a spatial grid that can be traversed through focus. 

!!! @TODO(05)
    Reatlasing of Grid Tiles needs to occur.

There must be precisely *two* Grid tiles:

* `focus`: A Grid Tile to represent active selections.
* `cell`: A Grid Tile to represent idle selections.

**Frame: SingleFrame**

* `keys(id, state): returns [ (id, 0, 0) ]`
* `index(id, properties): returns { id: (0, 0, properties.dimension.w, properties.dimensions.l) }`
