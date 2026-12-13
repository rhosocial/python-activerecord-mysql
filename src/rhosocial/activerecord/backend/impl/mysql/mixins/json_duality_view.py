# src/rhosocial/activerecord/backend/impl/mysql/mixins/json_duality_view.py
from typing import TYPE_CHECKING, Tuple

if TYPE_CHECKING:
    from rhosocial.activerecord.backend.impl.mysql.expression.statements import (
        MySQLCreateJsonDualityViewStatement,
        MySQLDropJsonDualityViewStatement,
        DualityNestedMapping,
        DualityObjectSpec,
    )


class MySQLJsonDualityViewMixin:
    """MySQL JSON Duality View implementation (MySQL 9.7+)."""

    #: Two independent members: whether duality views exist at all, and whether
    #: they are DML-writable; neither probe is a gate over the whole group.
    __capability_gate__ = False

    def supports_json_duality_view(self) -> bool:
        return self.version_at_least((9, 7, 0))

    def supports_json_duality_view_dml(self) -> bool:
        return self.version_at_least((9, 7, 0))

    def format_create_json_duality_view_statement(
        self, expr: "MySQLCreateJsonDualityViewStatement"
    ) -> Tuple[str, tuple]:
        """Format CREATE JSON RELATIONAL DUALITY VIEW statement."""
        parts = []
        if expr.replace:
            parts.append("CREATE OR REPLACE JSON RELATIONAL DUALITY VIEW")
        else:
            parts.append("CREATE JSON RELATIONAL DUALITY VIEW")
        parts.append(f"`{expr.view_name}`")
        parts.append("AS")

        select_clause = self.format_mysql_duality_object_select_expression(expr.root_spec)
        parts.append(select_clause)

        return " ".join(parts), ()

    def format_drop_json_duality_view_statement(self, expr: "MySQLDropJsonDualityViewStatement") -> Tuple[str, tuple]:
        """Format DROP VIEW for a JSON Duality View."""
        if expr.if_exists:
            return f"DROP VIEW IF EXISTS `{expr.view_name}`", ()
        return f"DROP VIEW `{expr.view_name}`", ()

    def format_mysql_duality_object_select_expression(self, expr: "DualityObjectSpec") -> str:
        """Format the SELECT JSON_DUALITY_OBJECT(...) FROM table clause."""
        obj_body = self.format_mysql_duality_object_body_expression(expr)
        table_ref = f"`{expr.from_table}`"
        if expr.from_alias:
            table_ref += f" `{expr.from_alias}`"
        return f"SELECT {obj_body} FROM {table_ref}"

    def format_mysql_duality_object_body_expression(self, expr: "DualityObjectSpec") -> str:
        """Format JSON_DUALITY_OBJECT( WITH(...) 'key': col, ... )."""
        inner_parts = []

        if expr.tags:
            tag_names = ",".join(t.value for t in expr.tags)
            inner_parts.append(f"WITH({tag_names})")

        for col in expr.columns:
            inner_parts.append(f"'{col.json_key}': {col.column_expr}")

        for nested in expr.nested:
            nested_subquery = self.format_mysql_nested_duality_expression(nested)
            inner_parts.append(f"'{nested.json_key}': ({nested_subquery})")

        if expr.tags:
            with_part = inner_parts[0]
            field_parts = inner_parts[1:]
            fields_str = ", ".join(field_parts)
            return f"JSON_DUALITY_OBJECT({with_part} {fields_str})"
        else:
            fields_str = ", ".join(inner_parts)
            return f"JSON_DUALITY_OBJECT({fields_str})"

    def format_mysql_nested_duality_expression(self, expr: "DualityNestedMapping") -> str:
        """Format a nested JSON_ARRAYAGG(JSON_DUALITY_OBJECT(...)) subquery."""
        sub_spec = expr.subquery
        obj_body = self.format_mysql_duality_object_body_expression(sub_spec)
        table_ref = f"`{sub_spec.from_table}`"
        if sub_spec.from_alias:
            table_ref += f" `{sub_spec.from_alias}`"
        sql = f"SELECT JSON_ARRAYAGG({obj_body}) FROM {table_ref}"
        if sub_spec.join_condition:
            sql += f" WHERE {sub_spec.join_condition}"
        return sql
