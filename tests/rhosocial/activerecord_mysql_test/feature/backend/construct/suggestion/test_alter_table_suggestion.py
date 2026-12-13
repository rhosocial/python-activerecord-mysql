# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/suggestion/test_alter_table_suggestion.py
"""MySQL's per-operation ALTER TABLE suggestions: routes and refusals.

Every ALTER intent is its own protocol method.  These tests are offline only:
a dialect and expression references, no connection.
"""

from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    ColumnDefinition,
    IndexDefinition,
    TableConstraint,
    TablePrimaryKeyConstraint,
    TableUniqueConstraint,
)
from rhosocial.activerecord.backend.expression.types import IntegerType
from rhosocial.activerecord.backend.suggestion import (
    AlterAddColumnRequest,
    AlterAddConstraintRequest,
    AlterAddIndexRequest,
    AlterAddPrimaryKeyRequest,
    AlterCommentRequest,
    AlterCreateSequenceRequest,
    AlterDropColumnRequest,
    AlterDropConstraintRequest,
    AlterDropIndexRequest,
    AlterDropPrimaryKeyRequest,
    AlterModifyColumnRequest,
    AlterPartitionRequest,
    AlterRenameColumnRequest,
    AlterRenameConstraintRequest,
    AlterRenameIndexRequest,
    AlterRenameTableRequest,
    AlterReorderColumnRequest,
    AlterStepRole,
    AlterTableOptionsRequest,
    AlterTableProperty,
    ColumnPosition,
    ColumnPositionKind,
    CommentTarget,
    FailurePolicy,
    PartitionAddRequest,
    SuggestionAnswerStatus,
    SuggestionValueState,
)
from rhosocial.activerecord.backend.suggestion.protocols import (
    AlterAddColumnSuggestionSupport,
    AlterAddConstraintSuggestionSupport,
    AlterAddIndexSuggestionSupport,
    AlterAddPrimaryKeySuggestionSupport,
    AlterAlterSequenceSuggestionSupport,
    AlterCommentSuggestionSupport,
    AlterCreateSequenceSuggestionSupport,
    AlterDropColumnSuggestionSupport,
    AlterDropConstraintSuggestionSupport,
    AlterDropIndexSuggestionSupport,
    AlterDropPrimaryKeySuggestionSupport,
    AlterDropSequenceSuggestionSupport,
    AlterModifyColumnSuggestionSupport,
    AlterPartitionSuggestionSupport,
    AlterRenameColumnSuggestionSupport,
    AlterRenameConstraintSuggestionSupport,
    AlterRenameIndexSuggestionSupport,
    AlterRenameTableSuggestionSupport,
    AlterReorderColumnSuggestionSupport,
    AlterTableOptionsSuggestionSupport,
)

from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect
from rhosocial.activerecord.backend.impl.mysql.expression.query_parts.table_options import (
    MySQLCreateTableOptions,
)

_PROTOCOLS = (
    AlterAddColumnSuggestionSupport,
    AlterDropColumnSuggestionSupport,
    AlterRenameColumnSuggestionSupport,
    AlterModifyColumnSuggestionSupport,
    AlterReorderColumnSuggestionSupport,
    AlterAddIndexSuggestionSupport,
    AlterDropIndexSuggestionSupport,
    AlterRenameIndexSuggestionSupport,
    AlterAddConstraintSuggestionSupport,
    AlterDropConstraintSuggestionSupport,
    AlterRenameConstraintSuggestionSupport,
    AlterAddPrimaryKeySuggestionSupport,
    AlterDropPrimaryKeySuggestionSupport,
    AlterCommentSuggestionSupport,
    AlterCreateSequenceSuggestionSupport,
    AlterDropSequenceSuggestionSupport,
    AlterAlterSequenceSuggestionSupport,
    AlterPartitionSuggestionSupport,
    AlterTableOptionsSuggestionSupport,
    AlterRenameTableSuggestionSupport,
)


def _dialect(version=(8, 0, 0)) -> MySQLDialect:
    return MySQLDialect(version)


def _table(dialect=None):
    dialect = dialect or _dialect()
    return Table(dialect, "demo")


