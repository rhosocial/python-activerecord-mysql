# tests/rhosocial/activerecord_mysql_test/feature/partition/test_partition_suggestions.py
"""Offline contracts for MySQL's per-operation partition suggestions.

Every supported operation has its own protocol, method and frozen value class.
The tests also render the returned expression nodes, so a happy path proves real
MySQL SQL rather than merely returning an object with the right shape.
"""

import dataclasses

import pytest
from rhosocial.activerecord.backend.dialect.capability_surface import snapshot_dialect
from rhosocial.activerecord.backend.expression import Column, DropTableStatement
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    PartitionDefinitionExpression,
    SubpartitionDefinitionExpression,
)
from rhosocial.activerecord.backend.suggestion import (
    CreateTableRequest,
    CreateTableSuggestion,
    DropTableRequest,
    DropTableSuggestion,
    PartitionAddRequest,
    PartitionAnalyzeRequest,
    PartitionAttachRequest,
    PartitionBuildRequest,
    PartitionCheckRequest,
    PartitionCoalesceRequest,
    PartitionDetachRequest,
    PartitionDropRequest,
    PartitionExchangeRequest,
    PartitionMergeRequest,
    PartitionMoveRequest,
    PartitionOperation,
    PartitionOptimizeRequest,
    PartitionProperty,
    PartitionRebuildRequest,
    PartitionRemovePartitioningRequest,
    PartitionRepairRequest,
    PartitionRetentionRequest,
    PartitionSplitRequest,
    PartitionStrategy,
    PartitionSubAddRequest,
    PartitionSubCoalesceRequest,
    PartitionSubDropRequest,
    PartitionSubExchangeRequest,
    PartitionSubMergeRequest,
    PartitionSubMoveRequest,
    PartitionSubpartition,
    PartitionSubSplitRequest,
    PartitionTableDropRequest,
    PartitionTruncateRequest,
    SuggestionAnswerStatus,
    SuggestionValueState,
)
from rhosocial.activerecord.backend.suggestion import definitions as suggestion_values
from rhosocial.activerecord.backend.suggestion import protocols as suggestion_protocols
from rhosocial.activerecord.backend.suggestion import resolve_partition_suggestion

from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect
from rhosocial.activerecord.backend.impl.mysql.expression.query_parts import (
    MySQLAddPartitionExpression,
    MySQLAnalyzePartitionExpression,
    MySQLCheckPartitionExpression,
    MySQLCoalescePartitionExpression,
    MySQLDropPartitionExpression,
    MySQLExchangePartitionExpression,
    MySQLOptimizePartitionExpression,
    MySQLPartitionByHash,
    MySQLPartitionByKey,
    MySQLPartitionByList,
    MySQLPartitionByRange,
    MySQLPartitionValue,
    MySQLRebuildPartitionExpression,
    MySQLRemovePartitioningExpression,
    MySQLReorganizePartitionExpression,
    MySQLRepairPartitionExpression,
    MySQLSubpartitionClause,
    MySQLTruncatePartitionExpression,
)


@pytest.fixture
def dialect():
    return MySQLDialect(version=(8, 0, 0))


def test_maintenance_capabilities_live_in_their_own_provider(dialect):
    groups = snapshot_dialect(dialect, "mysql").groups
    maintenance = groups["mysql:partition_maintenance"]
    declaration = groups.get("mysql:partition", {})
    assert "supports_add_partition" in maintenance
    assert "format_mysql_reorganize_partition_expression" in maintenance
    assert "supports_add_partition" not in declaration


