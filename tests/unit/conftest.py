"""
@domain.test
@test.config

# Ontology: Tests - tests.unit.conftest

Unit test configuration.
"""
# Standard Libraries
import sys
import os
from pathlib import Path

# External Libraries
import pytest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["SDL_RENDER_DRIVER"] = "software"

UNIT_DIR = Path(__file__).resolve().parent
ROOT_DIR = UNIT_DIR.parent.parent

# Inject src/ into Python path prior to local imports
sys.path.insert(0, str(ROOT_DIR / "src"))

pytest_plugins = [
    "tests.unit.fixtures.schemas",
    "tests.unit.fixtures.assets",
    "tests.unit.fixtures.components",
    "tests.unit.fixtures.menus",
    "tests.unit.fixtures.services",
    "tests.unit.fixtures.structures",
]

@pytest.fixture(scope="session")
def testbed():
    return "world-testbed"

@pytest.fixture(autouse=True)
def patch_app_settings(monkeypatch, tmp_path: Path):
    """
    Overrides settings and isolates save-state output to an ephemeral tmp_path.
    """
    monkeypatch.setattr("app.static.settings.SAVE_DIR", tmp_path / "saves")
    monkeypatch.setattr("app.static.settings.LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr("app.static.settings.DUMP_DIR", tmp_path / "dumps")