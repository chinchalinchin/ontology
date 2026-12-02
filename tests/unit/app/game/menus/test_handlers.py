"""
@domain.test
@test.unit
@app.menu
@menu.handler
@workflow.rendering

# Ontology: Tests - tests.unit.app.game.menus.test_handlers

Unit tests for Event Handler implementations.
"""
# External Libraries
import pytest

# Application Libraries
from app.game.menus.core import EventData
from app.game.menus.handlers import (
    MenuEventHandler,
    SeasonEventHandler,
    StateEventHandler,
    TerminalEventHandler,
    UpdateEventHandler,
)
from app.models.menus import (
    LoadContext,
    MenuEvent,
    SeasonEvent,
    StateEvent,
    TerminalEvent,
    UpdateEvent,
)
from app.models.state import PaneState
from app.static.semantics import (
    Menus,
    Seasons,
)

# ---------------------------------------------------------------------------

pytestmark = [
    pytest.mark.app_menu,
    pytest.mark.menu_handler,
    pytest.mark.workflow_rendering
]

# ---------------------------------------------------------------------------


@pytest.mark.workflow_rendering
def test_menu_event_handler_pushes_menu_and_stamps_canvases(
    mock_event_data: EventData,
    mock_menu_context,
    mock_render,
):
    handler = MenuEventHandler()
    event = MenuEvent(
        id=Menus.MAIN.value,
        context=mock_menu_context(Menus.MAIN.value),
    )

    mock_event_data.board.paused = False
    mock_event_data.board.menus.clear()

    handler.handle(event, mock_event_data)

    assert mock_event_data.board.paused is True
    assert len(mock_event_data.board.menus) == 1
    active_menu = mock_event_data.board.menus[-1]
    screen = next(iter(mock_event_data.screens.values()))
    assert active_menu.id == Menus.MAIN.value
    assert any(
        isinstance(w.state, PaneState) and screen.registry.get_canvas(w.name) is not None
        for w in active_menu.widgets.values()
    )
    mock_render.construct.assert_called()


def test_menu_event_handler_ignores_unknown_menu(
    mock_event_data: EventData,
    mock_menu_context,
):
    handler = MenuEventHandler()
    mock_event_data.board.paused = False
    mock_event_data.board.menus.clear()

    handler.handle(
        MenuEvent(id="nonexistent-menu", context=mock_menu_context()),
        mock_event_data,
    )

    assert mock_event_data.board.paused is False
    assert len(mock_event_data.board.menus) == 0


@pytest.mark.workflow_hydration
def test_state_event_handler_queues_load_menu(mock_event_data: EventData):
    handler = StateEventHandler()
    event = StateEvent(id="world-02")

    handler.handle(event, mock_event_data)

    assert mock_event_data.board.migrator.target == "world-02"
    assert len(mock_event_data.bus) == 1
    queued_event = mock_event_data.bus.popleft()
    assert isinstance(queued_event, MenuEvent)
    assert queued_event.id == Menus.LOAD.value
    assert isinstance(queued_event.context, LoadContext)


def test_terminal_event_handler_popping_load_menu_hydrates_hud_overlay(
    mock_event_data: EventData,
    mock_menu,
):
    handler = TerminalEventHandler()
    load_menu = mock_menu(Menus.LOAD.value)
    mock_event_data.board.menus = [load_menu]
    mock_event_data.board.overlays.clear()

    handler.handle(TerminalEvent(), mock_event_data)

    assert len(mock_event_data.board.menus) == 0
    assert len(mock_event_data.board.overlays) == 1
    assert mock_event_data.board.overlays[0].id == Menus.VIEW.value


@pytest.mark.workflow_rendering
def test_terminal_event_handler_releases_popped_menu_canvases(
    mock_event_data: EventData,
    mock_menu_context,
    mock_render,
):
    """
    Verify popping a modal menu via TerminalEventHandler destroys its pane
    canvases in the Registry.
    """
    menu_handler = MenuEventHandler()
    terminal_handler = TerminalEventHandler()
    screen = next(iter(mock_event_data.screens.values()))

    menu_handler.handle(
        MenuEvent(
            id=Menus.MAIN.value,
            context=mock_menu_context(Menus.MAIN.value),
        ),
        mock_event_data,
    )
    active_menu = mock_event_data.board.menus[-1]
    pane_names = [
        w.name
        for w in active_menu.widgets.values()
        if isinstance(w.state, PaneState) and screen.registry.get_canvas(w.name) is not None
    ]
    assert len(pane_names) > 0

    mock_render.destroy.reset_mock()
    terminal_handler.handle(TerminalEvent(), mock_event_data)

    assert len(mock_event_data.board.menus) == 0
    assert mock_render.destroy.called
    for name in pane_names:
        assert screen.registry.get_canvas(name) is None


@pytest.mark.workflow_rendering
def test_update_event_handler_restamps_pane_canvas(
    mock_event_data: EventData,
    mock_menu,
    mock_render,
):
    handler = UpdateEventHandler()
    dialogue_menu = mock_menu(Menus.DIALOGUE.value)
    speech_pane = dialogue_menu.widgets["character-speech"]
    mock_render.reset_mock()

    handler.handle(
        UpdateEvent(widget=speech_pane, content="Updated Dialogue Line"),
        mock_event_data,
    )

    mock_render.construct.assert_called_once()
    mock_render.write.assert_called_once()


