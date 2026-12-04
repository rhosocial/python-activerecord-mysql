# tests/rhosocial/activerecord_mysql_test/feature/partition/test_partition_suggestions.py
"""Offline contract tests for the 8 MySQL partition suggestion methods.

No server is needed: the dialect's own formatters render each suggestion's
expression chain, so these tests verify both the tri-state shape and that the
returned nodes are real MySQL statements/clauses rather than hand-built SQL.
"""

import dataclasses

import pytest
from rhosocial.activerecord.backend.expression import (
    Column,
    DropTableStatement,
    PartitionByRangeClause,
)
from rhosocial.activerecord.backend.expression.statements import PartitionDefinitionExpression
from rhosocial.activerecord.backend.suggestion import (
    PartitionAddSuggestion,
    PartitionBuildSuggestion,
    PartitionDropSuggestion,
    PartitionMergeSuggestion,
    PartitionRequest,
    PartitionRetentionSuggestion,
    PartitionSplitSuggestion,
    PartitionTableAlterSuggestion,
    PartitionTableDropSuggestion,
)
from rhosocial.activerecord.backend.suggestion.definitions import PartitionSuggestionOutcome
from rhosocial.activerecord.backend.suggestion.protocols import (
    PartitionAddSuggestionSupport,
    PartitionBuildSuggestionSupport,
    PartitionDropSuggestionSupport,
    PartitionMergeSuggestionSupport,
    PartitionRetentionSuggestionSupport,
    PartitionSplitSuggestionSupport,
    PartitionTableAlterSuggestionSupport,
    PartitionTableDropSuggestionSupport,
)

from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect
from rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition import (
    MySQLAddPartitionExpression,
    MySQLCoalescePartitionExpression,
    MySQLDropPartitionExpression,
    MySQLPartitionByHash,
    MySQLPartitionByKey,
    MySQLPartitionByList,
    MySQLPartitionByListColumns,
    MySQLPartitionByRange,
    MySQLPartitionByRangeColumns,
    MySQLPartitionValue,
    MySQLRemovePartitioningExpression,
    MySQLReorganizePartitionExpression,
)

PROTOCOLS = (
    ("build", PartitionBuildSuggestionSupport, PartitionBuildSuggestion),
    ("add", PartitionAddSuggestionSupport, PartitionAddSuggestion),
    ("drop", PartitionDropSuggestionSupport, PartitionDropSuggestion),
    ("retention", PartitionRetentionSuggestionSupport, PartitionRetentionSuggestion),
    ("table_drop", PartitionTableDropSuggestionSupport, PartitionTableDropSuggestion),
    ("table_alter", PartitionTableAlterSuggestionSupport, PartitionTableAlterSuggestion),
    ("split", PartitionSplitSuggestionSupport, PartitionSplitSuggestion),
    ("merge", PartitionMergeSuggestionSupport, PartitionMergeSuggestion),
)


@pytest.fixture
def dialect():
    return MySQLDialect(version=(8, 0, 0))


_STRATEGY_WORDS = (
    "RANGE",
    "RANGE COLUMNS",
    "LIST",
    "LIST COLUMNS",
    "HASH",
    "LINEAR HASH",
    "KEY",
    "LINEAR KEY",
)

_REQUEST_FACTORIES = {
    "build": PartitionRequest.for_build,
    "add": PartitionRequest.for_add,
    "drop": PartitionRequest.for_drop,
    "split": PartitionRequest.for_split,
    "merge": PartitionRequest.for_merge,
    "retention": PartitionRequest.for_retention,
    "table_alter": PartitionRequest.for_table_alter,
    "table_drop": PartitionRequest.for_table_drop,
}


def _strategy(dialect, word):
    """A strategy clause carrying the given MySQL word.

    Core offers only the three base RANGE/LIST/HASH clause classes; MySQL's
    COLUMNS and LINEAR variants share the same shape, so the clause word is
    overridden here. The suggestion methods read the word off the clause.
    """
    clause = PartitionByRangeClause(dialect, [Column(dialect, "id")])
    clause.method = word
    clause.word = word
    return clause


