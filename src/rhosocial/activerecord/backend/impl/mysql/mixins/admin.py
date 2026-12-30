# src/rhosocial/activerecord/backend/impl/mysql/mixins/admin.py
from typing import TYPE_CHECKING, Tuple

from rhosocial.activerecord.backend.expression.bases import BaseExpression
from rhosocial.activerecord.backend.expression.objects import Table

from .object_kind import require_kind

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.impl.mysql.expression.statements import (
        MySQLCacheIndexStatement,
        MySQLCloneStatement,
        MySQLCreateUserStatement,
        MySQLDropUserStatement,
        MySQLFlushStatement,
        MySQLGrantStatement,
        MySQLHelpStatement,
        MySQLInstallComponentStatement,
        MySQLInstallPluginStatement,
        MySQLKillStatement,
        MySQLLoadIndexIntoCacheStatement,
        MySQLResetStatement,
        MySQLRestartStatement,
        MySQLRevokeStatement,
        MySQLShutdownStatement,
        MySQLBinlogStatement,
        MySQLUninstallComponentStatement,
        MySQLUninstallPluginStatement,
        MySQLDoStatement,
        MySQLHandlerOpenStatement,
        MySQLHandlerReadStatement,
        MySQLHandlerCloseStatement,
    )


class MySQLAdminCommandMixin:
    """MySQL administrative / instance-level utility command support."""

    #: This module aggregates instance-level statements; each command answers
    #: its own question, so the group has no master gate.
    __capability_kind__ = "container"

    # --- FLUSH ---

    def supports_flush(self) -> bool:
        return True

    def format_mysql_flush_statement(self, expr: "MySQLFlushStatement") -> Tuple[str, tuple]:
        """Format ``FLUSH [NO_WRITE_TO_BINLOG|LOCAL] option [, option ...]``."""
        expr.validate(strict=self.strict_validation)
        parts = ["FLUSH"]
        if expr.no_write_to_binlog:
            parts.append("NO_WRITE_TO_BINLOG")
        parts.append(", ".join(option.value for option in expr.options))
        return " ".join(parts), ()

    # --- RESET ---

    def supports_reset(self) -> bool:
        return True

    def format_mysql_reset_statement(self, expr: "MySQLResetStatement") -> Tuple[str, tuple]:
        """Format ``RESET option``."""
        return f"RESET {expr.option.value}", ()

    # --- CACHE INDEX / LOAD INDEX INTO CACHE ---

    def supports_cache_index(self) -> bool:
        return True

    def _format_cache_entries(self, cache_entries) -> str:
        entries = []
        for entry in cache_entries:
            table_sql = self._format_admin_table(entry["table"])
            if entry.get("indexes"):
                idx = ", ".join(self.format_identifier(i) for i in entry["indexes"])
                table_sql += f" INDEX ({idx})"
            entries.append(table_sql)
        return ", ".join(entries)

    def _format_admin_table(self, table) -> str:
        """Format one administrative statement's table through its own formatter.

        ``HANDLER``, ``CACHE INDEX`` and ``LOAD INDEX INTO CACHE`` all name a
        table; the object carries its own database, so a qualified name needs no
        tuple unpacking here.

        Raises:
            TypeError: *table* is not a Table. The check is here rather than in
                each of the five statements that call this helper because they
                all reach it through the same line, and a wrong kind would be
                formatted by whichever object's own formatter it happened to be.
        """
        require_kind(table, Table, "administrative statement table")
        return table.to_sql()[0]

    def _format_accounts(self, accounts) -> str:
        """Format account specifications as ``'user'@'host'``."""
        parts = []
        for acct in accounts:
            host = acct.host if acct.host else "%"
            parts.append(f"'{acct.user}'@'{host}'")
        return ", ".join(parts)

    def format_mysql_cache_index_statement(
        self,
        expr: "MySQLCacheIndexStatement",
    ) -> Tuple[str, tuple]:
        """Format ``CACHE INDEX table [INDEX (...)] IN key_cache``."""
        expr.validate(strict=self.strict_validation)
        entries = self._format_cache_entries(expr.cache_entries)
        return f"CACHE INDEX {entries} IN {self.format_identifier(expr.key_cache)}", ()

    def supports_load_index_into_cache(self) -> bool:
        return True

    def format_mysql_load_index_into_cache_statement(
        self,
        expr: "MySQLLoadIndexIntoCacheStatement",
    ) -> Tuple[str, tuple]:
        """Format ``LOAD INDEX INTO CACHE table [INDEX (...)]``."""
        expr.validate(strict=self.strict_validation)
        entries = self._format_cache_entries(expr.cache_entries)
        return f"LOAD INDEX INTO CACHE {entries}", ()

    # --- INSTALL / UNINSTALL COMPONENT / PLUGIN ---

    def supports_install_component(self) -> bool:
        return True

    def format_mysql_install_component_statement(
        self,
        expr: "MySQLInstallComponentStatement",
    ) -> Tuple[str, tuple]:
        """Format ``INSTALL COMPONENT 'name' [, 'name' ...]``."""
        expr.validate(strict=self.strict_validation)
        names = ", ".join(f"'{n}'" for n in expr.names)
        return f"INSTALL COMPONENT {names}", ()

    def supports_uninstall_component(self) -> bool:
        return True

    def format_mysql_uninstall_component_statement(
        self,
        expr: "MySQLUninstallComponentStatement",
    ) -> Tuple[str, tuple]:
        """Format ``UNINSTALL COMPONENT 'name' [, 'name' ...]``."""
        expr.validate(strict=self.strict_validation)
        names = ", ".join(f"'{n}'" for n in expr.names)
        return f"UNINSTALL COMPONENT {names}", ()

    def supports_install_plugin(self) -> bool:
        return True

    def format_mysql_install_plugin_statement(
        self,
        expr: "MySQLInstallPluginStatement",
    ) -> Tuple[str, tuple]:
        """Format ``INSTALL PLUGIN name SONAME 'library.so'``."""
        expr.validate(strict=self.strict_validation)
        return f"INSTALL PLUGIN {self.format_identifier(expr.plugin_name)} SONAME '{expr.soname}'", ()

    def supports_uninstall_plugin(self) -> bool:
        return True

    def format_mysql_uninstall_plugin_statement(
        self,
        expr: "MySQLUninstallPluginStatement",
    ) -> Tuple[str, tuple]:
        """Format ``UNINSTALL PLUGIN name``."""
        expr.validate(strict=self.strict_validation)
        return f"UNINSTALL PLUGIN {self.format_identifier(expr.plugin_name)}", ()

    # --- CLONE / RESTART / BINLOG ---

    def supports_clone(self) -> bool:
        return True

    def format_mysql_clone_statement(self, expr: "MySQLCloneStatement") -> Tuple[str, tuple]:
        """Format ``CLONE INSTANCE FROM ...`` / ``CLONE LOCAL DATA DIRECTORY``."""
        parts = ["CLONE"]
        if expr.from_data_directory:
            parts.append("LOCAL DATA DIRECTORY")
            parts.append(f"'{expr.from_data_directory}'")
            if expr.to_data_directory:
                parts.append(f"TO DATA DIRECTORY = '{expr.to_data_directory}'")
            return " ".join(parts), ()
        parts.append("INSTANCE FROM")
        user_host = f"'{expr.from_user}'@'{expr.from_host}'"
        parts.append(user_host)
        port = expr.from_port or 3306
        parts.append(f"PORT = {port}")
        if expr.password:
            parts.append(f"PASSWORD = '{expr.password}'")
        return " ".join(parts), ()

    def supports_restart(self) -> bool:
        return True

    def format_mysql_restart_statement(self, expr: "MySQLRestartStatement") -> Tuple[str, tuple]:
        """Format the ``RESTART`` server statement."""
        return "RESTART", ()

    def supports_binlog(self) -> bool:
        return True

    def format_mysql_binlog_statement(self, expr: "MySQLBinlogStatement") -> Tuple[str, tuple]:
        """Format ``BINLOG 'base64_encoded_event'``."""
        return f"BINLOG '{expr.encoded}'", ()

    # --- HANDLER ---

    def supports_handler(self) -> bool:
        return True

    def format_mysql_handler_open_statement(
        self,
        expr: "MySQLHandlerOpenStatement",
    ) -> Tuple[str, tuple]:
        """Format ``HANDLER table OPEN [AS alias]``."""
        parts = ["HANDLER", self._format_admin_table(expr.table), "OPEN"]
        if expr.alias:
            parts.append("AS")
            parts.append(self.format_identifier(expr.alias))
        return " ".join(parts), ()

    def format_mysql_handler_read_statement(
        self,
        expr: "MySQLHandlerReadStatement",
    ) -> Tuple[str, tuple]:
        """Format ``HANDLER table READ ...``."""
        params = []
        parts = ["HANDLER", self._format_admin_table(expr.table), "READ"]
        if expr.index:
            parts.append(self.format_identifier(expr.index))
        parts.append(expr.mode.value)
        if expr.key_value is not None:
            if isinstance(expr.key_value, BaseExpression):
                sql, p = expr.key_value.to_sql()
                parts.append(f"({sql})")
                params.extend(p)
            else:
                parts.append("(" + self.get_parameter_placeholder() + ")")
                params.append(expr.key_value)
        if expr.where is not None:
            where_sql, where_params = expr.where.to_sql()
            parts.append(f"WHERE {where_sql}")
            params.extend(where_params)
        if expr.limit is not None:
            parts.append(f"LIMIT {int(expr.limit)}")
        return " ".join(parts), tuple(params)

    def format_mysql_handler_close_statement(
        self,
        expr: "MySQLHandlerCloseStatement",
    ) -> Tuple[str, tuple]:
        """Format ``HANDLER table CLOSE``."""
        return f"HANDLER {self._format_admin_table(expr.table)} CLOSE", ()

    # --- DO / KILL / SHUTDOWN / HELP ---

    def supports_do(self) -> bool:
        return True

    def format_mysql_do_statement(self, expr: "MySQLDoStatement") -> Tuple[str, tuple]:
        """Format ``DO expr [, expr ...]``."""
        params = []
        expr_parts = []
        for e in expr.expressions:
            if isinstance(e, BaseExpression):
                sql, p = e.to_sql()
                expr_parts.append(sql)
                params.extend(p)
            else:
                expr_parts.append(self.get_parameter_placeholder())
                params.append(e)
        return "DO " + ", ".join(expr_parts), tuple(params)

    def supports_kill(self) -> bool:
        return True

    def format_mysql_kill_statement(self, expr: "MySQLKillStatement") -> Tuple[str, tuple]:
        """Format ``KILL [CONNECTION | QUERY] processlist_id``."""
        parts = ["KILL"]
        if expr.target.value:
            parts.append(expr.target.value)
        parts.append(str(int(expr.processlist_id)))
        return " ".join(parts), ()

    def supports_shutdown(self) -> bool:
        return True

    def format_mysql_shutdown_statement(self, expr: "MySQLShutdownStatement") -> Tuple[str, tuple]:
        """Format the ``SHUTDOWN`` statement."""
        return "SHUTDOWN", ()

    def supports_help(self) -> bool:
        return True

    def format_mysql_help_statement(self, expr: "MySQLHelpStatement") -> Tuple[str, tuple]:
        """Format ``HELP 'topic'``."""
        return f"HELP '{expr.topic}'", ()

    # --- Account management (GRANT / REVOKE / CREATE / DROP USER) ---

    def supports_create_user(self) -> bool:
        return True

    def format_mysql_create_user_statement(
        self,
        expr: "MySQLCreateUserStatement",
    ) -> Tuple[str, tuple]:
        """Format ``CREATE USER [IF NOT EXISTS] acct [IDENTIFIED BY 'pwd']``."""
        parts = ["CREATE USER"]
        if expr.if_not_exists:
            parts.append("IF NOT EXISTS")
        parts.append(self._format_accounts(expr.accounts))
        if expr.identified_by:
            parts.append(f"IDENTIFIED BY '{expr.identified_by}'")
        return " ".join(parts), ()

    def supports_drop_user(self) -> bool:
        return True

    def format_mysql_drop_user_statement(self, expr: "MySQLDropUserStatement") -> Tuple[str, tuple]:
        """Format ``DROP USER [IF EXISTS] acct [, acct ...]``."""
        parts = ["DROP USER"]
        if expr.if_exists:
            parts.append("IF EXISTS")
        parts.append(self._format_accounts(expr.accounts))
        return " ".join(parts), ()

    def supports_grant(self) -> bool:
        return True

    def format_mysql_grant_statement(self, expr: "MySQLGrantStatement") -> Tuple[str, tuple]:
        """Format ``GRANT priv ON obj TO acct [WITH GRANT OPTION]``."""
        priv_parts = []
        for p in expr.privileges:
            if p.columns:
                cols = ", ".join(self.format_identifier(c) for c in p.columns)
                priv_parts.append(f"{p.privilege} ({cols})")
            else:
                priv_parts.append(p.privilege)
        parts = ["GRANT", ", ".join(priv_parts)]
        parts.append("ON")
        parts.append(expr.on_object or "*.*")
        parts.append("TO")
        parts.append(self._format_accounts(expr.accounts))
        if expr.with_grant_option:
            parts.append("WITH GRANT OPTION")
        return " ".join(parts), ()

    def supports_revoke(self) -> bool:
        return True

    def format_mysql_revoke_statement(self, expr: "MySQLRevokeStatement") -> Tuple[str, tuple]:
        """Format ``REVOKE priv ON obj FROM acct``."""
        priv_parts = []
        for p in expr.privileges:
            if p.columns:
                cols = ", ".join(self.format_identifier(c) for c in p.columns)
                priv_parts.append(f"{p.privilege} ({cols})")
            else:
                priv_parts.append(p.privilege)
        parts = ["REVOKE", ", ".join(priv_parts)]
        parts.append("ON")
        parts.append(expr.on_object or "*.*")
        parts.append("FROM")
        parts.append(self._format_accounts(expr.accounts))
        return " ".join(parts), ()