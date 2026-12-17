"""
@domain.test
@test.unit
@workflow.fluids

# Ontology: Tests - tests.unit.app.game.logic.relations.test_terrain

Unit tests for TerrainIndex.
"""
# Standard Libraries
from dataclasses import replace

# External Libraries
import pytest

# Application Libraries
from app.game.logic.relations import TerrainIndex
from app.models.properties import PropertiesSchema

# -----------------------------------------------------

pytestmark = [
    pytest.mark.workflow_fluids
]

# -----------------------------------------------------

def test_shoreline_index_exact_match(mock_terrain_index: TerrainIndex):
    assert mock_terrain_index.resolve("temperate", "water") == "temperate-banks"


def test_shoreline_index_substrate_fallback(
    mock_properties_schema: PropertiesSchema,
):
    shorelines = {
        k: replace(v, fluid=None)
        for k, v in mock_properties_schema.geography.shorelines.items()
    }
    index = TerrainIndex.from_properties(shorelines)

    assert index.resolve("temperate", "unknown-fluid") == "temperate-banks"
    assert index.resolve("temperate", None) == "temperate-banks"


def test_shoreline_index_unmapped_returns_none(
    mock_terrain_index: TerrainIndex,
):
    assert mock_terrain_index.resolve("unregistered-tile", "water") is None
    assert mock_terrain_index.resolve("unregistered-tile", None) is None


def test_shoreline_index_from_properties(
    mock_properties_schema: PropertiesSchema,
):
    index = TerrainIndex.from_properties(
        mock_properties_schema.geography.shorelines
    )
    assert index.resolve("temperate", "water") == "temperate-banks"
    assert index.resolve("unregistered-tile", "water") is None