def _request(intent, dialect, word, **fields):
    """Build a PartitionRequest for one lifecycle verb."""
    return _REQUEST_FACTORIES[intent](_strategy(dialect, word), **fields)


def _range(dialect, name, bound):
    return PartitionDefinitionExpression(
        dialect, name=name, less_than=[MySQLPartitionValue(dialect, bound)]
    )


def _list(dialect, name, value):
    return PartitionDefinitionExpression(
        dialect, name=name, in_values=[MySQLPartitionValue(dialect, value)]
    )


def _sql(operations):
    return " ".join(expr.to_sql()[0] for expr in operations)


def test_dialect_satisfies_all_eight_protocols(dialect):
    for _name, protocol, _dataclass in PROTOCOLS:
        assert isinstance(dialect, protocol)


def test_suggestion_values_are_frozen_dataclasses(dialect):
    for name, _protocol, cls in PROTOCOLS:
        suggestion = getattr(dialect, f"suggest_partition_{name}")(_request(name, dialect, "RANGE"))
        assert isinstance(suggestion, cls)
        assert dataclasses.is_dataclass(suggestion)
        with pytest.raises(dataclasses.FrozenInstanceError):
            suggestion.operations = False


def test_build_returns_real_partition_by_clauses(dialect):
    definitions = [_range(dialect, "p0", 100), _range(dialect, "p1", 200)]
    list_definitions = [_list(dialect, "p0", "a"), _list(dialect, "p1", "b")]
    cases = (
        ("RANGE", definitions, MySQLPartitionByRange),
        ("RANGE COLUMNS", definitions, MySQLPartitionByRangeColumns),
        ("LIST", list_definitions, MySQLPartitionByList),
        ("LIST COLUMNS", list_definitions, MySQLPartitionByListColumns),
    )
    for word, partition_definitions, clause_class in cases:
        request = _request(
            "build",
            dialect,
            word,
            keys=[Column(dialect, "id")],
            definitions=partition_definitions,
            requested=("strategy", "keys", "definitions"),
        )
        suggestion = dialect.suggest_partition_build(request)
        assert len(suggestion.operations) == 1
        assert isinstance(suggestion.operations[0], clause_class)
        assert "PARTITION BY" in _sql(suggestion.operations)
    for word, clause_class in (
        ("HASH", MySQLPartitionByHash),
        ("LINEAR HASH", MySQLPartitionByHash),
        ("KEY", MySQLPartitionByKey),
        ("LINEAR KEY", MySQLPartitionByKey),
    ):
        request = _request(
            "build",
            dialect,
            word,
            keys=[Column(dialect, "id")],
            count=4,
            requested=("strategy", "keys", "count"),
        )
        suggestion = dialect.suggest_partition_build(request)
        assert len(suggestion.operations) == 1
        assert isinstance(suggestion.operations[0], clause_class)
        assert "PARTITION BY" in _sql(suggestion.operations)
    assert "LINEAR HASH" in _sql(
        dialect.suggest_partition_build(
            _request(
                "build",
                dialect,
                "LINEAR HASH",
                keys=[Column(dialect, "id")],
                count=4,
                requested=("strategy", "keys", "count"),
            )
        ).operations
    )


def test_build_declines_unknown_strategy(dialect):
    suggestion = dialect.suggest_partition_build(
        PartitionRequest.for_build("SPATIAL", keys=[Column(dialect, "id")], requested=("strategy",))
    )
    assert suggestion.operations is False
    assert (
        dialect.suggest_partition_build(
            _request("build", dialect, "RANGE", requested=("strategy", "keys", "definitions"))
        ).operations
        is False
    )


