# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_attach_suggestion.py
"""MySQL's ``attach`` partition suggestion."""

from __future__ import annotations

from ....suggestion import (
    PartitionAttachRequest,
    PartitionAttachSuggestion,
    PartitionOperation,
    PartitionProperty,
)
from ._common import MySQLPartitionSuggestionBase, _refused

__all__ = ["MySQLPartitionAttachSuggestionMixin"]


class MySQLPartitionAttachSuggestionMixin(MySQLPartitionSuggestionBase):
    """Name add plus exchange as the alternative to native attach."""

    def suggest_partition_attach(
        self, request: PartitionAttachRequest
    ) -> PartitionAttachSuggestion:
        honoured = (PartitionProperty.TABLE,) if self._suggestion_table(request.table) else ()
        return _refused(
            request,
            PartitionAttachSuggestion,
            alternatives=(PartitionOperation.ADD, PartitionOperation.EXCHANGE),
            honoured=honoured,
            reasons={
                PartitionProperty.NAMES: "MySQL has no ATTACH PARTITION statement",
                PartitionProperty.DEFINITIONS: "MySQL has no ATTACH PARTITION statement",
                PartitionProperty.TARGET: "MySQL has no ATTACH PARTITION statement",
            },
        )
