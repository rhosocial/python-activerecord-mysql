# src/rhosocial/activerecord/backend/impl/mysql/cli/info.py
"""MySQL's adapter for the shared backend ``info`` command.

The vocabulary, section selection, rendering and exit codes live in
:mod:`rhosocial.activerecord.backend.cli.info`; this module supplies the MySQL
answers: connection flags from :mod:`.connection`, a ``MySQLBackend`` factory
that connects only when the caller named a database, the capability protocol
families this backend displays, and MySQL's own protocols.
"""

from __future__ import annotations

import argparse
from typing import Any, Dict, List, Tuple

from rhosocial.activerecord.backend.cli import info as info_cli
from rhosocial.activerecord.backend.dialect.protocols import (
    AdvancedGroupingSupport,
    ArraySupport,
    CTESupport,
    DataProfileIntrospectionSupport,
    DdlExtractionIntrospectionSupport,
    ExplainSupport,
    FilterClauseSupport,
    GeneratedColumnSupport,
    GraphSupport,
    ILIKESupport,
    IndexObjectSupport,
    JoinSupport,
    JSONSupport,
    LateralJoinSupport,
    LockingSupport,
    MergeSupport,
    NamespaceSupport,
    OperationalStatsIntrospectionSupport,
    OrderedSetAggregationSupport,
    QualifyClauseSupport,
    ReturningSupport,
    RoutineObjectSupport,
    SequenceObjectSupport,
    SetOperationSupport,
    StructureIntrospectionSupport,
    TableObjectSupport,
    TemporalTableSupport,
    TriggerObjectSupport,
    TruncateSupport,
    UpsertSupport,
    ViewObjectSupport,
    WindowFunctionSupport,
)
from rhosocial.activerecord.backend.impl.mysql.backend import MySQLBackend
from rhosocial.activerecord.backend.impl.mysql.protocols import (
    MySQLJSONFunctionSupport,
    MySQLSetTypeSupport,
    MySQLSpatialSupport,
    MySQLTableSupport,
    MySQLTriggerSupport,
)
from rhosocial.activerecord.logging.defaults import get_logger

from .connection import (
    add_connection_args,
    add_version_arg,
    create_backend,
    resolve_connection_config_from_args,
)

logger = get_logger("rhosocial.activerecord.backend.mysql.cli.info")

#: The version a backend with no live server describes itself as.
DEFAULT_VERSION: Tuple[int, int, int] = (8, 0, 0)

#: Protocol family groups for display. MySQL's own protocols are not listed
#: here: the shared command appends them under ``MySQL-specific``.
PROTOCOL_FAMILY_GROUPS: Dict[str, List[type]] = {
    "Query Features": [
        WindowFunctionSupport,
        CTESupport,
        FilterClauseSupport,
        SetOperationSupport,
        AdvancedGroupingSupport,
    ],
    "JOIN Support": [JoinSupport, LateralJoinSupport],
    "Data Types": [JSONSupport, ArraySupport],
    "DML Features": [
        ReturningSupport,
        UpsertSupport,
        MergeSupport,
        OrderedSetAggregationSupport,
    ],
    "Transaction & Locking": [LockingSupport, TemporalTableSupport],
    # What the catalogue declares, how objects have behaved, what the rows look
    # like, and the text that recreates them -- one group per question, so a
    # family's switches are read together rather than mixed into other groups.
    "Introspection": [
        StructureIntrospectionSupport,
        OperationalStatsIntrospectionSupport,
        DataProfileIntrospectionSupport,
        DdlExtractionIntrospectionSupport,
    ],
    "Query Analysis": [ExplainSupport, GraphSupport, QualifyClauseSupport],
    "DDL - Table": [TableObjectSupport, TruncateSupport, GeneratedColumnSupport],
    "DDL - View": [ViewObjectSupport],
    # MySQL's database is its catalog; there is no inner schema namespace, so
    # NamespaceSupport is the naming protocol that reports True here while
    # supports_schema_qualification() reports False.
    "DDL - Schema & Index": [NamespaceSupport, IndexObjectSupport],
    "DDL - Sequence & Trigger": [SequenceObjectSupport, TriggerObjectSupport, RoutineObjectSupport],
    "String Matching": [ILIKESupport],
}

#: MySQL's own capability protocols, printed as the ``MySQL-specific`` family.
VENDOR_PROTOCOLS: Tuple[type, ...] = (
    MySQLTriggerSupport,
    MySQLTableSupport,
    MySQLSetTypeSupport,
    MySQLJSONFunctionSupport,
    MySQLSpatialSupport,
)


class _OfflineMySQLBackend(MySQLBackend):
    """A MySQL backend that describes itself without opening a connection.

    The shared command calls ``introspect_and_adapt()`` unconditionally and
    treats a failure as "no live server". Left unmodified, a ``MySQLBackend``
    would connect to the default host even when the caller named no database,
    so the offline form short-circuits that probe and the live version read.
    """

    def introspect_and_adapt(self) -> None:
        if self._connection is None:
            return
        super().introspect_and_adapt()

    def get_server_version(self) -> Tuple[int, int, int]:
        if self._connection is None:
            return (0, 0, 0)
        return super().get_server_version()


def _offline_backend(args: argparse.Namespace) -> Any:
    """Build an unconnected backend carrying *args*' connection identity."""
    version = info_cli._parse_version(
        getattr(args, "version", None) or ".".join(str(part) for part in DEFAULT_VERSION)
    )
    try:
        config = resolve_connection_config_from_args(args)
        return _OfflineMySQLBackend(connection_config=config, version=version)
    except Exception:  # noqa: BLE001 -- a named connection that cannot load is still describable
        return _OfflineMySQLBackend(version=version)


class MySQLInfoCliAdapter:
    """What the shared info command needs from the MySQL backend."""

    def add_connection_args(self, parser: argparse.ArgumentParser) -> None:
        """Add MySQL connection flags to *parser*."""
        add_connection_args(parser)

    def open_backend(self, args: argparse.Namespace) -> Any:
        """Return a backend for *args*.

        A database (or a named connection) is an explicit request to ask a
        server, so the backend connects and introspects. Without one the
        command stays offline and describes the dialect the flags simulate;
        a connection that fails falls back to the same description.
        """
        if getattr(args, "named_connection", None) or getattr(args, "database", None):
            try:
                return create_backend(args)
            except Exception as error:  # noqa: BLE001 -- offline info is a legitimate answer
                logger.warning("Could not connect to database for introspection: %s", error)
                logger.warning("Using default values for dialect information.")
        return _offline_backend(args)

    def protocol_families(self) -> Dict[str, List[type]]:
        return PROTOCOL_FAMILY_GROUPS

    def vendor_protocols(self) -> List[type]:
        return list(VENDOR_PROTOCOLS)

    def version_arg(self, parser: argparse.ArgumentParser) -> None:
        add_version_arg(parser)


ADAPTER = MySQLInfoCliAdapter()


def create_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register the ``info`` command."""
    return info_cli.register(subparsers, ADAPTER)


def handle(args: argparse.Namespace) -> None:
    """Handle one ``info`` invocation."""
    code = info_cli.run(args, ADAPTER)
    if code:
        raise SystemExit(code)


__all__ = [
    "ADAPTER",
    "DEFAULT_VERSION",
    "MySQLInfoCliAdapter",
    "PROTOCOL_FAMILY_GROUPS",
    "VENDOR_PROTOCOLS",
    "create_parser",
    "handle",
]
