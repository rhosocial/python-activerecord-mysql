# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_drop_suggestion.py
"""MySQL's partition drop suggestion.

Suggests DROP PARTITION for one or more named partitions of a RANGE/LIST
table. HASH/KEY shrink via COALESCE PARTITION (table_alter), so they answer
explicit ``False``; a plan naming no partitions answers ``None``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ....suggestion import PartitionDropSuggestion
from ....suggestion.definitions import partition_property_reports
from ..expression.query_parts.partition import MySQLDropPartitionExpression
from ._common import (
    _LIST,
    _RANGE,
    MySQLPartitionSuggestionBase,
    _get,
    _word,
)

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.statements import PartitionByClause

__all__ = ["MySQLPartitionDropSuggestionMixin"]


class MySQLPartitionDropSuggestionMixin(MySQLPartitionSuggestionBase):
    """Suggest DROP PARTITION for named RANGE/LIST partitions."""

    def suggest_partition_drop(
        self, strategy: "PartitionByClause", plan: object
    ) -> PartitionDropSuggestion:
        """Suggest DROP PARTITION for one or more named partitions."""
        requested = ("table", "names")
        table = self._suggestion_table(plan)
        if table is None:
            reason = "no target table was named in the plan"
            return PartitionDropSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    requested,
                    (),
                    {
                        "table": reason,
                        "names": ("names were not evaluated because the target table is missing"),
                    },
                ),
            )
        if _word(strategy) not in _RANGE | _LIST:
            # HASH/KEY shrink via COALESCE PARTITION (table_alter), not DROP PARTITION.
            reason = (
                f"{_word(strategy)} partitions shrink via COALESCE PARTITION (table_alter), "
                "not DROP PARTITION"
            )
            return PartitionDropSuggestion(
                False,
                alternatives=("COALESCE PARTITION",),
                reason=reason,
                property_reports=partition_property_reports(
                    requested, ("table",), {"names": reason}
                ),
            )
        raw = _get(plan, "names")
        if raw is None:
            single = _get(plan, "partition")
            raw = [single] if single else None
        if not raw:
            return PartitionDropSuggestion(
                None,
                property_reports=partition_property_reports(
                    requested, ("table",), {"names": "no partition names were supplied"}
                ),
            )
        if not self.supports_drop_partition():
            reason = "this server does not support DROP PARTITION"
            return PartitionDropSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    requested, ("table",), {"names": reason}
                ),
            )
        names = [str(name) for name in raw]
        return PartitionDropSuggestion(
            (MySQLDropPartitionExpression(self, table, names),),
            property_reports=partition_property_reports(requested, requested),
        )
