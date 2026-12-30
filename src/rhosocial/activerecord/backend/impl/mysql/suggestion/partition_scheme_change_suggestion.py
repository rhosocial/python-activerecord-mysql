# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_scheme_change_suggestion.py
"""MySQL's answer to the partition-scheme-change migration decision point.

Only one transition has a real migration-time chain on this server: dropping
partitioning from an already partitioned table. The existing
``remove_partitioning`` maintenance operation turns the old strategy into
``MySQLRemovePartitioningExpression``, formatted by this dialect as ``ALTER TABLE
<t> REMOVE PARTITIONING``; this request delegates to it rather than constructing DDL.

The other transitions have no such chain. Adding partitioning to an existing
table needs a table rebuild (``partition_build`` returns a CREATE TABLE clause, not an
ALTER action), and MySQL cannot change one scheme into another in place --
REORGANIZE PARTITION only redistributes partitions within the current scheme.
Both are answered with an explicit refusal; no partition DDL is invented here.

A delegated refusal is propagated: its alternatives are translated into the
change-point fallback vocabulary and its report reasons are carried into this
answer's reason, never folded into a silent ``absent``.
"""

from __future__ import annotations

from ....suggestion import (
    PartitionOperation,
    PartitionRemovePartitioningRequest,
)
from ....suggestion.definitions.change_plan import (
    ChangePointFallback,
    ChangePointProperty,
    PartitionSchemeChangeRequest,
    PartitionSchemeChangeSuggestion,
)
from ....suggestion.definitions.state import SuggestionAnswerStatus
from ._change_projection import partition_strategy
from ._change_refusal import absent, refuse, valued

__all__ = ["MySQLPartitionSchemeChangeSuggestionMixin"]

#: The mechanisms a refusal can still point to. The kinds are the vocabulary;
#: the spelling an operator reads stays in ``reason``.
_REBUILD = (ChangePointFallback.REBUILD, ChangePointFallback.MIGRATION)
_MANUAL = (ChangePointFallback.MIGRATION,)

#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_PARTITION_SCHEME_CHANGE_REQUEST = PartitionSchemeChangeRequest()


def _fallbacks(operations) -> tuple:
    """Translate a partition operation's alternatives into change-point ones."""
    mapped = []
    for operation in operations:
        fallback = (
            ChangePointFallback.REBUILD
            if operation is PartitionOperation.BUILD
            else ChangePointFallback.OTHER_CLAUSE
        )
        if fallback not in mapped:
            mapped.append(fallback)
    if ChangePointFallback.MIGRATION not in mapped:
        mapped.append(ChangePointFallback.MIGRATION)
    return tuple(mapped)


def _refusal_reason(answer) -> str:
    """Read a delegated refusal's explanations back into one sentence."""
    words = [report.reason for report in answer.property_reports if report.reason]
    if words:
        return "REMOVE PARTITIONING cannot be applied: " + "; ".join(words)
    return "REMOVE PARTITIONING cannot be applied to this table"


