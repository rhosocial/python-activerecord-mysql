# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/suggestion/test_change_point_suggestions.py
"""MySQL's four migration decision-point suggestion protocols, offline.

The plan hands a backend *frozen projections* of declarations. These tests
exercise both those real plan shapes and hand-built points carrying live nodes,
then render every supported chain one action per statement through the dialect's
own formatter -- so the asserted SQL proves the chain is made of existing nodes
and not a hand-written string.
"""

import dataclasses
from enum import Enum

import pytest
from rhosocial.activerecord.backend.expression import BaseExpression, Column, Parameter
from rhosocial.activerecord.backend.expression.objects import Index, Table
from rhosocial.activerecord.backend.expression.predicates import ComparisonPredicate
from rhosocial.activerecord.backend.expression.statements import (
    AddIndexAction,
    AddTableConstraintAction,
    AlterTableStatement,
    DropIndexAction,
    DropTableConstraintAction,
)
from rhosocial.activerecord.backend.expression.statements.ddl_alter import ModifyColumnAction
from rhosocial.activerecord.backend.expression.statements.ddl_partition import PartitionClause
from rhosocial.activerecord.backend.expression.statements.ddl_table import (
    ColumnDefinition,
    IndexDefinition,
    TableCheckConstraint,
    TableConstraint,
    TableExcludeConstraint,
    TableForeignKeyConstraint,
    TablePrimaryKeyConstraint,
    TableUniqueConstraint,
)
from rhosocial.activerecord.backend.expression.types import IntegerType, VarCharType
from rhosocial.activerecord.backend.suggestion import (
    ChangePointFallback,
    ColumnReorderSuggestion,
    PartitionSchemeChangeSuggestion,
    TableConstraintChangeSuggestion,
    TableIndexChangeSuggestion,
)
from rhosocial.activerecord.backend.suggestion.protocols import (
    ColumnReorderSuggestionSupport,
    PartitionSchemeChangeSuggestionSupport,
    TableConstraintChangeSuggestionSupport,
    TableIndexChangeSuggestionSupport,
)
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect
from rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition import (
    MySQLRemovePartitioningExpression,
)


def _freeze(value):
    """Comparable form of a declaration value, without rendering SQL."""
    if value is None or isinstance(value, (str, int, float, bool, bytes, tuple)):
        return value
    if isinstance(value, Enum):
        return ("enum", type(value).__name__, value.name)
    if isinstance(value, BaseExpression):
        return ("params", _freeze(value.get_params()))
    if isinstance(value, (list, set, frozenset)):
        return tuple(_freeze(item) for item in value)
    if isinstance(value, dict):
        return tuple(sorted((str(key), _freeze(item)) for key, item in value.items()))
    return ("repr", repr(value))


PROTOCOLS = (
    (ColumnReorderSuggestionSupport, "suggest_column_reorder"),
    (TableConstraintChangeSuggestionSupport, "suggest_table_constraint_change"),
    (TableIndexChangeSuggestionSupport, "suggest_table_index_change"),
    (PartitionSchemeChangeSuggestionSupport, "suggest_partition_scheme_change"),
)


@pytest.fixture
def dialect():
    return MySQLDialect((8, 0, 0))


def _alter(dialect, action):
    """One action in one statement: no multi-action SQL strings."""
    return AlterTableStatement(dialect, Table(dialect, "events"), action).to_sql()[0]


def _assert_frozen_answer(answer, point, state):
    assert type(answer) is type(point)
    assert answer.state == state
    with pytest.raises(dataclasses.FrozenInstanceError):
        answer.operations = False


_REQUESTED = {
    ColumnReorderSuggestion: ("table_name", "old_fields", "new_fields"),
    TableConstraintChangeSuggestion: (
        "table_name",
        "old_constraint_declarations",
        "new_constraint_declarations",
    ),
    TableIndexChangeSuggestion: (
        "table_name",
        "old_index_declarations",
        "new_index_declarations",
    ),
    PartitionSchemeChangeSuggestion: (
        "table_name",
        "old_partition_declaration",
        "new_partition_declaration",
    ),
}


