# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_scheme_change_suggestion.py
"""MySQL's answer to the partition-scheme-change migration decision point.

Only one transition has a real migration-time chain on this server: dropping
partitioning from an already partitioned table. The existing
``suggest_partition_table_alter`` suggestion turns the old strategy into
``MySQLRemovePartitioningExpression``, rendered by this dialect as ``ALTER TABLE
<t> REMOVE PARTITIONING``; this point delegates to it rather than building DDL.

The other transitions have no such chain. Adding partitioning to an existing
table needs a table rebuild (``suggest_partition_build`` returns a CREATE TABLE
clause, not an ALTER action), and MySQL cannot change one scheme into another
in place -- REORGANIZE PARTITION only redistributes partitions within the
current scheme. Both are answered explicit ``False``; no partition DDL is
invented here.
"""

from __future__ import annotations

from dataclasses import replace

from ....suggestion import PartitionMode, PartitionRequest, PartitionSchemeChangeSuggestion
from ....suggestion.definitions import PartitionFallback
from ._change_projection import partition_strategy
from ._change_refusal import refuse

__all__ = ["MySQLPartitionSchemeChangeSuggestionMixin"]

_REQUESTED = ("table_name", "old_partition_declaration", "new_partition_declaration")

#: The mechanisms a refusal can still point to. The kinds are the vocabulary;
#: the spelling an operator reads stays in ``reason``.
_REBUILD = (PartitionFallback.REBUILD, PartitionFallback.MANUAL_MIGRATION)
_MANUAL = (PartitionFallback.MANUAL_MIGRATION,)


class MySQLPartitionSchemeChangeSuggestionMixin:
    """Reuse the existing REMOVE PARTITIONING chain where it applies."""

    def suggest_partition_scheme_change(
        self, point: PartitionSchemeChangeSuggestion
    ) -> PartitionSchemeChangeSuggestion:
        """Return the remove-partitioning chain, ``False`` or ``None``.

        ``None`` means the old and new projections agree. A partitioned table
        becoming unpartitioned delegates to ``suggest_partition_table_alter``
        with mode ``PartitionMode.REMOVE``. An unreadable old strategy, a table
        gaining partitioning, or a scheme-to-scheme change answers explicit
        ``False``.
        """
        old, new = point.old_partition, point.new_partition
        if old == new:
            return replace(point, operations=None)
        if old is None:
            reason = (
                "adding partitioning to an unpartitioned table needs a table rebuild, "
                "not an ALTER action"
            )
            honoured = ["table_name"]
            reasons = {}
            if point.new_partition_declaration is not None:
                honoured.append("new_partition_declaration")
            else:
                reasons["new_partition_declaration"] = (
                    "only the frozen new-partition projection was supplied"
                )
            reasons["old_partition_declaration"] = "there is no old partitioning to change from"
            return refuse(
                point,
                requested=_REQUESTED,
                honoured=honoured,
                reasons=reasons,
                reason=reason,
                alternatives=_REBUILD,
            )
        strategy = partition_strategy(self, old)
        if strategy is None:
            reason = "the old partitioning cannot be read as a strategy"
            honoured = ["table_name"]
            reasons = {
                "old_partition_declaration": (
                    "the scheme is read from the old partition projection, which "
                    "cannot be rebuilt"
                )
            }
            if point.new_partition_declaration is not None:
                honoured.append("new_partition_declaration")
            else:
                reasons["new_partition_declaration"] = (
                    "only the frozen new-partition projection was supplied"
                )
            return refuse(
                point,
                requested=_REQUESTED,
                honoured=honoured,
                reasons=reasons,
                reason=reason,
                alternatives=_MANUAL,
            )
        if new is not None:
            reason = (
                "MySQL cannot change one partitioning scheme into another in place; "
                "REORGANIZE PARTITION only redistributes partitions within the current "
                "scheme"
            )
            honoured = ["table_name"]
            reasons = {}
            if point.old_partition_declaration is not None:
                honoured.append("old_partition_declaration")
            else:
                reasons["old_partition_declaration"] = (
                    "only the frozen old-partition projection was supplied"
                )
            if point.new_partition_declaration is not None:
                honoured.append("new_partition_declaration")
            else:
                reasons["new_partition_declaration"] = (
                    "only the frozen new-partition projection was supplied"
                )
            return refuse(
                point,
                requested=_REQUESTED,
                honoured=honoured,
                reasons=reasons,
                reason=reason,
                alternatives=_REBUILD,
            )
        answer = self.suggest_partition_table_alter(
            PartitionRequest.for_table_alter(
                strategy,
                table=point.table_name,
                mode=PartitionMode.REMOVE,
            )
        )
        return replace(point, operations=answer.operations)