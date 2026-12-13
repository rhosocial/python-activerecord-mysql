# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_add_suggestion.py
"""MySQL's ``add`` partition suggestion."""

from __future__ import annotations

from ....suggestion import (
    PartitionAddRequest,
    PartitionAddSuggestion,
    PartitionOperation,
    PartitionProperty,
)
from ..expression.query_parts.partition import (
    MySQLAddPartitionExpression,
    MySQLReorganizePartitionExpression,
)
from ._common import (
    _LIST,
    _RANGE,
    MySQLPartitionSuggestionBase,
    _refused,
    _valued,
    _word,
)

__all__ = ["MySQLPartitionAddSuggestionMixin"]


class MySQLPartitionAddSuggestionMixin(MySQLPartitionSuggestionBase):
    """Append a RANGE/LIST partition or reorganize one into replacements."""

    def suggest_partition_add(self, request: PartitionAddRequest) -> PartitionAddSuggestion:
        table = self._suggestion_table(request.table)
        if table is None:
            reason = "no target table was named in the request"
            return _refused(
                request,
                PartitionAddSuggestion,
                reasons={
                    PartitionProperty.TABLE: reason,
                    PartitionProperty.DEFINITIONS: (
                        "definitions were not evaluated because the table is missing"
                    ),
                },
            )
        word = _word(request.strategy)
        if word not in _RANGE | _LIST or not (
            self.supports_range_table_partitioning()
            or self.supports_list_table_partitioning()
        ):
            return _refused(
                request,
                PartitionAddSuggestion,
                alternatives=(PartitionOperation.COALESCE,),
                honoured=(PartitionProperty.TABLE,),
                reasons={
                    PartitionProperty.DEFINITIONS: (
                        f"{word} grows by partition count rather than definitions"
                    )
                },
            )
        source = request.source
        into = self._suggestion_definitions(request.target)
        if source is not None and into:
            if not self.supports_reorganize_partition():
                return _refused(
                    request,
                    PartitionAddSuggestion,
                    honoured=(PartitionProperty.TABLE,),
                    reasons={
                        PartitionProperty.TARGET: (
                            "this server does not support REORGANIZE PARTITION"
                        )
                    },
                )
            operation = MySQLReorganizePartitionExpression(self, table, str(source), into)
            return _valued(
                request,
                PartitionAddSuggestion,
                (operation,),
                honoured=(
                    PartitionProperty.TABLE,
                    PartitionProperty.SOURCE,
                    PartitionProperty.TARGET,
                ),
            )
        definitions = self._suggestion_definitions(request.definitions)
        if not definitions:
            return _refused(
                request,
                PartitionAddSuggestion,
                honoured=(PartitionProperty.TABLE,),
                reasons={PartitionProperty.DEFINITIONS: "no partition definitions were supplied"},
            )
        if not self.supports_add_partition():
            return _refused(
                request,
                PartitionAddSuggestion,
                alternatives=(PartitionOperation.BUILD,),
                honoured=(PartitionProperty.TABLE, PartitionProperty.DEFINITIONS),
                reasons={
                    PartitionProperty.DEFINITIONS: "this server does not support ADD PARTITION"
                },
            )
        operation = MySQLAddPartitionExpression(self, table, definitions)
        return _valued(
            request,
            PartitionAddSuggestion,
            (operation,),
            honoured=(PartitionProperty.TABLE, PartitionProperty.DEFINITIONS),
        )
