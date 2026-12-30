# src/rhosocial/activerecord/backend/impl/mysql/transaction.py
"""MySQL synchronous transaction manager implementation.

This module provides MySQL-specific transaction management that handles
MySQL's requirement for SET TRANSACTION before START TRANSACTION.
"""

import logging
from typing import TYPE_CHECKING, Optional

from rhosocial.activerecord.backend.errors import TransactionError
from rhosocial.activerecord.backend.transaction import (
    TransactionManager,
)

from .mixins import MySQLTransactionMixin

if TYPE_CHECKING:
    from .backend import MySQLBackend


class MySQLTransactionManager(MySQLTransactionMixin, TransactionManager):
    """MySQL synchronous transaction manager implementation.

    MySQL requires SET TRANSACTION ISOLATION LEVEL to be executed before
    START TRANSACTION when a specific isolation level is needed. This class
    overrides _do_begin() to handle this sequencing.

    The format_begin_transaction_statement() in MySQLDialect returns only "START TRANSACTION",
    while this class handles the SET TRANSACTION step separately.

    Non-I/O methods (isolation_level) are inherited from MySQLTransactionMixin.
    The SET TRANSACTION step is expressed as a ``SetTransactionStatement``
    node, so its SQL comes from the dialect's own formatter.
    """

    def __init__(
        self,
        backend: "MySQLBackend",
        logger: Optional[logging.Logger] = None,
    ) -> None:
        """Initialize MySQL transaction manager.

        Args:
            backend: MySQLBackend instance.
            logger: Optional logger instance.
        """
        super().__init__(backend, logger)
        # Note: _isolation_level defaults to None (use database default).
        # MySQL's default isolation level is REPEATABLE READ, but we only
        # send SET TRANSACTION when user explicitly specifies a level.

    def _do_begin(self) -> None:
        """Begin a new transaction with MySQL-specific sequencing.

        MySQL requires:
        1. SET TRANSACTION ISOLATION LEVEL (if needed, before START)
        2. START TRANSACTION [READ ONLY]

        Each statement is executed separately via backend.execute().
        """
        # Step 1: Set isolation level if needed
        if self._isolation_level is not None:
            from rhosocial.activerecord.backend.expression.statements.transaction import (
                SetTransactionStatement,
            )

            sql, params = SetTransactionStatement(
                self._backend.dialect, isolation_level=self._isolation_level
            ).to_sql()
            self._backend.execute(sql, params)

        # Step 2: Execute START TRANSACTION
        sql, params = self._build_begin_sql()
        self._backend.execute(sql, params)

    def _do_commit(self) -> None:
        """Commit the transaction on the connection it began on.

        Going through ``backend.execute()`` would let its connection pre-ping
        replace a dead session and commit on a fresh autocommit connection,
        reporting success for work the server has already rolled back.
        """
        connection = self._backend._connection
        if connection is None:
            raise TransactionError("cannot commit: the backend has no connection")
        self.log(logging.DEBUG, "Executing: COMMIT")
        cursor = connection.cursor()
        try:
            cursor.execute("COMMIT")
        finally:
            cursor.close()

    def _do_rollback(self) -> None:
        """Roll back the transaction on the connection it began on.

        Same reasoning as ``_do_commit``: never let the pre-ping swap the
        session under a transaction that is being ended.
        """
        connection = self._backend._connection
        if connection is None:
            raise TransactionError("cannot roll back: the backend has no connection")
        self.log(logging.DEBUG, "Executing: ROLLBACK")
        cursor = connection.cursor()
        try:
            cursor.execute("ROLLBACK")
        finally:
            cursor.close()
