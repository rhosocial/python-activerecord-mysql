# src/rhosocial/activerecord/backend/impl/mysql/suggestion/alter_table_suggestion.py
"""MySQL's per-operation ALTER TABLE suggestions.

Every ALTER intent is its own decision point: one request class, one protocol,
one ``suggest_alter_<operation>`` method and one value class.  This module
implements the operations MySQL truly addresses:

* columns -- add, drop, rename (8.0+, else the operation is refused and points
  at ``modify_column``), modify and reorder;
* indexes and constraints -- add and drop; a rename has no expression node, so
  it is refused and points at drop + add;
* comments -- a table comment is one ``ALTER TABLE ... COMMENT=`` statement; a
  column comment is part of the column declaration, so it points at
  ``modify_column``;
* table options and table rename -- native;
* sequences -- MySQL has no standalone sequence object, so every sequence
  operation is refused with the migration route;
* partitioning -- the partition-maintenance protocols answer it, not the
  ALTER plan, so the ALTER operation is refused with the migration route.

MySQL commits each DDL statement implicitly.  A single statement is therefore
``SINGLE_STATEMENT``; a composed chain (drop + add) is ``STOP_AND_REPORT`` with
the three advisories, never ``ATOMIC``.  There is no family method: each
protocol method below reads only its own typed request.
"""

from __future__ import annotations

from typing import Any, Optional, Tuple

from ....expression.objects import Index, Table
from ....expression.statements import (
    AddIndexAction,
    AddTableConstraintAction,
    AlterTableStatement,
    DropColumnAction,
    DropIndexAction,
    DropTableConstraintAction,
    IndexDefinition,
    ModifyColumnAction,
    RenameColumnAction,
    RenameTableAction,
    TableConstraint,
)
from ....suggestion import (
    AlterAddColumnRequest,
    AlterAddColumnSuggestion,
    AlterAddConstraintRequest,
    AlterAddConstraintSuggestion,
    AlterAddIndexRequest,
    AlterAddIndexSuggestion,
    AlterAddPrimaryKeyRequest,
    AlterAddPrimaryKeySuggestion,
    AlterAlterSequenceRequest,
    AlterAlterSequenceSuggestion,
    AlterCommentRequest,
    AlterCommentSuggestion,
    AlterCreateSequenceRequest,
    AlterCreateSequenceSuggestion,
    AlterDropColumnRequest,
    AlterDropColumnSuggestion,
    AlterDropConstraintRequest,
    AlterDropConstraintSuggestion,
    AlterDropIndexRequest,
    AlterDropIndexSuggestion,
    AlterDropPrimaryKeyRequest,
    AlterDropPrimaryKeySuggestion,
    AlterDropSequenceRequest,
    AlterDropSequenceSuggestion,
    AlterModifyColumnRequest,
    AlterModifyColumnSuggestion,
    AlterPartitionRequest,
    AlterPartitionSuggestion,
    AlterRenameColumnRequest,
    AlterRenameColumnSuggestion,
    AlterRenameConstraintRequest,
    AlterRenameConstraintSuggestion,
    AlterRenameIndexRequest,
    AlterRenameIndexSuggestion,
    AlterRenameTableRequest,
    AlterRenameTableSuggestion,
    AlterReorderColumnRequest,
    AlterReorderColumnSuggestion,
    AlterStep,
    AlterStepRole,
    AlterTableOperation,
    AlterTableOptionsRequest,
    AlterTableOptionsSuggestion,
    AlterTableProperty,
    ChangePointFallback,
    ColumnPositionKind,
    CommentTarget,
    SuggestionAnswerStatus,
    SuggestionValueState,
    chain_advisories,
    dialect_transactional_ddl,
    failure_policy,
    suggestion_property_reports,
)
from ..expression.query_parts.table_options import MySQLCreateTableOptions
from ..expression.statements.alter_column import MySQLAddColumn
from ..expression.statements.alter_table_options import MySQLAlterTableOptionsStatement