#: One request, protocol and value class per operation -- the single explicit
#: pairing this test reads. Nothing is resolved by name at run time.
_REQUEST_CLASSES = {
    PartitionOperation.BUILD: PartitionBuildRequest,
    PartitionOperation.ADD: PartitionAddRequest,
    PartitionOperation.DROP: PartitionDropRequest,
    PartitionOperation.TRUNCATE: PartitionTruncateRequest,
    PartitionOperation.DETACH: PartitionDetachRequest,
    PartitionOperation.ATTACH: PartitionAttachRequest,
    PartitionOperation.EXCHANGE: PartitionExchangeRequest,
    PartitionOperation.SPLIT: PartitionSplitRequest,
    PartitionOperation.MERGE: PartitionMergeRequest,
    PartitionOperation.COALESCE: PartitionCoalesceRequest,
    PartitionOperation.REMOVE_PARTITIONING: PartitionRemovePartitioningRequest,
    PartitionOperation.MOVE: PartitionMoveRequest,
    PartitionOperation.ANALYZE: PartitionAnalyzeRequest,
    PartitionOperation.CHECK: PartitionCheckRequest,
    PartitionOperation.OPTIMIZE: PartitionOptimizeRequest,
    PartitionOperation.REBUILD: PartitionRebuildRequest,
    PartitionOperation.REPAIR: PartitionRepairRequest,
    PartitionOperation.RETENTION: PartitionRetentionRequest,
    PartitionOperation.TABLE_DROP: PartitionTableDropRequest,
    PartitionOperation.SUB_ADD: PartitionSubAddRequest,
    PartitionOperation.SUB_DROP: PartitionSubDropRequest,
    PartitionOperation.SUB_SPLIT: PartitionSubSplitRequest,
    PartitionOperation.SUB_MERGE: PartitionSubMergeRequest,
    PartitionOperation.SUB_MOVE: PartitionSubMoveRequest,
    PartitionOperation.SUB_EXCHANGE: PartitionSubExchangeRequest,
    PartitionOperation.SUB_COALESCE: PartitionSubCoalesceRequest,
}

_PROTOCOLS = {
    PartitionOperation.BUILD: suggestion_protocols.PartitionBuildSuggestionSupport,
    PartitionOperation.ADD: suggestion_protocols.PartitionAddSuggestionSupport,
    PartitionOperation.DROP: suggestion_protocols.PartitionDropSuggestionSupport,
    PartitionOperation.TRUNCATE: suggestion_protocols.PartitionTruncateSuggestionSupport,
    PartitionOperation.DETACH: suggestion_protocols.PartitionDetachSuggestionSupport,
    PartitionOperation.ATTACH: suggestion_protocols.PartitionAttachSuggestionSupport,
    PartitionOperation.EXCHANGE: suggestion_protocols.PartitionExchangeSuggestionSupport,
    PartitionOperation.SPLIT: suggestion_protocols.PartitionSplitSuggestionSupport,
    PartitionOperation.MERGE: suggestion_protocols.PartitionMergeSuggestionSupport,
    PartitionOperation.COALESCE: suggestion_protocols.PartitionCoalesceSuggestionSupport,
    PartitionOperation.REMOVE_PARTITIONING: (
        suggestion_protocols.PartitionRemovePartitioningSuggestionSupport
    ),
    PartitionOperation.MOVE: suggestion_protocols.PartitionMoveSuggestionSupport,
    PartitionOperation.ANALYZE: suggestion_protocols.PartitionAnalyzeSuggestionSupport,
    PartitionOperation.CHECK: suggestion_protocols.PartitionCheckSuggestionSupport,
    PartitionOperation.OPTIMIZE: suggestion_protocols.PartitionOptimizeSuggestionSupport,
    PartitionOperation.REBUILD: suggestion_protocols.PartitionRebuildSuggestionSupport,
    PartitionOperation.REPAIR: suggestion_protocols.PartitionRepairSuggestionSupport,
    PartitionOperation.RETENTION: suggestion_protocols.PartitionRetentionSuggestionSupport,
    PartitionOperation.TABLE_DROP: suggestion_protocols.PartitionTableDropSuggestionSupport,
    PartitionOperation.SUB_ADD: suggestion_protocols.PartitionSubAddSuggestionSupport,
    PartitionOperation.SUB_DROP: suggestion_protocols.PartitionSubDropSuggestionSupport,
    PartitionOperation.SUB_SPLIT: suggestion_protocols.PartitionSubSplitSuggestionSupport,
    PartitionOperation.SUB_MERGE: suggestion_protocols.PartitionSubMergeSuggestionSupport,
    PartitionOperation.SUB_MOVE: suggestion_protocols.PartitionSubMoveSuggestionSupport,
    PartitionOperation.SUB_EXCHANGE: suggestion_protocols.PartitionSubExchangeSuggestionSupport,
    PartitionOperation.SUB_COALESCE: suggestion_protocols.PartitionSubCoalesceSuggestionSupport,
}

