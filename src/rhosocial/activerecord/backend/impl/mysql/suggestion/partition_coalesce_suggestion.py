# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_coalesce_suggestion.py
"""MySQL's ``coalesce`` partition suggestion."""

from __future__ import annotations

from ....suggestion import (
    PartitionCoalesceRequest,
    PartitionCoalesceSuggestion,
    PartitionProperty,
)
from ..expression.query_parts.partition import MySQLCoalescePartitionExpression
from ._common import (
    _HASH,
    _KEY,
    MySQLPartitionSuggestionBase,
    _refused,
    _valued,
    _word,
)

__all__ = ["MySQLPartitionCoalesceSuggestionMixin"]


class MySQLPartitionCoalesceSuggestionMixin(MySQLPartitionSuggestionBase):
    """Shrink a HASH/KEY table by a positive partition count."""

    def suggest_partition_coalesce(
        self, request: PartitionCoalesceRequest
    ) -> PartitionCoalesceSuggestion:
        table = self._suggestion_table(request.table)
        if table is None:
            return _refused(
                request,
                PartitionCoalesceSuggestion,
                reasons={PartitionProperty.TABLE: "no target table was named"},
            )
        word = _word(request.strategy)
        if word not in _HASH | _KEY or not (
            self.supports_hash_table_partitioning() or self.supports_key_table_partitioning()
        ):
            return _refused(
                request,
                PartitionCoalesceSuggestion,
                honoured=(PartitionProperty.TABLE,),
                reasons={
                    PartitionProperty.STRATEGY: f"{word} is not a HASH/KEY strategy",
                    PartitionProperty.COUNT: (
                        "count was not evaluated because the strategy is unsupported"
                    ),
                },
            )
        if not self.supports_coalesce_partition():
            return _refused(
                request,
                PartitionCoalesceSuggestion,
                honoured=(PartitionProperty.TABLE, PartitionProperty.STRATEGY),
                reasons={
                    PartitionProperty.COUNT: "this server does not support COALESCE PARTITION"
                },
            )
        count = request.count
        if not isinstance(count, int) or isinstance(count, bool) or count <= 0:
            return _refused(
                request,
                PartitionCoalesceSuggestion,
                honoured=(PartitionProperty.TABLE, PartitionProperty.STRATEGY),
                reasons={
                    PartitionProperty.COUNT: (
                        f"COALESCE PARTITION needs a positive integer count, got {count!r}"
                    )
                },
            )
        operation = MySQLCoalescePartitionExpression(self, table, count)
        return _valued(
            request,
            PartitionCoalesceSuggestion,
            (operation,),
            honoured=(
                PartitionProperty.TABLE,
                PartitionProperty.STRATEGY,
                PartitionProperty.COUNT,
            ),
        )