#: The closed vocabulary each point types its ``alternatives`` against.
_FALLBACK = {
    ColumnReorderSuggestion: ChangePointFallback,
    TableConstraintChangeSuggestion: ChangePointFallback,
    TableIndexChangeSuggestion: ChangePointFallback,
    PartitionSchemeChangeSuggestion: ChangePointFallback,
}


def _assert_refusal(answer, point):
    """A ``False`` answer explains itself and reports every requested property."""
    _assert_frozen_answer(answer, point, "unaddressable")
    assert answer.operations is False
    assert answer.reason
    # A mechanism kind from the point family's closed vocabulary, never prose.
    assert answer.alternatives
    assert all(isinstance(alt, _FALLBACK[type(point)]) for alt in answer.alternatives)
    assert {report.name for report in answer.property_reports} == set(_REQUESTED[type(point)])
    for report in answer.property_reports:
        if report.honoured:
            assert not report.reason
        else:
            assert report.reason


def test_dialect_advertises_all_four_protocols(dialect):
    for protocol, method in PROTOCOLS:
        assert isinstance(dialect, protocol)
        assert callable(getattr(dialect, method))


class TestColumnReorder:
    def test_chain_is_absent_for_empty_point_and_unaddressable_for_a_real_reorder(self, dialect):
        empty = dialect.suggest_column_reorder(
            ColumnReorderSuggestion(
                table_name="events",
                old_order=("id", "created_at"),
                new_order=("id", "created_at"),
            )
        )
        _assert_frozen_answer(empty, empty, "absent")
        assert empty.operations is None

        point = ColumnReorderSuggestion(
            table_name="events",
            old_order=("id", "created_at"),
            new_order=("created_at", "id"),
            reordered_columns=("id", "created_at"),
        )
        answer = dialect.suggest_column_reorder(point)
        _assert_refusal(answer, point)
        assert answer.table_name == point.table_name
        assert answer.new_order == point.new_order
        # The kinds a refusal points at are the declared vocabulary, not prose.
        assert answer.alternatives == (
            ChangePointFallback.REBUILD,
            ChangePointFallback.MIGRATION,
        )
        # The incoming point is untouched: the answer is a new frozen value.
        assert point.operations is None

    def test_docstring_names_available_and_missing_mechanisms(self):
        doc = MySQLDialect.suggest_column_reorder.__doc__
        assert "MySQLAddColumn" in doc and "FIRST" in doc
        assert "ModifyColumnAction" in doc and "after_column" in doc
        assert "ColumnDefinition" in doc and "DataType" in doc
        assert "drop+add" in doc