_VALUE_CLASSES = {
    PartitionOperation.BUILD: suggestion_values.PartitionBuildSuggestion,
    PartitionOperation.ADD: suggestion_values.PartitionAddSuggestion,
    PartitionOperation.DROP: suggestion_values.PartitionDropSuggestion,
    PartitionOperation.TRUNCATE: suggestion_values.PartitionTruncateSuggestion,
    PartitionOperation.DETACH: suggestion_values.PartitionDetachSuggestion,
    PartitionOperation.ATTACH: suggestion_values.PartitionAttachSuggestion,
    PartitionOperation.EXCHANGE: suggestion_values.PartitionExchangeSuggestion,
    PartitionOperation.SPLIT: suggestion_values.PartitionSplitSuggestion,
    PartitionOperation.MERGE: suggestion_values.PartitionMergeSuggestion,
    PartitionOperation.COALESCE: suggestion_values.PartitionCoalesceSuggestion,
    PartitionOperation.REMOVE_PARTITIONING: (
        suggestion_values.PartitionRemovePartitioningSuggestion
    ),
    PartitionOperation.MOVE: suggestion_values.PartitionMoveSuggestion,
    PartitionOperation.ANALYZE: suggestion_values.PartitionAnalyzeSuggestion,
    PartitionOperation.CHECK: suggestion_values.PartitionCheckSuggestion,
    PartitionOperation.OPTIMIZE: suggestion_values.PartitionOptimizeSuggestion,
    PartitionOperation.REBUILD: suggestion_values.PartitionRebuildSuggestion,
    PartitionOperation.REPAIR: suggestion_values.PartitionRepairSuggestion,
    PartitionOperation.RETENTION: suggestion_values.PartitionRetentionSuggestion,
    PartitionOperation.TABLE_DROP: suggestion_values.PartitionTableDropSuggestion,
    PartitionOperation.SUB_ADD: suggestion_values.PartitionSubAddSuggestion,
    PartitionOperation.SUB_DROP: suggestion_values.PartitionSubDropSuggestion,
    PartitionOperation.SUB_SPLIT: suggestion_values.PartitionSubSplitSuggestion,
    PartitionOperation.SUB_MERGE: suggestion_values.PartitionSubMergeSuggestion,
    PartitionOperation.SUB_MOVE: suggestion_values.PartitionSubMoveSuggestion,
    PartitionOperation.SUB_EXCHANGE: suggestion_values.PartitionSubExchangeSuggestion,
    PartitionOperation.SUB_COALESCE: suggestion_values.PartitionSubCoalesceSuggestion,
}


def _value_class(operation):
    return _VALUE_CLASSES[operation]


_METHODS = {
    PartitionOperation.BUILD: lambda dialect: dialect.suggest_partition_build,
    PartitionOperation.ADD: lambda dialect: dialect.suggest_partition_add,
    PartitionOperation.DROP: lambda dialect: dialect.suggest_partition_drop,
    PartitionOperation.TRUNCATE: lambda dialect: dialect.suggest_partition_truncate,
    PartitionOperation.DETACH: lambda dialect: dialect.suggest_partition_detach,
    PartitionOperation.ATTACH: lambda dialect: dialect.suggest_partition_attach,
    PartitionOperation.EXCHANGE: lambda dialect: dialect.suggest_partition_exchange,
    PartitionOperation.SPLIT: lambda dialect: dialect.suggest_partition_split,
    PartitionOperation.MERGE: lambda dialect: dialect.suggest_partition_merge,
    PartitionOperation.COALESCE: lambda dialect: dialect.suggest_partition_coalesce,
    PartitionOperation.REMOVE_PARTITIONING: (
        lambda dialect: dialect.suggest_partition_remove_partitioning
    ),
    PartitionOperation.MOVE: lambda dialect: dialect.suggest_partition_move,
    PartitionOperation.ANALYZE: lambda dialect: dialect.suggest_partition_analyze,
    PartitionOperation.CHECK: lambda dialect: dialect.suggest_partition_check,
    PartitionOperation.OPTIMIZE: lambda dialect: dialect.suggest_partition_optimize,
    PartitionOperation.REBUILD: lambda dialect: dialect.suggest_partition_rebuild,
    PartitionOperation.REPAIR: lambda dialect: dialect.suggest_partition_repair,
    PartitionOperation.RETENTION: lambda dialect: dialect.suggest_partition_retention,
    PartitionOperation.TABLE_DROP: lambda dialect: dialect.suggest_partition_table_drop,
    PartitionOperation.SUB_ADD: lambda dialect: dialect.suggest_partition_sub_add,
    PartitionOperation.SUB_DROP: lambda dialect: dialect.suggest_partition_sub_drop,
    PartitionOperation.SUB_SPLIT: lambda dialect: dialect.suggest_partition_sub_split,
    PartitionOperation.SUB_MERGE: lambda dialect: dialect.suggest_partition_sub_merge,
    PartitionOperation.SUB_MOVE: lambda dialect: dialect.suggest_partition_sub_move,
    PartitionOperation.SUB_EXCHANGE: lambda dialect: dialect.suggest_partition_sub_exchange,
    PartitionOperation.SUB_COALESCE: lambda dialect: dialect.suggest_partition_sub_coalesce,
}


