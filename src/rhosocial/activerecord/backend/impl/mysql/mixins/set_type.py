# src/rhosocial/activerecord/backend/impl/mysql/mixins/set_type.py
from typing import TYPE_CHECKING, List, Tuple

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

if TYPE_CHECKING:
    from ..expression.functions.set_type import (
        MySQLFindInSetExpression,
        MySQLSetContainsExpression,
    )
    from ..expression.value_types.set_type import MySQLSetLiteralExpression


class MySQLSetTypeMixin:
    """MySQL SET type implementation."""

    #: One capability question, one switch: ``supports_set_type``.
    __capability_gate__ = True

    def supports_set_type(self) -> bool:
        return True

    def validate_set_type_gate(self, expr: object) -> bool:
        """One check: the SET type is supported. Returns True or raises."""
        if not self.supports_set_type():
            raise UnsupportedFeatureError(self.name, "the SET type")
        return True

    def format_mysql_set_literal_expression(self, expr: "MySQLSetLiteralExpression") -> Tuple[str, tuple]:
        """Format a :class:`MySQLSetLiteralExpression` node."""
        self.validate_set_type_gate(expr)
        from ..expression.value_types.set_type import MySQLSetLiteralExpression

        if not isinstance(expr, MySQLSetLiteralExpression):
            raise TypeError(
                f"format_mysql_set_literal_expression expects MySQLSetLiteralExpression, got {type(expr).__name__}"
            )

        values = expr.values
        column_values = expr.column_values
        if len(values) > 64:
            raise ValueError("MySQL SET type supports maximum 64 members")

        if column_values is not None:
            invalid_values = [v for v in values if v not in column_values]
            if invalid_values:
                raise ValueError(f"Invalid SET values: {invalid_values}. Allowed values: {column_values}")

        if not values:
            return "'", ()

        sorted_values = sorted(values)
        literal = ",".join(sorted_values)
        sql = f"{self.get_parameter_placeholder()}"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, (literal,)

    def format_mysql_find_in_set_expression(self, expr: "MySQLFindInSetExpression") -> Tuple[str, tuple]:
        """Format a :class:`MySQLFindInSetExpression` node."""
        self.validate_set_type_gate(expr)
        from ..expression.functions.set_type import MySQLFindInSetExpression

        if not isinstance(expr, MySQLFindInSetExpression):
            raise TypeError(
                f"format_mysql_find_in_set_expression expects MySQLFindInSetExpression, got {type(expr).__name__}"
            )

        sql = f"FIND_IN_SET({self.p()}, {self.format_identifier(expr.set_column)}) > 0"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, (expr.value,)

    def format_mysql_set_contains_expression(self, expr: "MySQLSetContainsExpression") -> Tuple[str, tuple]:
        """Format a :class:`MySQLSetContainsExpression` node."""
        self.validate_set_type_gate(expr)
        from ..expression.functions.set_type import MySQLSetContainsExpression

        if not isinstance(expr, MySQLSetContainsExpression):
            raise TypeError(
                f"format_mysql_set_contains_expression expects MySQLSetContainsExpression, got {type(expr).__name__}"
            )

        conditions = []
        params: List[str] = []

        for value in expr.values:
            conditions.append(f"FIND_IN_SET({self.p()}, {self.format_identifier(expr.column)}) > 0")
            params.append(value)

        sql = " AND ".join(conditions)
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, tuple(params)
