# src/rhosocial/activerecord/backend/impl/mysql/backend/backend.py
"""
MySQL-specific implementation of the StorageBackend.

This module provides the concrete implementation for interacting with MySQL databases,
handling connections, queries, transactions, and type adaptations tailored for MySQL's
specific behaviors and SQL dialect.
"""

import datetime
import logging
import threading
from typing import Any, List, Optional, Tuple

import mysql.connector
from mysql.connector.errors import Error as MySQLError

from rhosocial.activerecord.backend.base import (
    StorageBackend,
    ensure_reconnect_allowed,
    retry_allowed,
)
from rhosocial.activerecord.backend.base.execution_logging import (
    log_batch_start,
    log_batch_summary,
    log_execution_error,
)
from rhosocial.activerecord.backend.errors import (
    ConnectionError,
    DatabaseError,
    OperationalError,
    TransactionError,
)
from rhosocial.activerecord.backend.options import ExecutionOptions, StatementType
from rhosocial.activerecord.backend.result import QueryResult
from rhosocial.activerecord.backend.introspection.backend_mixin import IntrospectorBackendMixin
from rhosocial.activerecord.backend.explain import SyncExplainBackendMixin
from rhosocial.activerecord.logging.redaction import unwrap_sensitive
from ..config import MySQLConnectionConfig
from ..dialect import MySQLDialect
from ..transaction import MySQLTransactionManager
from ..mixins import MySQLBackendMixin, MySQLConcurrencyMixin

#: The session parameters the dialect answers from.
#:
#: ``SHOW SESSION VARIABLES`` returns the whole set in one round trip -- 456
#: rows on 5.6.51, 648 on 8.4.13 -- so a parameter that matters can be read
#: without a bespoke query, and one this code has never heard of is still
#: recorded. The dialect exposes the record and parses the values a caller
#: asks about; nothing is guessed from the version when the session answered.
_SERVER_PARAMETERS_QUERY = "SHOW SESSION VARIABLES"