def _method(dialect, operation):
    """The operation's method, read from an explicit table (absent -> None)."""
    try:
        return _METHODS[operation](dialect)
    except AttributeError:
        return None


def _protocol(operation):
    return _PROTOCOLS[operation]


def _range(dialect, name, bound, subpartitions=()):
    return PartitionDefinitionExpression(
        dialect,
        name=name,
        less_than=[MySQLPartitionValue(dialect, bound)],
        subpartitions=list(subpartitions),
    )


def _fields(dialect, operation):
    definitions = [_range(dialect, "p0", 100), _range(dialect, "p1", 200)]
    replacements = [_range(dialect, "p0", 100), _range(dialect, "p1", 200)]
    common = {"table": Table(dialect, "orders")}
    return {
        PartitionOperation.BUILD: {
            "keys": [Column(dialect, "id")],
            "definitions": definitions,
        },
        PartitionOperation.ADD: dict(common, definitions=[_range(dialect, "p2", 300)]),
        PartitionOperation.DROP: dict(common, names=("p0",)),
        PartitionOperation.TRUNCATE: dict(common, names=("p0",)),
        PartitionOperation.DETACH: dict(common, names=("p0",), target="plain"),
        PartitionOperation.ATTACH: dict(
            common,
            names=("p0",),
            definitions=[_range(dialect, "p0", 100)],
            target="plain",
        ),
        PartitionOperation.EXCHANGE: dict(common, names=("p0",), target="plain", validation=True),
        PartitionOperation.SPLIT: dict(common, source="p0", target=replacements),
        PartitionOperation.COALESCE: dict(common, count=2),
        PartitionOperation.REMOVE_PARTITIONING: common,
        PartitionOperation.MOVE: dict(common, names=("p0",), destination="fast_storage"),
        PartitionOperation.ANALYZE: dict(common, names=("p0",)),
        PartitionOperation.CHECK: dict(common, names=("p0",)),
        PartitionOperation.OPTIMIZE: dict(common, names=("p0",)),
        PartitionOperation.REBUILD: dict(common, names=("p0",)),
        PartitionOperation.REPAIR: dict(common, names=("p0",)),
        PartitionOperation.RETENTION: dict(
            common,
            definitions=[
                _range(dialect, "p0", "2024-01-01"),
                _range(dialect, "p1", "2024-02-01"),
                _range(dialect, "p2", "2024-03-01"),
            ],
            cutoff="2024-02-15",
        ),
        PartitionOperation.TABLE_DROP: common,
        PartitionOperation.SUB_SPLIT: dict(common, source="p0", target=replacements),
        PartitionOperation.SUB_MERGE: dict(
            common, names=("p0", "p1"), target=[_range(dialect, "p01", 200)]
        ),
    }[operation]


