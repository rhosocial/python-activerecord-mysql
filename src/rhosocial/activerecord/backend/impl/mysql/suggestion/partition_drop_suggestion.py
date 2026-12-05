# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_drop_suggestion.py
"""MySQL's partition drop suggestion.

Suggests DROP PARTITION for one or more named partitions of a RANGE/LIST
table. HASH/KEY shrink via COALESCE PARTITION (table_alter), so they answer
explicit ``False``; a request naming no partitions answers ``None``.
"""

from __future__ import annotations

from ....suggestion import PartitionDropSuggestion, PartitionRequest
from ....suggestion.definitions import PartitionFallback, PartitionProperty
from ....suggestion.definitions import partition_property_reports
from ..expression.query_parts.partition import MySQLDropPartitionExpression
from ._common import (
    _LIST,
    _RANGE,
    MySQLPartitionSuggestionBase,
    _word,
)

__all__ = ["MySQLPartitionDropSuggestionMixin"]


class MySQLPartitionDropSuggestionMixin(MySQLPartitionSuggestionBase):
    """Suggest DROP PARTITION for named RANGE/LIST partitions."""

    def suggest_partition_drop(self, request: PartitionRequest) -> PartitionDropSuggestion:
        """Suggest DROP PARTITION for one or more named partitions."""
        table = self._suggestion_table(request)
        if table is None:
            reason = "no target table was named in the plan"
            return PartitionDropSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    request.requested,
                    (),
                    {
                        PartitionProperty.TABLE: reason,
                        PartitionProperty.NAMES: (
                            "names were not evaluated because the target table is missing"
                        ),
                    },
                ),
            )
        if _word(request.strategy) not in _RANGE | _LIST:
            # HASH/KEY shrink via COALESCE PARTITION (table_alter), not DROP PARTITION.
            reason = (
                f"{_word(request.strategy)} partitions shrink via COALESCE PARTITION "
                "(table_alter), not DROP PARTITION"
            )
            return PartitionDropSuggestion(
                False,
                alternatives=(PartitionFallback.COALESCE,),
                reason=reason,
                property_reports=partition_property_reports(
                    request.requested,
                    (PartitionProperty.TABLE,),
                    {PartitionProperty.NAMES: reason},
                ),
            )
        raw = request.names or None
        if raw is None:
            raw = [request.source] if request.source else None
        if not raw:
            return PartitionDropSuggestion(
                None,
                property_reports=partition_property_reports(
                    request.requested,
                    (PartitionProperty.TABLE,),
                    {PartitionProperty.NAMES: "no partition names were supplied"},
                ),
            )
        if not self.supports_drop_partition():
            reason = "this server does not support DROP PARTITION"
            return PartitionDropSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    request.requested,
                    (PartitionProperty.TABLE,),
                    {PartitionProperty.NAMES: reason},
                ),
            )
        names = [str(name) for name in raw]
        return PartitionDropSuggestion(
            (MySQLDropPartitionExpression(self, table, names),),
            property_reports=partition_property_reports(
                request.requested, (PartitionProperty.TABLE, PartitionProperty.NAMES)
            ),
        )