class TestTableConstraintChange:
    def test_drop_chain_from_frozen_projection_renders(self, dialect):
        # A foreign-key branch is identified by its ``references`` parameter,
        # so the projection unambiguously names a kind MySQL drops by name.
        constraint = TableConstraint(
            dialect,
            branch=TableForeignKeyConstraint(dialect, ["b"], (Table(dialect, "parents"), ["id"])),
            name="fk_b",
        )
        point = TableConstraintChangeSuggestion(
            table_name="events", old_constraints=(_freeze(constraint),), new_constraints=()
        )
        answer = dialect.suggest_table_constraint_change(point)
        _assert_frozen_answer(answer, point, "actions")
        assert len(answer.operations) == 1
        assert isinstance(answer.operations[0], DropTableConstraintAction)
        assert _alter(dialect, answer.operations[0]) == (
            "ALTER TABLE `events` DROP CONSTRAINT `fk_b`"
        )

    def test_ambiguous_frozen_columns_branch_is_false(self, dialect):
        """PRIMARY KEY and UNIQUE freeze to the same ``{columns}`` branch."""
        unique = TableConstraint(
            dialect, branch=TableUniqueConstraint(dialect, ["created_at"]), name="uq_created"
        )
        point = TableConstraintChangeSuggestion(
            table_name="events", old_constraints=(_freeze(unique),), new_constraints=()
        )
        answer = dialect.suggest_table_constraint_change(point)
        _assert_refusal(answer, point)
        assert answer.alternatives == (ChangePointFallback.MIGRATION,)

    def test_add_chain_from_live_node_renders(self, dialect):
        constraint = TableConstraint(
            dialect, branch=TableUniqueConstraint(dialect, ["created_at"]), name="uq_created"
        )
        point = TableConstraintChangeSuggestion(
            table_name="events", old_constraints=(), new_constraints=(constraint,)
        )
        answer = dialect.suggest_table_constraint_change(point)
        _assert_frozen_answer(answer, point, "actions")
        assert len(answer.operations) == 1
        assert isinstance(answer.operations[0], AddTableConstraintAction)
        assert _alter(dialect, answer.operations[0]) == (
            "ALTER TABLE `events` ADD CONSTRAINT `uq_created` UNIQUE (`created_at`)"
        )

    def test_drop_then_add_is_two_actions(self, dialect):
        old = TableConstraint(dialect, branch=TableUniqueConstraint(dialect, ["a"]), name="uq_a")
        new = TableConstraint(
            dialect,
            branch=TableForeignKeyConstraint(dialect, ["b"], (Table(dialect, "parents"), ["id"])),
            name="fk_b",
        )
        point = TableConstraintChangeSuggestion(
            table_name="events", old_constraints=(old,), new_constraints=(new,)
        )
        answer = dialect.suggest_table_constraint_change(point)
        assert [type(op) for op in answer.operations] == [
            DropTableConstraintAction,
            AddTableConstraintAction,
        ]
        assert _alter(dialect, answer.operations[0]) == (
            "ALTER TABLE `events` DROP CONSTRAINT `uq_a`"
        )
        assert _alter(dialect, answer.operations[1]) == (
            "ALTER TABLE `events` ADD CONSTRAINT `fk_b` "
            "FOREIGN KEY (`b`) REFERENCES `parents` (`id`)"
        )

    def test_unaddressable_kinds_and_ambiguous_projections_are_false(self, dialect):
        primary_key = TableConstraint(
            dialect, branch=TablePrimaryKeyConstraint(dialect, ["id"]), name="pk_events"
        )
        excluded = TableConstraint(
            dialect, branch=TableExcludeConstraint(dialect, ["a"]), name="ex_a"
        )
        cases = (
            TableConstraintChangeSuggestion(table_name="events", old_constraints=(primary_key,)),
            TableConstraintChangeSuggestion(table_name="events", new_constraints=(excluded,)),
            TableConstraintChangeSuggestion(
                table_name="events", new_constraints=(_freeze(primary_key),)
            ),
            TableConstraintChangeSuggestion(
                table_name="events",
                old_constraints=(_freeze(primary_key),),
                new_constraints=(primary_key,),
            ),
        )
        for point in cases:
            answer = dialect.suggest_table_constraint_change(point)
            _assert_refusal(answer, point)

    def test_unchanged_point_is_absent(self, dialect):
        point = TableConstraintChangeSuggestion(table_name="events")
        answer = dialect.suggest_table_constraint_change(point)
        _assert_frozen_answer(answer, point, "absent")
        assert answer.operations is None