def _request(dialect, operation, **overrides):
    strategy = (
        PartitionStrategy.HASH
        if operation is PartitionOperation.COALESCE
        else PartitionStrategy.RANGE
    )
    strategy = overrides.pop("strategy", strategy)
    fields = _fields(dialect, operation)
    fields.update(overrides)
    return _REQUEST_CLASSES[operation](strategy, **fields)


def _answer(dialect, operation, **overrides):
    request = _request(dialect, operation, **overrides)
    return _method(dialect, operation)(request)


def _sql(answer):
    return " ".join(operation.to_sql()[0] for operation in answer.operations)


def _assert_invariants(answer):
    assert dataclasses.is_dataclass(answer)
    assert "reason" not in {field.name for field in dataclasses.fields(answer)}
    if answer.state is SuggestionValueState.VALUED:
        assert answer.operations
        assert answer.is_actionable
    else:
        assert answer.operations == ()
        assert not answer.is_actionable
    if answer.status is SuggestionAnswerStatus.REFUSED:
        assert answer.state is SuggestionValueState.ABSENT
        assert answer.alternatives
        assert all(isinstance(item, PartitionOperation) for item in answer.alternatives)


# -- structural protocols and values ----------------------------------------


def test_protocol_surface_and_structural_resolution_agree(dialect):
    """Read the suggestion surface from the dialect, never from a test-side list."""
    for operation in PartitionOperation:
        offered = isinstance(dialect, _protocol(operation))
        assert offered == callable(_method(dialect, operation)), operation

        request = _REQUEST_CLASSES[operation](PartitionStrategy.RANGE)
        resolution = resolve_partition_suggestion(dialect, request)
        assert resolution.implemented is offered, operation
        if offered:
            assert type(resolution.answer) is _value_class(operation), operation
            _assert_invariants(resolution.answer)
        else:
            assert resolution.answer is None, operation


@pytest.mark.parametrize("operation", list(PartitionOperation), ids=lambda item: item.value)
def test_each_offered_operation_returns_its_own_frozen_value(dialect, operation):
    if not isinstance(dialect, _protocol(operation)):
        assert _method(dialect, operation) is None
        return
    answer = _answer(dialect, operation)
    assert type(answer) is _value_class(operation)
    _assert_invariants(answer)
    with pytest.raises(dataclasses.FrozenInstanceError):
        answer.state = SuggestionValueState.ABSENT


@pytest.mark.parametrize("operation", list(PartitionOperation), ids=lambda item: item.value)
def test_every_answer_covers_exactly_the_requested_properties(dialect, operation):
    if not isinstance(dialect, _protocol(operation)):
        assert _method(dialect, operation) is None
        return
    request = _request(dialect, operation)
    answer = _method(dialect, operation)(request)
    assert answer.reports_cover(request.requested)
    assert len(answer.property_reports) == len(set(request.requested))
    assert {report.name for report in answer.property_reports} == set(request.requested)
    for report in answer.property_reports:
        assert isinstance(report.honoured, bool)
        if answer.status is SuggestionAnswerStatus.REFUSED and not report.honoured:
            assert report.reason


def test_unrequested_properties_are_not_reported(dialect):
    answer = _answer(
        dialect,
        PartitionOperation.DROP,
        requested=(PartitionProperty.TABLE,),
    )
    assert [report.name for report in answer.property_reports] == [PartitionProperty.TABLE]


# -- real happy-path expressions and SQL ------------------------------------


