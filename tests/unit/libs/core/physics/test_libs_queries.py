"""
@domain.test
@test.unit
@app.library
@physics.space
@workflow.collisions

# Ontology: Tests - tests.unit.libs.core.physics.test_queries

Unit tests for the Cython Physics Spatial Query Library.
"""
# External Libraries
import pytest

# Cython Libraries
from libs.core.models import (
    Dimensions,
    Hitbox,
    Position,
)
import libs.core.physics.queries as queries

# -----------------------------------------------------

pytestmark = [
    pytest.mark.app_library,
    pytest.mark.physics_space,
    pytest.mark.workflow_collisions,
]

# ----------------------------------------------------------------------------------------
# ENTITY HITBOX QUERIES
# ----------------------------------------------------------------------------------------


def test_queries_pairs_overlap_and_guards(mock_space_grid):
    hb = Hitbox(Position(0, 0), Dimensions(32, 32))
    p1 = (0, 10, 10, 32, 32, [hb])
    p2 = (1, 20, 20, 32, 32, [hb])
    p3 = (2, 200, 200, 32, 32, [hb])

    assert queries.pairs([p1, p2, p3], mock_space_grid) == [(0, 1)]
    assert queries.pairs([], mock_space_grid) == []
    assert queries.pairs([p1], mock_space_grid) == []


def test_queries_pairs_compound_hitboxes_and_degenerate_skip(mock_space_grid):
    hb_a1 = Hitbox(Position(0, 0), Dimensions(10, 10))
    hb_a2 = Hitbox(Position(100, 0), Dimensions(20, 20))
    hb_b1 = Hitbox(Position(200, 0), Dimensions(10, 10))
    hb_b2 = Hitbox(Position(110, 5), Dimensions(20, 20))
    hb_zero = Hitbox(Position(110, 5), Dimensions(0, 20))

    p1 = (0, 0, 0, 32, 32, [hb_a1, hb_a2])
    p2 = (1, 0, 0, 32, 32, [hb_b1, hb_b2])
    p3 = (2, 0, 0, 32, 32, [hb_zero])
    p4 = (3, 0, 0, 32, 32, [])

    assert queries.pairs([p1, p2, p3, p4], mock_space_grid) == [(0, 1)]


def test_queries_bipartite_hitboxes_excludes_same_group_pairs(mock_space_grid):
    hb = Hitbox(Position(0, 0), Dimensions(32, 32))
    dynamics = [
        (0, 10, 10, 32, 32, [hb]),
        (1, 15, 15, 32, 32, [hb]),
        (2, 300, 300, 32, 32, [hb]),
    ]
    statics = [
        (0, 20, 20, 32, 32, [hb]),
        (1, 25, 25, 32, 32, [hb]),
        (2, 500, 500, 32, 32, [hb]),
    ]

    pairs = set(queries.bipartite_hitboxes(dynamics, statics, mock_space_grid))
    assert pairs == {(0, 0), (0, 1), (1, 0), (1, 1)}

    assert queries.bipartite_hitboxes([], statics, mock_space_grid) == []
    assert queries.bipartite_hitboxes(dynamics, [], mock_space_grid) == []


def test_queries_bipartite_hitboxes_compound(mock_space_grid):
    dyn = [(
        0, 0, 0, 32, 32,
        [
            Hitbox(Position(0, 0), Dimensions(10, 10)),
            Hitbox(Position(100, 0), Dimensions(20, 20)),
        ],
    )]
    stat = [(
        0, 0, 0, 32, 32,
        [
            Hitbox(Position(200, 0), Dimensions(10, 10)),
            Hitbox(Position(110, 5), Dimensions(20, 20)),
        ],
    )]

    assert queries.bipartite_hitboxes(dyn, stat, mock_space_grid) == [(0, 0)]


