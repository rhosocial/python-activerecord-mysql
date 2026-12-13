# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_sub_split_suggestion.py
"""MySQL's subpartition-split suggestion, carried by REORGANIZE PARTITION."""

from __future__ import annotations

from ....suggestion import (
    PartitionProperty,
    PartitionSubSplitRequest,
    PartitionSubSplitSuggestion,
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

__all__ = ["MySQLPartitionSubSplitSuggestionMixin"]


class MySQLPartitionSubSplitSuggestionMixin(MySQLPartitionSuggestionBase):
    """Rewrite a parent partition definition with its new subpartitions."""

    def suggest_partition_sub_split(self, request: PartitionSubSplitRequest) -> PartitionSubSplitSuggestion:
        table = self._suggestion_table(request.table)
        if table is None:
            return _refused(
                request,
                PartitionSubSplitSuggestion,
                reasons={PartitionProperty.TABLE: "no target table was named"},
            )
        if _word(request.strategy) not in _RANGE | _LIST or not (
            self.supports_range_table_partitioning()
            or self.supports_list_table_partitioning()
        ):
            return _refused(
                request,
                PartitionSubSplitSuggestion,
                honoured=(PartitionProperty.TABLE,),
                reasons={
                    PartitionProperty.SOURCE: "MySQL subpartitions require RANGE/LIST parents",
                    PartitionProperty.TARGET: "MySQL subpartitions require RANGE/LIST parents",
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
                reasons[PartitionProperty.TARGET] = (
                    "no replacement definitions with subpartitions were supplied"
                )
            return _refused(
                request,
                PartitionSubSplitSuggestion,
                honoured=honoured,
                reasons=reasons,
            )
        if not self.supports_subpartitioning() or not self.supports_reorganize_partition():
            reason = "this server cannot reorganize subpartitioned partitions"
            return _refused(
                request,
                PartitionSubSplitSuggestion,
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
            PartitionSubSplitSuggestion,
            (operation,),
            honoured=(
                PartitionProperty.TABLE,
                PartitionProperty.SOURCE,
                PartitionProperty.TARGET,
            ),
        )