class TestTableIndexChange:
    def test_add_and_drop_chains_from_frozen_projections_render(self, dialect):
        old = IndexDefinition(dialect, "idx_old", ["a"])
        new = IndexDefinition(dialect, "idx_new", ["b"])
        point = TableIndexChangeSuggestion(
            table_name="events", old_indexes=(_freeze(old),), new_indexes=(_freeze(new),)
        )
        answer = dialect.suggest_table_index_change(point)
        _assert_frozen_answer(answer, point, "actions")
        assert [type(op) for op in answer.operations] == [
            DropIndexAction,
            AddIndexAction,
        ]
        assert _alter(dialect, answer.operations[0]) == (
            "ALTER TABLE `events` DROP INDEX `idx_old`"
        )
        assert _alter(dialect, answer.operations[1]) == (
            "ALTER TABLE `events` ADD INDEX `idx_new` (`b`)"
        )

    def test_redefined_index_is_drop_then_add(self, dialect):
        old = IndexDefinition(dialect, "idx", ["a"])
        new = IndexDefinition(dialect, "idx", ["b"])
        point = TableIndexChangeSuggestion(
            table_name="events", old_indexes=(_freeze(old),), new_indexes=(_freeze(new),)
        )
        answer = dialect.suggest_table_index_change(point)
        assert _alter(dialect, answer.operations[0]) == ("ALTER TABLE `events` DROP INDEX `idx`")
        assert _alter(dialect, answer.operations[1]) == (
            "ALTER TABLE `events` ADD INDEX `idx` (`b`)"
        )

    def test_live_index_instances_are_used_as_is(self, dialect):
        index = IndexDefinition(dialect, "idx", ["a"])
        point = TableIndexChangeSuggestion(table_name="events", new_indexes=(index,))
        answer = dialect.suggest_table_index_change(point)
        assert answer.operations[0].index is index
        assert _alter(dialect, answer.operations[0]) == (
            "ALTER TABLE `events` ADD INDEX `idx` (`a`)"
        )
        dropped = TableIndexChangeSuggestion(
            table_name="events", old_indexes=(Index(dialect, "idx"),)
        )
        answer = dialect.suggest_table_index_change(dropped)
        assert _alter(dialect, answer.operations[0]) == ("ALTER TABLE `events` DROP INDEX `idx`")

    def test_options_the_alter_path_cannot_spell_are_false(self, dialect):
        typed = _freeze(IndexDefinition(dialect, "idx", ["a"], type="HASH"))
        partial = _freeze(IndexDefinition(dialect, "idx", ["a"], if_not_exists=True))
        for point in (
            TableIndexChangeSuggestion(table_name="events", new_indexes=(typed,)),
            TableIndexChangeSuggestion(table_name="events", new_indexes=(partial,)),
        ):
            answer = dialect.suggest_table_index_change(point)
            _assert_refusal(answer, point)
            assert answer.alternatives == (
                ChangePointFallback.REBUILD,
                ChangePointFallback.MIGRATION,
            )

    def test_an_unidentifiable_name_is_a_named_manual_migration(self, dialect):
        """A projection the reader cannot name refuses without inventing a name."""
        point = TableIndexChangeSuggestion(table_name="events", new_indexes=({"columns": ["b"]},))
        answer = dialect.suggest_table_index_change(point)
        _assert_refusal(answer, point)
        assert answer.alternatives == (ChangePointFallback.MIGRATION,)

    def test_unchanged_point_is_absent(self, dialect):
        point = TableIndexChangeSuggestion(table_name="events")
        answer = dialect.suggest_table_index_change(point)
        _assert_frozen_answer(answer, point, "absent")
        assert answer.operations is None


