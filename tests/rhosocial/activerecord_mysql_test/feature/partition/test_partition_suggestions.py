# tests/rhosocial/activerecord_mysql_test/feature/partition/test_partition_suggestions.py
"""Offline contract tests for the 8 MySQL partition suggestion methods.

No server is needed: the dialect's own formatters render each suggestion's
expression chain, so these tests verify both the tri-state shape and that the
returned nodes are real MySQL statements/clauses rather than hand-built SQL.

The vocabularies a request and an answer speak are core's enums
(``PartitionStrategy``, ``PartitionMode``, ``PartitionProperty``,
``PartitionFallback``): the tests state them as members, which are str-Enums so
the historical words keep working underneath.
"""

import dataclasses

import pytest
from rhosocial.activerecord.backend.expression import (
    Column,
    DropTableStatement,
    PartitionByRangeClause,
)
from rhosocial.activerecord.backend.expression.statements import (
    PartitionDefinitionExpression,
    SubpartitionDefinitionExpression,
)
from rhosocial.activerecord.backend.suggestion import (
    PartitionAddSuggestion,
    PartitionBuildSuggestion,
    PartitionDropSuggestion,
    PartitionFallback,
    PartitionMergeSuggestion,
    PartitionMode,
    PartitionProperty,
    PartitionRequest,
    PartitionRetentionSuggestion,
    PartitionSplitSuggestion,
    PartitionStrategy,
    PartitionSubpartition,
    PartitionTableAlterSuggestion,
    PartitionTableDropSuggestion,
)
from rhosocial.activerecord.backend.suggestion.definitions import (
    PartitionSuggestionOutcome,
    PartitionSuggestionState,
)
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
from rhosocial.activerecord.backend.impl.mysql.expression.query_parts import (
    MySQLSubpartitionClause,
    MySQLSubpartitionStrategy,
)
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