def test_table_drop_is_drop_table_statement(dialect):
    suggestion = dialect.suggest_partition_table_drop(
        _request("table_drop", dialect, "RANGE", table="t")
    )
    assert len(suggestion.operations) == 1
    assert isinstance(suggestion.operations[0], DropTableStatement)
    assert _sql(suggestion.operations).upper().startswith("DROP TABLE")
    assert (
        dialect.suggest_partition_table_drop(_request("table_drop", dialect, "RANGE")).operations
        is False
    )


def test_table_alter_remove_and_coalesce(dialect):
    remove = dialect.suggest_partition_table_alter(
        _request(
            "table_alter", dialect, "RANGE", table="t", requested=("table", "strategy", "count")
        )
    )
    assert isinstance(remove.operations[0], MySQLRemovePartitioningExpression)
    assert "REMOVE PARTITIONING" in _sql(remove.operations)

    coalesce = dialect.suggest_partition_table_alter(
        _request(
            "table_alter",
            dialect,
            "HASH",
            table="t",
            mode="coalesce",
            count=2,
            requested=("table", "strategy", "count"),
        )
    )
    assert isinstance(coalesce.operations[0], MySQLCoalescePartitionExpression)
    assert "COALESCE PARTITION 2" in _sql(coalesce.operations)

    # COALESCE has no RANGE/LIST meaning, and a missing count is refused.
    assert (
        dialect.suggest_partition_table_alter(
            _request(
                "table_alter",
                dialect,
                "RANGE",
                table="t",
                mode="coalesce",
                count=2,
                requested=("table", "strategy", "count"),
            )
        ).operations
        is False
    )
    assert (
        dialect.suggest_partition_table_alter(
            _request(
                "table_alter",
                dialect,
                "HASH",
                table="t",
                mode="coalesce",
                requested=("table", "strategy", "count"),
            )
        ).operations
        is False
    )


def test_add_append_and_reorganize(dialect):
    append = dialect.suggest_partition_add(
        _request(
            "add",
            dialect,
            "RANGE",
            table="t",
            definitions=[_range(dialect, "p2", 300)],
        )
    )
    assert isinstance(append.operations[0], MySQLAddPartitionExpression)
    assert "ADD PARTITION" in _sql(append.operations)

    # for_add carries table/definitions; the reorganize inputs are set directly.
    reorg = dialect.suggest_partition_add(
        dataclasses.replace(
            _request("add", dialect, "RANGE", table="t"),
            source="p0",
            target=tuple([_range(dialect, "p0", 50), _range(dialect, "pX", 100)]),
        )
    )
    assert isinstance(reorg.operations[0], MySQLReorganizePartitionExpression)
    assert "REORGANIZE PARTITION" in _sql(reorg.operations)

    # HASH/KEY growth is `ADD PARTITION PARTITIONS n`, which has no node here.
    assert (
        dialect.suggest_partition_add(
            _request(
                "add",
                dialect,
                "HASH",
                table="t",
                definitions=[_range(dialect, "p2", 300)],
            )
        ).operations
        is False
    )
    assert dialect.suggest_partition_add(_request("add", dialect, "RANGE")).operations is False


def test_drop_returns_drop_partition_and_tri_state(dialect):
    dropped = dialect.suggest_partition_drop(
        _request("drop", dialect, "RANGE", table="t", names=["p0", "p1"])
    )
    assert isinstance(dropped.operations[0], MySQLDropPartitionExpression)
    assert "DROP PARTITION" in _sql(dropped.operations)
    assert (
        dialect.suggest_partition_drop(_request("drop", dialect, "RANGE", table="t")).operations
        is None
    )
    assert (
        dialect.suggest_partition_drop(
            _request("drop", dialect, "HASH", table="t", names=["p0"])
        ).operations
        is False
    )