__all__ = ["MySQLAlterTableSuggestionMixin"]


class MySQLAlterTableSuggestionMixin:
    """Answer each ALTER operation MySQL can address, one protocol at a time."""

    # ------------------------------------------------------------------ #
    # Shared answer builders
    # ------------------------------------------------------------------ #

    def _alter_reports(self, request, honoured: Tuple[Any, ...] = ()):
        """One property report per requested property, in request order."""
        honoured = tuple(honoured) + (AlterTableProperty.TRANSACTIONAL,)
        return suggestion_property_reports(
            request.requested,
            honoured,
            {
                name: "MySQL cannot honour this property for the requested operation"
                for name in request.requested
            },
        )

    def _alter_promise(self, step_count: int) -> dict:
        """The failure policy and advisories a chain of *step_count* steps allows."""
        transactional = dialect_transactional_ddl(self)
        return {
            "failure_policy": failure_policy(transactional, step_count),
            "advisories": chain_advisories(transactional, step_count),
        }

    def _alter_valued(
        self,
        value_class,
        request,
        steps,
        honoured: Tuple[Any, ...] = (),
        requires_data: bool = False,
    ):
        """A satisfied answer carrying an executable step chain."""
        steps = tuple(steps)
        return value_class(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            steps=steps,
            requires_data=requires_data,
            property_reports=self._alter_reports(request, honoured),
            **self._alter_promise(len(steps)),
        )

    def _alter_refused(
        self,
        value_class,
        request,
        *,
        reason: str,
        alternatives: Tuple[AlterTableOperation, ...] = (),
        fallbacks: Tuple[ChangePointFallback, ...] = (ChangePointFallback.MIGRATION,),
        honoured: Tuple[Any, ...] = (),
    ):
        """A refusal naming a typed route and explaining itself."""
        return value_class(
            status=SuggestionAnswerStatus.REFUSED,
            state=SuggestionValueState.ABSENT,
            alternatives=tuple(alternatives),
            fallbacks=tuple(fallbacks),
            reason=reason,
            property_reports=self._alter_reports(request, honoured),
            **self._alter_promise(1),
        )

    @staticmethod
    def _alter_table(request) -> Optional[Table]:
        """The request's table when it is a real expression reference."""
        table = request.table
        return table if isinstance(table, Table) else None

    def _needs_table(self, value_class, request):
        """The shared "no table" refusal, or ``None`` when the table is usable."""
        if self._alter_table(request) is not None:
            return None
        return self._alter_refused(
            value_class,
            request,
            reason="ALTER TABLE needs an expression Table reference",
            fallbacks=(ChangePointFallback.SUPPLY_DECLARATION,),
        )

    # ------------------------------------------------------------------ #
    # Columns
    # ------------------------------------------------------------------ #

    def suggest_alter_add_column(self, request: AlterAddColumnRequest) -> AlterAddColumnSuggestion:
        """``ALTER TABLE ... ADD COLUMN [FIRST|AFTER]``."""
        answer = self._needs_table(AlterAddColumnSuggestion, request)
        if answer is not None:
            return answer
        if request.declaration is None:
            return self._alter_refused(
                AlterAddColumnSuggestion,
                request,
                reason="no column declaration was supplied",
                fallbacks=(ChangePointFallback.SUPPLY_DECLARATION,),
            )
        if request.if_not_exists and not self.supports_add_column_if_not_exists():
            return self._alter_refused(
                AlterAddColumnSuggestion,
                request,
                reason="MySQL does not support ADD COLUMN IF NOT EXISTS",
                fallbacks=(ChangePointFallback.MIGRATION,),
            )
        position = request.position
        first = position is not None and position.kind is ColumnPositionKind.FIRST
        after = (
            position.after
            if position is not None and position.kind is ColumnPositionKind.AFTER
            else None
        )
        action = MySQLAddColumn(
            self,
            request.declaration,
            if_not_exists=True if request.if_not_exists else None,
            first=True if first else None,
            after=after,
        )
        step = AlterStep(
            AlterStepRole.ADD_COLUMN,
            AlterTableStatement(self, self._alter_table(request), action),
            target=request.declaration.name,
        )
        return self._alter_valued(
            AlterAddColumnSuggestion, request, (step,), honoured=request.requested
        )

    def suggest_alter_drop_column(
        self, request: AlterDropColumnRequest
    ) -> AlterDropColumnSuggestion:
        """``ALTER TABLE ... DROP COLUMN``."""
        answer = self._needs_table(AlterDropColumnSuggestion, request)
        if answer is not None:
            return answer
        if request.if_exists and not self.supports_drop_column_if_exists():
            return self._alter_refused(
                AlterDropColumnSuggestion,
                request,
                reason="MySQL does not support DROP COLUMN IF EXISTS",
                fallbacks=(ChangePointFallback.MIGRATION,),
            )
        action = DropColumnAction(
            self,
            request.name,
            if_exists=True if request.if_exists else None,
        )
        step = AlterStep(
            AlterStepRole.DROP_COLUMN,
            AlterTableStatement(self, self._alter_table(request), action),
            target=request.name,
        )
        return self._alter_valued(
            AlterDropColumnSuggestion, request, (step,), honoured=request.requested
        )

    def suggest_alter_rename_column(
        self, request: AlterRenameColumnRequest
    ) -> AlterRenameColumnSuggestion:
        """``RENAME COLUMN`` on 8.0+, otherwise point at ``MODIFY COLUMN``."""
        answer = self._needs_table(AlterRenameColumnSuggestion, request)
        if answer is not None:
            return answer
        if not self.supports_rename_column():
            return self._alter_refused(
                AlterRenameColumnSuggestion,
                request,
                reason=(
                    "this server has no RENAME COLUMN; a 5.7 server renames by "
                    "restating the whole definition with MODIFY COLUMN"
                ),
                alternatives=(AlterTableOperation.MODIFY_COLUMN,),
            )
        action = RenameColumnAction(self, old_name=request.name, new_name=request.new_name)
        step = AlterStep(
            AlterStepRole.RENAME_COLUMN,
            AlterTableStatement(self, self._alter_table(request), action),
            target=request.new_name,
        )
        return self._alter_valued(
            AlterRenameColumnSuggestion, request, (step,), honoured=request.requested
        )

    def suggest_alter_modify_column(
        self, request: AlterModifyColumnRequest
    ) -> AlterModifyColumnSuggestion:
        """``ALTER TABLE ... MODIFY COLUMN <definition>``."""
        answer = self._needs_table(AlterModifyColumnSuggestion, request)
        if answer is not None:
            return answer
        if request.new_declaration is None:
            return self._alter_refused(
                AlterModifyColumnSuggestion,
                request,
                reason="no new column declaration was supplied",
                fallbacks=(ChangePointFallback.SUPPLY_DECLARATION,),
            )
        action = ModifyColumnAction(self, request.new_declaration)
        step = AlterStep(
            AlterStepRole.MODIFY_COLUMN,
            AlterTableStatement(self, self._alter_table(request), action),
            target=request.name,
        )
        return self._alter_valued(
            AlterModifyColumnSuggestion,
            request,
            (step,),
            honoured=request.requested,
            requires_data=bool(request.needs_backfill or request.data_change),
        )

    def suggest_alter_reorder_column(
        self, request: AlterReorderColumnRequest
    ) -> AlterReorderColumnSuggestion:
        """``MODIFY COLUMN <definition> FIRST|AFTER <column>``."""
        answer = self._needs_table(AlterReorderColumnSuggestion, request)
        if answer is not None:
            return answer
        if request.declaration is None:
            return self._alter_refused(
                AlterReorderColumnSuggestion,
                request,
                reason=(
                    "no column declaration was supplied; a move restates the " "complete definition"
                ),
                fallbacks=(ChangePointFallback.SUPPLY_DECLARATION,),
            )
        position = request.position
        first = position is not None and position.kind is ColumnPositionKind.FIRST
        after = (
            position.after
            if position is not None and position.kind is ColumnPositionKind.AFTER
            else None
        )
        action = ModifyColumnAction(self, request.declaration, first=first, after_column=after)
        step = AlterStep(
            AlterStepRole.REORDER_COLUMN,
            AlterTableStatement(self, self._alter_table(request), action),
            target=request.name,
        )
        return self._alter_valued(
            AlterReorderColumnSuggestion, request, (step,), honoured=request.requested
        )

    # ------------------------------------------------------------------ #
    # Indexes
    # ------------------------------------------------------------------ #

    def suggest_alter_add_index(self, request: AlterAddIndexRequest) -> AlterAddIndexSuggestion:
        """``ALTER TABLE ... ADD INDEX``."""
        answer = self._needs_table(AlterAddIndexSuggestion, request)
        if answer is not None:
            return answer
        if not self.supports_alter_table_index_actions():
            return self._alter_refused(
                AlterAddIndexSuggestion,
                request,
                reason="this server does not support ALTER TABLE index actions",
            )
        if not isinstance(request.declaration, IndexDefinition):
            return self._alter_refused(
                AlterAddIndexSuggestion,
                request,
                reason="the index declaration must be an IndexDefinition expression",
                fallbacks=(ChangePointFallback.SUPPLY_DECLARATION,),
            )
        step = AlterStep(
            AlterStepRole.ADD_INDEX,
            AlterTableStatement(
                self, self._alter_table(request), AddIndexAction(self, request.declaration)
            ),
            target=request.declaration.name,
        )
        return self._alter_valued(
            AlterAddIndexSuggestion, request, (step,), honoured=request.requested
        )

    def suggest_alter_drop_index(self, request: AlterDropIndexRequest) -> AlterDropIndexSuggestion:
        """``ALTER TABLE ... DROP INDEX``."""
        answer = self._needs_table(AlterDropIndexSuggestion, request)
        if answer is not None:
            return answer
        if not self.supports_alter_table_index_actions():
            return self._alter_refused(
                AlterDropIndexSuggestion,
                request,
                reason="this server does not support ALTER TABLE index actions",
            )
        if request.if_exists and not self.supports_index_if_exists():
            return self._alter_refused(
                AlterDropIndexSuggestion,
                request,
                reason="MySQL does not support DROP INDEX IF EXISTS",
                fallbacks=(ChangePointFallback.MIGRATION,),
            )
        action = DropIndexAction(
            self,
            Index(self, request.name),
            if_exists=bool(request.if_exists),
        )
        step = AlterStep(
            AlterStepRole.DROP_INDEX,
            AlterTableStatement(self, self._alter_table(request), action),
            target=request.name,
        )
        return self._alter_valued(
            AlterDropIndexSuggestion, request, (step,), honoured=request.requested
        )

    def suggest_alter_rename_index(
        self, request: AlterRenameIndexRequest
    ) -> AlterRenameIndexSuggestion:
        """No rename-index node exists: point at drop + add."""
        answer = self._needs_table(AlterRenameIndexSuggestion, request)
        if answer is not None:
            return answer
        return self._alter_refused(
            AlterRenameIndexSuggestion,
            request,
            reason=(
                "MySQL's ALTER TABLE has no rename-index action in this expression "
                "layer; drop the old index and add the new one"
            ),
            alternatives=(AlterTableOperation.DROP_INDEX, AlterTableOperation.ADD_INDEX),
        )

    # ------------------------------------------------------------------ #
    # Constraints and the primary key
    # ------------------------------------------------------------------ #

    def suggest_alter_add_constraint(
        self, request: AlterAddConstraintRequest
    ) -> AlterAddConstraintSuggestion:
        """``ALTER TABLE ... ADD CONSTRAINT``."""
        answer = self._needs_table(AlterAddConstraintSuggestion, request)
        if answer is not None:
            return answer
        if not isinstance(request.declaration, TableConstraint):
            return self._alter_refused(
                AlterAddConstraintSuggestion,
                request,
                reason="the constraint declaration must be a TableConstraint expression",
                fallbacks=(ChangePointFallback.SUPPLY_DECLARATION,),
            )
        step = AlterStep(
            AlterStepRole.ADD_CONSTRAINT,
            AlterTableStatement(
                self,
                self._alter_table(request),
                AddTableConstraintAction(self, request.declaration),
            ),
            target=request.declaration.name or "constraint",
        )
        return self._alter_valued(
            AlterAddConstraintSuggestion, request, (step,), honoured=request.requested
        )

    def suggest_alter_drop_constraint(
        self, request: AlterDropConstraintRequest
    ) -> AlterDropConstraintSuggestion:
        """``ALTER TABLE ... DROP CONSTRAINT`` addressed by name."""
        answer = self._needs_table(AlterDropConstraintSuggestion, request)
        if answer is not None:
            return answer
        name = request.name
        declaration = request.old_declaration
        if name is None and isinstance(declaration, TableConstraint):
            name = declaration.name
        if name is None:
            return self._alter_refused(
                AlterDropConstraintSuggestion,
                request,
                reason=(
                    "MySQL drops a constraint by name; neither a name nor a named "
                    "declaration was supplied"
                ),
                fallbacks=(ChangePointFallback.SUPPLY_FIELD,),
            )
        if (
            isinstance(declaration, TableConstraint)
            and declaration.name
            and declaration.name != name
        ):
            return self._alter_refused(
                AlterDropConstraintSuggestion,
                request,
                reason=(
                    "the requested name and the declaration's name disagree; "
                    "an ambiguous address is refused"
                ),
                fallbacks=(ChangePointFallback.SUPPLY_FIELD,),
            )
        action = DropTableConstraintAction(self, constraint_name=name, constraint=declaration)
        step = AlterStep(
            AlterStepRole.DROP_CONSTRAINT,
            AlterTableStatement(self, self._alter_table(request), action),
            target=name,
        )
        return self._alter_valued(
            AlterDropConstraintSuggestion, request, (step,), honoured=request.requested
        )

    def suggest_alter_rename_constraint(
        self, request: AlterRenameConstraintRequest
    ) -> AlterRenameConstraintSuggestion:
        """MySQL cannot rename a constraint: point at drop + add."""
        answer = self._needs_table(AlterRenameConstraintSuggestion, request)
        if answer is not None:
            return answer
        return self._alter_refused(
            AlterRenameConstraintSuggestion,
            request,
            reason=(
                "MySQL has no RENAME CONSTRAINT; drop the old constraint and add " "the renamed one"
            ),
            alternatives=(
                AlterTableOperation.DROP_CONSTRAINT,
                AlterTableOperation.ADD_CONSTRAINT,
            ),
        )

    def suggest_alter_add_primary_key(
        self, request: AlterAddPrimaryKeyRequest
    ) -> AlterAddPrimaryKeySuggestion:
        """``ALTER TABLE ... ADD PRIMARY KEY`` through ``ADD CONSTRAINT``."""
        answer = self._needs_table(AlterAddPrimaryKeySuggestion, request)
        if answer is not None:
            return answer
        if not isinstance(request.declaration, TableConstraint):
            return self._alter_refused(
                AlterAddPrimaryKeySuggestion,
                request,
                reason="the primary-key declaration must be a TableConstraint expression",
                fallbacks=(ChangePointFallback.SUPPLY_DECLARATION,),
            )
        step = AlterStep(
            AlterStepRole.ADD_CONSTRAINT,
            AlterTableStatement(
                self,
                self._alter_table(request),
                AddTableConstraintAction(self, request.declaration),
            ),
            target=request.declaration.name or "primary_key",
        )
        return self._alter_valued(
            AlterAddPrimaryKeySuggestion, request, (step,), honoured=request.requested
        )

    def suggest_alter_drop_primary_key(
        self, request: AlterDropPrimaryKeyRequest
    ) -> AlterDropPrimaryKeySuggestion:
        """Drop the primary key by the name its declaration carries."""
        answer = self._needs_table(AlterDropPrimaryKeySuggestion, request)
        if answer is not None:
            return answer
        name = request.name
        declaration = request.old_declaration
        if name is None and isinstance(declaration, TableConstraint):
            name = declaration.name
        if name is None:
            return self._alter_refused(
                AlterDropPrimaryKeySuggestion,
                request,
                reason=(
                    "MySQL addresses the primary key by name; neither a name nor a "
                    "named declaration was supplied"
                ),
                fallbacks=(ChangePointFallback.SUPPLY_FIELD,),
            )
        if (
            isinstance(declaration, TableConstraint)
            and declaration.name
            and declaration.name != name
        ):
            return self._alter_refused(
                AlterDropPrimaryKeySuggestion,
                request,
                reason=(
                    "the requested name and the declaration's name disagree; "
                    "an ambiguous address is refused"
                ),
                fallbacks=(ChangePointFallback.SUPPLY_FIELD,),
            )
        action = DropTableConstraintAction(self, constraint_name=name, constraint=declaration)
        step = AlterStep(
            AlterStepRole.DROP_CONSTRAINT,
            AlterTableStatement(self, self._alter_table(request), action),
            target=name,
        )
        return self._alter_valued(
            AlterDropPrimaryKeySuggestion, request, (step,), honoured=request.requested
        )

    # ------------------------------------------------------------------ #
    # Comments
    # ------------------------------------------------------------------ #

    def suggest_alter_comment(self, request: AlterCommentRequest) -> AlterCommentSuggestion:
        """A table comment is an ALTER TABLE option; a column comment is not."""
        answer = self._needs_table(AlterCommentSuggestion, request)
        if answer is not None:
            return answer
        if request.target is CommentTarget.COLUMN:
            return self._alter_refused(
                AlterCommentSuggestion,
                request,
                reason=(
                    "a MySQL column comment is part of the column declaration; "
                    "restate it with MODIFY COLUMN"
                ),
                alternatives=(AlterTableOperation.MODIFY_COLUMN,),
            )
        if not request.clear and request.new_text is None:
            return self._alter_refused(
                AlterCommentSuggestion,
                request,
                reason="no new comment text was supplied (and clear was not set)",
                fallbacks=(ChangePointFallback.SUPPLY_DECLARATION,),
            )
        statement = MySQLAlterTableOptionsStatement(
            self,
            self._alter_table(request).name,
            comment="" if request.clear else request.new_text,
        )
        step = AlterStep(AlterStepRole.TABLE_OPTIONS, statement, target="comment")
        return self._alter_valued(
            AlterCommentSuggestion, request, (step,), honoured=request.requested
        )

    # ------------------------------------------------------------------ #
    # Sequences
    # ------------------------------------------------------------------ #

    def _sequence_refusal(self, value_class, request):
        return self._alter_refused(
            value_class,
            request,
            reason="MySQL has no standalone sequence object",
        )

    def suggest_alter_create_sequence(
        self, request: AlterCreateSequenceRequest
    ) -> AlterCreateSequenceSuggestion:
        """MySQL has no standalone sequence object."""
        answer = self._needs_table(AlterCreateSequenceSuggestion, request)
        if answer is not None:
            return answer
        return self._sequence_refusal(AlterCreateSequenceSuggestion, request)

    def suggest_alter_drop_sequence(
        self, request: AlterDropSequenceRequest
    ) -> AlterDropSequenceSuggestion:
        """MySQL has no standalone sequence object."""
        answer = self._needs_table(AlterDropSequenceSuggestion, request)
        if answer is not None:
            return answer
        return self._sequence_refusal(AlterDropSequenceSuggestion, request)

    def suggest_alter_alter_sequence(
        self, request: AlterAlterSequenceRequest
    ) -> AlterAlterSequenceSuggestion:
        """MySQL has no standalone sequence object."""
        answer = self._needs_table(AlterAlterSequenceSuggestion, request)
        if answer is not None:
            return answer
        return self._sequence_refusal(AlterAlterSequenceSuggestion, request)

    # ------------------------------------------------------------------ #
    # Table level
    # ------------------------------------------------------------------ #

    def suggest_alter_partition(self, request: AlterPartitionRequest) -> AlterPartitionSuggestion:
        """The partition-maintenance protocols answer this, not the ALTER plan."""
        answer = self._needs_table(AlterPartitionSuggestion, request)
        if answer is not None:
            return answer
        if request.change is None:
            return self._alter_refused(
                AlterPartitionSuggestion,
                request,
                reason="no partition change was supplied",
                fallbacks=(ChangePointFallback.SUPPLY_DECLARATION,),
            )
        return self._alter_refused(
            AlterPartitionSuggestion,
            request,
            reason=(
                "a partition change is carried by the partition-maintenance "
                "protocols, not by the ALTER TABLE plan"
            ),
        )

    def suggest_alter_table_options(
        self, request: AlterTableOptionsRequest
    ) -> AlterTableOptionsSuggestion:
        """One ``ALTER TABLE ... <options>`` statement from the new declaration."""
        answer = self._needs_table(AlterTableOptionsSuggestion, request)
        if answer is not None:
            return answer
        statement = self._table_options_statement(request)
        if statement is None:
            return self._alter_refused(
                AlterTableOptionsSuggestion,
                request,
                reason="the new table options declaration was not supplied",
                fallbacks=(ChangePointFallback.SUPPLY_DECLARATION,),
            )
        step = AlterStep(AlterStepRole.TABLE_OPTIONS, statement, target="table_options")
        return self._alter_valued(
            AlterTableOptionsSuggestion, request, (step,), honoured=request.requested
        )

    def suggest_alter_rename_table(
        self, request: AlterRenameTableRequest
    ) -> AlterRenameTableSuggestion:
        """``ALTER TABLE ... RENAME TO``."""
        answer = self._needs_table(AlterRenameTableSuggestion, request)
        if answer is not None:
            return answer
        table = self._alter_table(request)
        step = AlterStep(
            AlterStepRole.RENAME_TABLE,
            AlterTableStatement(self, table, RenameTableAction(self, table.name, request.new_name)),
            target=request.new_name,
        )
        return self._alter_valued(
            AlterRenameTableSuggestion, request, (step,), honoured=request.requested
        )

    # ------------------------------------------------------------------ #
    # Table-option helper
    # ------------------------------------------------------------------ #

    def _table_options_statement(self, request) -> Optional[Any]:
        """One options statement from the new declaration, or ``None``."""
        new = request.new
        if not isinstance(new, MySQLCreateTableOptions):
            return None
        kwargs = {}
        if new.engine is not None:
            kwargs["engine"] = new.engine
        if new.charset is not None:
            kwargs["charset"] = new.charset
        if new.collate is not None:
            kwargs["collate"] = new.collate
        if new.row_format is not None:
            kwargs["row_format"] = new.row_format
        if new.auto_increment is not None:
            kwargs["auto_increment"] = new.auto_increment
        if new.comment is not None:
            kwargs["comment"] = new.comment
        if not kwargs:
            return None
        return MySQLAlterTableOptionsStatement(self, request.table.name, **kwargs)
