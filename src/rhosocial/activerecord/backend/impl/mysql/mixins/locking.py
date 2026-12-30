# src/rhosocial/activerecord/backend/impl/mysql/mixins/locking.py
from typing import TYPE_CHECKING, Tuple

if TYPE_CHECKING:
    from rhosocial.activerecord.backend.expression.query_parts.query_parts import (
        ForUpdateClause,
    )


class MySQLLockingMixin:
    """MySQL row-level locking mixin."""

    #: FOR SHARE, NOWAIT and SKIP LOCKED are independent locking options,
    #: each answered by its own probe.
    __capability_gate__ = False

    def supports_for_share(self) -> bool:
        return self.version_at_least((8, 0, 0))

    def supports_for_update_nowait(self) -> bool:
        return self.version_at_least((8, 0, 0))

    def supports_for_update_skip_locked(self) -> bool:
        return self.version_at_least((8, 0, 0))

    def format_for_update_clause(self, expr: "ForUpdateClause") -> Tuple[str, tuple]:
        """Format MySQL-specific FOR UPDATE / FOR SHARE clause.

        The node normalises ``strength`` to a :class:`LockStrength` member,
        so the clause text is written from the member's ``phrase``: the wire
        value stays the language-neutral strength word (``update`` / ``share``)
        and the SQL spelling (``FOR UPDATE`` / ``FOR SHARE``) belongs to the
        dialect, not to the artifact.
        """
        from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
        from rhosocial.activerecord.backend.expression import LockStrength

        all_params = []

        strength = expr.strength

        if strength == LockStrength.SHARE:
            if not self.supports_for_share():
                raise UnsupportedFeatureError(self.name, "FOR SHARE (requires MySQL 8.0+)")
        elif strength != LockStrength.UPDATE:
            raise UnsupportedFeatureError(
                self.name, f"{strength.value} (unsupported lock strength)"
            )

        sql_parts = [strength.phrase]

        if expr.of_columns:
            # MySQL's ``OF`` names tables (``OF t1, t2``), while the framework
            # API passes a column list. Formatting that list yields a statement
            # the server rejects, so refuse the request instead.
            raise UnsupportedFeatureError(
                self.name,
                f"{strength.phrase} OF",
                "MySQL's OF takes table names, not the column list this API passes.",
            )

        if expr.nowait:
            if not self.supports_for_update_nowait():
                raise UnsupportedFeatureError(self.name, "NOWAIT (requires MySQL 8.0+)")
            sql_parts.append("NOWAIT")
        elif expr.skip_locked:
            if not self.supports_for_update_skip_locked():
                raise UnsupportedFeatureError(self.name, "SKIP LOCKED (requires MySQL 8.0+)")
            sql_parts.append("SKIP LOCKED")

        return " ".join(sql_parts), tuple(all_params)
