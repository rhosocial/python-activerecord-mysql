# src/rhosocial/activerecord/backend/impl/mysql/mixins/partition_selection.py
"""MySQL's answers for explicit partition selection.

MySQL accepts ``PARTITION (...)`` after the table reference on SELECT,
INSERT, REPLACE, UPDATE and DELETE, and the named list may hold subpartition
names as well as partition names. There is no ``PARTITION FOR`` form.
"""

from rhosocial.activerecord.backend.dialect.mixins.partition_selection import (
    PartitionSelectionMixin,
)


class MySQLPartitionSelectionMixin(PartitionSelectionMixin):

    #: No group-level master gate: every member answers its own question.
    __capability_gate__ = False
    """MySQL spells the shared ``PARTITION (...)`` clause on every DML/DQL verb."""

    def supports_partition_selection_select(self) -> bool:
        """MySQL accepts ``SELECT ... FROM t PARTITION (...).``"""
        return True

    def supports_partition_selection_insert(self) -> bool:
        """MySQL accepts ``INSERT/REPLACE INTO t PARTITION (...).``"""
        return True

    def supports_partition_selection_update(self) -> bool:
        """MySQL accepts ``UPDATE t PARTITION (...) SET ...``."""
        return True

    def supports_partition_selection_delete(self) -> bool:
        """MySQL accepts ``DELETE FROM t PARTITION (...) WHERE ...``."""
        return True

    def supports_subpartition_selection(self) -> bool:
        """MySQL accepts subpartition names in the partition list."""
        return True