_STRATEGIES = (
    PartitionStrategy.RANGE,
    PartitionStrategy.RANGE_COLUMNS,
    PartitionStrategy.LIST,
    PartitionStrategy.LIST_COLUMNS,
    PartitionStrategy.HASH,
    PartitionStrategy.LINEAR_HASH,
    PartitionStrategy.KEY,
    PartitionStrategy.LINEAR_KEY,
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

    An artifact carries the word, so a request read back from one presents a
    clause rather than a member: the suggestion methods read the word off it
    through ``.word``. ``PartitionStrategy`` spells every word MySQL does.
    """
    clause = PartitionByRangeClause(dialect, [Column(dialect, "id")])
    clause.method = word
    clause.word = word
    return clause


def _request(intent, dialect, strategy, **fields):
    """Build a PartitionRequest for one lifecycle verb."""
    return _REQUEST_FACTORIES[intent](strategy, **fields)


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
        suggestion = getattr(dialect, f"suggest_partition_{name}")(
            _request(name, dialect, PartitionStrategy.RANGE)
        )
        assert isinstance(suggestion, cls)
        assert dataclasses.is_dataclass(suggestion)
        with pytest.raises(dataclasses.FrozenInstanceError):
            suggestion.operations = False


def test_build_returns_real_partition_by_clauses(dialect):
    definitions = [_range(dialect, "p0", 100), _range(dialect, "p1", 200)]
    list_definitions = [_list(dialect, "p0", "a"), _list(dialect, "p1", "b")]
    cases = (
        (PartitionStrategy.RANGE, definitions, MySQLPartitionByRange),
        (PartitionStrategy.RANGE_COLUMNS, definitions, MySQLPartitionByRangeColumns),
        (PartitionStrategy.LIST, list_definitions, MySQLPartitionByList),
        (PartitionStrategy.LIST_COLUMNS, list_definitions, MySQLPartitionByListColumns),
    )
    for strategy, partition_definitions, clause_class in cases:
        request = _request(
            "build",
            dialect,
            strategy,
            keys=[Column(dialect, "id")],
            definitions=partition_definitions,
            requested=(
                PartitionProperty.STRATEGY,
                PartitionProperty.KEYS,
                PartitionProperty.DEFINITIONS,
            ),
        )
        suggestion = dialect.suggest_partition_build(request)
        assert len(suggestion.operations) == 1
        assert isinstance(suggestion.operations[0], clause_class)
        assert "PARTITION BY" in _sql(suggestion.operations)
    for strategy, clause_class in (
        (PartitionStrategy.HASH, MySQLPartitionByHash),
        (PartitionStrategy.LINEAR_HASH, MySQLPartitionByHash),
        (PartitionStrategy.KEY, MySQLPartitionByKey),
        (PartitionStrategy.LINEAR_KEY, MySQLPartitionByKey),
    ):
        request = _request(
            "build",
            dialect,
            strategy,
            keys=[Column(dialect, "id")],
            count=4,
            requested=(
                PartitionProperty.STRATEGY,
                PartitionProperty.KEYS,
                PartitionProperty.COUNT,
            ),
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
                PartitionStrategy.LINEAR_HASH,
                keys=[Column(dialect, "id")],
                count=4,
                requested=(
                    PartitionProperty.STRATEGY,
                    PartitionProperty.KEYS,
                    PartitionProperty.COUNT,
                ),
            )
        ).operations
    )


def test_request_strategy_accepts_a_member_or_a_clause_node(dialect):
    """The member or a clause carrying its word: both land on the same answer."""
    definitions = [_range(dialect, "p0", 100), _range(dialect, "p1", 200)]
    request = _request(
        "build",
        dialect,
        _strategy(dialect, "RANGE"),
        keys=[Column(dialect, "id")],
        definitions=definitions,
    )
    suggestion = dialect.suggest_partition_build(request)
    assert isinstance(suggestion.operations[0], MySQLPartitionByRange)


def test_build_declines_unknown_strategy(dialect):
    suggestion = dialect.suggest_partition_build(
        PartitionRequest.for_build(
            PartitionStrategy.INTERVAL, keys=[Column(dialect, "id")],
            requested=(PartitionProperty.STRATEGY,),
        )
    )
    assert suggestion.operations is False
    # The vocabulary a refusal used to carry in ``alternatives`` now lives in the
    # reason: alternates are mechanism kinds, and "choose a supported strategy"
    # is not one of them.
    assert suggestion.alternatives == ()
    for word in ("RANGE", "HASH", "LINEAR KEY"):
        assert word in suggestion.reason
    assert (
        dialect.suggest_partition_build(
            _request(
                "build",
                dialect,
                PartitionStrategy.RANGE,
                requested=(
                    PartitionProperty.STRATEGY,
                    PartitionProperty.KEYS,
                    PartitionProperty.DEFINITIONS,
                ),
            )
        ).operations
        is False
    )


def test_table_drop_is_drop_table_statement(dialect):
    suggestion = dialect.suggest_partition_table_drop(
        _request("table_drop", dialect, PartitionStrategy.RANGE, table="t")
    )
    assert len(suggestion.operations) == 1
    assert isinstance(suggestion.operations[0], DropTableStatement)
    assert _sql(suggestion.operations).upper().startswith("DROP TABLE")
    assert (
        dialect.suggest_partition_table_drop(
            _request("table_drop", dialect, PartitionStrategy.RANGE)
        ).operations
        is False
    )


def test_table_alter_remove_and_coalesce(dialect):
    remove = dialect.suggest_partition_table_alter(
        _request(
            "table_alter",
            dialect,
            PartitionStrategy.RANGE,
            table="t",
            requested=(PartitionProperty.TABLE, PartitionProperty.STRATEGY, PartitionProperty.COUNT),
        )
    )
    assert isinstance(remove.operations[0], MySQLRemovePartitioningExpression)
    assert "REMOVE PARTITIONING" in _sql(remove.operations)

    coalesce = dialect.suggest_partition_table_alter(
        _request(
            "table_alter",
            dialect,
            PartitionStrategy.HASH,
            table="t",
            mode=PartitionMode.COALESCE,
            count=2,
            requested=(PartitionProperty.TABLE, PartitionProperty.STRATEGY, PartitionProperty.COUNT),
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
                PartitionStrategy.RANGE,
                table="t",
                mode=PartitionMode.COALESCE,
                count=2,
                requested=(PartitionProperty.TABLE, PartitionProperty.STRATEGY, PartitionProperty.COUNT),
            )
        ).operations
        is False
    )
    assert (
        dialect.suggest_partition_table_alter(
            _request(
                "table_alter",
                dialect,
                PartitionStrategy.HASH,
                table="t",
                mode=PartitionMode.COALESCE,
                requested=(PartitionProperty.TABLE, PartitionProperty.STRATEGY, PartitionProperty.COUNT),
            )
        ).operations
        is False
    )


def test_add_append_and_reorganize(dialect):
    append = dialect.suggest_partition_add(
        _request(
            "add",
            dialect,
            PartitionStrategy.RANGE,
            table="t",
            definitions=[_range(dialect, "p2", 300)],
        )
    )
    assert isinstance(append.operations[0], MySQLAddPartitionExpression)
    assert "ADD PARTITION" in _sql(append.operations)

    # for_add carries table/definitions; the reorganize inputs are set directly.
    reorg = dialect.suggest_partition_add(
        dataclasses.replace(
            _request("add", dialect, PartitionStrategy.RANGE, table="t"),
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
                PartitionStrategy.HASH,
                table="t",
                definitions=[_range(dialect, "p2", 300)],
            )
        ).operations
        is False
    )
    assert dialect.suggest_partition_add(
        _request("add", dialect, PartitionStrategy.RANGE),
    ).operations is False


def test_drop_returns_drop_partition_and_tri_state(dialect):
    dropped = dialect.suggest_partition_drop(
        _request("drop", dialect, PartitionStrategy.RANGE, table="t", names=["p0", "p1"])
    )
    assert isinstance(dropped.operations[0], MySQLDropPartitionExpression)
    assert "DROP PARTITION" in _sql(dropped.operations)
    assert (
        dialect.suggest_partition_drop(
            _request("drop", dialect, PartitionStrategy.RANGE, table="t")
        ).operations
        is None
    )
    assert (
        dialect.suggest_partition_drop(
            _request("drop", dialect, PartitionStrategy.HASH, table="t", names=["p0"])
        ).operations
        is False
    )


def test_drop_and_merge_point_at_the_coalesce_kind(dialect):
    """A refusal's ``alternatives`` names a mechanism kind, not SQL text."""
    suggestion = dialect.suggest_partition_drop(
        _request("drop", dialect, PartitionStrategy.HASH, table="t", names=["p0"])
    )
    assert suggestion.operations is False
    assert suggestion.alternatives == (PartitionFallback.COALESCE,)

    merge = dialect.suggest_partition_merge(_request("merge", dialect, PartitionStrategy.HASH))
    assert merge.operations is False
    assert merge.alternatives == (PartitionFallback.COALESCE,)

    # The historical word keeps working underneath: the member is a str-Enum.
    assert PartitionFallback.COALESCE == "coalesce"


def test_split_uses_reorganize_partition(dialect):
    suggestion = dialect.suggest_partition_split(
        _request(
            "split",
            dialect,
            PartitionStrategy.RANGE,
            table="t",
            source="p0",
            target=[_range(dialect, "p0", 50), _range(dialect, "pX", 100)],
        )
    )
    assert isinstance(suggestion.operations[0], MySQLReorganizePartitionExpression)
    assert "REORGANIZE PARTITION" in _sql(suggestion.operations)
    assert (
        dialect.suggest_partition_split(
            _request("split", dialect, PartitionStrategy.HASH, table="t")
        ).operations
        is False
    )


def test_merge_is_always_false(dialect):
    for strategy in _STRATEGIES:
        assert (
            dialect.suggest_partition_merge(
                _request(
                    "merge",
                    dialect,
                    strategy,
                    requested=(PartitionProperty.STRATEGY,),
                )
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
        PartitionStrategy.RANGE,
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
                PartitionStrategy.LIST,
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
    return PartitionSuggestionOutcome(
        PartitionSuggestionState.UNSUPPORTED, property_reports=suggestion.property_reports
    )


def test_refusals_explain_themselves_and_cover_the_requested_properties(dialect):
    """Every explicit refusal carries a reason and one report per requested property."""
    definitions = [_range(dialect, "p0", 100), _range(dialect, "p1", 200)]
    cases = (
        (
            "build",
            PartitionStrategy.INTERVAL,
            {"keys": [Column(dialect, "id")]},
            (PartitionProperty.STRATEGY,),
        ),
        (
            "build",
            PartitionStrategy.RANGE,
            {},
            (
                PartitionProperty.STRATEGY,
                PartitionProperty.KEYS,
                PartitionProperty.DEFINITIONS,
            ),
        ),
        (
            "build",
            PartitionStrategy.HASH,
            {"keys": [Column(dialect, "id")], "count": 0},
            (
                PartitionProperty.STRATEGY,
                PartitionProperty.KEYS,
                PartitionProperty.COUNT,
            ),
        ),
        (
            "build",
            PartitionStrategy.HASH,
            {"count": 4},
            (
                PartitionProperty.STRATEGY,
                PartitionProperty.KEYS,
                PartitionProperty.COUNT,
            ),
        ),
        (
            "add",
            PartitionStrategy.RANGE,
            {},
            (PartitionProperty.TABLE, PartitionProperty.DEFINITIONS),
        ),
        (
            "add",
            PartitionStrategy.HASH,
            {"table": "t", "definitions": definitions},
            (PartitionProperty.TABLE, PartitionProperty.DEFINITIONS),
        ),
        (
            "add",
            PartitionStrategy.RANGE,
            {"table": "t"},
            (PartitionProperty.TABLE, PartitionProperty.DEFINITIONS),
        ),
        ("drop", PartitionStrategy.RANGE, {}, (PartitionProperty.TABLE, PartitionProperty.NAMES)),
        (
            "drop",
            PartitionStrategy.HASH,
            {"table": "t", "names": ["p0"]},
            (PartitionProperty.TABLE, PartitionProperty.NAMES),
        ),
        (
            "split",
            PartitionStrategy.RANGE,
            {},
            (
                PartitionProperty.TABLE,
                PartitionProperty.SOURCE,
                PartitionProperty.TARGET,
            ),
        ),
        (
            "split",
            PartitionStrategy.HASH,
            {"table": "t"},
            (
                PartitionProperty.TABLE,
                PartitionProperty.SOURCE,
                PartitionProperty.TARGET,
            ),
        ),
        (
            "split",
            PartitionStrategy.RANGE,
            {"table": "t", "source": "p0"},
            (
                PartitionProperty.TABLE,
                PartitionProperty.SOURCE,
                PartitionProperty.TARGET,
            ),
        ),
        (
            "split",
            PartitionStrategy.RANGE,
            {"table": "t", "target": definitions},
            (
                PartitionProperty.TABLE,
                PartitionProperty.SOURCE,
                PartitionProperty.TARGET,
            ),
        ),
        (
            "retention",
            PartitionStrategy.LIST,
            {"table": "t", "definitions": definitions, "cutoff": 100},
            (
                PartitionProperty.STRATEGY,
                PartitionProperty.CUTOFF,
                PartitionProperty.DEFINITIONS,
                PartitionProperty.TABLE,
            ),
        ),
        (
            "retention",
            PartitionStrategy.RANGE,
            {"table": "t", "definitions": definitions},
            (
                PartitionProperty.STRATEGY,
                PartitionProperty.CUTOFF,
                PartitionProperty.DEFINITIONS,
                PartitionProperty.TABLE,
            ),
        ),
        (
            "retention",
            PartitionStrategy.RANGE,
            {"table": "t", "cutoff": 100},
            (
                PartitionProperty.STRATEGY,
                PartitionProperty.CUTOFF,
                PartitionProperty.DEFINITIONS,
                PartitionProperty.TABLE,
            ),
        ),
        (
            "table_alter",
            PartitionStrategy.RANGE,
            {},
            (
                PartitionProperty.TABLE,
                PartitionProperty.STRATEGY,
                PartitionProperty.COUNT,
            ),
        ),
        (
            "table_alter",
            PartitionStrategy.RANGE,
            {
                "table": "t",
                "mode": PartitionMode.COALESCE,
                "count": 2,
            },
            (
                PartitionProperty.TABLE,
                PartitionProperty.STRATEGY,
                PartitionProperty.COUNT,
            ),
        ),
        (
            "table_alter",
            PartitionStrategy.HASH,
            {"table": "t", "mode": PartitionMode.COALESCE},
            (
                PartitionProperty.TABLE,
                PartitionProperty.STRATEGY,
                PartitionProperty.COUNT,
            ),
        ),
        (
            "table_alter",
            PartitionStrategy.RANGE,
            {"table": "t", "mode": "bogus"},
            (
                PartitionProperty.TABLE,
                PartitionProperty.STRATEGY,
                PartitionProperty.COUNT,
            ),
        ),
        (
            "table_alter",
            PartitionStrategy.RANGE,
            {"table": "t", "mode": "COALESCE"},
            (
                PartitionProperty.TABLE,
                PartitionProperty.STRATEGY,
                PartitionProperty.COUNT,
            ),
        ),
        ("table_drop", PartitionStrategy.RANGE, {}, (PartitionProperty.TABLE,)),
        ("merge", PartitionStrategy.RANGE, {}, (PartitionProperty.STRATEGY,)),
    )
    for name, strategy, fields, requested in cases:
        request = _request(name, dialect, strategy, requested=requested, **fields)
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
            PartitionStrategy.RANGE,
            {"keys": [Column(dialect, "id")], "definitions": definitions},
            (
                PartitionProperty.STRATEGY,
                PartitionProperty.KEYS,
                PartitionProperty.DEFINITIONS,
            ),
        ),
        (
            "build",
            PartitionStrategy.HASH,
            {"keys": [Column(dialect, "id")], "count": 4},
            (
                PartitionProperty.STRATEGY,
                PartitionProperty.KEYS,
                PartitionProperty.COUNT,
            ),
        ),
        (
            "add",
            PartitionStrategy.RANGE,
            {"table": "t", "definitions": definitions},
            (PartitionProperty.TABLE, PartitionProperty.DEFINITIONS),
        ),
        (
            "drop",
            PartitionStrategy.RANGE,
            {"table": "t", "names": ["p0"]},
            (PartitionProperty.TABLE, PartitionProperty.NAMES),
        ),
        (
            "split",
            PartitionStrategy.RANGE,
            {"table": "t", "source": "p0", "target": definitions},
            (
                PartitionProperty.TABLE,
                PartitionProperty.SOURCE,
                PartitionProperty.TARGET,
            ),
        ),
        (
            "retention",
            PartitionStrategy.RANGE,
            {"table": "t", "definitions": definitions, "cutoff": 150},
            (
                PartitionProperty.STRATEGY,
                PartitionProperty.CUTOFF,
                PartitionProperty.DEFINITIONS,
                PartitionProperty.TABLE,
            ),
        ),
        (
            "table_drop",
            PartitionStrategy.RANGE,
            {"table": "t"},
            (PartitionProperty.TABLE,),
        ),
        (
            "table_alter",
            PartitionStrategy.RANGE,
            {"table": "t"},
            (
                PartitionProperty.TABLE,
                PartitionProperty.STRATEGY,
                PartitionProperty.COUNT,
            ),
        ),
        (
            "table_alter",
            PartitionStrategy.HASH,
            {
                "table": "t",
                "mode": PartitionMode.COALESCE,
                "count": 2,
            },
            (
                PartitionProperty.TABLE,
                PartitionProperty.STRATEGY,
                PartitionProperty.COUNT,
            ),
        ),
    )
    for name, strategy, fields, requested in cases:
        request = _request(name, dialect, strategy, requested=requested, **fields)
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
            _request("add", dialect, PartitionStrategy.RANGE, table="t"),
            source="p0",
            target=tuple(definitions),
        )
    )
    assert reorg_add.operations
    assert _outcome(reorg_add).reports_cover((PartitionProperty.TABLE, PartitionProperty.DEFINITIONS))

    no_action = (
        (
            "drop",
            PartitionStrategy.RANGE,
            {"table": "t"},
            (PartitionProperty.TABLE, PartitionProperty.NAMES),
        ),
        (
            "retention",
            PartitionStrategy.RANGE,
            {"table": "t", "definitions": definitions, "cutoff": 50},
            (
                PartitionProperty.STRATEGY,
                PartitionProperty.CUTOFF,
                PartitionProperty.DEFINITIONS,
                PartitionProperty.TABLE,
            ),
        ),
    )
    for name, strategy, fields, requested in no_action:
        request = _request(name, dialect, strategy, requested=requested, **fields)
        suggestion = getattr(dialect, f"suggest_partition_{name}")(request)
        assert suggestion.operations is None, (name, fields)
        assert _outcome(suggestion).reports_cover(requested), (
            name,
            fields,
            _report_names(suggestion),
        )


