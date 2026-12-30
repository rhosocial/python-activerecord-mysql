# src/rhosocial/activerecord/backend/impl/mysql/suggestion/column_reorder_suggestion.py
"""MySQL's answer to the column-reorder migration decision point.

MySQL spells a positional change natively: a *new* column goes ``FIRST`` or
``AFTER <column>`` through ``MySQLAddColumn``, and an *existing* column is
restated with ``MODIFY COLUMN <definition> FIRST|AFTER <column>`` through core's
``ModifyColumnAction``, which ``MySQLModifyColumnMixin`` formats itself.

The minimal request carries column *names* only. ``ModifyColumnAction`` needs a
complete ``ColumnDefinition`` (a ``DataType`` plus every constraint and
attribute) to restate the column without changing it, and there is no name-only
reorder node in this backend. A drop+add chain would discard the column's data,
so that point is answered with an explicit refusal. The enriched request
carries full typed definitions in ``new_fields``: each moved column can then be
restated in place, with ``after_column`` naming its predecessor (or ``first``
for the head), one single-action statement per moved column and no data loss.
"""

from __future__ import annotations

from ....expression.objects import Table
from ....expression.statements.ddl_alter import AlterTableStatement, ModifyColumnAction
from ....expression.statements.ddl_table import ColumnDefinition
from ....suggestion.definitions.change_plan import (
    ChangePointFallback,
    ColumnReorderRequest,
    ColumnReorderSuggestion,
)
from ....suggestion.definitions.change_plan import ChangePointProperty
from ._change_refusal import absent, refuse, valued

__all__ = ["MySQLColumnReorderSuggestionMixin"]

#: The mechanisms a refusal can still point to. The kinds are the vocabulary;
#: the spelling an operator reads stays in ``reason``.
_REBUILD = (ChangePointFallback.REBUILD, ChangePointFallback.MIGRATION)

#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_COLUMN_REORDER_REQUEST = ColumnReorderRequest()


class MySQLColumnReorderSuggestionMixin:
    """Answer a column-reorder request, or decline when no safe chain exists."""

    def suggest_column_reorder(
        self, request: ColumnReorderRequest = _DEFAULT_COLUMN_REORDER_REQUEST
    ) -> ColumnReorderSuggestion:
        """One ``MODIFY COLUMN ... FIRST|AFTER`` statement per moved column.

        ``MySQLAddColumn`` already spells ``FIRST``/``AFTER`` for a *new*
        column, but a moved column needs core's ``ModifyColumnAction``: it
        restates a complete ``ColumnDefinition`` (a ``DataType`` plus every
        constraint and attribute) and this backend formats it itself. The
        enriched request supplies those definitions in ``new_fields``, so each
        moved column is restated with ``after_column`` naming its predecessor
        in ``new_order`` (or ``first`` for the head). Columns that did not move
        are left alone.

        A request without usable definitions (a moved column missing from
        ``new_fields``, a moved name absent from ``new_order``) or a dialect
        that refuses MODIFY COLUMN is answered ``refused`` with alternatives.
        An unchanged request answers ``satisfied/absent``; a drop+add chain is
        never created because it would lose data.
        """
        if not request.reordered_columns:
            return absent(
                ColumnReorderSuggestion,
                request,
                honoured=(ChangePointProperty.TABLE_NAME,),
                reasons={
                    ChangePointProperty.OLD_FIELDS: "no column was reordered",
                    ChangePointProperty.NEW_FIELDS: "no column was reordered",
                },
                reason="the declaration keeps its column order",
            )
        if not self.supports_modify_column():
            return refuse(
                ColumnReorderSuggestion,
                request,
                reasons={
                    ChangePointProperty.TABLE_NAME: "not read: the dialect has no MODIFY COLUMN form",
                    ChangePointProperty.OLD_FIELDS: "not read: the dialect has no MODIFY COLUMN form",
                    ChangePointProperty.NEW_FIELDS: "not read: the dialect has no MODIFY COLUMN form",
                },
                reason=(
                    "this server does not support MODIFY COLUMN, so a column cannot "
                    "be moved in place"
                ),
                alternatives=_REBUILD,
            )

        new_order = request.new_order
        moved = set(request.reordered_columns)
        if not new_order or not moved <= set(new_order):
            return refuse(
                ColumnReorderSuggestion,
                request,
                honoured=(ChangePointProperty.TABLE_NAME,),
                reasons={
                    ChangePointProperty.OLD_FIELDS: "a move is restated from new_fields, not old_fields",
                    ChangePointProperty.NEW_FIELDS: (
                        "there is no complete new order to place new_fields in"
                    ),
                },
                reason="the request does not carry a complete target order for the moved columns",
                alternatives=_REBUILD,
            )

        table = Table(self, request.table_name)
        operations = []
        previous = None
        for name in new_order:
            if name not in moved:
                previous = name
                continue
            column = request.new_fields.get(name)
            if not isinstance(column, ColumnDefinition):
                return refuse(
                    ColumnReorderSuggestion,
                    request,
                    honoured=(ChangePointProperty.TABLE_NAME,),
                    reasons={
                        ChangePointProperty.OLD_FIELDS: (
                            "a move is restated from new_fields, not old_fields"
                        ),
                        ChangePointProperty.NEW_FIELDS: (
                            f"the moved column {name!r} has no ColumnDefinition in new_fields"
                        ),
                    },
                    reason=f"the moved column {name!r} has no ColumnDefinition in new_fields",
                    alternatives=_REBUILD,
                )
            operations.append(
                AlterTableStatement(
                    self,
                    table,
                    ModifyColumnAction(
                        self,
                        column,
                        first=previous is None,
                        after_column=previous,
                    ),
                )
            )
            previous = name
        if not operations:
            return absent(
                ColumnReorderSuggestion,
                request,
                honoured=request.requested,
                reason="every reordered column already sits in place",
            )
        return valued(
            ColumnReorderSuggestion,
            request,
            operations,
            honoured=request.requested,
        )