@pytest.mark.parametrize(
    "operation,expression_class",
    [
        (PartitionOperation.ADD, MySQLAddPartitionExpression),
        (PartitionOperation.DROP, MySQLDropPartitionExpression),
        (PartitionOperation.TRUNCATE, MySQLTruncatePartitionExpression),
        (PartitionOperation.EXCHANGE, MySQLExchangePartitionExpression),
        (PartitionOperation.SPLIT, MySQLReorganizePartitionExpression),
        (PartitionOperation.COALESCE, MySQLCoalescePartitionExpression),
        (PartitionOperation.REMOVE_PARTITIONING, MySQLRemovePartitioningExpression),
        (PartitionOperation.ANALYZE, MySQLAnalyzePartitionExpression),
        (PartitionOperation.CHECK, MySQLCheckPartitionExpression),
        (PartitionOperation.OPTIMIZE, MySQLOptimizePartitionExpression),
        (PartitionOperation.REBUILD, MySQLRebuildPartitionExpression),
        (PartitionOperation.REPAIR, MySQLRepairPartitionExpression),
        (PartitionOperation.RETENTION, MySQLDropPartitionExpression),
        (PartitionOperation.TABLE_DROP, DropTableStatement),
        (PartitionOperation.SUB_SPLIT, MySQLReorganizePartitionExpression),
        (PartitionOperation.SUB_MERGE, MySQLReorganizePartitionExpression),
    ],
)
def test_happy_paths_return_real_expressions(dialect, operation, expression_class):
    answer = _answer(dialect, operation)
    assert answer.status is SuggestionAnswerStatus.SATISFIED
    assert answer.state is SuggestionValueState.VALUED
    assert len(answer.operations) == 1
    assert type(answer.operations[0]) is expression_class
    assert answer.operations[0].to_sql()[0]


def test_build_returns_real_range_list_hash_and_key_clauses(dialect):
    range_answer = _answer(dialect, PartitionOperation.BUILD)
    assert type(range_answer.operations[0]) is MySQLPartitionByRange
    assert "PARTITION BY RANGE" in _sql(range_answer)
    assert "PARTITION `p0`" in _sql(range_answer)

    list_answer = _answer(dialect, PartitionOperation.BUILD, strategy=PartitionStrategy.LIST)
    assert type(list_answer.operations[0]) is MySQLPartitionByList

    hash_answer = _answer(
        dialect,
        PartitionOperation.BUILD,
        strategy=PartitionStrategy.HASH,
        keys=[Column(dialect, "id")],
        definitions=(),
        count=4,
    )
    assert type(hash_answer.operations[0]) is MySQLPartitionByHash
    assert "PARTITIONS 4" in _sql(hash_answer)

    key_answer = _answer(
        dialect,
        PartitionOperation.BUILD,
        strategy=PartitionStrategy.KEY,
        keys=(),
        definitions=(),
        count=2,
    )
    assert type(key_answer.operations[0]) is MySQLPartitionByKey
    assert "KEY ()" in _sql(key_answer)


def test_build_appends_a_real_subpartition_clause(dialect):
    subpartition = PartitionSubpartition(
        strategy=PartitionStrategy.HASH,
        keys=(Column(dialect, "tenant_id"),),
        count=2,
    )
    answer = _answer(dialect, PartitionOperation.BUILD, subpartition=subpartition)
    clause = answer.operations[0].subpartition_by
    assert isinstance(clause, MySQLSubpartitionClause)
    sql = _sql(answer)
    assert "SUBPARTITION BY HASH" in sql
    assert "SUBPARTITIONS 2" in sql


@pytest.mark.parametrize(
    "operation,expected",
    [
        (PartitionOperation.DROP, "ALTER TABLE `orders` DROP PARTITION `p0`"),
        (PartitionOperation.TRUNCATE, "ALTER TABLE `orders` TRUNCATE PARTITION `p0`"),
        (
            PartitionOperation.EXCHANGE,
            "ALTER TABLE `orders` EXCHANGE PARTITION `p0` WITH TABLE `plain` WITH VALIDATION",
        ),
        (PartitionOperation.COALESCE, "ALTER TABLE `orders` COALESCE PARTITION 2"),
        (PartitionOperation.REMOVE_PARTITIONING, "ALTER TABLE `orders` REMOVE PARTITIONING"),
        (PartitionOperation.ANALYZE, "ALTER TABLE `orders` ANALYZE PARTITION `p0`"),
        (PartitionOperation.CHECK, "ALTER TABLE `orders` CHECK PARTITION `p0`"),
        (PartitionOperation.OPTIMIZE, "ALTER TABLE `orders` OPTIMIZE PARTITION `p0`"),
        (PartitionOperation.REBUILD, "ALTER TABLE `orders` REBUILD PARTITION `p0`"),
        (PartitionOperation.REPAIR, "ALTER TABLE `orders` REPAIR PARTITION `p0`"),
        (PartitionOperation.TABLE_DROP, "DROP TABLE `orders`"),
    ],
)
def test_happy_paths_render_exact_mysql_sql(dialect, operation, expected):
    assert _sql(_answer(dialect, operation)) == expected


