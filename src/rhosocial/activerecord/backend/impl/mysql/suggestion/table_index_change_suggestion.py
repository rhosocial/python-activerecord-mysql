# src/rhosocial/activerecord/backend/impl/mysql/suggestion/table_index_change_suggestion.py
"""MySQL's answer to the table-index-change migration decision point.

``supports_alter_table_index_actions()`` is True on every MySQL version, and
core's ``AddIndexAction`` / ``DropIndexAction`` format exactly the spellings the
server accepts: ``ADD INDEX <name> (<columns>)`` and ``DROP INDEX <name>``.
The frozen index projections carry the constructor parameters needed to rebuild
an ``IndexDefinition`` exactly; the enriched request also carries the live
``IndexDefinition`` declarations, which take precedence when present.

An option this ALTER path cannot spell (``USING``, partial/covering clauses,
``IF [NOT] EXISTS`` or ``CONCURRENTLY``) is declined instead of having that
option silently dropped -- the same is true of an expression column, which the
formatter would have to quote as an identifier. Each returned operation is a
separate action instance; a caller puts one action in one
``AlterTableStatement`` and no multi-action SQL string is ever formatted here.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from ....expression.objects import Index
from ....expression.statements.ddl_alter import AddIndexAction, DropIndexAction
from ....expression.statements.ddl_table import IndexDefinition
from ....suggestion.definitions.change_plan import (
    ChangePointFallback,
    ChangePointProperty,
    TableIndexChangeRequest,
    TableIndexChangeSuggestion,
)
from ._change_projection import fingerprint, index_definition, index_name
from ._change_refusal import absent, refuse, valued

__all__ = ["MySQLTableIndexChangeSuggestionMixin"]

#: The mechanisms a refusal can still point to. The kinds are the vocabulary;
#: the spelling an operator reads stays in ``reason``.
_REBUILD = (ChangePointFallback.REBUILD, ChangePointFallback.MIGRATION)
_MANUAL = (ChangePointFallback.MIGRATION,)

#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_TABLE_INDEX_CHANGE_REQUEST = TableIndexChangeRequest()

#: (name, projected or live value, comparable form, source)
_Entry = Tuple[str, object, object, str]


def _entries(
    projections: Tuple[object, ...], declarations: Tuple[object, ...]
) -> Optional[List[_Entry]]:
    """Read one side of a request, preferring its live ``IndexDefinition``s."""
    entries: List[_Entry] = []
    seen = set()
    for value in declarations:
        name = index_name(value)
        if name is None or name in seen or not isinstance(value, IndexDefinition):
            return None
        seen.add(name)
        entries.append((name, value, fingerprint(value), "live"))
    for value in projections:
        name = index_name(value)
        if name is None:
            return None
        if name in seen:
            continue
        seen.add(name)
        source = "live" if isinstance(value, IndexDefinition) else "projection"
        entries.append((name, value, fingerprint(value), source))
    return entries


class MySQLTableIndexChangeSuggestionMixin:
    """Suggest ADD/DROP INDEX actions for an index-change request."""

    def suggest_table_index_change(
        self,
        request: TableIndexChangeRequest = _DEFAULT_TABLE_INDEX_CHANGE_REQUEST,
    ) -> TableIndexChangeSuggestion:
        """Return one real action per added, removed or redefined index.

        A same-name redefinition becomes a drop followed by an add. An
        unreadable name, an index option the ALTER path cannot carry, or a
        dialect that refuses ALTER TABLE index actions answers an explicit
        refusal; an unchanged request answers ``satisfied/absent``.
        """
        if (
            not request.old_indexes
            and not request.new_indexes
            and not (request.old_index_declarations or request.new_index_declarations)
        ):
            return absent(
                TableIndexChangeSuggestion,
                request,
                honoured=(ChangePointProperty.TABLE_NAME,),
                reasons={
                    ChangePointProperty.OLD_INDEXES: "no old index was supplied",
                    ChangePointProperty.NEW_INDEXES: "no new index was supplied",
                },
                reason="the declaration keeps its index set",
            )
        if not self.supports_alter_table_index_actions():
            return refuse(
                TableIndexChangeSuggestion,
                request,
                reasons={
                    ChangePointProperty.TABLE_NAME: (
                        "not read: the dialect lacks ALTER TABLE index actions"
                    ),
                    ChangePointProperty.OLD_INDEX_DECLARATIONS: (
                        "not read: the dialect lacks ALTER TABLE index actions"
                    ),
                    ChangePointProperty.NEW_INDEX_DECLARATIONS: (
                        "not read: the dialect lacks ALTER TABLE index actions"
                    ),
                },
                reason=(
                    "this server does not accept ALTER TABLE index actions, so an "
                    "index change has no ALTER spelling"
                ),
                alternatives=_REBUILD,
            )

        old_entries = _entries(request.old_indexes, request.old_index_declarations)
        new_entries = _entries(request.new_indexes, request.new_index_declarations)
        if old_entries is None or new_entries is None:
            reason = "an index name is missing or repeated, or a declaration cannot be identified"
            honoured = [ChangePointProperty.TABLE_NAME]
            reasons = {}
            if old_entries is None:
                reasons[ChangePointProperty.OLD_INDEX_DECLARATIONS] = reason
            else:
                honoured.append(ChangePointProperty.OLD_INDEX_DECLARATIONS)
            if new_entries is None:
                reasons[ChangePointProperty.NEW_INDEX_DECLARATIONS] = reason
            else:
                honoured.append(ChangePointProperty.NEW_INDEX_DECLARATIONS)
            return refuse(
                TableIndexChangeSuggestion,
                request,
                honoured=honoured,
                reasons=reasons,
                reason=reason,
                alternatives=_MANUAL,
            )
        old_map: Dict[str, Tuple[object, object, str]] = {
            entry[0]: entry[1:] for entry in old_entries
        }
        new_map: Dict[str, Tuple[object, object, str]] = {
            entry[0]: entry[1:] for entry in new_entries
        }

        operations = []
        for name, (value, fp, source) in old_map.items():
            previous = new_map.get(name)
            if previous is not None and previous[2] == source and previous[1] == fp:
                continue
            index = value if isinstance(value, Index) else Index(self, name)
            operations.append(DropIndexAction(self, index))
        for name, (value, fp, source) in new_map.items():
            previous = old_map.get(name)
            if previous is not None and previous[2] == source and previous[1] == fp:
                continue
            definition = index_definition(self, value)
            if definition is None:
                reason = (
                    f"index {name!r} cannot be rebuilt into an ADD INDEX clause because "
                    "its options or columns are outside what the ALTER path can spell"
                )
                honoured = [ChangePointProperty.TABLE_NAME]
                reasons = {ChangePointProperty.NEW_INDEX_DECLARATIONS: reason}
                if request.old_index_declarations:
                    honoured.append(ChangePointProperty.OLD_INDEX_DECLARATIONS)
                else:
                    reasons[ChangePointProperty.OLD_INDEX_DECLARATIONS] = (
                        "no live old index declaration was supplied"
                    )
                return refuse(
                    TableIndexChangeSuggestion,
                    request,
                    honoured=honoured,
                    reasons=reasons,
                    reason=reason,
                    alternatives=_REBUILD,
                )
            operations.append(AddIndexAction(self, definition))
        if not operations:
            return absent(
                TableIndexChangeSuggestion,
                request,
                honoured=request.requested,
                reason="the old and new index sets agree",
            )
        return valued(
            TableIndexChangeSuggestion,
            request,
            operations,
            honoured=request.requested,
        )
