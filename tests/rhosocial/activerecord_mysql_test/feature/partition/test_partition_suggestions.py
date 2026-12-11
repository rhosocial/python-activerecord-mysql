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
    PartitionOperation,
    PartitionProperty,
    PartitionRequest,
    PartitionStrategy,
    PartitionSubpartition,
    SuggestionAnswerStatus,
    SuggestionValueState,
)
from rhosocial.activerecord.backend.suggestion import definitions as suggestion_values
from rhosocial.activerecord.backend.suggestion import protocols as suggestion_protocols
from rhosocial.activerecord.migration.manager import TableMigrationManager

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


def _suffix(operation):
    return "".join(part.capitalize() for part in operation.value.split("_"))


def _value_class(operation):
    return getattr(suggestion_values, f"Partition{_suffix(operation)}Suggestion")


def _protocol(operation):
    return getattr(suggestion_protocols, f"Partition{_suffix(operation)}SuggestionSupport")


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
    factory = getattr(PartitionRequest, f"for_{operation.value}")
    return factory(strategy, **fields)


def _answer(dialect, operation, **overrides):
    request = _request(dialect, operation, **overrides)
    return getattr(dialect, f"suggest_partition_{operation.value}")(request)


def _sql(answer):
    return " ".join(operation.to_sql()[0] for operation in answer.operations)


def _assert_invariants(answer):
    assert dataclasses.is_dataclass(answer)
    assert not hasattr(answer, "reason")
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
        method_name = f"suggest_partition_{operation.value}"
        offered = isinstance(dialect, _protocol(operation))
        assert offered == callable(getattr(dialect, method_name, None)), operation

        request = PartitionRequest(
            operation=operation,
            strategy=PartitionStrategy.RANGE,
            requested=(),
        )
        resolution = TableMigrationManager.partition_suggestion_outcome(dialect, request)
        assert resolution.implemented is offered, operation
        if offered:
            assert type(resolution.answer) is _value_class(operation), operation
            _assert_invariants(resolution.answer)
        else:
            assert resolution.answer is None, operation


@pytest.mark.parametrize("operation", list(PartitionOperation), ids=lambda item: item.value)
def test_each_offered_operation_returns_its_own_frozen_value(dialect, operation):
    if not isinstance(dialect, _protocol(operation)):
        assert not hasattr(dialect, f"suggest_partition_{operation.value}")
        return
    answer = _answer(dialect, operation)
    assert type(answer) is _value_class(operation)
    _assert_invariants(answer)
    with pytest.raises(dataclasses.FrozenInstanceError):
        answer.state = SuggestionValueState.ABSENT


@pytest.mark.parametrize("operation", list(PartitionOperation), ids=lambda item: item.value)
def test_every_answer_covers_exactly_the_requested_properties(dialect, operation):
    if not isinstance(dialect, _protocol(operation)):
        assert not hasattr(dialect, f"suggest_partition_{operation.value}")
        return
    request = _request(dialect, operation)
    answer = getattr(dialect, f"suggest_partition_{operation.value}")(request)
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
