# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_split_suggestion.py
"""MySQL's partition split suggestion.

Suggests REORGANIZE PARTITION -- MySQL's way to split a RANGE/LIST partition
into the replacement definitions named by the request. Every other strategy, or
a request missing the partition or its replacements, answers explicit ``False``.
"""

from __future__ import annotations

from ....suggestion import PartitionRequest, PartitionSplitSuggestion
from ....suggestion.definitions import partition_property_reports
from ..expression.query_parts.partition import MySQLReorganizePartitionExpression
from ._common import (
    _LIST,
    _RANGE,
    MySQLPartitionSuggestionBase,
    _word,
)

__all__ = ["MySQLPartitionSplitSuggestionMixin"]


class MySQLPartitionSplitSuggestionMixin(MySQLPartitionSuggestionBase):
    """Suggest REORGANIZE PARTITION to split a RANGE/LIST partition."""

    def suggest_partition_split(self, request: PartitionRequest) -> PartitionSplitSuggestion:
        """Suggest REORGANIZE PARTITION -- MySQL's way to split a partition."""
        table = self._suggestion_table(request)
        if table is None:
            reason = "no target table was named in the plan"
            return PartitionSplitSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    request.requested,
                    (),
                    {
                        "table": reason,
                        "source": ("source was not evaluated because the target table is missing"),
                        "target": ("target was not evaluated because the target table is missing"),
                    },
                ),
            )
        if _word(request.strategy) not in _RANGE | _LIST:
            reason = (
                "only RANGE/LIST partitions can be split; MySQL does it with "
                "REORGANIZE PARTITION"
            )
            return PartitionSplitSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    request.requested,
                    ("table",),
                    {"source": reason, "target": reason},
                ),
            )
        partition = request.source
        into = self._suggestion_definitions(request, "target")
        if not partition or not into or not self.supports_reorganize_partition():
            reasons = {}
            honoured = ["table"]
            if partition:
                honoured.append("source")
            else:
                reasons["source"] = "no source partition was named in the plan"
            if into:
                honoured.append("target")
            else:
                reasons["target"] = "no replacement definitions were supplied in 'into'"
            if partition and into:
                # The request supplied both endpoints; only the capability can fail here.
                reasons["source"] = "this server does not support REORGANIZE PARTITION"
                reasons["target"] = "this server does not support REORGANIZE PARTITION"
                honoured = ["table"]
            return PartitionSplitSuggestion(
                False,
                reason="; ".join(reasons.values()),
                property_reports=partition_property_reports(request.requested, honoured, reasons),
            )
        reorganize = MySQLReorganizePartitionExpression(self, table, str(partition), into)
        return PartitionSplitSuggestion(
            (reorganize,),
            property_reports=partition_property_reports(
                request.requested, ("table", "source", "target")
            ),
        )