# --- subpartition requests (S3a) -------------------------------------------


def _with_subpartition(request, subpartition):
    """A frozen request carrying ``subpartition`` (the field an artifact carries)."""
    return dataclasses.replace(request, subpartition=subpartition)


def test_build_appends_a_subpartition_clause_for_range_and_list_parents(dialect):
    """A declared subpartition renders through the existing clause nodes."""
    definitions = [_range(dialect, "p0", 100), _range(dialect, "p1", 200)]
    list_definitions = [_list(dialect, "p0", "a"), _list(dialect, "p1", "b")]
    cases = (
        (PartitionStrategy.RANGE, definitions, "PARTITION BY RANGE", MySQLPartitionByRange),
        (
            PartitionStrategy.RANGE_COLUMNS,
            definitions,
            "PARTITION BY RANGE COLUMNS",
            MySQLPartitionByRangeColumns,
        ),
        (PartitionStrategy.LIST, list_definitions, "PARTITION BY LIST", MySQLPartitionByList),
        (
            PartitionStrategy.LIST_COLUMNS,
            list_definitions,
            "PARTITION BY LIST COLUMNS",
            MySQLPartitionByListColumns,
        ),
    )
    for strategy, partition_definitions, clause_word, clause_class in cases:
        request = _with_subpartition(
            _request(
                "build",
                dialect,
                strategy,
                keys=[Column(dialect, "created_at")],
                definitions=partition_definitions,
                requested=(
                    PartitionProperty.STRATEGY,
                    PartitionProperty.KEYS,
                    PartitionProperty.DEFINITIONS,
                    PartitionProperty.COUNT,
                    PartitionProperty.SUBPARTITION,
                ),
            ),
            PartitionSubpartition(
                strategy=PartitionStrategy.HASH,
                keys=("tenant_id",),
                count=2,
            ),
        )
        suggestion = dialect.suggest_partition_build(request)
        assert suggestion.operations is not False, (clause_word, _report_names(suggestion))
        clause = suggestion.operations[0]
        assert isinstance(clause, clause_class)
        assert isinstance(clause.subpartition_by, MySQLSubpartitionClause)
        sql = _sql(suggestion.operations)
        assert sql.index(clause_word) < sql.index("SUBPARTITION BY HASH")
        assert "SUBPARTITION BY HASH (`tenant_id`)" in sql
        assert "SUBPARTITIONS 2" in sql
        # The subpartition appears between the parent clause and the definitions.
        assert sql.index("SUBPARTITION BY HASH") < sql.index("PARTITION `p0`")
        assert _outcome(suggestion).reports_cover(
            (
                PartitionProperty.STRATEGY,
                PartitionProperty.KEYS,
                PartitionProperty.DEFINITIONS,
                PartitionProperty.COUNT,
                PartitionProperty.SUBPARTITION,
            )
        )
        reports = {report.name: report for report in suggestion.property_reports}
        assert reports[PartitionProperty.SUBPARTITION].honoured