class TestPartitionSchemeChange:
    def test_removing_partitioning_reuses_existing_suggestion(self, dialect):
        strategy = PartitionClause(dialect, "HASH", [Column(dialect, "id")])
        for old in (strategy, _freeze(strategy)):
            point = PartitionSchemeChangeSuggestion(
                table_name="events", old_partition=old, new_partition=None
            )
            answer = dialect.suggest_partition_scheme_change(point)
            _assert_frozen_answer(answer, point, "actions")
            assert len(answer.operations) == 1
            assert isinstance(answer.operations[0], MySQLRemovePartitioningExpression)
            assert answer.operations[0].to_sql()[0] == ("ALTER TABLE `events` REMOVE PARTITIONING")

    def test_adding_or_changing_a_scheme_is_false(self, dialect):
        old = PartitionClause(dialect, "HASH", [Column(dialect, "id")])
        other = PartitionClause(dialect, "RANGE", [Column(dialect, "created_at")])
        for point in (
            PartitionSchemeChangeSuggestion(table_name="events", new_partition=_freeze(old)),
            PartitionSchemeChangeSuggestion(
                table_name="events", old_partition=_freeze(old), new_partition=_freeze(other)
            ),
            PartitionSchemeChangeSuggestion(
                table_name="events", old_partition=(("not", "a", "clause"),)
            ),
        ):
            answer = dialect.suggest_partition_scheme_change(point)
            _assert_refusal(answer, point)
            # The mechanisms a refusal points to are the declared kinds.
            assert all(isinstance(alt, ChangePointFallback) for alt in answer.alternatives)
            assert (
                ChangePointFallback.REBUILD in answer.alternatives
                or ChangePointFallback.MIGRATION in answer.alternatives
            )

    def test_unchanged_scheme_is_absent(self, dialect):
        strategy = PartitionClause(dialect, "HASH", [Column(dialect, "id")])
        point = PartitionSchemeChangeSuggestion(
            table_name="events", old_partition=strategy, new_partition=strategy
        )
        answer = dialect.suggest_partition_scheme_change(point)
        _assert_frozen_answer(answer, point, "absent")
        assert answer.operations is None

    def test_check_constraint_is_drop_addressable(self, dialect):
        """The per-kind probe distinguishes DROP CONSTRAINT (3940) from DROP CHECK (3821)."""
        check = TableConstraint(
            dialect,
            branch=TableCheckConstraint(
                dialect, ComparisonPredicate(dialect, ">", Column(dialect, "a"), 0)
            ),
            name="ck_a",
        )
        point = TableConstraintChangeSuggestion(
            table_name="events", old_constraints=(check,), new_constraints=()
        )
        answer = dialect.suggest_table_constraint_change(point)
        assert answer.operations is not False
        assert _alter(dialect, answer.operations[0]) == (
            "ALTER TABLE `events` DROP CONSTRAINT `ck_a`"
        )


class TestEnrichedColumnReorder:
    def test_full_definitions_yield_one_non_destructive_statement_per_moved_column(self, dialect):
        fields = {
            "created_at": ColumnDefinition(dialect, "created_at", VarCharType(dialect, 64)),
            "id": ColumnDefinition(dialect, "id", IntegerType(dialect)),
        }
        point = ColumnReorderSuggestion(
            table_name="events",
            old_order=("id", "created_at"),
            new_order=("created_at", "id"),
            reordered_columns=("id", "created_at"),
            old_fields=fields,
            new_fields=fields,
        )
        answer = dialect.suggest_column_reorder(point)
        _assert_frozen_answer(answer, point, "actions")
        assert len(answer.operations) == 2
        assert all(isinstance(stmt, AlterTableStatement) for stmt in answer.operations)
        actions = [stmt.action for stmt in answer.operations]
        assert all(isinstance(action, ModifyColumnAction) for action in actions)
        assert actions[0].first is True and actions[0].after_column is None
        assert actions[1].first is False and actions[1].after_column == "created_at"
        # The very definitions carried by the point are reused, not rebuilt.
        assert actions[0].column is fields["created_at"]
        assert actions[1].column is fields["id"]
        assert [stmt.to_sql()[0] for stmt in answer.operations] == [
            "ALTER TABLE `events` MODIFY COLUMN `created_at` VARCHAR(64) FIRST",
            "ALTER TABLE `events` MODIFY COLUMN `id` INT AFTER `created_at`",
        ]
        assert all("DROP" not in stmt.to_sql()[0] for stmt in answer.operations)

    def test_only_columns_whose_index_changed_are_repositioned(self, dialect):
        fields = {
            "a": ColumnDefinition(dialect, "a", IntegerType(dialect)),
            "b": ColumnDefinition(dialect, "b", IntegerType(dialect)),
            "c": ColumnDefinition(dialect, "c", VarCharType(dialect, 64)),
        }
        point = ColumnReorderSuggestion(
            table_name="events",
            old_order=("a", "b", "c"),
            new_order=("a", "c", "b"),
            reordered_columns=("c", "b"),
            new_fields=fields,
        )
        answer = dialect.suggest_column_reorder(point)
        _assert_frozen_answer(answer, point, "actions")
        assert [stmt.to_sql()[0] for stmt in answer.operations] == [
            "ALTER TABLE `events` MODIFY COLUMN `c` VARCHAR(64) AFTER `a`",
            "ALTER TABLE `events` MODIFY COLUMN `b` INT AFTER `c`",
        ]

    def test_missing_definition_is_still_unaddressable(self, dialect):
        point = ColumnReorderSuggestion(
            table_name="events",
            old_order=("id", "created_at"),
            new_order=("created_at", "id"),
            reordered_columns=("id", "created_at"),
            new_fields={
                "created_at": ColumnDefinition(dialect, "created_at", IntegerType(dialect))
            },
        )
        answer = dialect.suggest_column_reorder(point)
        _assert_refusal(answer, point)