def test_mysql_implements_every_per_operation_alter_protocol():
    dialect = _dialect()
    for protocol in _PROTOCOLS:
        assert isinstance(dialect, protocol), protocol.__name__


def test_add_column_renders_the_typed_position():
    dialect = _dialect()
    declaration = ColumnDefinition(dialect, "code", IntegerType(dialect))
    answer = dialect.suggest_alter_add_column(
        AlterAddColumnRequest(
            table=_table(dialect),
            declaration=declaration,
            position=ColumnPosition(ColumnPositionKind.AFTER, after="id"),
        )
    )
    assert answer.status is SuggestionAnswerStatus.SATISFIED
    assert answer.state is SuggestionValueState.VALUED
    assert answer.step_roles == (AlterStepRole.ADD_COLUMN,)
    sql, _ = answer.steps[0].statement.to_sql()
    assert "ADD COLUMN" in sql
    assert sql.endswith("AFTER `id`")


def test_add_column_without_a_declaration_is_refused():
    answer = _dialect().suggest_alter_add_column(AlterAddColumnRequest(table=_table()))
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.state is SuggestionValueState.ABSENT
    assert answer.fallbacks
    assert answer.reason


def test_drop_column_is_one_native_statement():
    answer = _dialect().suggest_alter_drop_column(
        AlterDropColumnRequest(table=_table(), name="legacy")
    )
    assert answer.step_roles == (AlterStepRole.DROP_COLUMN,)
    assert answer.failure_policy is FailurePolicy.SINGLE_STATEMENT
    assert answer.advisories == ()


def test_rename_column_is_native_on_8_and_points_at_modify_on_5_7():
    dialect = _dialect()
    answer = dialect.suggest_alter_rename_column(
        AlterRenameColumnRequest(table=_table(dialect), name="legacy", new_name="current")
    )
    assert answer.step_roles == (AlterStepRole.RENAME_COLUMN,)

    old = _dialect((5, 7, 0))
    refused = old.suggest_alter_rename_column(
        AlterRenameColumnRequest(table=_table(old), name="legacy", new_name="current")
    )
    assert refused.status is SuggestionAnswerStatus.REFUSED
    assert AlterTableProperty.COLUMNS in (report.name for report in refused.property_reports)
    assert refused.reason


def test_modify_column_marks_a_backfill_as_incomplete():
    dialect = _dialect()
    declaration = ColumnDefinition(dialect, "code", IntegerType(dialect))
    answer = dialect.suggest_alter_modify_column(
        AlterModifyColumnRequest(
            table=_table(dialect), name="code", new_declaration=declaration, needs_backfill=True
        )
    )
    assert answer.state is SuggestionValueState.VALUED
    assert answer.requires_data
    assert not answer.is_complete
    assert answer.rebuild is None


def test_reorder_column_restates_the_definition_with_the_position():
    dialect = _dialect()
    declaration = ColumnDefinition(dialect, "code", IntegerType(dialect))
    answer = dialect.suggest_alter_reorder_column(
        AlterReorderColumnRequest(
            table=_table(dialect),
            name="code",
            declaration=declaration,
            position=ColumnPosition(ColumnPositionKind.FIRST),
        )
    )
    assert answer.step_roles == (AlterStepRole.REORDER_COLUMN,)
    sql, _ = answer.steps[0].statement.to_sql()
    assert sql.endswith("FIRST")


def test_add_and_drop_index():
    dialect = _dialect()
    added = dialect.suggest_alter_add_index(
        AlterAddIndexRequest(
            table=_table(dialect),
            declaration=IndexDefinition(dialect, name="idx_code", columns=["code"]),
        )
    )
    assert added.step_roles == (AlterStepRole.ADD_INDEX,)
    dropped = dialect.suggest_alter_drop_index(
        AlterDropIndexRequest(table=_table(dialect), name="idx_code")
    )
    assert dropped.step_roles == (AlterStepRole.DROP_INDEX,)


def test_rename_index_points_at_drop_and_add():
    answer = _dialect().suggest_alter_rename_index(
        AlterRenameIndexRequest(table=_table(), name="ix_a", new_name="ix_b")
    )
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.alternatives
    assert answer.reason