def test_build_subpartition_renders_a_multi_key_column_list(dialect):
    """``SUBPARTITION BY HASH (a, b)`` spells the whole column list."""
    request = _with_subpartition(
        _request(
            "build",
            dialect,
            PartitionStrategy.RANGE,
            keys=[Column(dialect, "created_at")],
            definitions=[_range(dialect, "p0", 100)],
            requested=(
                PartitionProperty.STRATEGY,
                PartitionProperty.KEYS,
                PartitionProperty.DEFINITIONS,
                PartitionProperty.SUBPARTITION,
            ),
        ),
        PartitionSubpartition(
            strategy=PartitionStrategy.HASH,
            keys=("tenant_id", "region_id"),
            count=4,
        ),
    )
    suggestion = dialect.suggest_partition_build(request)
    assert suggestion.operations is not False
    clause = suggestion.operations[0]
    rendered_keys = clause.subpartition_by.keys
    assert len(rendered_keys) == 2
    assert [key.name for key in rendered_keys] == ["tenant_id", "region_id"]
    sql = _sql(suggestion.operations)
    assert "SUBPARTITION BY HASH (`tenant_id`, `region_id`)" in sql
    assert "SUBPARTITIONS 4" in sql


def test_build_subpartition_rejects_a_non_expression_key(dialect):
    """A key that is not an expression is refused at the node, not rendered."""
    with pytest.raises(TypeError):
        MySQLSubpartitionClause(
            dialect,
            MySQLSubpartitionStrategy.HASH,
            keys=("tenant_id",),
        )


