# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_split_suggestion.py
"""MySQL's ``split`` partition suggestion."""

from __future__ import annotations

from ....suggestion import (
    PartitionProperty,
    PartitionSplitRequest,
    PartitionSplitSuggestion,
)
from ..expression.query_parts.partition import MySQLReorganizePartitionExpression
from ._common import (
    _LIST,
    _RANGE,
    MySQLPartitionSuggestionBase,
    _refused,
    _valued,
    _word,
)

__all__ = ["MySQLPartitionSplitSuggestionMixin"]


class MySQLPartitionSplitSuggestionMixin(MySQLPartitionSuggestionBase):
    """Split a RANGE/LIST partition with ``REORGANIZE PARTITION``."""

    def suggest_partition_split(self, request: PartitionSplitRequest) -> PartitionSplitSuggestion:
        table = self._suggestion_table(request.table)
        if table is None:
            reason = "no target table was named in the request"
            return _refused(
                request,
                PartitionSplitSuggestion,
                reasons={
                    PartitionProperty.TABLE: reason,
                    PartitionProperty.SOURCE: "source was not evaluated without a table",
                    PartitionProperty.TARGET: "target was not evaluated without a table",
                },
            )
        if _word(request.strategy) not in _RANGE | _LIST or not (
            self.supports_range_table_partitioning()
            or self.supports_list_table_partitioning()
        ):
            reason = "only RANGE/LIST partitions can be split with REORGANIZE PARTITION"
            return _refused(
                request,
                PartitionSplitSuggestion,
                honoured=(PartitionProperty.TABLE,),
                reasons={
                    PartitionProperty.SOURCE: reason,
                    PartitionProperty.TARGET: reason,
                },
            )
        source = request.source
        into = self._suggestion_definitions(request.target)
        if not source or not into:
            honoured = [PartitionProperty.TABLE]
            reasons = {}
            if source:
                honoured.append(PartitionProperty.SOURCE)
            else:
                reasons[PartitionProperty.SOURCE] = "no source partition was named"
            if into:
                honoured.append(PartitionProperty.TARGET)
            else:
                reasons[PartitionProperty.TARGET] = "no replacement definitions were supplied"
            return _refused(
                request,
                PartitionSplitSuggestion,
                honoured=honoured,
                reasons=reasons,
            )
        if not self.supports_reorganize_partition():
            reason = "this server does not support REORGANIZE PARTITION"
            return _refused(
                request,
                PartitionSplitSuggestion,
                honoured=(
                    PartitionProperty.TABLE,
                    PartitionProperty.SOURCE,
                    PartitionProperty.TARGET,
                ),
                reasons={
                    PartitionProperty.SOURCE: reason,
                    PartitionProperty.TARGET: reason,
                },
            )
        operation = MySQLReorganizePartitionExpression(self, table, str(source), into)
        return _valued(
            request,
            PartitionSplitSuggestion,
            (operation,),
            honoured=(
                PartitionProperty.TABLE,
                PartitionProperty.SOURCE,
                PartitionProperty.TARGET,
            ),
        )
