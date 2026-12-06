# tests/rhosocial/activerecord_mysql_test/feature/partition/test_partition_suggestions.py
"""Offline contract tests for MySQL's partition-maintenance answers.

No server is needed: the dialect's own formatters render each answer's expression
chain, so these tests verify both the value shape and that the returned nodes
are real MySQL statements/clauses rather than hand-built SQL.

The vocabularies a request and an answer speak are core's enums
(``PartitionOperation``, ``PartitionStrategy``, ``PartitionProperty``,
``PartitionFallback``, ``SuggestionAnswerStatus``, ``SuggestionValueState``):
the tests state them as members, which are str-Enums so the historical words
keep working underneath.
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
)
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect
from rhosocial.activerecord.backend.impl.mysql.expression.query_parts import (
    MySQLAddPartitionExpression,
    MySQLCoalescePartitionExpression,
    MySQLDropPartitionExpression,
    MySQLExchangePartitionExpression,
    MySQLPartitionByHash,
    MySQLPartitionByKey,
    MySQLPartitionByList,
    MySQLPartitionByListColumns,
    MySQLPartitionByRange,
    MySQLPartitionByRangeColumns,
    MySQLPartitionValue,
    MySQLReorganizePartitionExpression,
    MySQLRemovePartitioningExpression,
    MySQLSubpartitionClause,
    MySQLSubpartitionStrategy,
    MySQLTruncatePartitionExpression,
)
from rhosocial.activerecord.backend.suggestion import (
    PartitionFallback,
    PartitionOperation,
    PartitionProperty,
    PartitionRequest,
    PartitionStrategy,
    PartitionSubpartition,
    SuggestionAnswerStatus,
    SuggestionValueState,
)
from rhosocial.activerecord.backend.suggestion.protocols import (
    PartitionMaintenanceSuggestionSupport,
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
    "truncate": PartitionRequest.for_truncate,
    "detach": PartitionRequest.for_detach,
    "attach": PartitionRequest.for_attach,
    "exchange": PartitionRequest.for_exchange,
    "split": PartitionRequest.for_split,
    "merge": PartitionRequest.for_merge,
    "coalesce": PartitionRequest.for_coalesce,
    "remove_partitioning": PartitionRequest.for_remove_partitioning,
    "move": PartitionRequest.for_move,
    "analyze": PartitionRequest.for_analyze,
    "check": PartitionRequest.for_check,
    "optimize": PartitionRequest.for_optimize,
    "rebuild": PartitionRequest.for_rebuild,
    "repair": PartitionRequest.for_repair,
    "retention": PartitionRequest.for_retention,
    "table_drop": PartitionRequest.for_table_drop,
}


def _strategy(dialect, word):
    """A strategy clause carrying the given MySQL word.

    An artifact carries the word, so a request read back from one presents a
    clause rather than a member: the maintenance branches read the word off it
    through ``.word``. ``PartitionStrategy`` spells every word MySQL does.
    """
    clause = PartitionByRangeClause(dialect, [Column(dialect, "id")])
    clause.method = word
    clause.word = word
    return clause


def _request(intent, dialect, strategy, **fields):
    """Build a PartitionRequest for one maintenance operation."""
    return _REQUEST_FACTORIES[intent](strategy, **fields)


def _answer(dialect, intent, strategy=None, **fields):
    return dialect.suggest_partition_maintenance(
        _request(intent, dialect, strategy or PartitionStrategy.RANGE, **fields)
    )


def _range(dialect, name, bound):
    return PartitionDefinitionExpression(
        dialect, name=name, less_than=[MySQLPartitionValue(dialect, bound)]
    )


def _keyed(dialect):
    """The key every range clause needs so the node accepts its construction."""
    return [Column(dialect, "id")]


def _sql(operations):
    return " ".join(expr.to_sql()[0] for expr in operations)


def _report_names(answer):
    return {report.name for report in answer.property_reports}


# -- protocol shape --------------------------------------------------------- #


def test_dialect_satisfies_the_maintenance_protocol(dialect):
    assert isinstance(dialect, PartitionMaintenanceSuggestionSupport)


def test_answer_is_one_frozen_value_for_every_operation(dialect):
    for operation in PartitionOperation:
        answer = dialect.suggest_partition_maintenance(
            _request(operation.value, dialect, PartitionStrategy.RANGE)
        )
        assert dataclasses.is_dataclass(answer)
        assert answer.operation is operation
        assert answer.status in set(SuggestionAnswerStatus)
        assert answer.state in set(SuggestionValueState)
        with pytest.raises(dataclasses.FrozenInstanceError):
            answer.state = SuggestionValueState.VALUED


def test_every_operation_is_answered_with_the_canonical_vocabulary(dialect):
    for operation in PartitionOperation:
        request = _request(operation.value, dialect, PartitionStrategy.RANGE)
        answer = dialect.suggest_partition_maintenance(request)
        if answer.status is SuggestionAnswerStatus.REFUSED:
            assert answer.state is SuggestionValueState.ABSENT
            assert answer.alternatives
            assert answer.reason
        else:
            assert answer.state is not None
            assert answer.operations == () or answer.is_actionable
        assert answer.reports_cover(request.requested)


# -- build ------------------------------------------------------------------ #


def test_build_returns_real_partition_by_clauses(dialect):
    for word, cls in (
        ("RANGE", MySQLPartitionByRange),
        ("RANGE COLUMNS", MySQLPartitionByRangeColumns),
        ("LIST", MySQLPartitionByList),
        ("LIST COLUMNS", MySQLPartitionByListColumns),
    ):
        answer = _answer(
            dialect,
            "build",
            _strategy(dialect, word),
            keys=_keyed(dialect),
            definitions=[_range(dialect, "p0", 100), _range(dialect, "p1", 200)],
        )
        assert answer.state is SuggestionValueState.VALUED
        assert len(answer.operations) == 1
        assert type(answer.operations[0]) is cls


def test_build_accepts_a_word_or_a_clause_node_as_the_strategy(dialect):
    """A member and a clause carrying the same word answer identically."""
    from_word = _answer(
        dialect,
        "build",
        PartitionStrategy.RANGE,
        keys=_keyed(dialect),
        definitions=[_range(dialect, "p0", 100)],
    )
    from_clause = _answer(
        dialect,
        "build",
        _strategy(dialect, "RANGE"),
        keys=_keyed(dialect),
        definitions=[_range(dialect, "p0", 100)],
    )
    assert from_word.state is from_clause.state
    assert from_word.state is SuggestionValueState.VALUED
    assert type(from_clause.operations[0]) is MySQLPartitionByRange


def test_build_hash_without_keys_is_refused(dialect):
    answer = _answer(dialect, "build", PartitionStrategy.HASH)
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert PartitionProperty.KEYS in _report_names(answer)


def test_build_range_without_definitions_is_refused(dialect):
    answer = _answer(dialect, "build", PartitionStrategy.RANGE)
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert PartitionProperty.DEFINITIONS in _report_names(answer)


def test_build_negative_count_is_refused(dialect):
    answer = _answer(dialect, "build", PartitionStrategy.HASH, count=-2)
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert PartitionProperty.COUNT in _report_names(answer)


# -- table_drop and remove_partitioning ------------------------------------- #


def test_table_drop_is_drop_table_statement(dialect):
    answer = _answer(dialect, "table_drop", table="orders")
    assert len(answer.operations) == 1
    assert isinstance(answer.operations[0], DropTableStatement)


def test_remove_partitioning_renders_the_real_expression(dialect):
    answer = _answer(dialect, "remove_partitioning", table="orders")
    assert len(answer.operations) == 1
    assert type(answer.operations[0]) is MySQLRemovePartitioningExpression


# -- coalesce --------------------------------------------------------------- #


def test_coalesce_for_hash_and_key_only(dialect):
    answer = _answer(
        dialect, "coalesce", PartitionStrategy.HASH, table="orders", count=2
    )
    assert len(answer.operations) == 1
    assert type(answer.operations[0]) is MySQLCoalescePartitionExpression

    answer = _answer(
        dialect,
        "coalesce",
        PartitionStrategy.RANGE,
        table="orders",
        count=2,
        requested=(
            PartitionProperty.TABLE,
            PartitionProperty.STRATEGY,
            PartitionProperty.COUNT,
        ),
    )
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert PartitionProperty.STRATEGY in _report_names(answer)


def test_coalesce_needs_a_positive_count(dialect):
    for count in (0, -1, "two", None):
        answer = _answer(
            dialect, "coalesce", PartitionStrategy.HASH, table="orders", count=count
        )
        assert answer.status is SuggestionAnswerStatus.REFUSED
        assert PartitionProperty.COUNT in _report_names(answer)


# -- add / split ------------------------------------------------------------ #


def test_add_append_and_reorganize(dialect):
    answer = _answer(
        dialect,
        "add",
        PartitionStrategy.RANGE,
        table="orders",
        definitions=[_range(dialect, "p9", 900)],
    )
    assert len(answer.operations) == 1
    assert type(answer.operations[0]) is MySQLAddPartitionExpression

    answer = _answer(
        dialect,
        "add",
        PartitionStrategy.RANGE,
        table="orders",
        source="p9",
        target=[_range(dialect, "p9", 800), _range(dialect, "p10", 900)],
    )
    assert len(answer.operations) == 1
    assert type(answer.operations[0]) is MySQLReorganizePartitionExpression


def test_add_hash_growth_is_refused_by_name(dialect):
    answer = _answer(
        dialect, "add", PartitionStrategy.HASH, table="orders", definitions=[]
    )
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert "ADD PARTITION PARTITIONS" in answer.reason


def test_split_uses_reorganize_partition(dialect):
    answer = _answer(
        dialect,
        "split",
        PartitionStrategy.RANGE,
        table="orders",
        source="p9",
        target=[_range(dialect, "p9", 800), _range(dialect, "p10", 900)],
    )
    assert len(answer.operations) == 1
    assert type(answer.operations[0]) is MySQLReorganizePartitionExpression


def test_split_of_a_hash_table_is_refused(dialect):
    answer = _answer(
        dialect,
        "split",
        PartitionStrategy.HASH,
        table="orders",
        source="p0",
        target=[_range(dialect, "p0", 10), _range(dialect, "p1", 20)],
    )
    assert answer.status is SuggestionAnswerStatus.REFUSED


# -- drop ------------------------------------------------------------------- #


def test_drop_returns_drop_partition_and_tri_state(dialect):
    answer = _answer(
        dialect, "drop", PartitionStrategy.RANGE, table="orders", names=("p0",)
    )
    assert len(answer.operations) == 1
    assert type(answer.operations[0]) is MySQLDropPartitionExpression

    answer = _answer(dialect, "drop", PartitionStrategy.RANGE, table="orders")
    assert answer.status is SuggestionAnswerStatus.SATISFIED
    assert answer.state is SuggestionValueState.ABSENT
    assert answer.is_actionable is False


def test_drop_points_at_the_coalesce_kind_for_hash(dialect):
    answer = _answer(
        dialect, "drop", PartitionStrategy.HASH, table="orders", names=("p0",)
    )
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert PartitionFallback.COALESCE in answer.alternatives


def test_drop_without_a_table_is_refused(dialect):
    answer = _answer(dialect, "drop", PartitionStrategy.RANGE, names=("p0",))
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert PartitionProperty.TABLE in _report_names(answer)


def test_merge_is_always_refused(dialect):
    answer = _answer(
        dialect, "merge", PartitionStrategy.RANGE, table="orders", source="p0"
    )
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.alternatives


# -- truncate and the table-wide maintenance ones --------------------------- #


def test_truncate_renders_the_real_expression(dialect):
    answer = _answer(
        dialect, "truncate", PartitionStrategy.RANGE, table="orders", names=("p0",)
    )
    assert len(answer.operations) == 1
    assert type(answer.operations[0]) is MySQLTruncatePartitionExpression


@pytest.mark.parametrize(
    "intent", ["analyze", "check", "optimize", "rebuild", "repair"]
)
def test_table_wide_maintenance_is_answered(dialect, intent):
    answer = _answer(
        dialect, intent, PartitionStrategy.RANGE, table="orders", names=("p0",)
    )
    # Either the server spells the per-partition form, or the answer refuses
    # and names a fallback; silence is never an option.
    assert answer.status is SuggestionAnswerStatus.REFUSED or answer.is_actionable
    if answer.status is SuggestionAnswerStatus.REFUSED:
        assert answer.alternatives and answer.reason


def test_truncate_without_names_does_nothing(dialect):
    answer = _answer(dialect, "truncate", PartitionStrategy.RANGE, table="orders")
    assert answer.status is SuggestionAnswerStatus.SATISFIED
    assert answer.state is SuggestionValueState.ABSENT


# -- retention -------------------------------------------------------------- #


def test_retention_drops_old_partitions_and_keeps_last(dialect):
    definitions = [
        _range(dialect, "p0", "2024-01-01"),
        _range(dialect, "p1", "2024-02-01"),
        _range(dialect, "p2", "2024-03-01"),
        _range(dialect, "p3", "2024-04-01"),
    ]
    answer = _answer(
        dialect,
        "retention",
        PartitionStrategy.RANGE,
        table="orders",
        definitions=definitions,
        cutoff="2024-02-15",
    )
    assert answer.is_actionable
    sql = _sql(answer.operations)
    assert "DROP PARTITION" in sql
    assert "p0" in sql and "p1" in sql
    assert "p2" not in sql and "p3" not in sql


def test_retention_keeps_one_when_everything_is_expired(dialect):
    definitions = [
        _range(dialect, "p0", "2024-01-01"),
        _range(dialect, "p1", "2024-02-01"),
    ]
    answer = _answer(
        dialect,
        "retention",
        PartitionStrategy.RANGE,
        table="orders",
        definitions=definitions,
        cutoff="2025-01-01",
    )
    sql = _sql(answer.operations)
    assert "DROP PARTITION" in sql
    assert "p1" not in sql


def test_retention_without_candidates_does_nothing(dialect):
    definitions = [_range(dialect, "p0", "2024-01-01")]
    answer = _answer(
        dialect,
        "retention",
        PartitionStrategy.RANGE,
        table="orders",
        definitions=definitions,
        cutoff="2020-01-01",
    )
    assert answer.status is SuggestionAnswerStatus.SATISFIED
    assert answer.state is SuggestionValueState.ABSENT
    assert answer.operations == ()


def test_retention_refuses_a_non_range_strategy(dialect):
    answer = _answer(
        dialect,
        "retention",
        PartitionStrategy.HASH,
        table="orders",
        definitions=[_range(dialect, "p0", 1)],
        cutoff="2024-01-01",
    )
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert PartitionProperty.STRATEGY in _report_names(answer)


# -- exchange / detach / attach -------------------------------------------- #


def test_exchange_renders_the_expression(dialect):
    answer = _answer(
        dialect,
        "exchange",
        PartitionStrategy.RANGE,
        table="orders",
        names=("p0",),
        target="plain",
        validation=True,
    )
    assert answer.is_actionable
    assert type(answer.operations[0]) is MySQLExchangePartitionExpression


def test_exchange_names_both_tables(dialect):
    answer = _answer(
        dialect, "exchange", PartitionStrategy.RANGE, names=("p0",), target="plain"
    )
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert PartitionProperty.TABLE in _report_names(answer)


def test_detach_and_attach_are_refused_with_chain_fallbacks(dialect):
    for intent, fallback in (
        ("detach", PartitionFallback.EXCHANGE),
        ("attach", PartitionFallback.ADD_PARTITION),
    ):
        answer = _answer(
            dialect,
            intent,
            PartitionStrategy.RANGE,
            table="orders",
            names=("p0",),
            target="plain",
        )
        assert answer.status is SuggestionAnswerStatus.REFUSED
        assert answer.state is SuggestionValueState.ABSENT
        assert fallback in answer.alternatives
        assert answer.reason


# -- move and the unspellable ones ----------------------------------------- #


def test_move_is_refused_with_a_fallback(dialect):
    answer = _answer(
        dialect, "move", PartitionStrategy.RANGE, table="orders", names=("p0",)
    )
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.alternatives


# -- refusals and property reports ----------------------------------------- #


def test_refusals_explain_themselves_and_cover_the_requested_properties(dialect):
    for operation in PartitionOperation:
        request = _request(operation.value, dialect, PartitionStrategy.RANGE)
        answer = dialect.suggest_partition_maintenance(request)
        if answer.status is not SuggestionAnswerStatus.REFUSED:
            continue
        assert answer.reason, operation
        assert answer.alternatives, operation
        assert all(
            alternative in set(PartitionFallback) for alternative in answer.alternatives
        ), operation
        assert answer.reports_cover(request.requested), operation
        for report in answer.property_reports:
            assert isinstance(report.honoured, bool)
            assert report.name in set(PartitionRequest.PROPERTIES)


def test_answers_report_only_the_properties_they_read(dialect):
    for intent, fields in (
        ("build", dict(keys=_keyed(dialect))),
        ("drop", dict(table="orders")),
        ("add", dict(table="orders")),
        ("split", dict(table="orders")),
        ("retention", dict(table="orders")),
        ("table_drop", dict(table="orders")),
    ):
        answer = _answer(dialect, intent, PartitionStrategy.RANGE, **fields)
        assert answer.property_reports, intent


# -- subpartitions --------------------------------------------------------- #


def _with_subpartition(request, subpartition):
    return dataclasses.replace(request, subpartition=subpartition)


def test_build_appends_a_subpartition_clause_for_range_parents(dialect):
    sub = PartitionSubpartition(
        strategy=PartitionStrategy.HASH, count=2, keys=[Column(dialect, "tenant_id")]
    )
    answer = dialect.suggest_partition_maintenance(
        _with_subpartition(
            _request(
                "build",
                dialect,
                PartitionStrategy.RANGE,
                keys=_keyed(dialect),
                definitions=[_range(dialect, "p0", 100)],
            ),
            sub,
        )
    )
    assert answer.is_actionable
    assert answer.operations[0].subpartition_by is not None
    assert isinstance(answer.operations[0].subpartition_by, MySQLSubpartitionClause)


def test_build_subpartition_by_key_without_count(dialect):
    sub = PartitionSubpartition(
        strategy=PartitionStrategy.KEY, keys=[Column(dialect, "tenant_id")]
    )
    answer = dialect.suggest_partition_maintenance(
        _with_subpartition(
            _request(
                "build",
                dialect,
                PartitionStrategy.RANGE,
                keys=_keyed(dialect),
                definitions=[_range(dialect, "p0", 100)],
            ),
            sub,
        )
    )
    assert answer.is_actionable
    clause = answer.operations[0].subpartition_by
    assert clause.strategy is MySQLSubpartitionStrategy("KEY")


def test_build_subpartition_is_refused_for_a_hash_parent(dialect):
    sub = PartitionSubpartition(strategy=PartitionStrategy.HASH, count=2)
    answer = dialect.suggest_partition_maintenance(
        _with_subpartition(
            _request(
                "build",
                dialect,
                PartitionStrategy.HASH,
                count=4,
                requested=(
                    PartitionProperty.STRATEGY,
                    PartitionProperty.KEYS,
                    PartitionProperty.DEFINITIONS,
                    PartitionProperty.COUNT,
                    PartitionProperty.SUBPARTITION,
                ),
            ),
            sub,
        )
    )
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert PartitionProperty.SUBPARTITION in _report_names(answer)


def test_build_subpartition_refuses_a_non_hash_key_strategy(dialect):
    sub = PartitionSubpartition(strategy=PartitionStrategy.RANGE)
    answer = dialect.suggest_partition_maintenance(
        _with_subpartition(
            _request(
                "build",
                dialect,
                PartitionStrategy.RANGE,
                keys=_keyed(dialect),
                definitions=[_range(dialect, "p0", 100)],
            ),
            sub,
        )
    )
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert "subpartition strategy" in answer.reason


def test_build_without_a_subpartition_is_unchanged(dialect):
    plain = _answer(
        dialect,
        "build",
        PartitionStrategy.RANGE,
        keys=_keyed(dialect),
        definitions=[_range(dialect, "p0", 100)],
    )
    assert plain.is_actionable
    assert plain.operations[0].subpartition_by is None


def test_property_reports_omit_unrequested_names(dialect):
    answer = _answer(
        dialect,
        "drop",
        PartitionStrategy.RANGE,
        table="orders",
        names=("p0",),
        requested=(PartitionProperty.TABLE,),
    )
    assert answer.reports_cover((PartitionProperty.TABLE,))
    assert PartitionProperty.NAMES not in _report_names(answer)
