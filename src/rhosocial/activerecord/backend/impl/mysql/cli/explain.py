# src/rhosocial/activerecord/backend/impl/mysql/cli/explain.py
"""explain subcommand - MySQL adapter for the shared backend CLI.

The shared ``rhosocial.activerecord.backend.cli.explain`` owns the command,
input modes, explainability checks and exit codes. This module supplies the
MySQL connection flags and backend factories.

MySQL's EXPLAIN grammar takes ``EXPLAIN [ANALYZE] [FORMAT=...]`` and nothing
else. The shared command still offers the PostgreSQL-style option words; this
backend's dialect refuses them by name when they reach SQL generation, so no
option is silently dropped.
"""

from __future__ import annotations

import argparse
from typing import Any

from rhosocial.activerecord.backend.cli import explain as explain_cli
from rhosocial.activerecord.backend.impl.mysql.backend import MySQLBackend
from rhosocial.activerecord.backend.impl.mysql.backend.async_backend import (
    AsyncMySQLBackend,
)

from .connection import add_connection_args, resolve_connection_config_from_args

__all__ = ["MySQLExplainCliAdapter", "create_parser", "handle"]


class MySQLExplainCliAdapter:
    """MySQL's half of the shared explain command."""

    def add_connection_args(self, parser: argparse.ArgumentParser) -> None:
        """Add the MySQL connection flags to *parser*."""
        add_connection_args(parser)

    def open_sync_backend(self, args: argparse.Namespace) -> Any:
        """Return an unconnected MySQL backend for *args*."""
        return MySQLBackend(
            connection_config=resolve_connection_config_from_args(args)
        )

    def open_async_backend(self, args: argparse.Namespace) -> Any:
        """Return an unconnected asynchronous MySQL backend for *args*."""
        return AsyncMySQLBackend(
            connection_config=resolve_connection_config_from_args(args)
        )


_ADAPTER = MySQLExplainCliAdapter()


def create_parser(subparsers):
    """Register the shared ``explain`` command with the MySQL adapter."""
    return explain_cli.register(subparsers, _ADAPTER)


def handle(args):
    """Run one ``explain`` command and translate its exit code to the shell."""
    explain_cli.run_or_exit(args, _ADAPTER)
