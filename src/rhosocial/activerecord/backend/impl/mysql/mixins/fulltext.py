# src/rhosocial/activerecord/backend/impl/mysql/mixins/fulltext.py
from typing import TYPE_CHECKING, Tuple

if TYPE_CHECKING:
    from ..expression.statements.fulltext import (
        MySQLFulltextIndexOptionsExpression,
        MySQLMatchAgainstExpression,
    )


class MySQLFullTextSearchMixin:
    """MySQL full-text search mixin."""

    #: Indexing and searching are separate questions, each with its own probe.
    __capability_kind__ = "container"

    def supports_fulltext_index(self) -> bool:
        """Whether FULLTEXT index is supported (MySQL 5.6+ InnoDB)."""
        return self.version_at_least((5, 6, 0))

    def supports_fulltext_search(self) -> bool:
        """Whether full-text search (MATCH ... AGAINST) is supported.

        MySQL exposes FULLTEXT indexes and ``MATCH ... AGAINST`` together,
        so this delegates to :meth:`supports_fulltext_index`. Override in
        subclasses only if a future MySQL-flavoured backend decouples the
        two.
        """
        return self.supports_fulltext_index()

    def supports_fulltext_parser(self) -> bool:
        return self.version_at_least((5, 1, 0))

    def supports_fulltext_query_expansion(self) -> bool:
        return True

    def format_mysql_fulltext_index_options_expression(
        self, expr: "MySQLFulltextIndexOptionsExpression"
    ) -> Tuple[str, tuple]:
        """Format a :class:`MySQLFulltextIndexOptionsExpression` node."""
        from ..expression.statements.fulltext import MySQLFulltextIndexOptionsExpression

        if not isinstance(expr, MySQLFulltextIndexOptionsExpression):
            raise TypeError(
                f"format_mysql_fulltext_index_options_expression expects MySQLFulltextIndexOptionsExpression, "
                f"got {type(expr).__name__}"
            )

        col_parts = [self.format_identifier(c) for c in expr.columns]
        sql = f"FULLTEXT {self.format_identifier(expr.index_name)} ({', '.join(col_parts)})"
        if expr.parser_name:
            sql += f" WITH PARSER {self.format_identifier(expr.parser_name)}"
        return sql, ()

    def format_mysql_match_against_expression(self, expr: "MySQLMatchAgainstExpression") -> Tuple[str, tuple]:
        """Format a :class:`MySQLMatchAgainstExpression` node."""
        cols_sql = ", ".join(self.format_identifier(c) for c in expr.columns)

        placeholder = self.get_parameter_placeholder()
        search_sql = placeholder
        search_params = (expr.search_string,)

        mode = expr.mode
        if mode:
            mode_upper = mode.upper()
            if mode_upper == "NATURAL_LANGUAGE":
                mode_str = "IN NATURAL LANGUAGE MODE"
            elif mode_upper == "BOOLEAN":
                mode_str = "IN BOOLEAN MODE"
            elif mode_upper == "QUERY_EXPANSION":
                mode_str = "IN NATURAL LANGUAGE MODE WITH QUERY EXPANSION"
            else:
                mode_str = ""
        else:
            mode_str = "IN NATURAL LANGUAGE MODE"

        sql = f"MATCH({cols_sql}) AGAINST({search_sql} {mode_str})"
        if expr.alias:
            sql = f"{sql} AS {self.format_identifier(expr.alias)}"
        return sql, search_params