class MySQLBackend(
    SyncExplainBackendMixin,
    IntrospectorBackendMixin,
    MySQLBackendMixin,
    MySQLConcurrencyMixin,
    StorageBackend,
):
    """MySQL-specific backend implementation."""

    def __init__(self, **kwargs: Any) -> None:
        """Initialize MySQL backend with connection configuration.

        Args:
            version: Expected MySQL server version tuple (major, minor, patch).
                    Used for dialect and type adapter initialization.
                    If None, actual version will be detected via introspect_and_adapt().
                    Can be passed as 'version' in kwargs.
        """
        # Extract version from kwargs if provided
        version = kwargs.pop("version", None)

        # Ensure we have proper MySQL configuration
        connection_config = kwargs.get("connection_config")

        if connection_config is None:
            # Extract MySQL-specific parameters from kwargs
            config_params = {}
            mysql_specific_params = [
                "host",
                "port",
                "database",
                "username",
                "password",
                "charset",
                "collation",
                "timezone",
                "version",
                "pool_size",
                "pool_timeout",
                "pool_name",
                "pool_reset_session",
                "pool_pre_ping",
                "ssl_ca",
                "ssl_cert",
                "ssl_key",
                "ssl_verify_cert",
                "ssl_verify_identity",
                "log_queries",
                "log_level",
                "auth_plugin",
                "autocommit",
                "init_command",
                "connect_timeout",
                "read_timeout",
                "write_timeout",
                "use_pure",
                "get_warnings",
                "raise_on_warnings",
                "buffered",
                "raw",
                "consume_results",
                "force_ipv6",
                "option_files",
                "option_groups",
                "use_unicode",
                "sql_mode",
                "time_zone",
                "sql_log_off",
                "compress",
                "allow_local_infile",
                "conn_attrs",
                "client_flags",
                "unix_socket",
                "allow_local_infile_in_path",
                "dsn",
            ]

            for param in mysql_specific_params:
                if param in kwargs:
                    config_params[param] = kwargs[param]

            # Set defaults if not provided
            if "charset" not in config_params:
                config_params["charset"] = "utf8mb4"
            if "autocommit" not in config_params:
                config_params["autocommit"] = True
            if "host" not in config_params:
                config_params["host"] = "localhost"
            if "port" not in config_params:
                config_params["port"] = 3306

            kwargs["connection_config"] = MySQLConnectionConfig(**config_params)

        super().__init__(**kwargs)

        # Store the expected MySQL server version
        self._version = version
        # Initialize MySQL-specific components (lazy load dialect)
        self._dialect = None
        # Initialize transaction manager (will use backend.execute())
        self._transaction_manager = MySQLTransactionManager(self, self.logger)
        # Serialises connect/disconnect/reconnect/ping. Re-entrant because
        # connect() may be reached from a caller that already holds it (for
        # example ping() or _reconnect()).
        self._connection_lock = threading.RLock()

        # Register MySQL-specific type adapters (uses self._version)
        self._register_mysql_adapters()

        self.log(logging.DEBUG, "MySQLBackend initialized")

    def _create_introspector(self) -> Any:
        """Create a MySQLIntrospector backed by a IntrospectorExecutor."""
        from rhosocial.activerecord.backend.introspection.executor import IntrospectorExecutor
        from ..introspection import MySQLIntrospector

        return MySQLIntrospector(self, IntrospectorExecutor(self))

    def introspect_and_adapt(self) -> None:
        """Introspect backend and adapt backend instance to actual server capabilities.

        This method ensures a connection exists, queries the actual MySQL server version,
        and updates the backend's internal state (version, dialect, type adapters) accordingly.
        """
        # Ensure connection exists
        if not self._connection:
            self.connect()
        actual_version = self.get_server_version()
        if self._version != actual_version:
            self._version = actual_version
            self._dialect = MySQLDialect(
                actual_version,
                sql_mode=getattr(self.config, "sql_mode", None),
            )
            self._register_mysql_adapters()
            self.log(logging.INFO, f"Adapted to MySQL server version {actual_version}")
        self._record_server_parameters()

    def _record_server_parameters(self) -> None:
        """Record the session parameters the dialect answers from.

        These belong to the session, not to the version: an operator may have
        changed them, so a version cannot decide them. Read once here, now that
        a connection exists, so asking the dialect gets the server's real
        answer. A server that cannot report them leaves them unrecorded, and
        the log line says so rather than a guessed value being stored.
        """
        dialect = self.dialect
        try:
            rows = self.execute(_SERVER_PARAMETERS_QUERY, ()).data
        except Exception as error:  # noqa: BLE001 - reported, then left unrecorded
            self.log(
                logging.WARNING,
                f"could not read the MySQL session variables: {error}",
            )
            return
        dialect.set_server_parameters(
            {
                row["Variable_name"]: row["Value"]
                for row in rows
            }
        )

    @property
    def transaction_manager(self) -> MySQLTransactionManager:
        """Get the MySQL transaction manager, creating it on demand.

        ``disconnect()`` discards the manager together with the connection it
        belonged to, so the next transaction starts from a clean one.
        """
        if self._transaction_manager is None:
            self._transaction_manager = MySQLTransactionManager(self, self.logger)
        return self._transaction_manager

    def connect(self) -> None:
        """Establish connection to MySQL database."""
        with self._connection_lock:
            # Two threads that both saw "no connection" must not each open
            # one: the second would overwrite the first and leak it.
            if self._connection is not None:
                return
            try:
                # Prepare connection parameters from config
                conn_params = {
                    "host": self.config.host,
                    "port": self.config.port,
                    "database": self.config.database,
                    "user": self.config.username,
                    "password": self.config.password,
                    "charset": getattr(self.config, "charset", "utf8mb4"),
                    "autocommit": getattr(self.config, "autocommit", True),
                    "use_unicode": getattr(self.config, "use_unicode", True),
                    "raise_on_warnings": getattr(self.config, "raise_on_warnings", False),
                    "get_warnings": getattr(self.config, "get_warnings", False),
                    "connection_timeout": getattr(self.config, "connect_timeout", 10),
                    "sql_mode": getattr(self.config, "sql_mode", "STRICT_TRANS_TABLES"),
                }

                # Add SSL parameters. Certificate material is only forwarded when it
                # is actually set, so mysql-connector's own defaults stay in effect
                # for everything the caller did not ask for.
                if self.config.ssl_ca:
                    conn_params["ssl_ca"] = self.config.ssl_ca
                if self.config.ssl_cert:
                    conn_params["ssl_cert"] = self.config.ssl_cert
                if self.config.ssl_key:
                    conn_params["ssl_key"] = self.config.ssl_key
                if self.config.ssl_verify_cert:
                    conn_params["ssl_verify_cert"] = self.config.ssl_verify_cert
                if self.config.ssl_verify_identity:
                    conn_params["ssl_verify_identity"] = self.config.ssl_verify_identity

                # Add additional parameters if they exist in config
                # Only include parameters that are supported by mysql.connector
                additional_params = [
                    "auth_plugin",
                    "init_command",
                    "connect_timeout",
                    "read_timeout",
                    "write_timeout",
                    "use_pure",
                    "get_warnings",
                    "buffered",
                    "raw",
                    "compress",
                    "allow_local_infile",
                    "conn_attrs",
                    "client_flags",
                    "unix_socket",
                    "ssl_disabled",
                    "tls_versions",
                    "tls_ciphersuites",
                    # Note: pool_pre_ping is not supported by mysql.connector
                ]

                for param in additional_params:
                    if hasattr(self.config, param):
                        # Skip pool-related parameters as they're not supported by mysql.connector
                        if param.startswith("pool_"):
                            continue
                        value = getattr(self.config, param)
                        # Only add the parameter if it's not None
                        if value is not None:
                            conn_params[param] = value

                self._connection = mysql.connector.connect(**conn_params)

                # Set additional session settings if specified
                init_command = getattr(self.config, "init_command", None)
                if init_command:
                    cursor = self._connection.cursor()
                    cursor.execute(init_command)
                    cursor.close()

                self.log(
                    logging.INFO,
                    f"Connected to MySQL database: {self.config.host}:{self.config.port}/{self.config.database}",
                )
                self._fetch_concurrency_hint()
            except MySQLError as e:
                self.log(logging.DEBUG, f"Failed to connect to MySQL database: {str(e)}")
                raise ConnectionError(f"Failed to connect to MySQL: {str(e)}") from e

    def disconnect(self) -> None:
        """Close connection to MySQL database.

        An active transaction is rolled back first. Whatever happens to that
        rollback (it typically fails when the session already died), the
        connection object and the transaction manager are cleared in
        ``finally``: keeping a dead connection around would let the next
        statement silently run outside the caller's transaction.
        """
        with self._connection_lock:
            connection = self._connection
            manager = self._transaction_manager
            if connection is None:
                self._connection = None
                self._cursor = None
                self._transaction_manager = None
                self.log(logging.DEBUG, "Disconnect called on already closed connection")
                return

            self.log(logging.INFO, "Disconnecting from MySQL database")
            try:
                if manager is not None and manager.is_active:
                    self.log(logging.WARNING, "Active transaction detected during disconnect, rolling back")
                    try:
                        manager.rollback()
                    except Exception as exc:  # noqa: BLE001 - the close must still run
                        self.log(
                            logging.WARNING,
                            f"Rollback during disconnect failed; the transaction outcome is "
                            f"unknown and the manager is discarded: {exc}",
                        )
                connection.close()
                self.log(logging.INFO, "Disconnected from MySQL database")
            except (MySQLError, BrokenPipeError, OSError) as e:
                # MySQL 5.6 may raise BrokenPipeError when closing a dead connection
                # after KILL CONNECTION. The reference is discarded regardless.
                self.log(logging.WARNING, f"Error during disconnection (ignored): {str(e)}")
            finally:
                self._connection = None
                self._cursor = None
                self._transaction_manager = None

    def _get_cursor(self) -> Any:
        """Get a database cursor, ensuring connection is active.

        This method implements automatic connection health checking (Plan A):
        - Checks if connection object exists
        - Checks if connection is still valid using is_connected()
        - Automatically reconnects if connection was lost -- but never while a
          transaction owns the connection (see ``ensure_reconnect_allowed``)
        """
        if not self._connection:
            self.log(logging.DEBUG, "No connection, connecting...")
            self.connect()
        else:
            # Protect is_connected() call - may raise BrokenPipeError in MySQL 5.6
            try:
                is_connected = self._connection.is_connected()
            except (MySQLError, BrokenPipeError, OSError):
                is_connected = False

            if not is_connected:
                self.log(logging.DEBUG, "Connection lost, reconnecting...")
                ensure_reconnect_allowed(self, "reconnect after a lost connection")
                if not self._reconnect():
                    raise ConnectionError(
                        "Failed to reconnect to MySQL after the connection was lost"
                    )

        return self._connection.cursor()

    def execute_many(
        self,
        sql: str,
        params_list: List[Tuple],
        *,
        options: Optional[ExecutionOptions] = None,
    ) -> QueryResult:
        """Execute the same SQL statement multiple times with different parameters.

        The backend owns the canonical DEBUG batch record and INFO batch
        summary; callers only pass the logging context through ``options``.
        """
        if options is None:
            options = ExecutionOptions(stmt_type=StatementType.DML)
        params_list = [unwrap_sensitive(params) for params in params_list]
        log_batch_start(self, sql, params_list, options)

        if not self._connection:
            self.connect()

        cursor = None
        start_time = datetime.datetime.now()

        try:
            cursor = self._get_cursor()

            # Execute multiple statements
            affected_rows = 0
            for params in params_list:
                cursor.execute(sql, params)
                affected_rows += cursor.rowcount

            duration = (datetime.datetime.now() - start_time).total_seconds()

            result = QueryResult(affected_rows=affected_rows, data=None, duration=duration)

            # Surface commit failures as TransactionError instead of returning a
            # result for a batch that was never persisted.
            self._handle_auto_commit_if_needed()
            log_batch_summary(self, sql, params_list, affected_rows, duration, options)
            return result

        except Exception as e:
            log_execution_error(self, e, options)
            if isinstance(e, DatabaseError):
                raise
            self._handle_error(e)
            raise DatabaseError(str(e)) from e
        finally:
            if cursor:
                try:
                    cursor.close()
                except Exception as close_error:
                    self.log(
                        logging.WARNING,
                        f"Error closing batch cursor (ignored): {str(close_error)}",
                    )

    def get_server_version(self) -> Tuple[int, int, int]:
        """Get MySQL server version."""
        if self._version and self._version != (0, 0, 0):
            return self._version
        if not self._connection:
            self.connect()

        cursor = None
        try:
            from ..expression.introspection.system import version_query

            cursor = self._get_cursor()
            cursor.execute(*version_query(self.dialect).to_sql())
            version_row = cursor.fetchone()
            version_str = version_row[0] if version_row else "8.0.0"

            # Parse version string (e.g., "8.0.26" or "8.0.26-log")
            version_clean = version_str.split("-")[0]  # Remove suffix like "-log"
            version_parts = version_clean.split(".")

            major = int(version_parts[0]) if len(version_parts) > 0 else 0
            minor = int(version_parts[1]) if len(version_parts) > 1 else 0
            patch = int(version_parts[2]) if len(version_parts) > 2 else 0

            version_tuple = (major, minor, patch)

            self.log(logging.INFO, f"MySQL server version: {major}.{minor}.{patch}")
            return version_tuple
        except Exception as e:
            self.log(logging.WARNING, f"Could not determine MySQL version: {str(e)}, defaulting to 8.0.0")
            return (8, 0, 0)  # Default to a recent version
        finally:
            if cursor:
                cursor.close()

    def ping(self, reconnect: bool = True) -> bool:
        """
        Ping the MySQL server to check if the connection is alive.

        Args:
            reconnect: If True, attempt to reconnect if the connection is dead.
                      If False, just return the current connection status.

        Returns:
            True if the connection is alive (or was successfully reconnected),
            False if the connection is dead and reconnect is False or reconnection failed.

        Raises:
            ConnectionLostError: If a reconnect is needed while a transaction
                is active. The transaction owns the connection; replacing it
                would split the caller's work across two sessions.
        """
        with self._connection_lock:
            if not self._connection:
                self.log(logging.DEBUG, "No active connection during ping")
                if not reconnect:
                    return False
                ensure_reconnect_allowed(self, "ping")
                try:
                    self.log(logging.INFO, "Reconnecting during ping")
                    self.connect()
                    return True
                except ConnectionError as e:
                    self.log(logging.WARNING, f"Reconnection failed during ping: {str(e)}")
                    return False

            # Check connection status without triggering auto-reconnect.
            # Note: is_connected() may raise BrokenPipeError/OSError in MySQL 5.6 +
            # mysql-connector-python 9.x when connection has been killed.
            try:
                is_connected = self._connection.is_connected()
            except (MySQLError, BrokenPipeError, OSError):
                is_connected = False

            if not is_connected:
                self.log(logging.WARNING, "MySQL connection ping failed: connection is dead")
                if not reconnect:
                    return False
                # Raises ConnectionLostError instead of returning False when a
                # transaction owns the connection.
                if self._reconnect():
                    return True
                self.log(logging.WARNING, "Reconnection failed after ping")
                return False

            # When reconnect=False, don't send SELECT 1 to avoid potential
            # BrokenPipeError in MySQL 5.6 RST race condition.
            # Just trust the is_connected() result.
            if not reconnect:
                return True

            # reconnect=True: verify connection with SELECT 1
            try:
                from ..expression.introspection.system import ping_query

                cursor = self._connection.cursor()
                try:
                    cursor.execute(*ping_query(self.dialect).to_sql())
                    cursor.fetchone()
                finally:
                    cursor.close()
                return True
            except (MySQLError, BrokenPipeError, OSError) as e:
                # May occur in MySQL 5.6 RST race condition
                self.log(logging.WARNING, f"MySQL connection ping failed: {str(e)}")
                if not reconnect:
                    return False
                if self._reconnect():
                    return True
                self.log(logging.WARNING, "Reconnection failed after ping")
                return False

    def _reconnect(self) -> bool:
        """
        Attempt to reconnect to the MySQL server.

        This method safely disconnects and reconnects, handling any errors
        that might occur during the process.

        Returns:
            True if reconnection was successful, False otherwise.

        Raises:
            ConnectionLostError: If a transaction owns the connection; the
                caller must roll it back or abort it first.
        """
        stale = self._connection
        with self._connection_lock:
            # Another thread may have replaced the connection while this one
            # waited for the lock; reconnecting again would kill a healthy one.
            if self._connection is not None and self._connection is not stale:
                return True
            ensure_reconnect_allowed(self, "reconnect")
            try:
                self.log(logging.INFO, "Attempting to reconnect...")
                self.disconnect()
                self.connect()
                self.log(logging.INFO, "Reconnection successful")
                return True
            except Exception as e:
                self.log(logging.WARNING, f"Reconnection failed: {str(e)}")
                return False

    def _handle_auto_commit(self) -> None:
        """Handle auto commit based on MySQL connection and transaction state.

        This method will commit the current connection if:
        1. The connection exists and is open
        2. There is no active transaction managed by transaction_manager

        It's used by insert/update/delete operations to ensure changes are
        persisted immediately when auto_commit=True is specified.
        """
        if not self._connection:
            return

        # Check if we're not in an active transaction
        if not self.in_transaction:
            # For MySQL, if autocommit is disabled, we need to commit explicitly
            if not getattr(self.config, "autocommit", True):
                try:
                    self._connection.commit()
                except Exception as exc:
                    # A batch or statement the caller believes succeeded must not
                    # be reported as success when the commit failed.
                    raise TransactionError("Auto-commit failed") from exc
                self.log(logging.DEBUG, "Auto-committed operation (not in active transaction)")

    def _handle_auto_commit_if_needed(self) -> None:
        """
        Handle auto-commit for MySQL.

        MySQL respects the autocommit setting, but we also need to handle explicit commits.
        """
        self._handle_auto_commit()

    def execute(
        self,
        sql: str,
        params: Optional[Tuple] = None,
        *,
        options: Optional[ExecutionOptions] = None,
        max_retries: int = 2,
        **kwargs: Any,
    ) -> QueryResult:
        """Execute a SQL statement with automatic reconnection and options construction.

        This method combines:
        1. Automatic ExecutionOptions construction when none is provided
        2. Retry logic for connection errors (Plan B error recovery)

        Plan B: If a connection error occurs during execution, it will automatically
        attempt to reconnect and retry the query up to max_retries times.

        Args:
            sql: The SQL statement to execute
            params: Optional tuple of parameter values
            options: ExecutionOptions object (constructed automatically if None)
            max_retries: Maximum number of retry attempts (default: 2)
            **kwargs: Additional keyword arguments (column_mapping, column_adapters)

        Returns:
            QueryResult object containing execution results

        Raises:
            DatabaseError: If execution fails after all retries
        """
        # If no options provided, create default options from kwargs
        if options is None:
            # Determine statement type based on SQL
            sql_upper = sql.strip().upper()
            if sql_upper.startswith(("SELECT", "WITH", "SHOW", "DESCRIBE", "PRAGMA", "EXPLAIN")):
                stmt_type = StatementType.DQL
            elif sql_upper.startswith(("INSERT", "UPDATE", "DELETE", "REPLACE")):
                stmt_type = StatementType.DML
            else:
                stmt_type = StatementType.DDL

            # Extract column_mapping and column_adapters from kwargs if present
            column_mapping = kwargs.get("column_mapping")
            column_adapters = kwargs.get("column_adapters")

            options = ExecutionOptions(
                stmt_type=stmt_type,
                process_result_set=None,  # Let the base logic determine this based on stmt_type
                column_adapters=column_adapters,
                column_mapping=column_mapping,
            )
        else:
            # If options is provided but column_mapping or column_adapters are explicitly passed in kwargs,
            # update the options with these values
            if "column_mapping" in kwargs:
                options.column_mapping = kwargs["column_mapping"]
            if "column_adapters" in kwargs:
                options.column_adapters = kwargs["column_adapters"]

        # Execute with retry logic for transient connection errors. The core
        # execute already translates driver exceptions, so retry on the
        # framework errors and never translate an already-translated error again.
        for attempt in range(max_retries + 1):
            try:
                return super().execute(sql, params, options=options)
            except (ConnectionError, OperationalError) as exc:
                if exc.transient is not True:
                    raise
                # Replaying may duplicate a statement that already ran on the
                # server, so it needs an explicit opt-in -- and never inside a
                # transaction, where reconnecting would abandon the session's
                # uncommitted work.
                if not retry_allowed(self) or self.in_transaction:
                    raise
                if attempt < max_retries:
                    self.log(
                        logging.WARNING,
                        f"Transient error on attempt {attempt + 1}/{max_retries + 1}: {str(exc)}",
                    )
                    if self._reconnect():
                        continue
                    self.log(logging.WARNING, "Reconnection failed, aborting retry")
                raise

        # Only reachable when max_retries is negative; keep the defensive raise.
        raise DatabaseError(f"Execution failed after {max_retries + 1} attempts")

    def executescript(self, sql_script: str) -> None:
        """Execute a multi-statement SQL script.

        Handles mysql-connector-python version differences:
        - 9.2.0+: Uses execute() + nextset() (multi parameter removed)
        - < 9.2.0: Uses execute(sql, multi=True)

        Args:
            sql_script: A string containing one or more SQL statements separated
                       by semicolons.
        """
        import time
        import mysql.connector

        self.log(logging.DEBUG, "Executing SQL script.")
        start_time = time.perf_counter()

        if not self._connection:
            self.connect()

        cursor = None
        try:
            cursor = self._connection.cursor()

            # Check mysql-connector-python version for API compatibility
            # Version 9.2.0+ removed the 'multi' parameter
            version = mysql.connector.version.VERSION
            use_new_api = version >= (9, 2, 0)

            if use_new_api:
                # 9.2.0+: Execute directly, use nextset() for multiple result sets
                cursor.execute(sql_script)
                # Consume all result sets
                if cursor.with_rows:
                    cursor.fetchall()
                while cursor.nextset():
                    if cursor.with_rows:
                        cursor.fetchall()
            else:
                # < 9.2.0: Use multi=True parameter
                results = cursor.execute(sql_script, multi=True)
                for result in results:
                    if result.with_rows:
                        result.fetchall()

            duration = time.perf_counter() - start_time
            self.log(logging.DEBUG, f"SQL script executed successfully, duration={duration:.3f}s")

        except MySQLError as e:
            self.log(
                logging.DEBUG,
                f"Error executing SQL script, exception will be re-raised: {str(e)}",
            )
            self._handle_error(e)
        finally:
            if cursor:
                try:
                    cursor.close()
                except Exception as close_error:
                    self.log(
                        logging.WARNING,
                        f"Error closing script cursor (ignored): {str(close_error)}",
                    )

    def _parse_explain_result(self, raw_rows, sql, duration):
        """Return a typed MySQLExplainResult for MySQL's tabular EXPLAIN output.

        Note: This method must be defined on the backend class directly (not in
        MySQLBackendMixin) because _ExplainMixinBase appears earlier in the MRO
        and would otherwise take precedence.
        """
        from ..explain import MySQLExplainResult, MySQLExplainRow

        rows = [MySQLExplainRow(**r) for r in raw_rows]
        return MySQLExplainResult(raw_rows=raw_rows, sql=sql, duration=duration, rows=rows)