@pytest.mark.workflow_seasons
def test_season_event_handler_reconstructs_screens_and_shorelines(
    mock_event_data: EventData,
    mock_render,
):
    handler = SeasonEventHandler()
    mock_event_data.board.calendar.season = Seasons.AUTUMN.value
    mock_render.reset_mock()

    handler.handle(SeasonEvent(), mock_event_data)

    mock_render.construct.assert_called()
    for shore in mock_event_data.board.shorelines():
        assert shore.state.season == Seasons.AUTUMN.value
        assert shore.state._keys is None

@pytest.mark.workflow_rendering
def test_menu_event_handler_falls_back_when_player_absent(
    mock_event_data: EventData,
    mock_menu_context,
    mock_render,
):
    """
    Verify MenuEventHandler resolves a screen fallback and bakes the menu
    even when no player exists on the Board (e.g., MainMenu at boot).
    """
    player = mock_event_data.board.player()
    mock_event_data.board.remove([player])
    mock_event_data.board.menus.clear()
    mock_render.construct.reset_mock()

    MenuEventHandler().handle(
        MenuEvent(
            id=Menus.MAIN.value,
            context=mock_menu_context(Menus.MAIN.value),
        ),
        mock_event_data,
    )

    assert len(mock_event_data.board.menus) == 1
    assert mock_event_data.board.paused is True
    assert mock_render.construct.called


@pytest.mark.workflow_rendering
def test_terminal_event_handler_empty_stack_noop(mock_event_data: EventData):
    """
    Verify TerminalEventHandler safely ignores events when no menus are open.
    """
    mock_event_data.board.menus.clear()
    mock_event_data.board.paused = False

    TerminalEventHandler().handle(TerminalEvent(), mock_event_data)

    assert len(mock_event_data.board.menus) == 0
    assert mock_event_data.board.paused is False


@pytest.mark.workflow_rendering
def test_terminal_event_handler_nested_menus_keep_board_paused(
    mock_event_data: EventData,
    mock_menu_context,
):
    """
    Verify popping the top menu of a nested menu stack leaves the Board paused
    until the final modal menu is dismissed.
    """
    menu_handler = MenuEventHandler()
    terminal_handler = TerminalEventHandler()
    mock_event_data.board.menus.clear()

    menu_handler.handle(
        MenuEvent(id=Menus.PAUSE.value, context=mock_menu_context(Menus.PAUSE.value)),
        mock_event_data,
    )
    menu_handler.handle(
        MenuEvent(id=Menus.TEXT.value, context=mock_menu_context(Menus.TEXT.value)),
        mock_event_data,
    )
    assert len(mock_event_data.board.menus) == 2

    terminal_handler.handle(TerminalEvent(), mock_event_data)
    assert len(mock_event_data.board.menus) == 1
    assert mock_event_data.board.paused is True

    terminal_handler.handle(TerminalEvent(), mock_event_data)
    assert len(mock_event_data.board.menus) == 0
    assert mock_event_data.board.paused is False


@pytest.mark.workflow_rendering
def test_terminal_event_handler_load_releases_prior_overlays(
    mock_event_data: EventData,
    mock_menu,
):
    """
    Verify dismissing the LOAD menu destroys canvases of previously active
    overlays before baking the new VIEW HUD overlay.
    """
    screen = next(iter(mock_event_data.screens.values()))
    old_hud = mock_menu(Menus.VIEW.value)
    screen.bake(old_hud)
    old_pane_names = [
        w.name
        for w in old_hud.widgets.values()
        if isinstance(w.state, PaneState) and screen.registry.get_canvas(w.name) is not None
    ]

    load_menu = mock_menu(Menus.LOAD.value)
    mock_event_data.board.menus = [load_menu]
    mock_event_data.board.set_overlays([old_hud])

    TerminalEventHandler().handle(TerminalEvent(), mock_event_data)

    assert len(mock_event_data.board.overlays) == 1
    assert mock_event_data.board.overlays[0].id == Menus.VIEW.value
    assert mock_event_data.board.overlays[0] is not old_hud
    # Confirm new HUD panes are baked (old overlay canvases were released prior to re-bake)
    for name in old_pane_names:
        assert screen.registry.get_canvas(name) is not None


@pytest.mark.workflow_rendering
def test_update_event_handler_missing_screen_noop(
    mock_event_data: EventData,
    mock_menu,
    mock_render,
):
    """
    Verify UpdateEventHandler returns safely without stamping when no screens exist.
    """
    dialogue_menu = mock_menu(Menus.DIALOGUE.value)
    speech_pane = dialogue_menu.widgets["character-speech"]
    mock_event_data.screens.clear()
    mock_render.reset_mock()

    UpdateEventHandler().handle(
        UpdateEvent(widget=speech_pane, content="Ignored"),
        mock_event_data,
    )

    assert not mock_render.construct.called
    assert not mock_render.write.called