def test_queries_populate_and_query_statics_persistent_grid(mock_space_grid):
    hb = Hitbox(Position(0, 0), Dimensions(32, 32))
    statics = [
        (0, 100, 100, 32, 32, [hb]),
        (1, 300, 300, 32, 32, [hb]),
    ]
    queries.populate_statics(statics, mock_space_grid)

    dyn_pass_1 = [
        (0, 110, 110, 32, 32, [hb]),
        (1, 110, 110, 32, 32, []),
        (2, 110, 110, 32, 32, [Hitbox(Position(0, 0), Dimensions(0, 32))]),
    ]
    assert queries.query_statics(dyn_pass_1, statics, mock_space_grid) == [(0, 0)]

    dyn_pass_2 = [(0, 310, 310, 32, 32, [hb])]
    assert queries.query_statics(dyn_pass_2, statics, mock_space_grid) == [(0, 1)]

    assert queries.query_statics([], statics, mock_space_grid) == []
    queries.populate_statics([], mock_space_grid)
    assert queries.query_statics(dyn_pass_2, statics, mock_space_grid) == []


# ----------------------------------------------------------------------------------------
# ENVIRONMENT & BOUNDING QUERIES
# ----------------------------------------------------------------------------------------


def test_queries_bipartite_bounds_compound_and_guards(mock_space_grid):
    assets = [
        (
            0, 0, 0, 32, 32,
            [
                Hitbox(Position(0, 0), Dimensions(10, 10)),
                Hitbox(Position(100, 0), Dimensions(20, 20)),
            ],
        ),
        (
            1, 300, 300, 32, 32,
            [Hitbox(Position(0, 0), Dimensions(32, 32))],
        ),
    ]
    targets = [
        (0, 110, 5, 16, 16),
        (1, 500, 500, 16, 16),
    ]

    assert queries.bipartite_bounds(assets, targets, mock_space_grid) == [(0, 0)]
    assert queries.bipartite_bounds([], targets, mock_space_grid) == []
    assert queries.bipartite_bounds(assets, [], mock_space_grid) == []


def test_queries_populate_and_query_bounds_persistent_grid(mock_space_grid):
    hb = Hitbox(Position(0, 0), Dimensions(32, 32))
    bounds = [
        (0, 0, 0, 16, 128),
        (1, 200, 0, 16, 128),
    ]
    queries.populate_bounds(bounds, mock_space_grid)

    assert queries.query_bounds([(0, 10, 20, 32, 32, [hb])], bounds, mock_space_grid) == [(0, 0)]
    assert queries.query_bounds([(0, 190, 20, 32, 32, [hb])], bounds, mock_space_grid) == [(0, 1)]
    assert queries.query_bounds([(0, 80, 20, 32, 32, [hb])], bounds, mock_space_grid) == []
    assert queries.query_bounds([(0, 10, 20, 32, 32, [])], bounds, mock_space_grid) == []
    assert queries.query_bounds([], bounds, mock_space_grid) == []

    queries.populate_bounds([], mock_space_grid)
    assert queries.query_bounds([(0, 10, 20, 32, 32, [hb])], [], mock_space_grid) == []


def test_queries_query_bounds_elevation_filter(mock_space_grid):
    hb = Hitbox(Position(0, 0), Dimensions(32, 32))
    targets = [
        (0, 10, 10, 32, 32, 0),
        (1, 10, 10, 32, 32, 1),
        (2, 10, 10, 32, 32, 2),
    ]
    assets = [
        (0, 12, 12, 32, 32, [hb]),
        (1, 12, 12, 32, 32, [hb]),
    ]
    queries.populate_bounds(targets, mock_space_grid)

    matches = queries.query_bounds(
        assets,
        targets,
        mock_space_grid,
        asset_elevs=[1, 0],
    )
    assert matches == [(0, 1), (1, 0)]

    no_match = queries.query_bounds(
        [(0, 12, 12, 32, 32, [hb])],
        targets,
        mock_space_grid,
        asset_elevs=[3],
    )
    assert no_match == []