def test_build_subpartition_by_key_without_count(dialect):
    """``SUBPARTITION BY KEY (col)`` with no count leaves SUBPARTITIONS out."""
    request = _with_subpartition(
        _request(
            "build",
            dialect,
            PartitionStrategy.LIST,
            keys=[Column(dialect, "region")],
            definitions=[_list(dialect, "p0", "a")],
        ),
        PartitionSubpartition(
            strategy=PartitionStrategy.KEY,
            keys=("tenant_id",),
        ),
    )
    sql = _sql(dialect.suggest_partition_build(request).operations)
    assert "SUBPARTITION BY KEY (`tenant_id`)" in sql
    assert "SUBPARTITIONS" not in sql


def test_build_subpartition_accepts_the_historic_word_and_case(dialect):
    """A str-Enum entry: the word or the member, either spelling, same answer."""
    definitions = [_range(dialect, "p0", 100)]
    for strategy in ("hash", "HASH", PartitionStrategy.HASH):
        request = _with_subpartition(
            _request(
                "build",
                dialect,
                PartitionStrategy.RANGE,
                keys=[Column(dialect, "id")],
                definitions=definitions,
            ),
            PartitionSubpartition(strategy=strategy, keys=(Column(dialect, "tenant_id"),), count=1),
        )
        clause = dialect.suggest_partition_build(request).operations[0]
        assert clause.subpartition_by.strategy is MySQLSubpartitionStrategy.HASH