def test_add_and_drop_constraint():
    dialect = _dialect()
    declaration = TableConstraint(
        dialect, branch=TableUniqueConstraint(dialect, ["code"]), name="uq_code"
    )
    added = dialect.suggest_alter_add_constraint(
        AlterAddConstraintRequest(table=_table(dialect), declaration=declaration)
    )
    assert added.step_roles == (AlterStepRole.ADD_CONSTRAINT,)
    dropped = dialect.suggest_alter_drop_constraint(
        AlterDropConstraintRequest(table=_table(dialect), name="uq_code")
    )
    assert dropped.step_roles == (AlterStepRole.DROP_CONSTRAINT,)


def test_rename_constraint_points_at_drop_and_add():
    answer = _dialect().suggest_alter_rename_constraint(
        AlterRenameConstraintRequest(table=_table(), name="uq_a", new_name="uq_b")
    )
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.alternatives
    assert answer.reason


def test_add_and_drop_primary_key():
    dialect = _dialect()
    declaration = TableConstraint(
        dialect, branch=TablePrimaryKeyConstraint(dialect, ["id"]), name="pk_demo"
    )
    added = dialect.suggest_alter_add_primary_key(
        AlterAddPrimaryKeyRequest(table=_table(dialect), declaration=declaration)
    )
    assert added.step_roles == (AlterStepRole.ADD_CONSTRAINT,)
    dropped = dialect.suggest_alter_drop_primary_key(
        AlterDropPrimaryKeyRequest(table=_table(dialect), name="pk_demo")
    )
    assert dropped.step_roles == (AlterStepRole.DROP_CONSTRAINT,)


def test_a_table_comment_is_one_alter_table_options_step():
    dialect = _dialect()
    answer = dialect.suggest_alter_comment(
        AlterCommentRequest(table=_table(dialect), target=CommentTarget.TABLE, new_text="demo")
    )
    assert answer.step_roles == (AlterStepRole.TABLE_OPTIONS,)
    sql, _ = answer.steps[0].statement.to_sql()
    assert sql.startswith("ALTER TABLE")
    assert "COMMENT" in sql


def test_a_column_comment_points_at_modify_column():
    answer = _dialect().suggest_alter_comment(
        AlterCommentRequest(
            table=_table(), target=CommentTarget.COLUMN, column="code", new_text="demo"
        )
    )
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.alternatives
    assert answer.reason


def test_new_table_options_are_rendered_from_the_typed_declaration():
    dialect = _dialect()
    options = MySQLCreateTableOptions(dialect, engine="InnoDB", charset="utf8mb4")
    answer = dialect.suggest_alter_table_options(
        AlterTableOptionsRequest(table=_table(dialect), new=options)
    )
    assert answer.step_roles == (AlterStepRole.TABLE_OPTIONS,)
    sql, _ = answer.steps[0].statement.to_sql()
    assert "ENGINE=InnoDB" in sql
    assert "CHARSET=utf8mb4" in sql


def test_table_options_without_their_typed_declaration_are_refused():
    answer = _dialect().suggest_alter_table_options(AlterTableOptionsRequest(table=_table()))
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.reason


def test_a_sequence_operation_is_refused_with_the_migration_route():
    answer = _dialect().suggest_alter_create_sequence(
        AlterCreateSequenceRequest(table=_table(), name="demo_seq")
    )
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.state is SuggestionValueState.ABSENT
    assert answer.fallbacks
    assert answer.reason


def test_a_partition_change_is_refused_with_the_migration_route():
    answer = _dialect().suggest_alter_partition(
        AlterPartitionRequest(table=_table(), change=PartitionAddRequest(strategy="RANGE"))
    )
    assert answer.status is SuggestionAnswerStatus.REFUSED
    assert answer.fallbacks
    assert answer.reason


def test_rename_table_is_one_native_statement():
    answer = _dialect().suggest_alter_rename_table(
        AlterRenameTableRequest(table=_table(), new_name="demo_v2")
    )
    assert answer.step_roles == (AlterStepRole.RENAME_TABLE,)
    sql, _ = answer.steps[0].statement.to_sql()
    assert sql.endswith("RENAME TO `demo_v2`")
