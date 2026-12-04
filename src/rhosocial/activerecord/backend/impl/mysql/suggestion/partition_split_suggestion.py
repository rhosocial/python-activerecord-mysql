# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_split_suggestion.py
"""MySQL's partition split suggestion.

Suggests REORGANIZE PARTITION -- MySQL's way to split a RANGE/LIST partition
into the replacement definitions named by the plan. Every other strategy, or a
plan missing the partition or its replacements, answers explicit ``False``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ....suggestion import PartitionSplitSuggestion
from ....suggestion.definitions import partition_property_reports
from ..expression.query_parts.partition import MySQLReorganizePartitionExpression
from ._common import (
    _LIST,
    _RANGE,
    MySQLPartitionSuggestionBase,
    _get,
    _word,
)

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.statements import PartitionByClause

__all__ = ["MySQLPartitionSplitSuggestionMixin"]


class MySQLPartitionSplitSuggestionMixin(MySQLPartitionSuggestionBase):
    """Suggest REORGANIZE PARTITION to split a RANGE/LIST partition."""

    def suggest_partition_split(
        self, strategy: "PartitionByClause", plan: object
    ) -> PartitionSplitSuggestion:
        """Suggest REORGANIZE PARTITION -- MySQL's way to split a partition."""
        requested = ("table", "source", "target")
        table = self._suggestion_table(plan)
        if table is None:
            reason = "no target table was named in the plan"
            return PartitionSplitSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    requested,
                    (),
                    {
                        "table": reason,
                        "source": ("source was not evaluated because the target table is missing"),
                        "target": ("target was not evaluated because the target table is missing"),
                    },
                ),
            )
        if _word(strategy) not in _RANGE | _LIST:
            reason = (
                "only RANGE/LIST partitions can be split; MySQL does it with "
                "REORGANIZE PARTITION"
            )
            return PartitionSplitSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    requested,
                    ("table",),
                    {"source": reason, "target": reason},
                ),
            )
        partition = _get(plan, "partition")
        into = self._suggestion_definitions(plan, "into")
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
                # The plan supplied both endpoints; only the capability can fail here.
                reasons["source"] = "this server does not support REORGANIZE PARTITION"
                reasons["target"] = "this server does not support REORGANIZE PARTITION"
                honoured = ["table"]
            return PartitionSplitSuggestion(
                False,
                reason="; ".join(reasons.values()),
                property_reports=partition_property_reports(requested, honoured, reasons),
            )
        reorganize = MySQLReorganizePartitionExpression(self, table, str(partition), into)
        return PartitionSplitSuggestion(
            (reorganize,),
            property_reports=partition_property_reports(requested, requested),
        )
