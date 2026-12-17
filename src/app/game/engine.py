"""
@domain.system
@app.core
@app.component

# Ontology: Source - app.game.engine

Package for core game loop.

## TODOs

1. `self.handlers` should be injected from above.

"""
# Standard Libraries
import time
import collections
from typing import (
    List, 
    Dict
)
import logging

# Application Libraries
import app.static.settings as settings
from app.game.board import Board
from app.game.logic.mechanics import Mechanic
from app.game.screen import Screen
from app.services.generators.menus.provider import Provider
from app.models.menus import (
    MenuEvent, 
    TerminalEvent, 
    UpdateEvent,
    StateEvent,
    SeasonEvent,
    NewEvent
)
from app.game.menus.core import EventData
from app.game.menus.handlers import (
    MenuEventHandler,
    StateEventHandler,
    TerminalEventHandler,
    SeasonEventHandler,
    UpdateEventHandler,
    NewEventHandler,
    EventHandler
)

# Cython Libraries
from libs.graphics.registry import Registry

logger = logging.getLogger(__name__)

class Engine:
    """
    ## Engine

    Class for running the game loop and performing framerate calculations.
    """
    board: Board
    screens: Dict[str, Screen]
    core: List[Mechanic]
    world: List[Mechanic]
    bus: collections.deque
    provider: Provider
    registry: Registry
    running: bool
    data: EventData
    handlers: Dict[type, EventHandler]

    def __init__(self, 
        board: Board, 
        screens: Dict[str, Screen], 
        core: List[Mechanic],
        world: List[Mechanic],
        provider: Provider,
        registry: Registry = None
    ):
        self.board = board
        self.screens = screens
        self.core = core
        self.world = world
        self.provider = provider
        self.registry = registry
        self.bus = collections.deque()
        self.running = False
        
        # Package Engine dependencies for Event Handler distribution
        self.data = EventData(
            board=self.board,
            screens=self.screens,
            provider=self.provider,
            bus=self.bus
        )

        
        # Route Event classes to their Strategy implementation
        self.handlers = {
            MenuEvent: MenuEventHandler(),
            StateEvent: StateEventHandler(),
            NewEvent: NewEventHandler(),
            TerminalEvent: TerminalEventHandler(),
            UpdateEvent: UpdateEventHandler(),
            SeasonEvent: SeasonEventHandler()
        }


    def _drain(self) -> None:
        """
        Drains the event bus and routes events to their handlers.
        """
        while self.bus:
            event = self.bus.popleft()
            handler = self.handlers.get(type(event))
            
            if not handler:
                logger.warning(f"No Event Handler registered for type: {type(event)}")
                continue
            
            handler.handle(event, self.data)


    def _play(self, delta) -> None:
        """
        Apply Mechanics.
        """
        payload = self.board.device.poll()
        for mechanic in self.core:
            mechanic.update(self.board, delta, self.bus, payload)

        if not self.board.paused and self.board.loaded:
            for mechanic in self.world:
                mechanic.update(self.board, delta, self.bus, payload)


    def _render(self) -> None:
        """
        Render Assets.
        """
        player = self.board.player()
        
        # Trap the rendering flow if we are in MainMenu or Loading mode
        if not self.board.loaded or not player:
            screen = next(iter(self.screens.values()))
            screen.clear()
            screen.interface(self.board.menus, self.board.overlays)
            screen.present()
            return
            
        screen = self.screens[player.state.layer]
        screen.clear()
        screen.draw(
            self.board.renderables(player.state.layer), 
            player.state.position,
            player.dimensions
        )
        screen.interface(
            self.board.menus, 
            self.board.overlays
        )
        screen.present()


    def _telemetry(self, 
        frames: int, 
        updates: int, 
        start: float, 
        ticks: int  = settings.TELEMETRY_TICKS
    ) -> bool:
        """
        Returns True if telemetry was logged.
        """
        if frames % ticks == 0:
            elapsed = time.perf_counter() - start
            avg_fps = frames / elapsed
            avg_ups = updates / elapsed
            
            logger.info(
                f"Avg FPS: {avg_fps:.1f} |"
                f"Avg UPS: {avg_ups:.1f}"
            )
            return True
        return False


    def start(self, 
        delta: float = 1.0 / settings.TARGET_FPS,
        spin: float = settings.SPIN_RATE
    ) -> None:
        """Runs the fixed-timestep simulation loop and frame pacing until stopped."""
        logger.info("Entering Game Loop...")

        accumulator = 0.0
        last_time = time.perf_counter()

        telemetry_frames = 0
        telemetry_updates = 0
        telemetry_start_time = last_time

        self.running = True
        while self.running:
            current_time = time.perf_counter()
            frame_time = min(current_time - last_time, settings.MAX_FRAME_TIME)
            last_time = current_time
            accumulator += frame_time

            # Pump OS event queue once per render frame so SDL_QUIT is handled
            # immediately and window events stay drained even on 0-substep frames.
            if self.board.device is not None and self.board.device.pump():
                logger.info("Quit signal received from input device.")
                self.running = False
                break
            
            # Fixed-timestep Logic Updates
            while accumulator >= delta:
                self._play(delta)
                self._drain()

                accumulator -= delta
                telemetry_updates += 1

            self._render()
            telemetry_frames += 1

            #  Hybrid Pacing (Sleep + Spin)
            work_time = time.perf_counter() - current_time
            sleep_time = delta - work_time
            
            if sleep_time > 0:
                if sleep_time > spin:
                    time.sleep(sleep_time - spin)
                
                while (time.perf_counter() - current_time) < delta:
                    time.sleep(spin)

            if self._telemetry(
                telemetry_frames,
                telemetry_updates, 
                telemetry_start_time
            ):
                telemetry_frames = 0
                telemetry_updates = 0
                telemetry_start_time = time.perf_counter()

                
    def stop(self) -> None:
        """
        Stops the game loop, drains active screens, destroys screen canvas textures,
        clears registry caches, and releases board references.
        """
        logger.info("Stopping Engine and releasing resources...")
        self.running = False
        self.bus.clear()

        if self.registry is not None:
            self.registry.clear()

        for screen in list(self.screens.values()):
            screen.destroy()
            
        self.screens.clear()

        if self.board is not None:
            self.board.clear()

    # --------------------------------------------------------- 
    
    def get_mechanic(self, cls: type) -> Mechanic:
        """Retrieves a mechanic by class from the engine pipeline."""
        return next((m for m in self.core + self.world if isinstance(m, cls)), None)
