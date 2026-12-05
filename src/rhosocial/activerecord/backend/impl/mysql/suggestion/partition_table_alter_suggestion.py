# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_table_alter_suggestion.py
"""MySQL's partition table-alter suggestion.

Suggests REMOVE PARTITIONING (the default ``PartitionMode.REMOVE``), or COALESCE
PARTITION for HASH/KEY when the request asks for ``PartitionMode.COALESCE`` with
a positive count. Every mutating chain is gated by the dialect's capability
probes; an unsupported mode or strategy answers explicit ``False``.
"""

from __future__ import annotations

from ....suggestion import PartitionRequest, PartitionTableAlterSuggestion
from ....suggestion.definitions import PartitionMode, PartitionProperty
from ....suggestion.definitions import partition_property_reports
from ..expression.query_parts.partition import (
    MySQLCoalescePartitionExpression,
    MySQLRemovePartitioningExpression,
)
from ._common import (
    _HASH,
    _KEY,
    MySQLPartitionSuggestionBase,
    _mode,
    _word,
)

__all__ = ["MySQLPartitionTableAlterSuggestionMixin"]


class MySQLPartitionTableAlterSuggestionMixin(MySQLPartitionSuggestionBase):
    """Suggest REMOVE PARTITIONING or COALESCE for a partitioned table."""

    def suggest_partition_table_alter(
        self, request: PartitionRequest
    ) -> PartitionTableAlterSuggestion:
        """Suggest REMOVE PARTITIONING, or COALESCE for HASH/KEY when requested."""
        table = self._suggestion_table(request)
        if table is None:
            reason = "no target table was named in the plan"
            return PartitionTableAlterSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    request.requested,
                    (),
                    {
                        PartitionProperty.TABLE: reason,
                        PartitionProperty.STRATEGY: (
                            "strategy was not evaluated because the target table is missing"
                        ),
                        PartitionProperty.COUNT: (
                            "count was not evaluated because the target table is missing"
                        ),
                    },
                ),
            )
        mode = _mode(request.mode)
        if mode is PartitionMode.REMOVE:
            if not self.supports_remove_partitioning():
                # The request's properties are valid; only the capability is missing.
                return PartitionTableAlterSuggestion(
                    False,
                    reason="this server does not support REMOVE PARTITIONING",
                    property_reports=partition_property_reports(
                        request.requested,
                        (
                            PartitionProperty.TABLE,
                            PartitionProperty.STRATEGY,
                            PartitionProperty.COUNT,
                            PartitionProperty.MODE,
                        ),
                    ),
                )
            return PartitionTableAlterSuggestion(
                (MySQLRemovePartitioningExpression(self, table),),
                property_reports=partition_property_reports(
                    request.requested,
                    (
                        PartitionProperty.TABLE,
                        PartitionProperty.STRATEGY,
                        PartitionProperty.COUNT,
                        PartitionProperty.MODE,
                    ),
                ),
            )
        if mode is PartitionMode.COALESCE:
            word = _word(request.strategy)
            if word not in _HASH | _KEY:
                reason = "COALESCE PARTITION shrinks HASH/KEY tables only"
                return PartitionTableAlterSuggestion(
                    False,
                    reason=reason,
                    property_reports=partition_property_reports(
                        request.requested,
                        (PartitionProperty.TABLE, PartitionProperty.MODE),
                        {
                            PartitionProperty.STRATEGY: f"{word} is not a HASH/KEY strategy",
                            PartitionProperty.COUNT: (
                                "count was not evaluated because the strategy is unsupported"
                            ),
                        },
                    ),
                )
            if not self.supports_coalesce_partition():
                reason = "this server does not support COALESCE PARTITION"
                return PartitionTableAlterSuggestion(
                    False,
                    reason=reason,
                    property_reports=partition_property_reports(
                        request.requested,
                        (
                            PartitionProperty.TABLE,
                            PartitionProperty.STRATEGY,
                            PartitionProperty.MODE,
                        ),
                        {
                            PartitionProperty.COUNT: (
                                "count was not evaluated because the capability is missing"
                            )
                        },
                    ),
                )
            count = request.count
            if not isinstance(count, int) or count <= 0:
                reason = f"COALESCE PARTITION needs a positive integer count, got {count!r}"
                return PartitionTableAlterSuggestion(
                    False,
                    reason=reason,
                    property_reports=partition_property_reports(
                        request.requested,
                        (
                            PartitionProperty.TABLE,
                            PartitionProperty.STRATEGY,
                            PartitionProperty.MODE,
                        ),
                        {PartitionProperty.COUNT: reason},
                    ),
                )
            return PartitionTableAlterSuggestion(
                (MySQLCoalescePartitionExpression(self, table, count),),
                property_reports=partition_property_reports(
                    request.requested,
                    (
                        PartitionProperty.TABLE,
                        PartitionProperty.STRATEGY,
                        PartitionProperty.COUNT,
                        PartitionProperty.MODE,
                    ),
                ),
            )
        reason = f"unknown table-alter mode {request.mode!r}; expected 'remove' or 'coalesce'"
        return PartitionTableAlterSuggestion(
            False,
            reason=reason,
            property_reports=partition_property_reports(
                request.requested,
                (PartitionProperty.TABLE, PartitionProperty.STRATEGY),
                {
                    PartitionProperty.COUNT: (
                        "count was not evaluated because the mode is not recognised"
                    )
                },
            ),
        )