# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_add_suggestion.py
"""MySQL's partition add suggestion.

Suggests ADD PARTITION above the maximum, or REORGANIZE PARTITION inside a
RANGE/LIST partition when the plan names one and its replacements. HASH/KEY
growth has no expression node here, so it answers explicit ``False``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ....suggestion import PartitionAddSuggestion
from ....suggestion.definitions import partition_property_reports
from ..expression.query_parts.partition import (
    MySQLAddPartitionExpression,
    MySQLReorganizePartitionExpression,
)
from ._common import (
    _LIST,
    _RANGE,
    MySQLPartitionSuggestionBase,
    _get,
    _word,
)

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.statements import PartitionByClause

__all__ = ["MySQLPartitionAddSuggestionMixin"]


class MySQLPartitionAddSuggestionMixin(MySQLPartitionSuggestionBase):
    """Suggest ADD PARTITION or REORGANIZE PARTITION for a RANGE/LIST table."""

    def suggest_partition_add(
        self, strategy: "PartitionByClause", plan: object
    ) -> PartitionAddSuggestion:
        """Suggest ADD PARTITION above the maximum, or REORGANIZE inside a range."""
        requested = ("table", "definitions")
        table = self._suggestion_table(plan)
        if table is None:
            reason = "no target table was named in the plan"
            return PartitionAddSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    requested,
                    (),
                    {
                        "table": reason,
                        "definitions": (
                            "definitions were not evaluated because the target table is missing"
                        ),
                    },
                ),
            )
        word = _word(strategy)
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
                    requested, ("table",), {"definitions": reason}
                ),
            )

        partition = _get(plan, "partition")
        into = self._suggestion_definitions(plan, "into")
        if partition is not None and into:
            if not self.supports_reorganize_partition():
                reason = "this server does not support REORGANIZE PARTITION"
                return PartitionAddSuggestion(
                    False,
                    reason=reason,
                    property_reports=partition_property_reports(
                        requested, ("table",), {"definitions": reason}
                    ),
                )
            reorganize = MySQLReorganizePartitionExpression(self, table, str(partition), into)
            return PartitionAddSuggestion(
                (reorganize,),
                property_reports=partition_property_reports(requested, requested),
            )

        definitions = self._suggestion_definitions(plan)
        if definitions and self.supports_add_partition():
            return PartitionAddSuggestion(
                (MySQLAddPartitionExpression(self, table, definitions),),
                property_reports=partition_property_reports(requested, requested),
            )
        if not definitions:
            reason = "no partition definitions were supplied"
        else:
            reason = "this server does not support ADD PARTITION"
        return PartitionAddSuggestion(
            False,
            reason=reason,
            property_reports=partition_property_reports(
                requested, ("table",), {"definitions": reason}
            ),
        )
