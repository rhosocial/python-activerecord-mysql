# src/rhosocial/activerecord/backend/impl/mysql/async_transaction.py
"""
Asynchronous transaction management for MySQL backend.

This module provides async transaction management capabilities for MySQL.
MySQL requires SET TRANSACTION ISOLATION LEVEL to be executed before
START TRANSACTION as separate statements. This class overrides _do_begin()
to handle this sequencing properly.
"""

import logging
from typing import TYPE_CHECKING, Optional

from rhosocial.activerecord.backend.errors import TransactionError
from rhosocial.activerecord.backend.transaction import (
    AsyncTransactionManager,
)

from .mixins import MySQLTransactionMixin

if TYPE_CHECKING:
    from .backend.async_backend import AsyncMySQLBackend


class AsyncMySQLTransactionManager(MySQLTransactionMixin, AsyncTransactionManager):
    """Asynchronous transaction manager for MySQL backend.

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
        backend: "AsyncMySQLBackend",
        logger: Optional[logging.Logger] = None,
    ) -> None:
        """Initialize async MySQL transaction manager.

        Args:
            backend: AsyncMySQLBackend instance.
            logger: Optional logger instance.
        """
        super().__init__(backend, logger)
        # Note: _isolation_level defaults to None (use database default).
        # MySQL's default isolation level is REPEATABLE READ, but we only
        # send SET TRANSACTION when user explicitly specifies a level.

    async def _do_begin(self) -> None:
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
            await self._backend.execute(sql, params)

        # Step 2: Execute START TRANSACTION
        sql, params = self._build_begin_sql()
        await self._backend.execute(sql, params)

    async def _do_commit(self) -> None:
        """Commit the transaction on the connection it began on.

        Going through ``backend.execute()`` would let its connection pre-ping
        replace a dead session and commit on a fresh autocommit connection,
        reporting success for work the server has already rolled back.
        """
        connection = self._backend._connection
        if connection is None:
            raise TransactionError("cannot commit: the backend has no connection")
        self.log(logging.DEBUG, "Executing: COMMIT")
        cursor = await connection.cursor()
        try:
            await cursor.execute("COMMIT")
        finally:
            await cursor.close()

    async def _do_rollback(self) -> None:
        """Roll back the transaction on the connection it began on.

        Same reasoning as ``_do_commit``: never let the pre-ping swap the
        session under a transaction that is being ended.
        """
        connection = self._backend._connection
        if connection is None:
            raise TransactionError("cannot roll back: the backend has no connection")
        self.log(logging.DEBUG, "Executing: ROLLBACK")
        cursor = await connection.cursor()
        try:
            await cursor.execute("ROLLBACK")
        finally:
            await cursor.close()

    async def supports_savepoint(self) -> bool:
        """Async counterpart of the sync capability probe."""
        return self._backend.dialect.supports_savepoint()
