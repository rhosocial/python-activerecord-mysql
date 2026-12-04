# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_build_suggestion.py
"""MySQL's partition build suggestion.

Suggests the inline ``PARTITION BY`` clause for CREATE TABLE as a real chain of
this backend's clause nodes. RANGE/LIST need keys and definitions; HASH/KEY take
a partition count (KEY may have no keys). An unknown strategy or an incomplete
plan answers explicit ``False``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ....expression.bases import BaseExpression
from ....suggestion import PartitionBuildSuggestion
from ....suggestion.definitions import partition_property_reports
from ..expression.query_parts.partition import (
    MySQLPartitionByHash,
    MySQLPartitionByKey,
    MySQLPartitionByList,
    MySQLPartitionByListColumns,
    MySQLPartitionByRange,
    MySQLPartitionByRangeColumns,
)
from ._common import (
    _ALL_STRATEGIES,
    _HASH,
    _LIST,
    _RANGE,
    MySQLPartitionSuggestionBase,
    _get,
    _word,
)

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.statements import PartitionByClause

__all__ = ["MySQLPartitionBuildSuggestionMixin"]

_SUPPORTED_STRATEGIES = (
    "RANGE",
    "RANGE COLUMNS",
    "LIST",
    "LIST COLUMNS",
    "HASH",
    "LINEAR HASH",
    "KEY",
    "LINEAR KEY",
)


class MySQLPartitionBuildSuggestionMixin(MySQLPartitionSuggestionBase):
    """Suggest the inline ``PARTITION BY`` clause for CREATE TABLE."""

    def suggest_partition_build(
        self, strategy: "PartitionByClause", plan: object
    ) -> PartitionBuildSuggestion:
        """Suggest the inline ``PARTITION BY`` clause for CREATE TABLE."""
        word = _word(strategy)
        if word not in _ALL_STRATEGIES:
            reason = f"{word or 'the given'} is not a MySQL partition strategy"
            return PartitionBuildSuggestion(
                False,
                alternatives=_SUPPORTED_STRATEGIES,
                reason=reason,
                property_reports=partition_property_reports(
                    ("strategy",), (), {"strategy": reason}
                ),
            )
        subpartition_by = _get(plan, "subpartition_by")

        if word in _RANGE or word in _LIST:
            keys = self._suggestion_keys(plan)
            definitions = self._suggestion_definitions(plan)
            requested = ("strategy", "keys", "definitions")
            if not keys or not definitions:
                reasons = {}
                honoured = ["strategy"]
                if keys:
                    honoured.append("keys")
                else:
                    reasons["keys"] = "no partitioning keys were supplied"
                if definitions:
                    honoured.append("definitions")
                else:
                    reasons["definitions"] = "no partition definitions were supplied"
                return PartitionBuildSuggestion(
                    False,
                    reason="; ".join(reasons.values()),
                    property_reports=partition_property_reports(requested, honoured, reasons),
                )
            clause_class = {
                "RANGE": MySQLPartitionByRange,
                "RANGE COLUMNS": MySQLPartitionByRangeColumns,
                "LIST": MySQLPartitionByList,
                "LIST COLUMNS": MySQLPartitionByListColumns,
            }[word]
            clause = clause_class(
                self,
                keys,
                partitions=definitions,
                subpartition_by=subpartition_by,
            )
            return PartitionBuildSuggestion(
                (clause,),
                property_reports=partition_property_reports(requested, requested),
            )

        count = _get(plan, "partitions_count")
        requested = ("strategy", "keys", "count")
        if count is not None and (not isinstance(count, int) or count <= 0):
            reason = f"partitions_count must be a positive integer, got {count!r}"
            return PartitionBuildSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    requested,
                    ("strategy",),
                    {
                        "count": reason,
                        "keys": "keys were not evaluated because the count is invalid",
                    },
                ),
            )
        linear = word in {"LINEAR HASH", "LINEAR KEY"}
        if word in _HASH:
            keys = self._suggestion_keys(plan)
            if not keys:
                reason = "HASH needs at least one key column"
                return PartitionBuildSuggestion(
                    False,
                    reason=reason,
                    property_reports=partition_property_reports(
                        requested,
                        ("strategy", "count"),
                        {"keys": reason},
                    ),
                )
            clause: BaseExpression = MySQLPartitionByHash(
                self,
                keys,
                partitions_count=count,
                linear=linear,
            )
        else:
            # KEY / LINEAR KEY -- an empty key list is legal (KEY()).
            clause = MySQLPartitionByKey(
                self,
                self._suggestion_keys(plan),
                partitions_count=count,
                linear=linear,
            )
        return PartitionBuildSuggestion(
            (clause,),
            property_reports=partition_property_reports(requested, requested),
        )
