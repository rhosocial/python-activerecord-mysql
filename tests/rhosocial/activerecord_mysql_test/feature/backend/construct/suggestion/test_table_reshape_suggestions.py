# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/suggestion/test_table_reshape_suggestions.py
"""Offline conformance for MySQL's three table-reshape suggestions.

The answers are values: the tests assert the route matrix, the exact statements
MySQL can spell, and the invariants that make a satisfied answer executable
and a refusal explicit.  No database is touched.
"""

from rhosocial.activerecord.backend.expression import (
    Column,
    ColumnConstraint,
    ColumnDefinition,
    ColumnPrimaryKeyConstraint,
    ComparisonPredicate,
    CreateTableStatement,
    Parameter,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements.ddl_partition import (
    PartitionByHashClause,
)
from rhosocial.activerecord.backend.expression.types import IntegerType, VarCharType
from rhosocial.activerecord.backend.suggestion import (
    ChangePointFallback,
    DataCopyRequest,
    DataCopyRoute,
    DependentsPolicy,
    IdentityPolicy,
    ReshapeMode,
    ReshapeProperty,
    ReshapeRoute,
    ReshapeStrategy,
    SuggestionAnswerStatus,
    SuggestionValueState,
    SwapStrategy,
    TableReshapeRequest,
    TableSwapRequest,
)

from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect


def _dialect():
    return MySQLDialect((8, 0, 0))


def _primary_key(dialect, type_=IntegerType):
    return ColumnConstraint(dialect, branch=ColumnPrimaryKeyConstraint(dialect))


def _declaration(dialect, table_name, varchar_size=32, partition=None):
    return CreateTableStatement(
        dialect,
        Table(dialect, table_name),
        [
            ColumnDefinition(
                dialect,
                "id",
                IntegerType(dialect),
                constraints=[_primary_key(dialect)],
            ),
            ColumnDefinition(dialect, "code", VarCharType(dialect, varchar_size)),
        ],
        partition=partition,
    )


def _partitioned_declaration(dialect, table_name):
    return _declaration(
        dialect,
        table_name,
        partition=PartitionByHashClause(dialect, [Column(dialect, "id")]),
    )


def _reshape_request(dialect, declaration, **kwargs):
    return TableReshapeRequest(
        ReshapeMode.RESHAPE,
        (Table(dialect, "orders"),),
        (Table(dialect, "orders"),),
        target_declarations=(declaration,),
        staging_names=kwargs.pop("staging_names", ("orders__staging",)),
        backup_names=kwargs.pop("backup_names", ("orders__bak",)),
        **kwargs,
    )


def _split_request(dialect, declarations, rules=None):
    return TableReshapeRequest(
        ReshapeMode.SPLIT,
        (Table(dialect, "orders"),),
        (Table(dialect, "orders_2024"), Table(dialect, "orders_2025")),
        target_declarations=declarations,
        staging_names=("orders_2024__staging", "orders_2025__staging"),
        backup_names=("orders__bak",),
        split_rules=rules or (object(), object()),
    )


def _merge_request(dialect, declaration, rules=None):
    return TableReshapeRequest(
        ReshapeMode.MERGE,
        (Table(dialect, "orders_2024"), Table(dialect, "orders_2025")),
        (Table(dialect, "orders"),),
        target_declarations=(declaration,),
        staging_names=("orders__staging",),
        backup_names=("orders_2024__bak", "orders_2025__bak"),
        merge_rules=rules or (object(), object()),
    )


class TestShadowReshape:
    def test_type_reshape_creates_staging_copies_and_swaps(self):
        dialect = _dialect()
        declaration = _declaration(dialect, "orders", varchar_size=64)
        answer = dialect.suggest_table_reshape(_reshape_request(dialect, declaration))

        assert answer.status is SuggestionAnswerStatus.SATISFIED
        assert answer.state is SuggestionValueState.VALUED
        assert answer.mode is ReshapeMode.RESHAPE
        assert answer.route is ReshapeRoute.SHADOW
        assert answer.dependents_policy is DependentsPolicy.FOLLOW
        assert answer.requires_quiesce is True
        assert answer.is_actionable

        assert answer.swaps and answer.copies
        assert all(swap.is_actionable for swap in answer.swaps)
        assert all(copy.is_actionable for copy in answer.copies)
        assert all(step.statement is not None for step in answer.steps)
        assert answer.statements

        assert answer.steps[0].statement.to_sql() == (
            "CREATE TABLE `orders__staging` "
            "(`id` INT PRIMARY KEY, `code` VARCHAR(64))",
            (),
        )
        assert answer.swaps[0].strategy is SwapStrategy.ATOMIC_MULTI_RENAME
        assert answer.swaps[0].atomic is True
        assert answer.swaps[0].statements[0].to_sql() == (
            "RENAME TABLE `orders` TO `orders__bak`, `orders__staging` TO `orders`",
            (),
        )
        assert answer.copies[0].route is DataCopyRoute.INSERT_SELECT
        assert answer.copies[0].chunk_key == ("id",)
        assert answer.copies[0].identity_policy is IdentityPolicy.PRESERVE

    def test_partition_reshape_keeps_the_declared_partition_clause(self):
        dialect = _dialect()
        declaration = _partitioned_declaration(dialect, "orders")
        answer = dialect.suggest_table_reshape(_reshape_request(dialect, declaration))

        assert answer.is_actionable
        staging_sql = answer.steps[0].statement.to_sql()
        assert staging_sql == (
            "CREATE TABLE `orders__staging` (`id` INT PRIMARY KEY, `code` VARCHAR(32)) "
            "PARTITION BY HASH (`id`)",
            (),
        )

    def test_absent_declaration_carries_structure_forward_with_create_like(self):
        dialect = _dialect()
        answer = dialect.suggest_table_reshape(
            TableReshapeRequest(
                ReshapeMode.RESHAPE,
                (Table(dialect, "orders"),),
                (Table(dialect, "orders"),),
                staging_names=("orders__staging",),
                backup_names=("orders__bak",),
                column_mappings=((("id", "id"), ("code", "code")),),
            )
        )

        assert answer.status is SuggestionAnswerStatus.SATISFIED
        assert answer.state is SuggestionValueState.VALUED
        assert answer.steps[0].statement.to_sql() == (
            "CREATE TABLE `orders__staging` LIKE `orders`",
            (),
        )
        assert answer.copies[0].chunk_key == ("id",)

    def test_target_partition_without_declaration_is_refused(self):
        dialect = _dialect()
        answer = dialect.suggest_table_reshape(
            TableReshapeRequest(
                ReshapeMode.RESHAPE,
                (Table(dialect, "orders"),),
                (Table(dialect, "orders"),),
                staging_names=("orders__staging",),
                backup_names=("orders__bak",),
                column_mappings=((("id", "id"),),),
                target_partition="p2024",
            )
        )

        assert answer.status is SuggestionAnswerStatus.REFUSED
        assert answer.state is SuggestionValueState.ABSENT
        assert "target declaration" in answer.reason
        assert answer.alternatives == (ChangePointFallback.SUPPLY_DECLARATION,)

    def test_absent_declaration_without_a_mapping_cannot_chunk(self):
        dialect = _dialect()
        answer = dialect.suggest_table_reshape(
            TableReshapeRequest(
                ReshapeMode.RESHAPE,
                (Table(dialect, "orders"),),
                (Table(dialect, "orders"),),
                staging_names=("orders__staging",),
                backup_names=("orders__bak",),
            )
        )

        assert answer.status is SuggestionAnswerStatus.REFUSED
        assert answer.state is SuggestionValueState.ABSENT
        assert "chunk key" in answer.reason

    def test_property_reports_cover_every_requested_name(self):
        dialect = _dialect()
        requested = (
            ReshapeProperty.ROUTE,
            ReshapeProperty.SWAP,
            ReshapeProperty.COPY,
            ReshapeProperty.DEPENDENTS,
            ReshapeProperty.IDENTITY,
        )
        answer = dialect.suggest_table_reshape(
            _reshape_request(dialect, _declaration(dialect, "orders"), requested=requested)
        )

        assert answer.reports_cover(requested)
        assert all(report.honoured for report in answer.property_reports)


class TestSwap:
    def test_swap_is_one_atomic_multi_rename(self):
        dialect = _dialect()
        answer = dialect.suggest_table_swap(
            TableSwapRequest(
                staging_name="orders__staging",
                final_name="orders",
                table=Table(dialect, "orders"),
                backup_name="orders__bak",
            )
        )

        assert answer.status is SuggestionAnswerStatus.SATISFIED
        assert answer.state is SuggestionValueState.VALUED
        assert answer.is_actionable
        assert answer.strategy is SwapStrategy.ATOMIC_MULTI_RENAME
        assert answer.atomic is True
        assert answer.steps and all(step.statement is not None for step in answer.steps)
        assert answer.statements[0].to_sql() == (
            "RENAME TABLE `orders` TO `orders__bak`, `orders__staging` TO `orders`",
            (),
        )
        assert answer.rollback_statements[0].to_sql() == (
            "RENAME TABLE `orders` TO `orders__staging`, `orders__bak` TO `orders`",
            (),
        )

    def test_swap_refuses_duplicate_names(self):
        dialect = _dialect()
        answer = dialect.suggest_table_swap(
            TableSwapRequest(
                staging_name="orders",
                final_name="orders",
                table=Table(dialect, "orders"),
                backup_name="orders__bak",
            )
        )

        assert answer.status is SuggestionAnswerStatus.REFUSED
        assert answer.state is SuggestionValueState.ABSENT
        assert not answer.statements
        assert answer.reason
        assert answer.alternatives == (ChangePointFallback.SUPPLY_FIELD,)

    def test_new_name_swap_has_no_backup(self):
        dialect = _dialect()
        answer = dialect.suggest_table_swap(
            TableSwapRequest(
                staging_name="orders_2024__staging",
                final_name="orders_2024",
            )
        )

        assert answer.status is SuggestionAnswerStatus.SATISFIED
        assert answer.state is SuggestionValueState.VALUED
        assert answer.statements[0].to_sql() == (
            "RENAME TABLE `orders_2024__staging` TO `orders_2024`",
            (),
        )
        assert answer.rollback_statements[0].to_sql() == (
            "RENAME TABLE `orders_2024` TO `orders_2024__staging`",
            (),
        )


class TestDataCopy:
    def test_insert_select_supplies_chunk_key_and_limits(self):
        dialect = _dialect()
        answer = dialect.suggest_data_copy(
            DataCopyRequest(
                source=Table(dialect, "orders"),
                target=Table(dialect, "orders__staging"),
                chunk_key=("id",),
                batch_size=500,
                preserve_identity=True,
            )
        )

        assert answer.status is SuggestionAnswerStatus.SATISFIED
        assert answer.state is SuggestionValueState.VALUED
        assert answer.route is DataCopyRoute.INSERT_SELECT
        assert answer.chunk_key == ("id",)
        assert answer.batch_limit == 500
        assert answer.order_key == ("id",)
        assert answer.identity_policy is IdentityPolicy.PRESERVE
        assert answer.copy_statements == ()
        assert answer.is_actionable

    def test_insert_select_reports_reset_when_identity_is_not_preserved(self):
        dialect = _dialect()
        answer = dialect.suggest_data_copy(
            DataCopyRequest(
                source=Table(dialect, "orders"),
                target=Table(dialect, "orders__staging"),
                chunk_key=("id",),
            )
        )

        assert answer.identity_policy is IdentityPolicy.RESET
        assert answer.batch_limit is None

    def test_insert_select_without_chunk_key_is_refused(self):
        dialect = _dialect()
        answer = dialect.suggest_data_copy(
            DataCopyRequest(
                source=Table(dialect, "orders"),
                target=Table(dialect, "orders__staging"),
            )
        )

        assert answer.status is SuggestionAnswerStatus.REFUSED
        assert answer.state is SuggestionValueState.ABSENT
        assert answer.route is DataCopyRoute.UNSUPPORTED
        assert "chunk key" in answer.reason
        assert answer.alternatives == (ChangePointFallback.SUPPLY_FIELD,)

    def test_exchange_partition_carries_its_statement(self):
        dialect = _dialect()
        answer = dialect.suggest_data_copy(
            DataCopyRequest(
                source=Table(dialect, "orders__staging"),
                target=Table(dialect, "orders"),
                target_partition="p2024",
            )
        )

        assert answer.status is SuggestionAnswerStatus.SATISFIED
        assert answer.state is SuggestionValueState.VALUED
        assert answer.route is DataCopyRoute.PARTITION_EXCHANGE
        assert answer.chunk_key == ()
        assert answer.copy_statements[0].to_sql() == (
            "ALTER TABLE `orders` EXCHANGE PARTITION `p2024` "
            "WITH TABLE `orders__staging` WITH VALIDATION",
            (),
        )
        assert answer.is_actionable

    def test_exchange_partition_without_validation_before_5_7(self):
        dialect = MySQLDialect((5, 6, 0))
        answer = dialect.suggest_data_copy(
            DataCopyRequest(
                source=Table(dialect, "orders__staging"),
                target=Table(dialect, "orders"),
                target_partition="p2024",
            )
        )

        assert answer.copy_statements[0].to_sql() == (
            "ALTER TABLE `orders` EXCHANGE PARTITION `p2024` "
            "WITH TABLE `orders__staging` WITHOUT VALIDATION",
            (),
        )

    def test_exchange_partition_needs_a_named_partition(self):
        dialect = _dialect()
        answer = dialect.suggest_data_copy(
            DataCopyRequest(
                source=Table(dialect, "orders__staging"),
                target=Table(dialect, "orders"),
                target_partition=object(),
            )
        )

        assert answer.status is SuggestionAnswerStatus.REFUSED
        assert answer.state is SuggestionValueState.ABSENT
        assert not answer.copy_statements

    def test_online_copy_is_refused(self):
        dialect = _dialect()
        answer = dialect.suggest_data_copy(
            DataCopyRequest(
                source=Table(dialect, "orders"),
                target=Table(dialect, "orders__staging"),
                chunk_key=("id",),
                online=True,
            )
        )

        assert answer.status is SuggestionAnswerStatus.REFUSED
        assert answer.state is SuggestionValueState.ABSENT
        assert answer.reason
        assert answer.alternatives


class TestSplitAndMerge:
    def test_split_has_one_copy_and_swap_per_target(self):
        dialect = _dialect()
        request = _split_request(
            dialect,
            (
                _declaration(dialect, "orders_2024"),
                _declaration(dialect, "orders_2025", varchar_size=64),
            ),
        )
        answer = dialect.suggest_table_reshape(request)

        assert answer.status is SuggestionAnswerStatus.SATISFIED
        assert answer.state is SuggestionValueState.VALUED
        assert answer.mode is ReshapeMode.SPLIT
        assert answer.route is ReshapeRoute.SPLIT_MERGE
        assert len(answer.copies) == 2
        assert len(answer.swaps) == 2
        assert all(copy.is_actionable for copy in answer.copies)
        assert all(swap.is_actionable for swap in answer.swaps)
        assert all(step.statement is not None for step in answer.steps)

        # The branch swaps are new-name swaps; the old table's backup is a
        # separate SWAP_BEFORE step in the reshape plan.
        backup_step = next(
            step for step in answer.steps if step.role.value == "swap_before"
        )
        assert backup_step.statement.to_sql() == (
            "RENAME TABLE `orders` TO `orders__bak`",
            (),
        )
        assert answer.swaps[0].statements[0].to_sql() == (
            "RENAME TABLE `orders_2024__staging` TO `orders_2024`",
            (),
        )
        assert answer.swaps[1].statements[0].to_sql() == (
            "RENAME TABLE `orders_2025__staging` TO `orders_2025`",
            (),
        )

    def test_merge_copies_each_source_into_one_staging_table(self):
        dialect = _dialect()
        request = _merge_request(dialect, _declaration(dialect, "orders"))
        answer = dialect.suggest_table_reshape(request)

        assert answer.status is SuggestionAnswerStatus.SATISFIED
        assert answer.state is SuggestionValueState.VALUED
        assert answer.mode is ReshapeMode.MERGE
        assert answer.route is ReshapeRoute.SPLIT_MERGE
        assert len(answer.copies) == 2
        assert len(answer.swaps) == 1
        assert answer.copies[0].chunk_key == ("id",)
        assert answer.copies[1].chunk_key == ("id",)
        backup_sql = [
            step.statement.to_sql()[0]
            for step in answer.steps
            if step.role.value == "swap_before"
        ]
        assert backup_sql == [
            "RENAME TABLE `orders_2024` TO `orders_2024__bak`",
            "RENAME TABLE `orders_2025` TO `orders_2025__bak`",
        ]
        assert answer.swaps[0].statements[0].to_sql() == (
            "RENAME TABLE `orders__staging` TO `orders`",
            (),
        )

    def test_split_copies_carry_each_branch_rule_as_its_source_filter(self):
        dialect = _dialect()
        left = ComparisonPredicate(
            dialect, "=", Column(dialect, "year"), Parameter(dialect, 2024)
        )
        right = ComparisonPredicate(
            dialect, "=", Column(dialect, "year"), Parameter(dialect, 2025)
        )
        request = _split_request(
            dialect,
            (_declaration(dialect, "orders_2024"), _declaration(dialect, "orders_2025")),
            rules=(left, right),
        )
        answer = dialect.suggest_table_reshape(request)

        assert [copy.source_filter for copy in answer.copies] == [left, right]

    def test_merge_copies_carry_each_source_rule_as_its_source_filter(self):
        dialect = _dialect()
        first = ComparisonPredicate(
            dialect, ">=", Column(dialect, "year"), Parameter(dialect, 2024)
        )
        second = ComparisonPredicate(
            dialect, ">=", Column(dialect, "year"), Parameter(dialect, 2025)
        )
        request = _merge_request(
            dialect, _declaration(dialect, "orders"), rules=(first, second)
        )
        answer = dialect.suggest_table_reshape(request)

        assert [copy.source_filter for copy in answer.copies] == [first, second]

    def test_opaque_rules_leave_the_source_filter_unset(self):
        dialect = _dialect()
        answer = dialect.suggest_table_reshape(
            _split_request(
                dialect,
                (
                    _declaration(dialect, "orders_2024"),
                    _declaration(dialect, "orders_2025"),
                ),
            )
        )

        assert all(copy.source_filter is None for copy in answer.copies)


class TestValuedInvariants:
    def test_every_satisfied_answer_is_valued_and_executable(self):
        dialect = _dialect()
        reshape = dialect.suggest_table_reshape(
            _reshape_request(dialect, _declaration(dialect, "orders"))
        )
        split = dialect.suggest_table_reshape(
            _split_request(
                dialect,
                (
                    _declaration(dialect, "orders_2024"),
                    _declaration(dialect, "orders_2025"),
                ),
            )
        )
        merge = dialect.suggest_table_reshape(
            _merge_request(dialect, _declaration(dialect, "orders"))
        )
        swap = dialect.suggest_table_swap(
            TableSwapRequest(
                staging_name="orders__staging",
                final_name="orders",
                table=Table(dialect, "orders"),
                backup_name="orders__bak",
            )
        )
        copy = dialect.suggest_data_copy(
            DataCopyRequest(
                source=Table(dialect, "orders"),
                target=Table(dialect, "orders__staging"),
                chunk_key=("id",),
            )
        )
        exchange = dialect.suggest_data_copy(
            DataCopyRequest(
                source=Table(dialect, "orders__staging"),
                target=Table(dialect, "orders"),
                target_partition="p2024",
            )
        )

        answers = (reshape, split, merge, swap, copy, exchange)
        for answer in answers:
            assert answer.status is SuggestionAnswerStatus.SATISFIED
            assert answer.state is SuggestionValueState.VALUED
            assert answer.state is not SuggestionValueState.ABSORBED
            assert answer.is_actionable

        for answer in (reshape, split, merge):
            assert answer.swaps and answer.copies
            assert all(swap_item.is_actionable for swap_item in answer.swaps)
            assert all(copy_item.is_actionable for copy_item in answer.copies)
            assert all(step.statement is not None for step in answer.steps)
            assert answer.statements
            assert answer.rollback_statements

        for answer in (swap,):
            assert answer.statements
            assert all(step.statement is not None for step in answer.steps)

        assert copy.copy_statements == ()
        assert copy.chunk_key
        assert exchange.copy_statements


class TestRefusals:
    def test_native_route_is_refused_not_faked(self):
        dialect = _dialect()
        answer = dialect.suggest_table_reshape(
            _reshape_request(
                dialect,
                _declaration(dialect, "orders"),
                strategy=ReshapeStrategy.NATIVE,
            )
        )

        assert answer.status is SuggestionAnswerStatus.REFUSED
        assert answer.state is SuggestionValueState.ABSENT
        assert answer.route is ReshapeRoute.NATIVE
        assert answer.native is None
        assert not answer.swaps and not answer.copies
        assert not answer.steps and not answer.statements
        assert answer.reason
        assert ChangePointFallback.REBUILD in answer.alternatives

    def test_dependents_block_instead_of_claiming_recreation(self):
        dialect = _dialect()
        answer = dialect.suggest_table_reshape(
            _reshape_request(
                dialect,
                _declaration(dialect, "orders"),
                dependents=(object(),),
            )
        )

        assert answer.status is SuggestionAnswerStatus.REFUSED
        assert answer.state is SuggestionValueState.ABSENT
        assert answer.dependents_policy is DependentsPolicy.BLOCK
        assert not answer.swaps and not answer.copies
        assert "dependent" in answer.reason
        assert answer.alternatives

    def test_online_reshape_is_refused(self):
        dialect = _dialect()
        answer = dialect.suggest_table_reshape(
            _reshape_request(dialect, _declaration(dialect, "orders"), online=True)
        )

        assert answer.status is SuggestionAnswerStatus.REFUSED
        assert answer.state is SuggestionValueState.ABSENT
        assert not answer.swaps and not answer.copies
        assert answer.alternatives

    def test_missing_staging_and_backup_names(self):
        dialect = _dialect()
        answer = dialect.suggest_table_reshape(
            TableReshapeRequest(
                ReshapeMode.RESHAPE,
                (Table(dialect, "orders"),),
                (Table(dialect, "orders"),),
                target_declarations=(_declaration(dialect, "orders"),),
            )
        )

        assert answer.status is SuggestionAnswerStatus.REFUSED
        assert answer.state is SuggestionValueState.ABSENT
        assert "staging name" in answer.reason
        assert answer.alternatives == (ChangePointFallback.SUPPLY_FIELD,)

    def test_split_without_rules_is_refused(self):
        dialect = _dialect()
        answer = dialect.suggest_table_reshape(
            TableReshapeRequest(
                ReshapeMode.SPLIT,
                (Table(dialect, "orders"),),
                (Table(dialect, "orders_2024"), Table(dialect, "orders_2025")),
                target_declarations=(
                    _declaration(dialect, "orders_2024"),
                    _declaration(dialect, "orders_2025"),
                ),
                staging_names=("s1", "s2"),
                backup_names=("b1",),
            )
        )

        assert answer.status is SuggestionAnswerStatus.REFUSED
        assert answer.state is SuggestionValueState.ABSENT
        assert "split rules" in answer.reason

    def test_merge_without_rules_is_refused(self):
        dialect = _dialect()
        answer = dialect.suggest_table_reshape(
            TableReshapeRequest(
                ReshapeMode.MERGE,
                (Table(dialect, "orders_2024"), Table(dialect, "orders_2025")),
                (Table(dialect, "orders"),),
                target_declarations=(_declaration(dialect, "orders"),),
                staging_names=("s1",),
                backup_names=("b1", "b2"),
            )
        )

        assert answer.status is SuggestionAnswerStatus.REFUSED
        assert answer.state is SuggestionValueState.ABSENT
        assert "merge rules" in answer.reason

    def test_opaque_target_declaration_is_refused(self):
        dialect = _dialect()
        answer = dialect.suggest_table_reshape(
            _reshape_request(dialect, object())
        )

        assert answer.status is SuggestionAnswerStatus.REFUSED
        assert answer.state is SuggestionValueState.ABSENT
        assert answer.alternatives == (ChangePointFallback.SUPPLY_DECLARATION,)

    def test_declaration_without_primary_key_cannot_chunk(self):
        dialect = _dialect()
        declaration = CreateTableStatement(
            dialect,
            Table(dialect, "orders"),
            [ColumnDefinition(dialect, "code", VarCharType(dialect, 32))],
        )
        answer = dialect.suggest_table_reshape(_reshape_request(dialect, declaration))

        assert answer.status is SuggestionAnswerStatus.REFUSED
        assert answer.state is SuggestionValueState.ABSENT
        assert "primary key" in answer.reason

    def test_non_table_source_is_refused(self):
        dialect = _dialect()
        answer = dialect.suggest_table_reshape(
            TableReshapeRequest(
                ReshapeMode.RESHAPE,
                (object(),),
                (Table(dialect, "orders"),),
            )
        )

        assert answer.status is SuggestionAnswerStatus.REFUSED
        assert answer.state is SuggestionValueState.ABSENT
        assert answer.alternatives == (ChangePointFallback.SUPPLY_DECLARATION,)

    def test_every_refusal_names_an_alternative_and_carries_no_payload(self):
        dialect = _dialect()
        declaration = _declaration(dialect, "orders")
        answers = (
            dialect.suggest_table_reshape(
                _reshape_request(dialect, declaration, strategy=ReshapeStrategy.NATIVE)
            ),
            dialect.suggest_table_reshape(
                _reshape_request(dialect, declaration, dependents=(object(),))
            ),
            dialect.suggest_data_copy(
                DataCopyRequest(
                    source=Table(dialect, "orders"),
                    target=Table(dialect, "orders__staging"),
                )
            ),
            dialect.suggest_table_swap(
                TableSwapRequest(
                    staging_name="orders",
                    final_name="orders",
                    table=Table(dialect, "orders"),
                    backup_name="orders__bak",
                )
            ),
        )
        for answer in answers:
            assert answer.status is SuggestionAnswerStatus.REFUSED
            assert answer.state is SuggestionValueState.ABSENT
            assert answer.state is not SuggestionValueState.ABSORBED
            assert answer.alternatives
            assert answer.reason
