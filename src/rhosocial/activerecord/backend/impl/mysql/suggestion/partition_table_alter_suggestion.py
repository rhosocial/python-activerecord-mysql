# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_table_alter_suggestion.py
"""MySQL's partition table-alter suggestion.

Suggests REMOVE PARTITIONING (the default ``"remove"`` mode), or COALESCE
PARTITION for HASH/KEY when the plan asks for ``"coalesce"`` with a positive
count. Every mutating chain is gated by the dialect's capability probes; an
unsupported mode or strategy answers explicit ``False``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ....suggestion import PartitionTableAlterSuggestion
from ....suggestion.definitions import partition_property_reports
from ..expression.query_parts.partition import (
    MySQLCoalescePartitionExpression,
    MySQLRemovePartitioningExpression,
)
from ._common import (
    _HASH,
    _KEY,
    MySQLPartitionSuggestionBase,
    _get,
    _word,
)

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.statements import PartitionByClause

__all__ = ["MySQLPartitionTableAlterSuggestionMixin"]


class MySQLPartitionTableAlterSuggestionMixin(MySQLPartitionSuggestionBase):
    """Suggest REMOVE PARTITIONING or COALESCE for a partitioned table."""

    def suggest_partition_table_alter(
        self, strategy: "PartitionByClause", plan: object
    ) -> PartitionTableAlterSuggestion:
        """Suggest REMOVE PARTITIONING, or COALESCE for HASH/KEY when requested."""
        requested = ("table", "strategy", "count")
        table = self._suggestion_table(plan)
        if table is None:
            reason = "no target table was named in the plan"
            return PartitionTableAlterSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    requested,
                    (),
                    {
                        "table": reason,
                        "strategy": (
                            "strategy was not evaluated because the target table is missing"
                        ),
                        "count": ("count was not evaluated because the target table is missing"),
                    },
                ),
            )
        mode = str(_get(plan, "mode", "remove")).strip().lower()
        if mode == "remove":
            if not self.supports_remove_partitioning():
                # The plan's properties are valid; only the capability is missing.
                return PartitionTableAlterSuggestion(
                    False,
                    reason="this server does not support REMOVE PARTITIONING",
                    property_reports=partition_property_reports(requested, requested),
                )
            return PartitionTableAlterSuggestion(
                (MySQLRemovePartitioningExpression(self, table),),
                property_reports=partition_property_reports(requested, requested),
            )
        if mode == "coalesce":
            word = _word(strategy)
            if word not in _HASH | _KEY:
                reason = "COALESCE PARTITION shrinks HASH/KEY tables only"
                return PartitionTableAlterSuggestion(
                    False,
                    reason=reason,
                    property_reports=partition_property_reports(
                        requested,
                        ("table",),
                        {
                            "strategy": f"{word} is not a HASH/KEY strategy",
                            "count": (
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
                        requested,
                        ("table", "strategy"),
                        {"count": "count was not evaluated because the capability is missing"},
                    ),
                )
            count = _get(plan, "count")
            if not isinstance(count, int) or count <= 0:
                reason = f"COALESCE PARTITION needs a positive integer count, got {count!r}"
                return PartitionTableAlterSuggestion(
                    False,
                    reason=reason,
                    property_reports=partition_property_reports(
                        requested,
                        ("table", "strategy"),
                        {"count": reason},
                    ),
                )
            return PartitionTableAlterSuggestion(
                (MySQLCoalescePartitionExpression(self, table, count),),
                property_reports=partition_property_reports(requested, requested),
            )
        reason = f"unknown table-alter mode {mode!r}; expected 'remove' or 'coalesce'"
        return PartitionTableAlterSuggestion(
            False,
            reason=reason,
            property_reports=partition_property_reports(
                requested,
                ("table", "strategy"),
                {"count": "count was not evaluated because the mode is not recognised"},
            ),
        )
