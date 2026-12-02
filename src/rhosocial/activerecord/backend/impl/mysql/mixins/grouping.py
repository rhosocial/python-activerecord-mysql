# src/rhosocial/activerecord/backend/impl/mysql/mixins/grouping.py
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError


class MySQLGroupingMixin:
    """MySQL advanced grouping support (ROLLUP)."""

    #: One capability question -- rolling up a grouping -- answered by
    #: ``supports_rollup``; the address follows the switch's stem.
    __capability_gate__ = True
    __capability_group__ = "rollup"

    def supports_rollup(self) -> bool:
        """ROLLUP is supported using WITH ROLLUP syntax since early MySQL versions."""
        return True  # Supported since MySQL 4.0.0

    def validate_rollup_gate(self, expr: object) -> bool:
        """One check: ROLLUP is supported. Returns True or raises."""
        if not self.supports_rollup():
            raise UnsupportedFeatureError(self.name, "ROLLUP")
        return True