def test_split_uses_reorganize_partition(dialect):
    suggestion = dialect.suggest_partition_split(
        _request(
            "split",
            dialect,
            "RANGE",
            table="t",
            source="p0",
            target=[_range(dialect, "p0", 50), _range(dialect, "pX", 100)],
        )
    )
    assert isinstance(suggestion.operations[0], MySQLReorganizePartitionExpression)
    assert "REORGANIZE PARTITION" in _sql(suggestion.operations)
    assert (
        dialect.suggest_partition_split(_request("split", dialect, "HASH", table="t")).operations
        is False
    )


def test_merge_is_always_false(dialect):
    for word in _STRATEGY_WORDS:
        assert (
            dialect.suggest_partition_merge(
                _request("merge", dialect, word, requested=("strategy",))
            ).operations
            is False
        )


def test_retention_drops_old_partitions_and_keeps_last(dialect):
    definitions = [
        _range(dialect, "p0", 100),
        _range(dialect, "p1", 200),
        _range(dialect, "p2", 300),
    ]
    request = _request(
        "retention",
        dialect,
        "RANGE",
        table="t",
        definitions=definitions,
        cutoff=250,
    )
    suggestion = dialect.suggest_partition_retention(request)
    assert isinstance(suggestion.operations[0], MySQLDropPartitionExpression)
    assert suggestion.operations[0].partitions == ["p0", "p1"]
    assert "DROP PARTITION" in _sql(suggestion.operations)

    # When every partition qualifies, the newest one is kept (MySQL cannot drop the last).
    kept = dialect.suggest_partition_retention(dataclasses.replace(request, cutoff=300))
    assert kept.operations[0].partitions == ["p0", "p1"]

    nothing = dataclasses.replace(request, cutoff=50)
    assert dialect.suggest_partition_retention(nothing).operations is None
    assert (
        dialect.suggest_partition_retention(
            _request(
                "retention",
                dialect,
                "LIST",
                table="t",
                definitions=definitions,
                cutoff=250,
            )
        ).operations
        is False
    )


def _report_names(suggestion):
    return {report.name for report in suggestion.property_reports}


def _outcome(suggestion):
    return PartitionSuggestionOutcome("unsupported", property_reports=suggestion.property_reports)


def test_refusals_explain_themselves_and_cover_the_requested_properties(dialect):
    """Every explicit refusal carries a reason and one report per requested property."""
    definitions = [_range(dialect, "p0", 100), _range(dialect, "p1", 200)]
    cases = (
        (
            "build",
            "SPATIAL",
            {"keys": [Column(dialect, "id")]},
            ("strategy",),
        ),
        (
            "build",
            "RANGE",
            {},
            ("strategy", "keys", "definitions"),
        ),
        (
            "build",
            "HASH",
            {"keys": [Column(dialect, "id")], "count": 0},
            ("strategy", "keys", "count"),
        ),
        ("build", "HASH", {"count": 4}, ("strategy", "keys", "count")),
        ("add", "RANGE", {}, ("table", "definitions")),
        (
            "add",
            "HASH",
            {"table": "t", "definitions": definitions},
            ("table", "definitions"),
        ),
        ("add", "RANGE", {"table": "t"}, ("table", "definitions")),
        ("drop", "RANGE", {}, ("table", "names")),
        ("drop", "HASH", {"table": "t", "names": ["p0"]}, ("table", "names")),
        ("split", "RANGE", {}, ("table", "source", "target")),
        ("split", "HASH", {"table": "t"}, ("table", "source", "target")),
        (
            "split",
            "RANGE",
            {"table": "t", "source": "p0"},
            ("table", "source", "target"),
        ),
        (
            "split",
            "RANGE",
            {"table": "t", "target": definitions},
            ("table", "source", "target"),
        ),
        (
            "retention",
            "LIST",
            {"table": "t", "definitions": definitions, "cutoff": 100},
            ("strategy", "cutoff", "definitions", "table"),
        ),
        (
            "retention",
            "RANGE",
            {"table": "t", "definitions": definitions},
            ("strategy", "cutoff", "definitions", "table"),
        ),
        (
            "retention",
            "RANGE",
            {"table": "t", "cutoff": 100},
            ("strategy", "cutoff", "definitions", "table"),
        ),
        ("table_alter", "RANGE", {}, ("table", "strategy", "count")),
        (
            "table_alter",
            "RANGE",
            {"table": "t", "mode": "coalesce", "count": 2},
            ("table", "strategy", "count"),
        ),
        (
            "table_alter",
            "HASH",
            {"table": "t", "mode": "coalesce"},
            ("table", "strategy", "count"),
        ),
        (
            "table_alter",
            "RANGE",
            {"table": "t", "mode": "bogus"},
            ("table", "strategy", "count"),
        ),
        ("table_drop", "RANGE", {}, ("table",)),
        ("merge", "RANGE", {}, ("strategy",)),
    )
    for name, word, fields, requested in cases:
        request = _request(name, dialect, word, requested=requested, **fields)
        suggestion = getattr(dialect, f"suggest_partition_{name}")(request)
        assert suggestion.operations is False, (name, fields)
        assert suggestion.reason, (name, fields)
        assert _outcome(suggestion).reports_cover(requested), (
            name,
            fields,
            _report_names(suggestion),
        )