def test_add_and_split_render_their_distinct_reorganization_paths(dialect):
    add_sql = _sql(_answer(dialect, PartitionOperation.ADD))
    assert add_sql.startswith("ALTER TABLE `orders` ADD PARTITION (")
    assert "PARTITION `p2`" in add_sql

    reorganized_add = _answer(
        dialect,
        PartitionOperation.ADD,
        definitions=(),
        source="p1",
        target=[_range(dialect, "p1", 150), _range(dialect, "p2", 200)],
    )
    assert type(reorganized_add.operations[0]) is MySQLReorganizePartitionExpression
    assert "REORGANIZE PARTITION `p1` INTO" in _sql(reorganized_add)

    split_sql = _sql(_answer(dialect, PartitionOperation.SPLIT))
    assert split_sql.startswith("ALTER TABLE `orders` REORGANIZE PARTITION `p0` INTO (")
    assert "PARTITION `p1`" in split_sql


def test_retention_and_subpartition_reorganization_render_real_sql(dialect):
    retention = _answer(dialect, PartitionOperation.RETENTION)
    assert _sql(retention) == "ALTER TABLE `orders` DROP PARTITION `p0`, `p1`"

    sub_split = _answer(
        dialect,
        PartitionOperation.SUB_SPLIT,
        target=[
            _range(
                dialect,
                "p0",
                100,
                subpartitions=[
                    SubpartitionDefinitionExpression(dialect, "p0_s0"),
                    SubpartitionDefinitionExpression(dialect, "p0_s1"),
                ],
            )
        ],
    )
    assert "REORGANIZE PARTITION `p0` INTO" in _sql(sub_split)
    assert "`p0_s0`" in _sql(sub_split) and "`p0_s1`" in _sql(sub_split)

    sub_merge = _answer(dialect, PartitionOperation.SUB_MERGE)
    assert _sql(sub_merge).startswith("ALTER TABLE `orders` REORGANIZE PARTITION `p0`, `p1` INTO (")


# -- absent answers, refusals and per-property reports -----------------------


def test_no_names_is_a_satisfied_absent_answer(dialect):
    for operation in (
        PartitionOperation.DROP,
        PartitionOperation.TRUNCATE,
        PartitionOperation.ANALYZE,
        PartitionOperation.CHECK,
        PartitionOperation.OPTIMIZE,
        PartitionOperation.REBUILD,
        PartitionOperation.REPAIR,
    ):
        answer = _answer(dialect, operation, names=())
        assert answer.status is SuggestionAnswerStatus.SATISFIED
        assert answer.state is SuggestionValueState.ABSENT
        assert answer.operations == ()
        _assert_invariants(answer)


def test_detach_attach_and_move_name_operation_alternatives(dialect):
    detach = _answer(dialect, PartitionOperation.DETACH)
    assert detach.status is SuggestionAnswerStatus.SATISFIED
    assert detach.state is SuggestionValueState.VALUED
    assert detach.is_actionable

    expected = {
        PartitionOperation.ATTACH: (PartitionOperation.ADD, PartitionOperation.EXCHANGE),
        PartitionOperation.MOVE: (PartitionOperation.REBUILD,),
    }
    for operation, alternatives in expected.items():
        answer = _answer(dialect, operation)
        assert answer.status is SuggestionAnswerStatus.REFUSED
        assert answer.state is SuggestionValueState.ABSENT
        assert answer.alternatives == alternatives
        assert answer.operations == ()


def test_hash_drop_and_invalid_build_and_coalesce_reports(dialect):
    drop = _answer(
        dialect,
        PartitionOperation.DROP,
        strategy=PartitionStrategy.HASH,
    )
    assert drop.alternatives == (PartitionOperation.COALESCE,)

    build = _answer(
        dialect,
        PartitionOperation.BUILD,
        strategy=PartitionStrategy.HASH,
        keys=(),
        definitions=(),
    )
    assert build.status is SuggestionAnswerStatus.REFUSED
    reports = {report.name: report for report in build.property_reports}
    assert not reports[PartitionProperty.KEYS].honoured
    assert reports[PartitionProperty.KEYS].reason

    coalesce = _answer(dialect, PartitionOperation.COALESCE, count=0)
    reports = {report.name: report for report in coalesce.property_reports}
    assert coalesce.status is SuggestionAnswerStatus.REFUSED
    assert not reports[PartitionProperty.COUNT].honoured
    assert reports[PartitionProperty.COUNT].reason