class TestEnrichedConstraintChange:
    def test_live_declarations_add_all_four_spellable_kinds(self):
        # CHECK is enforced by this server only from 8.0.16 onward.
        dialect = MySQLDialect((8, 0, 36))
        check = TableConstraint(
            dialect,
            branch=TableCheckConstraint(
                dialect,
                ComparisonPredicate(dialect, ">", Column(dialect, "a"), Parameter(dialect, 0)),
            ),
            name="ck_a",
        )
        declarations = (
            TableConstraint(dialect, branch=TablePrimaryKeyConstraint(dialect, ["id"]), name="pk"),
            TableConstraint(
                dialect, branch=TableUniqueConstraint(dialect, ["created_at"]), name="uq_created"
            ),
            check,
            TableConstraint(
                dialect,
                branch=TableForeignKeyConstraint(
                    dialect, ["b"], (Table(dialect, "parents"), ["id"])
                ),
                name="fk_b",
            ),
        )
        point = TableConstraintChangeSuggestion(
            table_name="events", new_constraint_declarations=declarations
        )
        answer = dialect.suggest_table_constraint_change(point)
        _assert_frozen_answer(answer, point, "actions")
        assert all(isinstance(op, AddTableConstraintAction) for op in answer.operations)
        assert [_alter(dialect, op) for op in answer.operations] == [
            "ALTER TABLE `events` ADD CONSTRAINT `pk` PRIMARY KEY (`id`)",
            "ALTER TABLE `events` ADD CONSTRAINT `uq_created` UNIQUE (`created_at`)",
            "ALTER TABLE `events` ADD CONSTRAINT `ck_a` CHECK (`a` > %s)",
            "ALTER TABLE `events` ADD CONSTRAINT `fk_b` "
            "FOREIGN KEY (`b`) REFERENCES `parents` (`id`)",
        ]
        # Each declaration is passed through as-is; no node is invented.
        assert [op.constraint for op in answer.operations] == list(declarations)

    def test_exclude_and_primary_key_drop_declarations_stay_false(self, dialect):
        excluded = TableConstraint(
            dialect, branch=TableExcludeConstraint(dialect, ["a"]), name="ex_a"
        )
        primary_key = TableConstraint(
            dialect, branch=TablePrimaryKeyConstraint(dialect, ["id"]), name="pk"
        )
        for point in (
            TableConstraintChangeSuggestion(
                table_name="events", new_constraint_declarations=(excluded,)
            ),
            TableConstraintChangeSuggestion(
                table_name="events", old_constraint_declarations=(primary_key,)
            ),
        ):
            answer = dialect.suggest_table_constraint_change(point)
            _assert_refusal(answer, point)
            assert answer.alternatives == (ChangePointFallback.MIGRATION,)
            if point.old_constraint_declarations:
                # A PRIMARY KEY drop: the spelling it needs stays in the words.
                assert "DROP PRIMARY KEY" in answer.reason

    def test_same_name_redefinition_is_drop_then_add(self, dialect):
        old = TableConstraint(dialect, branch=TableUniqueConstraint(dialect, ["a"]), name="uq_a")
        new = TableConstraint(dialect, branch=TableUniqueConstraint(dialect, ["b"]), name="uq_a")
        point = TableConstraintChangeSuggestion(
            table_name="events",
            old_constraint_declarations=(old,),
            new_constraint_declarations=(new,),
        )
        answer = dialect.suggest_table_constraint_change(point)
        _assert_frozen_answer(answer, point, "actions")
        assert [type(op) for op in answer.operations] == [
            DropTableConstraintAction,
            AddTableConstraintAction,
        ]
        assert [_alter(dialect, op) for op in answer.operations] == [
            "ALTER TABLE `events` DROP CONSTRAINT `uq_a`",
            "ALTER TABLE `events` ADD CONSTRAINT `uq_a` UNIQUE (`b`)",
        ]

    def test_unchanged_live_declarations_are_absent(self, dialect):
        decl = TableConstraint(dialect, branch=TableUniqueConstraint(dialect, ["a"]), name="uq_a")
        point = TableConstraintChangeSuggestion(
            table_name="events",
            old_constraint_declarations=(decl,),
            new_constraint_declarations=(
                TableConstraint(dialect, branch=TableUniqueConstraint(dialect, ["a"]), name="uq_a"),
            ),
        )
        answer = dialect.suggest_table_constraint_change(point)
        _assert_frozen_answer(answer, point, "absent")
        assert answer.operations is None