class MySQLPartitionSchemeChangeSuggestionMixin:
    """Reuse the existing REMOVE PARTITIONING chain where it applies."""

    def suggest_partition_scheme_change(
        self,
        request: PartitionSchemeChangeRequest = _DEFAULT_PARTITION_SCHEME_CHANGE_REQUEST,
    ) -> PartitionSchemeChangeSuggestion:
        """Return the remove-partitioning chain, a refusal or an absent answer.

        ``absent`` means the old and new projections agree. A partitioned table
        becoming unpartitioned delegates to the ``remove_partitioning``
        operation's own protocol. An unreadable old strategy, a table gaining
        partitioning, or a scheme-to-scheme change is refused.
        """
        old, new = request.old_partition, request.new_partition
        if old == new:
            return absent(
                PartitionSchemeChangeSuggestion,
                request,
                honoured=(
                    ChangePointProperty.TABLE_NAME,
                    ChangePointProperty.OLD_PARTITION,
                    ChangePointProperty.NEW_PARTITION,
                ),
                reason="the old and new partition schemes agree",
            )
        if old is None:
            honoured = [ChangePointProperty.TABLE_NAME]
            reasons = {
                ChangePointProperty.OLD_PARTITION: (
                    "there is no old partitioning to change from"
                )
            }
            if request.new_partition_declaration is not None:
                honoured.append(ChangePointProperty.NEW_PARTITION_DECLARATION)
            else:
                reasons[ChangePointProperty.NEW_PARTITION_DECLARATION] = (
                    "only the frozen new-partition projection was supplied"
                )
            return refuse(
                PartitionSchemeChangeSuggestion,
                request,
                honoured=honoured,
                reasons=reasons,
                reason=(
                    "adding partitioning to an unpartitioned table needs a table "
                    "rebuild, not an ALTER action"
                ),
                alternatives=_REBUILD,
            )
        strategy = partition_strategy(self, old)
        if strategy is None:
            honoured = [ChangePointProperty.TABLE_NAME]
            reasons = {
                ChangePointProperty.OLD_PARTITION_DECLARATION: (
                    "the scheme is read from the old partition projection, which "
                    "cannot be rebuilt"
                )
            }
            if request.new_partition_declaration is not None:
                honoured.append(ChangePointProperty.NEW_PARTITION_DECLARATION)
            else:
                reasons[ChangePointProperty.NEW_PARTITION_DECLARATION] = (
                    "only the frozen new-partition projection was supplied"
                )
            return refuse(
                PartitionSchemeChangeSuggestion,
                request,
                honoured=honoured,
                reasons=reasons,
                reason="the old partitioning cannot be read as a strategy",
                alternatives=_MANUAL,
            )
        if new is not None:
            honoured = [ChangePointProperty.TABLE_NAME]
            reasons = {}
            if request.old_partition_declaration is not None:
                honoured.append(ChangePointProperty.OLD_PARTITION_DECLARATION)
            else:
                reasons[ChangePointProperty.OLD_PARTITION_DECLARATION] = (
                    "only the frozen old-partition projection was supplied"
                )
            if request.new_partition_declaration is not None:
                honoured.append(ChangePointProperty.NEW_PARTITION_DECLARATION)
            else:
                reasons[ChangePointProperty.NEW_PARTITION_DECLARATION] = (
                    "only the frozen new-partition projection was supplied"
                )
            return refuse(
                PartitionSchemeChangeSuggestion,
                request,
                honoured=honoured,
                reasons=reasons,
                reason=(
                    "MySQL cannot change one partitioning scheme into another in place; "
                    "REORGANIZE PARTITION only redistributes partitions within the "
                    "current scheme"
                ),
                alternatives=_REBUILD,
            )
        answer = self.suggest_partition_remove_partitioning(
            PartitionRemovePartitioningRequest(
                strategy=strategy, table=request.table_name
            )
        )
        if answer.is_actionable:
            return valued(
                PartitionSchemeChangeSuggestion,
                request,
                answer.operations,
                honoured=(
                    ChangePointProperty.TABLE_NAME,
                    ChangePointProperty.OLD_PARTITION,
                    ChangePointProperty.NEW_PARTITION,
                ),
            )
        if answer.status is SuggestionAnswerStatus.REFUSED:
            return refuse(
                PartitionSchemeChangeSuggestion,
                request,
                honoured=(ChangePointProperty.TABLE_NAME,),
                reasons={
                    ChangePointProperty.OLD_PARTITION: _refusal_reason(answer),
                },
                reason=_refusal_reason(answer),
                alternatives=_fallbacks(answer.alternatives),
            )
        return absent(
            PartitionSchemeChangeSuggestion,
            request,
            honoured=(ChangePointProperty.TABLE_NAME,),
            reason=_refusal_reason(answer)
            if answer.property_reports
            else "REMOVE PARTITIONING has no action for this table",
        )
