# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_add_suggestion.py
"""MySQL's partition add suggestion.

Suggests ADD PARTITION above the maximum, or REORGANIZE PARTITION inside a
RANGE/LIST partition when the request names one and its replacements. HASH/KEY
growth has no expression node here, so it answers explicit ``False``.
"""

from __future__ import annotations

from ....suggestion import PartitionAddSuggestion, PartitionRequest
from ....suggestion.definitions import PartitionProperty
from ....suggestion.definitions import partition_property_reports
from ..expression.query_parts.partition import (
    MySQLAddPartitionExpression,
    MySQLReorganizePartitionExpression,
)
from ._common import (
    _LIST,
    _RANGE,
    MySQLPartitionSuggestionBase,
    _word,
)

__all__ = ["MySQLPartitionAddSuggestionMixin"]


class MySQLPartitionAddSuggestionMixin(MySQLPartitionSuggestionBase):
    """Suggest ADD PARTITION or REORGANIZE PARTITION for a RANGE/LIST table."""

    def suggest_partition_add(self, request: PartitionRequest) -> PartitionAddSuggestion:
        """Suggest ADD PARTITION above the maximum, or REORGANIZE inside a range."""
        table = self._suggestion_table(request)
        if table is None:
            reason = "no target table was named in the plan"
            return PartitionAddSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    request.requested,
                    (),
                    {
                        PartitionProperty.TABLE: reason,
                        PartitionProperty.DEFINITIONS: (
                            "definitions were not evaluated because the target table is missing"
                        ),
                    },
                ),
            )
        word = _word(request.strategy)
        if word not in _RANGE | _LIST:
            # MySQL spells HASH/KEY growth as ``ADD PARTITION PARTITIONS n``, for
            # which this backend has no expression node; decline rather than fabricate SQL.
            reason = (
                f"{word} growth uses 'ADD PARTITION PARTITIONS n', for which this backend "
                "has no expression node"
            )
            return PartitionAddSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    request.requested,
                    (PartitionProperty.TABLE,),
                    {PartitionProperty.DEFINITIONS: reason},
                ),
            )

        partition = request.source
        into = self._suggestion_definitions(request, "target")
        if partition is not None and into:
            if not self.supports_reorganize_partition():
                reason = "this server does not support REORGANIZE PARTITION"
                return PartitionAddSuggestion(
                    False,
                    reason=reason,
                    property_reports=partition_property_reports(
                        request.requested,
                        (PartitionProperty.TABLE,),
                        {PartitionProperty.DEFINITIONS: reason},
                    ),
                )
            reorganize = MySQLReorganizePartitionExpression(self, table, str(partition), into)
            return PartitionAddSuggestion(
                (reorganize,),
                property_reports=partition_property_reports(
                    request.requested, (PartitionProperty.TABLE, PartitionProperty.DEFINITIONS)
                ),
            )

        definitions = self._suggestion_definitions(request)
        if definitions and self.supports_add_partition():
            return PartitionAddSuggestion(
                (MySQLAddPartitionExpression(self, table, definitions),),
                property_reports=partition_property_reports(
                    request.requested, (PartitionProperty.TABLE, PartitionProperty.DEFINITIONS)
                ),
            )
        if not definitions:
            reason = "no partition definitions were supplied"
        else:
            reason = "this server does not support ADD PARTITION"
        return PartitionAddSuggestion(
            False,
            reason=reason,
            property_reports=partition_property_reports(
                request.requested,
                (PartitionProperty.TABLE,),
                {PartitionProperty.DEFINITIONS: reason},
            ),
        )