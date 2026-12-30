# src/rhosocial/activerecord/backend/impl/mysql/mixins/ddl_view.py
from typing import Tuple, TYPE_CHECKING

from rhosocial.activerecord.backend.expression.objects import View

from .object_kind import require_kind

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.expression.statements import (
        CreateViewStatement,
        DropViewStatement,
    )


class MySQLViewMixin:
    """MySQL view support."""

    #: CREATE/DROP VIEW, replacement, TEMPORARY, check option and WITH DATA are
    #: independent questions, so the group aggregates them.
    __capability_kind__ = "container"

    def supports_or_replace_view(self) -> bool:
        """Whether CREATE OR REPLACE VIEW is supported."""
        return True

    def supports_create_or_replace_view(self) -> bool:
        """Whether CREATE OR REPLACE VIEW is supported."""
        return True

    def supports_if_not_exists_view(self) -> bool:
        """MySQL does not support IF NOT EXISTS for views."""
        return False

    def supports_temporary_view(self) -> bool:
        """Whether TEMPORARY views are supported."""
        return True


    def supports_create_view_bind_parameters(self) -> bool:
        """MySQL accepts bind parameters in a view body.

        Measured on 9.7: a view whose definition binds is accepted, because
        MySQL's "parameters" are interpolated client-side and the value is
        baked into the stored definition.
        """
        return True
    def supports_if_exists_view(self) -> bool:
        """Whether DROP VIEW IF EXISTS is supported."""
        return True

    def supports_view_check_option(self) -> bool:
        """Whether WITH CHECK OPTION is supported."""
        return True

    def supports_with_data_clause(self) -> bool:
        """Whether ``WITH [NO] DATA`` exists on CTAS or materialized views.

        MySQL's CTAS grammar is ``CREATE TABLE ... AS SELECT ...`` with no
        population clause: ``WITH DATA`` / ``WITH NO DATA`` after the query are
        syntax errors at every version measured (5.6.51, 5.7.44, 8.0.46,
        8.4.11, 9.2.0, 9.4.0, 26.7.0), and a failed statement leaves no table
        behind. The materialized-view consumers of the shared probe are
        unreachable on MySQL because ``supports_materialized_view()`` answers
        False. The declaration lives here (rather than in ``MySQLTableMixin``)
        because this mixin precedes core's ``ViewMixin`` in the MRO; a
        declaration after it would be shadowed by core's default. Core's CTAS
        formatter consults the resolved probe, so a requested clause is refused
        by name.
        """
        return False

    def format_create_view_statement(self, expr: "CreateViewStatement") -> Tuple[str, tuple]:
        """Format CREATE VIEW statement for MySQL.

        Raises:
            TypeError: ``expr.view`` is not a View. A Table there would be
                formatted through its own formatter and produce ``CREATE VIEW `users```,
                which is a well-formed statement creating a view over something
                the caller never named.
        """
        require_kind(expr.view, View, "CreateViewStatement.view")
        parts = ["CREATE"]

        if expr.temporary:
            parts.append("TEMPORARY")

        if expr.replace and self.supports_create_or_replace_view():
            parts.append("OR REPLACE")

        parts.append("VIEW")
        parts.append(expr.view.to_sql()[0])

        if expr.column_aliases:
            cols = ", ".join(self.format_identifier(c) for c in expr.column_aliases)
            parts.append(f"({cols})")

        query_sql, query_params = expr.query.to_sql()
        if query_params and not self.supports_create_view_bind_parameters():
            self.refuse_ddl_bind_parameters("CREATE VIEW with bound parameters")
        parts.append(f"AS {query_sql}")

        if expr.options and expr.options.check_option:
            if not self.supports_view_check_option():
                from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
                raise UnsupportedFeatureError(
                    self.name, "WITH CHECK OPTION",
                    f"{self.name} does not support WITH CHECK OPTION.",
                )
            check_option = expr.options.check_option.value
            parts.append(f"WITH {check_option} CHECK OPTION")

        return " ".join(parts), query_params

    def format_drop_view_statement(self, expr: "DropViewStatement") -> Tuple[str, tuple]:
        """Format DROP VIEW statement for MySQL.

        The CASCADE / RESTRICT pair is consumed here: MySQL does not provide
        either behavior (``supports_cascade_view`` / ``supports_restrict_view``
        answer False), so a caller who asks for one spelling is refused by name
        rather than silently dropped.

        Raises:
            TypeError: ``expr.view`` is not a View; a Table there would be
                formatted through its own formatter and be dropped by name.
            UnsupportedFeatureError: If the dialect does not accept the
                requested behavior keyword.
        """
        require_kind(expr.view, View, "DropViewStatement.view")
        if expr.cascade and not self.supports_cascade_view():
            from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
            raise UnsupportedFeatureError(
                self.name, "DROP VIEW CASCADE",
                f"{self.name} does not support DROP VIEW CASCADE.",
            )
        if expr.restrict and not self.supports_restrict_view():
            from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
            raise UnsupportedFeatureError(
                self.name, "DROP VIEW RESTRICT",
                f"{self.name} does not support DROP VIEW RESTRICT.",
            )
        parts = ["DROP VIEW"]
        if expr.if_exists:
            parts.append("IF EXISTS")
        parts.append(expr.view.to_sql()[0])
        if expr.cascade:
            parts.append("CASCADE")
        elif expr.restrict:
            parts.append("RESTRICT")
        return " ".join(parts), ()