def test_retention_without_candidates_is_absent_and_never_drops_last(dialect):
    none = _answer(
        dialect,
        PartitionOperation.RETENTION,
        definitions=[_range(dialect, "p0", "2024-01-01")],
        cutoff="2020-01-01",
    )
    assert none.status is SuggestionAnswerStatus.SATISFIED
    assert none.state is SuggestionValueState.ABSENT

    last = _answer(
        dialect,
        PartitionOperation.RETENTION,
        definitions=[_range(dialect, "p0", "2024-01-01")],
        cutoff="2025-01-01",
    )
    assert last.state is SuggestionValueState.ABSENT
    assert last.operations == ()


@pytest.mark.parametrize(
    "operation,probe,overrides",
    [
        (PartitionOperation.ADD, "supports_add_partition", {}),
        (PartitionOperation.DROP, "supports_drop_partition", {}),
        (PartitionOperation.TRUNCATE, "supports_truncate_partition", {}),
        (PartitionOperation.SPLIT, "supports_reorganize_partition", {}),
        (PartitionOperation.COALESCE, "supports_coalesce_partition", {}),
        (PartitionOperation.REMOVE_PARTITIONING, "supports_remove_partitioning", {}),
        (PartitionOperation.EXCHANGE, "supports_exchange_partition", {}),
        (PartitionOperation.DETACH, "supports_exchange_partition", {}),
        (PartitionOperation.DETACH, "supports_drop_partition", {}),
        (
            PartitionOperation.EXCHANGE,
            "supports_exchange_partition_with_validation",
            {"validation": True},
        ),
        (
            PartitionOperation.EXCHANGE,
            "supports_exchange_partition_without_validation",
            {"validation": False},
        ),
        (PartitionOperation.ANALYZE, "supports_analyze_partition", {}),
        (PartitionOperation.CHECK, "supports_check_partition", {}),
        (PartitionOperation.OPTIMIZE, "supports_optimize_partition", {}),
        (PartitionOperation.REBUILD, "supports_rebuild_partition", {}),
        (PartitionOperation.REPAIR, "supports_repair_partition", {}),
        (PartitionOperation.SUB_SPLIT, "supports_subpartitioning", {}),
    ],
)
def test_capability_probes_gate_their_operation(dialect, monkeypatch, operation, probe, overrides):
    monkeypatch.setattr(dialect, probe, lambda: False)
    answer = _answer(dialect, operation, **overrides)
    assert answer.status is SuggestionAnswerStatus.REFUSED
    _assert_invariants(answer)


# -- CREATE TABLE ------------------------------------------------------------


def test_create_table_is_inline_and_non_transactional(dialect):
    protocol = suggestion_protocols.CreateTableSuggestionSupport
    assert isinstance(dialect, protocol)
    table = Table(dialect, "orders")
    answer = dialect.suggest_create_table(CreateTableRequest(table=table))
    assert type(answer) is CreateTableSuggestion
    assert answer.status is SuggestionAnswerStatus.SATISFIED
    assert answer.state is SuggestionValueState.ABSORBED
    assert answer.inline is True
    assert answer.transactional_ddl is False
    assert answer.statements == ()


def test_drop_table_is_its_own_inline_suggestion(dialect):
    protocol = suggestion_protocols.DropTableSuggestionSupport
    assert isinstance(dialect, protocol)
    table = Table(dialect, "orders")
    answer = dialect.suggest_drop_table(DropTableRequest(table=table))
    assert type(answer) is DropTableSuggestion
    assert answer.status is SuggestionAnswerStatus.SATISFIED
    assert answer.state is SuggestionValueState.VALUED
    assert answer.inline is True
    assert answer.transactional_ddl is False
    assert answer.statements[0].to_sql()[0] == "DROP TABLE `orders`"
