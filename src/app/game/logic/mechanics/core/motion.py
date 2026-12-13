"""
@domain.logic
@domain.concrete
@app.mechanic
@physics.motion

# Ontology: Source - app.game.logic.mechanics.core.motion

MotionMechanics implementation.
"""
from __future__ import annotations

# Standard Libraries
from typing import (
    Any,
    Optional,
    TYPE_CHECKING
)
import collections
import logging

# Application Libraries
from app.static.semantics import (
    AssetInstances,
    Relations
)
from app.game.logic.modules.motion import (
    FieldCache,
    motive,
    kinematic,
    frictive,
    fields
)
from app.game.logic.mechanics import Mechanic
from app.models.state import DevicePayload

if TYPE_CHECKING:
    from app.game.board import Board

# Cython Libraries
import libs.core.physics.motion as motion
from libs.core.math.space import Space

logger = logging.getLogger(__name__)


class MotionMechanics(Mechanic):
    """Integrates locomotion, environmental fields, and symplectic Euler motion."""
    grid: Space
    cache: Optional[FieldCache]
    _cell_size: int

    def __init__(self, cell_size: int = 64, max_entities: int = 2000):
        super().__init__()
        self._cell_size = cell_size
        self.grid = Space(cell_size=cell_size, max_entities=max_entities)
        self.cache = None

    def set_relation(self, key: str, relation: Any) -> None:
        """Binds injected relations and initializes FieldCache on MaterialIndex."""
        super().set_relation(key, relation)
        if key == Relations.MATERIALS:
            self.cache = FieldCache(
                materials=relation,
                cell_size=self._cell_size
            )

    def update(self,
        board: Board,
        delta: float,
        bus: collections.deque,
        payload: DevicePayload
    ) -> None:
        players = board.instances(AssetInstances.PLAYERS)
        sprites = board.instances(AssetInstances.SPRITES)
        crates = board.instances(AssetInstances.CRATES)
        projectiles = board.instances(AssetInstances.PROJECTILES)
        rafts = board.instances(AssetInstances.RAFTS)

        kinematic.update(players, payload, delta)
        motive.update(sprites, board, delta)
        frictive.update(crates, board, delta)

        all_mutable = players + sprites + crates + projectiles + rafts
        fields.update(
            all_mutable,
            board,
            delta,
            cache=self.cache,
            grid=self.grid
        )
        bodies = [
            (asset.state.position, asset.state.velocity)
            for asset in all_mutable
        ]
        motion.integrate(bodies, delta)