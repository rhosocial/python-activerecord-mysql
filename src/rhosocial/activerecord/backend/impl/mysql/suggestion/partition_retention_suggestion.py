# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_retention_suggestion.py
"""MySQL's partition retention suggestion.

Suggests a DROP PARTITION chain for RANGE partitions whose upper bound is at or
below the plan's inclusive ``cutoff``. The newest partition is always kept,
because MySQL refuses to drop the last partition of a table. Tri-state: a real
chain, ``False`` when the strategy/plan cannot be answered, or ``None`` when
nothing needs dropping.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, List

from ....suggestion import PartitionRetentionSuggestion
from ....suggestion.definitions import partition_property_reports
from ..expression.query_parts.partition import MySQLDropPartitionExpression
from ._common import (
    _MAXVALUE,
    _RANGE,
    MySQLPartitionSuggestionBase,
    _comparable,
    _compare,
    _get,
    _upper_bound_value,
    _word,
)

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.statements import PartitionByClause

__all__ = ["MySQLPartitionRetentionSuggestionMixin"]


class MySQLPartitionRetentionSuggestionMixin(MySQLPartitionSuggestionBase):
    """Suggest DROP PARTITION for RANGE partitions older than a cutoff."""

    def suggest_partition_retention(
        self, strategy: "PartitionByClause", plan: object
    ) -> PartitionRetentionSuggestion:
        """Suggest a DROP PARTITION chain for RANGE partitions older than the cutoff."""
        requested = ("strategy", "cutoff", "definitions", "table")
        table = self._suggestion_table(plan)
        word = _word(strategy)
        if table is None or word not in _RANGE:
            reasons = {}
            honoured = []
            if word in _RANGE:
                honoured.append("strategy")
            else:
                reasons["strategy"] = f"retention applies to RANGE partitions only, not {word}"
            if table is None:
                reasons["table"] = "no target table was named in the plan"
            else:
                honoured.append("table")
            reasons["cutoff"] = "cutoff was not evaluated because the plan cannot be answered"
            reasons["definitions"] = (
                "definitions were not evaluated because the plan cannot be answered"
            )
            return PartitionRetentionSuggestion(
                False,
                reason="; ".join(reasons.values()),
                property_reports=partition_property_reports(requested, honoured, reasons),
            )
        definitions = self._suggestion_definitions(plan)
        cutoff = _get(plan, "cutoff")
        if not definitions or cutoff is None:
            reasons = {}
            honoured = ["strategy", "table"]
            if cutoff is None:
                reasons["cutoff"] = "no cutoff was supplied"
            else:
                honoured.append("cutoff")
            if not definitions:
                reasons["definitions"] = "no partition definitions were supplied"
            else:
                honoured.append("definitions")
            return PartitionRetentionSuggestion(
                False,
                reason="; ".join(reasons.values()),
                property_reports=partition_property_reports(requested, honoured, reasons),
            )
        if not self.supports_drop_partition():
            # Every requested property is valid; only the server capability is missing.
            return PartitionRetentionSuggestion(
                False,
                reason="this server does not support DROP PARTITION",
                property_reports=partition_property_reports(requested, requested),
            )

        try:
            threshold = _comparable(cutoff)
            candidates: List[str] = []
            for definition in definitions:
                if definition.less_than is None:
                    reason = f"partition {definition.name!r} has no upper bound to compare"
                    return PartitionRetentionSuggestion(
                        False,
                        reason=reason,
                        property_reports=partition_property_reports(
                            requested,
                            ("strategy", "cutoff", "table"),
                            {"definitions": reason},
                        ),
                    )
                bound = _upper_bound_value(definition)
                if bound is _MAXVALUE:
                    continue
                if _compare(_comparable(bound), threshold) <= 0:
                    candidates.append(definition.name)
        except (TypeError, ValueError) as error:
            reason = f"cutoff {cutoff!r} cannot be compared with the partition bounds: {error}"
            return PartitionRetentionSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    requested,
                    ("strategy", "definitions", "table"),
                    {"cutoff": reason},
                ),
            )

        if not candidates:
            return PartitionRetentionSuggestion(
                None,
                property_reports=partition_property_reports(requested, requested),
            )
        if len(candidates) == len(definitions):
            # MySQL refuses to drop the last partition of a table.
            candidates = candidates[:-1]
            if not candidates:
                return PartitionRetentionSuggestion(
                    None,
                    property_reports=partition_property_reports(requested, requested),
                )
        drop = MySQLDropPartitionExpression(self, table, candidates)
        return PartitionRetentionSuggestion(
            (drop,),
            property_reports=partition_property_reports(requested, requested),
        )
