# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_split_suggestion.py
"""MySQL's partition split suggestion.

Suggests REORGANIZE PARTITION -- MySQL's way to split a RANGE/LIST partition
into the replacement definitions named by the request. Every other strategy, or
a request missing the partition or its replacements, answers explicit ``False``.
"""

from __future__ import annotations

from typing import Dict

from ....suggestion import PartitionRequest, PartitionSplitSuggestion
from ....suggestion.definitions import PartitionProperty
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
                        PartitionProperty.TABLE: reason,
                        PartitionProperty.SOURCE: (
                            "source was not evaluated because the target table is missing"
                        ),
                        PartitionProperty.TARGET: (
                            "target was not evaluated because the target table is missing"
                        ),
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
                    (PartitionProperty.TABLE,),
                    {
                        PartitionProperty.SOURCE: reason,
                        PartitionProperty.TARGET: reason,
                    },
                ),
            )
        partition = request.source
        into = self._suggestion_definitions(request, "target")
        if not partition or not into or not self.supports_reorganize_partition():
            reasons: Dict[str, str] = {}
            honoured = [PartitionProperty.TABLE]
            if partition:
                honoured.append(PartitionProperty.SOURCE)
            else:
                reasons[PartitionProperty.SOURCE] = "no source partition was named in the plan"
            if into:
                honoured.append(PartitionProperty.TARGET)
            else:
                reasons[PartitionProperty.TARGET] = (
                    "no replacement definitions were supplied in 'into'"
                )
            if partition and into:
                # The request supplied both endpoints; only the capability can fail here.
                reasons[PartitionProperty.SOURCE] = (
                    "this server does not support REORGANIZE PARTITION"
                )
                reasons[PartitionProperty.TARGET] = (
                    "this server does not support REORGANIZE PARTITION"
                )
                honoured = [PartitionProperty.TABLE]
            return PartitionSplitSuggestion(
                False,
                reason="; ".join(reasons.values()),
                property_reports=partition_property_reports(request.requested, honoured, reasons),
            )
        reorganize = MySQLReorganizePartitionExpression(self, table, str(partition), into)
        return PartitionSplitSuggestion(
            (reorganize,),
            property_reports=partition_property_reports(
                request.requested,
                (
                    PartitionProperty.TABLE,
                    PartitionProperty.SOURCE,
                    PartitionProperty.TARGET,
                ),
            ),
        )