class TestEnrichedIndexChange:
    def test_live_declarations_yield_add_and_drop_actions(self, dialect):
        old = IndexDefinition(dialect, "idx_old", ["a"])
        new = IndexDefinition(dialect, "idx_new", ["b"])
        point = TableIndexChangeSuggestion(
            table_name="events",
            old_index_declarations=(old,),
            new_index_declarations=(new,),
        )
        answer = dialect.suggest_table_index_change(point)
        _assert_frozen_answer(answer, point, "actions")
        assert [type(op) for op in answer.operations] == [DropIndexAction, AddIndexAction]
        assert [_alter(dialect, op) for op in answer.operations] == [
            "ALTER TABLE `events` DROP INDEX `idx_old`",
            "ALTER TABLE `events` ADD INDEX `idx_new` (`b`)",
        ]
        assert answer.operations[1].index is new

    def test_live_options_the_alter_path_cannot_spell_stay_false(self, dialect):
        for index in (
            IndexDefinition(dialect, "idx", ["a"], type="HASH"),
            IndexDefinition(
                dialect,
                "idx",
                ["a"],
                partial_condition=ComparisonPredicate(
                    dialect, ">", Column(dialect, "a"), Parameter(dialect, 0)
                ),
            ),
            IndexDefinition(dialect, "idx", ["a"], include_columns=["b"]),
            IndexDefinition(dialect, "idx", ["a"], if_not_exists=True),
            IndexDefinition(dialect, "idx", ["a"], if_exists=True),
            IndexDefinition(dialect, "idx", ["a"], concurrent=True),
            IndexDefinition(dialect, "idx", [Column(dialect, "a")]),
        ):
            point = TableIndexChangeSuggestion(table_name="events", new_index_declarations=(index,))
            answer = dialect.suggest_table_index_change(point)
            _assert_refusal(answer, point)
            assert answer.alternatives == (
                ChangePointFallback.REBUILD,
                ChangePointFallback.MIGRATION,
            )

    def test_unchanged_live_declarations_are_absent(self, dialect):
        point = TableIndexChangeSuggestion(
            table_name="events",
            old_index_declarations=(IndexDefinition(dialect, "idx", ["a"]),),
            new_index_declarations=(IndexDefinition(dialect, "idx", ["a"]),),
        )
        answer = dialect.suggest_table_index_change(point)
        _assert_frozen_answer(answer, point, "absent")
        assert answer.operations is None


class TestEnrichedPartitionChange:
    def test_live_declarations_do_not_rehabilitate_a_scheme_change(self, dialect):
        old = PartitionClause(dialect, "HASH", [Column(dialect, "id")])
        new = PartitionClause(dialect, "RANGE", [Column(dialect, "created_at")])
        point = PartitionSchemeChangeSuggestion(
            table_name="events",
            old_partition=_freeze(old),
            new_partition=_freeze(new),
            old_partition_declaration=old,
            new_partition_declaration=new,
        )
        answer = dialect.suggest_partition_scheme_change(point)
        _assert_refusal(answer, point)
