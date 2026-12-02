# src/rhosocial/activerecord/backend/impl/mysql/mixins/optimizer_hint.py
from typing import TYPE_CHECKING, Tuple

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

if TYPE_CHECKING:
    from rhosocial.activerecord.backend.impl.mysql.expression.query_parts import (
        MySQLOptimizerHintExpression,
    )


class MySQLOptimizerHintMixin:
    """MySQL optimizer hint implementation."""

    #: One capability question, one switch: ``supports_optimizer_hint``.
    __capability_gate__ = True

    def supports_optimizer_hint(self) -> bool:
        return self.version_at_least((5, 7, 0))

    def validate_optimizer_hint_gate(self, expr: "MySQLOptimizerHintExpression") -> bool:
        """One check: optimizer hints are supported. Returns True or raises."""
        if not self.supports_optimizer_hint():
            raise UnsupportedFeatureError(self.name, "optimizer hints")
        return True

    def supports_hypergraph_optimizer(self) -> bool:
        return self.version_at_least((9, 7, 0))

    def format_mysql_optimizer_hint_expression(self, expr: "MySQLOptimizerHintExpression") -> "Tuple[str, tuple]":
        """Format /*+ SET_VAR(...) */ hint clause."""
        self.validate_optimizer_hint_gate(expr)
        parts = []
        for hint in expr.hints:
            parts.append(f"SET_VAR({hint.variable}='{hint.value}')")
        return "/*+ " + " ".join(parts) + " */", ()