def test_answers_cover_the_properties_they_read(dialect):
    """Successful and no-action answers report the same requested properties."""
    definitions = [_range(dialect, "p0", 100), _range(dialect, "p1", 200)]
    cases = (
        (
            "build",
            "RANGE",
            {"keys": [Column(dialect, "id")], "definitions": definitions},
            ("strategy", "keys", "definitions"),
        ),
        (
            "build",
            "HASH",
            {"keys": [Column(dialect, "id")], "count": 4},
            ("strategy", "keys", "count"),
        ),
        (
            "add",
            "RANGE",
            {"table": "t", "definitions": definitions},
            ("table", "definitions"),
        ),
        ("drop", "RANGE", {"table": "t", "names": ["p0"]}, ("table", "names")),
        (
            "split",
            "RANGE",
            {"table": "t", "source": "p0", "target": definitions},
            ("table", "source", "target"),
        ),
        (
            "retention",
            "RANGE",
            {"table": "t", "definitions": definitions, "cutoff": 150},
            ("strategy", "cutoff", "definitions", "table"),
        ),
        ("table_drop", "RANGE", {"table": "t"}, ("table",)),
        (
            "table_alter",
            "RANGE",
            {"table": "t"},
            ("table", "strategy", "count"),
        ),
        (
            "table_alter",
            "HASH",
            {"table": "t", "mode": "coalesce", "count": 2},
            ("table", "strategy", "count"),
        ),
    )
    for name, word, fields, requested in cases:
        request = _request(name, dialect, word, requested=requested, **fields)
        suggestion = getattr(dialect, f"suggest_partition_{name}")(request)
        assert suggestion.operations, (name, fields)
        assert _outcome(suggestion).reports_cover(requested), (
            name,
            fields,
            _report_names(suggestion),
        )

    # for_add carries table/definitions; the reorganize inputs are set directly.
    reorg_add = dialect.suggest_partition_add(
        dataclasses.replace(
            _request("add", dialect, "RANGE", table="t"),
            source="p0",
            target=tuple(definitions),
        )
    )
    assert reorg_add.operations
    assert _outcome(reorg_add).reports_cover(("table", "definitions"))

    no_action = (
        ("drop", "RANGE", {"table": "t"}, ("table", "names")),
        (
            "retention",
            "RANGE",
            {"table": "t", "definitions": definitions, "cutoff": 50},
            ("strategy", "cutoff", "definitions", "table"),
        ),
    )
    for name, word, fields, requested in no_action:
        request = _request(name, dialect, word, requested=requested, **fields)
        suggestion = getattr(dialect, f"suggest_partition_{name}")(request)
        assert suggestion.operations is None, (name, fields)
        assert _outcome(suggestion).reports_cover(requested), (
            name,
            fields,
            _report_names(suggestion),
        )