def test_build_multi_column_parent_keys_render_joined(dialect):
    """RANGE COLUMNS / LIST COLUMNS keys render as one comma-separated list."""
    cases = (
        (
            PartitionStrategy.RANGE_COLUMNS,
            [_range(dialect, "p0", 2026)],
            ("created_year", "created_month"),
            "PARTITION BY RANGE COLUMNS (`created_year`, `created_month`)",
        ),
        (
            PartitionStrategy.LIST_COLUMNS,
            [_list(dialect, "p0", "a")],
            ("region", "status"),
            "PARTITION BY LIST COLUMNS (`region`, `status`)",
        ),
    )
    for strategy, partition_definitions, columns, clause_sql in cases:
        keys = [Column(dialect, name) for name in columns]
        sql = _sql(
            dialect.suggest_partition_build(
                _request(
                    "build",
                    dialect,
                    strategy,
                    keys=keys,
                    definitions=partition_definitions,
                )
            ).operations
        )
        assert clause_sql in sql


def test_build_subpartition_refusals_name_what_is_wrong(dialect):
    """Only RANGE/LIST parents on a capable server spell SUBPARTITION BY."""
    definitions = [_range(dialect, "p0", 100), _range(dialect, "p1", 200)]
    build = _request(
        "build",
        dialect,
        PartitionStrategy.RANGE,
        keys=[Column(dialect, "id")],
        definitions=definitions,
        requested=(
            PartitionProperty.STRATEGY,
            PartitionProperty.KEYS,
            PartitionProperty.DEFINITIONS,
            PartitionProperty.SUBPARTITION,
        ),
    )

    # A subpartition strategy MySQL does not offer.
    range_sub = dataclasses.replace(
        build, subpartition=PartitionSubpartition(strategy=PartitionStrategy.RANGE)
    )
    suggestion = dialect.suggest_partition_build(range_sub)
    assert suggestion.operations is False
    assert "HASH and KEY" in suggestion.reason
    assert _outcome(suggestion).reports_cover(
        (PartitionProperty.STRATEGY, PartitionProperty.SUBPARTITION)
    )

    # No usable key column (KEY has no default column either).
    no_keys = dataclasses.replace(
        build,
        subpartition=PartitionSubpartition(strategy=PartitionStrategy.HASH),
    )
    suggestion = dialect.suggest_partition_build(no_keys)
    assert suggestion.operations is False
    assert "key column" in suggestion.reason

    # A non-positive subpartition count.
    bad_count = dataclasses.replace(
        build,
        subpartition=PartitionSubpartition(
            strategy=PartitionStrategy.HASH, keys=("tenant_id",), count=0
        ),
    )
    suggestion = dialect.suggest_partition_build(bad_count)
    assert suggestion.operations is False
    assert "positive integer" in suggestion.reason

    # Explicit subpartition definitions: they ride on each parent partition
    # definition, which the SUBPARTITION BY template cannot carry.
    explicit = dataclasses.replace(
        build,
        subpartition=PartitionSubpartition(
            strategy=PartitionStrategy.KEY,
            keys=("tenant_id",),
            count=2,
            definitions=(
                SubpartitionDefinitionExpression(dialect, "sp0"),
                SubpartitionDefinitionExpression(dialect, "sp1"),
            ),
        ),
    )
    suggestion = dialect.suggest_partition_build(explicit)
    assert suggestion.operations is False
    assert "partition definition" in suggestion.reason

    # A parent that is not RANGE/LIST: MySQL can only subpartition those.
    hashed = dataclasses.replace(
        _request(
            "build",
            dialect,
            PartitionStrategy.HASH,
            keys=[Column(dialect, "id")],
            count=4,
            requested=(
                PartitionProperty.STRATEGY,
                PartitionProperty.KEYS,
                PartitionProperty.COUNT,
                PartitionProperty.SUBPARTITION,
            ),
        ),
        subpartition=PartitionSubpartition(
            strategy=PartitionStrategy.HASH, keys=("tenant_id",), count=2
        ),
    )
    suggestion = dialect.suggest_partition_build(hashed)
    assert suggestion.operations is False
    assert "RANGE/LIST" in suggestion.reason
    assert _outcome(suggestion).reports_cover((PartitionProperty.SUBPARTITION,))

    # A KEY parent is an algorithmic one too: no RANGE/LIST parent, no clause.
    keyed = dataclasses.replace(
        _request(
            "build",
            dialect,
            PartitionStrategy.KEY,
            keys=[Column(dialect, "id")],
            count=4,
        ),
        subpartition=PartitionSubpartition(
            strategy=PartitionStrategy.HASH, keys=("tenant_id",), count=2
        ),
    )
    assert dialect.suggest_partition_build(keyed).operations is False


