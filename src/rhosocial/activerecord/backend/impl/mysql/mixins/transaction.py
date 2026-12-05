# src/rhosocial/activerecord/backend/impl/mysql/mixins/transaction.py
import logging
from typing import TYPE_CHECKING, Dict, Optional, Tuple

from rhosocial.activerecord.backend.transaction import IsolationLevel

if TYPE_CHECKING:
    from rhosocial.activerecord.backend.expression.statements import (
        BeginTransactionStatement,
        SetTransactionStatement,
    )


class MySQLTransactionMixin:
    """MySQL transaction common functionality."""

    #: BEGIN options, isolation level placement, READ ONLY, savepoints and
    #: deferrable/wait semantics are independent members, each with its own
    #: probe.
    __capability_gate__ = False

    _ISOLATION_LEVELS: Dict[IsolationLevel, str] = {
        IsolationLevel.READ_UNCOMMITTED: "READ UNCOMMITTED",
        IsolationLevel.READ_COMMITTED: "READ COMMITTED",
        IsolationLevel.REPEATABLE_READ: "REPEATABLE READ",
        IsolationLevel.SERIALIZABLE: "SERIALIZABLE",
    }

    @property
    def isolation_level(self) -> Optional[IsolationLevel]:
        """Get current transaction isolation level."""
        return self._isolation_level

    @isolation_level.setter
    def isolation_level(self, level: Optional[IsolationLevel]):
        """Set transaction isolation level."""
        from rhosocial.activerecord.backend.transaction import (
            IsolationLevelError,
            UnsupportedIsolationLevelError,
        )

        self.log(logging.DEBUG, f"Setting isolation level to {level}")
        if self.is_active:
            self.log(logging.DEBUG, "Cannot change isolation level during active transaction")
            raise IsolationLevelError("Cannot change isolation level during active transaction")

        if level is not None and level not in self._ISOLATION_LEVELS:
            self.log(logging.DEBUG, f"Unsupported isolation level: {level}")
            backend_name = getattr(getattr(self, "dialect", None), "name", None) or getattr(
                self, "name", type(self).__name__
            )
            raise UnsupportedIsolationLevelError(
                getattr(level, "name", str(level)),
                backend_name,
            )

        self._isolation_level = level
        self.log(logging.DEBUG, f"Isolation level set to {level}")

    def _build_set_isolation_sql(self, level: IsolationLevel) -> Tuple[str, tuple]:
        """Build SET TRANSACTION ISOLATION LEVEL SQL statement."""
        from rhosocial.activerecord.backend.transaction import IsolationLevelError

        level_str = self._ISOLATION_LEVELS.get(level)
        if not level_str:
            raise IsolationLevelError(f"Unsupported isolation level: {level}")
        return f"SET TRANSACTION ISOLATION LEVEL {level_str}", ()

    # --- Dialect-level transaction capability checks ---

    def supports_transaction_mode(self) -> bool:
        """MySQL supports READ ONLY transactions (5.6.5+)."""
        return self.version_at_least((5, 6, 5))

    def supported_isolation_levels(self) -> Tuple[IsolationLevel, ...]:
        """The isolation levels the server accepts in ``SET TRANSACTION``.

        All four SQL levels are accepted at every version measured (5.6.51,
        5.7.44, 8.0.46, 9.7.4), so no version gate is needed. ``SNAPSHOT`` is
        not a MySQL spelling: ``SET TRANSACTION ISOLATION LEVEL SNAPSHOT`` is
        rejected as a syntax error (1064/42000) on all four, so it is not
        claimed.
        """
        return tuple(self._ISOLATION_LEVELS)

    def supports_isolation_level_in_begin(self) -> bool:
        """MySQL does not support isolation level in START TRANSACTION."""
        return False

    def supports_read_only_transaction(self) -> bool:
        """MySQL supports READ ONLY transactions (5.6.5+)."""
        return self.version_at_least((5, 6, 5))

    def supports_deferrable_transaction(self) -> bool:
        """MySQL does not support DEFERRABLE mode."""
        return False

    def supports_transaction_wait(self) -> bool:
        """Whether ``WAIT`` / ``NO WAIT`` can be spelled on a transaction.

        MySQL has no lock-wait clause on ``START TRANSACTION`` or ``SET
        TRANSACTION`` at any version measured (5.6.51, 5.7.44, 8.0.46, 8.4.11,
        9.2.0, 9.4.0, 26.7.0): ``START TRANSACTION WAIT`` / ``NO WAIT`` are
        syntax errors everywhere, and ``SET TRANSACTION WAIT`` fails as an
        unknown system variable on 5.6 and as a syntax error on 5.7+. Both
        transaction formatters refuse a requested spelling by name rather than
        dropping it.
        """
        return False

    def _refuse_deferrable_transaction(self, statement: str, deferrable: bool) -> None:
        """Refuse a ``[NOT] DEFERRABLE`` transaction request by name.

        MySQL has no DEFERRABLE transaction mode, so an explicit spelling is
        refused rather than silently dropped (a drop would render the same
        statement as "unspecified").
        """
        from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

        spelling = "DEFERRABLE" if deferrable else "NOT DEFERRABLE"
        raise UnsupportedFeatureError(
            self.name,
            f"{statement} {spelling}",
            f"MySQL does not support {spelling} transactions.",
        )

    def _refuse_wait_transaction(self, statement: str, wait: bool) -> None:
        """Refuse a ``WAIT`` / ``NO WAIT`` transaction request by name.

        MySQL has no lock-wait clause, so an explicit spelling is refused
        rather than silently dropped (a drop would render the same statement
        as "unspecified").
        """
        from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

        spelling = "WAIT" if wait else "NO WAIT"
        raise UnsupportedFeatureError(
            self.name,
            f"{statement} {spelling}",
            f"MySQL does not support the {spelling} transaction clause.",
        )

    def supports_savepoint(self) -> bool:
        """MySQL supports savepoints."""
        return True

    def format_set_transaction_statement(self, expr: "SetTransactionStatement") -> Tuple[str, tuple]:
        """Format SET TRANSACTION statement for MySQL."""
        from rhosocial.activerecord.backend.transaction import IsolationLevel, TransactionMode

        params = expr.get_params()
        if params.get("deferrable") or params.get("not_deferrable"):
            self._refuse_deferrable_transaction(
                "SET TRANSACTION", bool(params.get("deferrable"))
            )
        if params.get("wait") or params.get("no_wait"):
            self._refuse_wait_transaction(
                "SET TRANSACTION", bool(params.get("wait"))
            )
        parts = []

        isolation_level = params.get("isolation_level")
        if isolation_level is not None:
            level_names = {
                IsolationLevel.READ_UNCOMMITTED: "READ UNCOMMITTED",
                IsolationLevel.READ_COMMITTED: "READ COMMITTED",
                IsolationLevel.REPEATABLE_READ: "REPEATABLE READ",
                IsolationLevel.SERIALIZABLE: "SERIALIZABLE",
            }
            level_name = level_names.get(isolation_level)
            if level_name:
                parts.append(f"ISOLATION LEVEL {level_name}")

        mode = params.get("mode")
        if mode is not None:
            if mode == TransactionMode.READ_ONLY:
                parts.append("READ ONLY")
            elif mode == TransactionMode.READ_WRITE:
                parts.append("READ WRITE")

        if not parts:
            return "SET TRANSACTION", ()

        return f"SET TRANSACTION {' '.join(parts)}", ()

    def format_begin_transaction_statement(self, expr: "BeginTransactionStatement") -> Tuple[str, tuple]:
        """Format START TRANSACTION statement for MySQL."""
        from rhosocial.activerecord.backend.transaction import TransactionMode

        params = expr.get_params()
        if params.get("deferrable") or params.get("not_deferrable"):
            self._refuse_deferrable_transaction(
                "START TRANSACTION", bool(params.get("deferrable"))
            )
        if params.get("wait") or params.get("no_wait"):
            self._refuse_wait_transaction(
                "START TRANSACTION", bool(params.get("wait"))
            )

        mode = params.get("mode")
        if mode == TransactionMode.READ_ONLY:
            if self.supports_read_only_transaction():
                return "START TRANSACTION READ ONLY", ()
            else:
                from rhosocial.activerecord.backend.errors import UnsupportedTransactionModeError

                raise UnsupportedTransactionModeError(
                    feature="READ ONLY transactions",
                    backend="MySQL",
                    message="READ ONLY transactions require MySQL 5.6.5 or later.",
                )
        else:
            return "START TRANSACTION", ()
