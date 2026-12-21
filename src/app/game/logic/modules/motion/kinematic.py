"""
@domain.logic
@app.module
@physics.motion

# Ontology: Source - app.game.logic.modules.motion.kinematic

Kinematic module for MotionMechanics.
"""
# Standard Libraries
from typing import List

# Application Libraries
from app.assets.base import Asset
from app.models.state.devices import DevicePayload
from app.static.semantics import PlayerGoals

# Cython Libraries
import libs.core.physics.motion as motion


def update(players: List[Asset], payload: DevicePayload, delta: float) -> None:
    """
    Snaps axis and applies velocity to kinematic player entities without generating impulses.
    """
    for player in players:
        if player.state.mutators.triggers.falling:
            continue

        ix, iy = 0.0, 0.0
        if PlayerGoals.UP in payload.world.goals:
            iy -= 1.0
        if PlayerGoals.DOWN in payload.world.goals:
            iy += 1.0
        if PlayerGoals.LEFT in payload.world.goals:
            ix -= 1.0
        if PlayerGoals.RIGHT in payload.world.goals:
            ix += 1.0

        motion.kinematics(player.state.velocity, ix, iy, player.state.character.speed)