def test_build_subpartition_is_refused_when_the_server_cannot(dialect, monkeypatch):
    """The capability switch is honoured: no supported-subpartition server."""
    definitions = [_range(dialect, "p0", 100), _range(dialect, "p1", 200)]
    request = dataclasses.replace(
        _request(
            "build",
            dialect,
            PartitionStrategy.RANGE,
            keys=[Column(dialect, "id")],
            definitions=definitions,
            requested=(
                PartitionProperty.STRATEGY,
                PartitionProperty.KEYS,
                PartitionProperty.DEFINITIONS,
                PartitionProperty.SUBPARTITION,
            ),
        ),
        subpartition=PartitionSubpartition(
            strategy=PartitionStrategy.HASH, keys=("tenant_id",), count=2
        ),
    )
    monkeypatch.setattr(dialect, "supports_subpartitioning", lambda: False)
    suggestion = dialect.suggest_partition_build(request)
    assert suggestion.operations is False
    assert "does not support subpartitioning" in suggestion.reason
    # The parent chain stays intact: only the subpartition is refused.
    reports = {report.name: report for report in suggestion.property_reports}
    assert reports[PartitionProperty.DEFINITIONS].honoured
    assert reports[PartitionProperty.SUBPARTITION].reason
    assert not reports[PartitionProperty.SUBPARTITION].honoured


def test_build_without_a_subpartition_is_unchanged(dialect):
    """The new field is opt-in: requests that omit it answer as before."""
    definitions = [_range(dialect, "p0", 100), _range(dialect, "p1", 200)]
    clause = dialect.suggest_partition_build(
        _request(
            "build",
            dialect,
            PartitionStrategy.RANGE,
            keys=[Column(dialect, "id")],
            definitions=definitions,
            requested=(
                PartitionProperty.STRATEGY,
                PartitionProperty.KEYS,
                PartitionProperty.DEFINITIONS,
            ),
        )
    ).operations[0]
    assert clause.subpartition_by is None
    assert "SUBPARTITION" not in _sql((clause,))