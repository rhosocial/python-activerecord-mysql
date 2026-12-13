# src/rhosocial/activerecord/backend/impl/mysql/cli/partition.py
"""MySQL's adapter for the shared backend ``partition`` command.

The vocabulary, request construction, rendering and exit codes live in
:mod:`rhosocial.activerecord.backend.cli.partition`; this module supplies the
MySQL answers: connection flags from :mod:`.connection`, a ``MySQLBackend``
factory, ``Table``/partition-definition nodes built from this backend's
expression classes, and the ``reorganize`` verb -- MySQL's REORGANIZE
PARTITION mechanism has no word in the shared operation vocabulary, so it is
registered as a MySQL-only extension under the same group.
"""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal
from typing import Any, Optional, TextIO

from rhosocial.activerecord.backend.cli import partition as partition_cli
from rhosocial.activerecord.backend.errors import ConnectionError, QueryError
from rhosocial.activerecord.backend.expression import Column
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    PartitionDefinitionExpression,
)
from rhosocial.activerecord.backend.suggestion import (
    PartitionStrategy,
    PartitionSubpartition,
)

from rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition import (
    MySQLPartitionMaxValue,
    MySQLPartitionValue,
    MySQLReorganizePartitionExpression,
)

from .connection import add_connection_args, create_backend


class _UsageError(ValueError):
    """A command-line value this backend cannot turn into an expression."""


def _number_kind(text: str) -> Optional[str]:
    """Classify a signed integer or decimal literal by scanning characters.

    Returns ``"int"``, ``"decimal"`` or ``None``. This backend's source must not
    import the regular-expression module, so the check is a character scan
    rather than a pattern (the same rule as ``impl/mysql/_scan.py``).
    """
    index = 0
    if index < len(text) and text[index] in "+-":
        index += 1
    digits = 0
    while index < len(text) and text[index].isdigit():
        index += 1
        digits += 1
    decimal = False
    if index < len(text) and text[index] == ".":
        decimal = True
        index += 1
        while index < len(text) and text[index].isdigit():
            index += 1
            digits += 1
    if digits == 0:
        return None
    if index < len(text) and text[index] in "eE":
        decimal = True
        index += 1
        if index < len(text) and text[index] in "+-":
            index += 1
        exponent_digits = 0
        while index < len(text) and text[index].isdigit():
            index += 1
            exponent_digits += 1
        if exponent_digits == 0:
            return None
    if index != len(text):
        return None
    return "decimal" if decimal else "int"


def _parse_value(dialect: Any, text: str) -> Any:
    """Turn one boundary token into a MySQL partition value expression.

    ``MAXVALUE`` is the grammar token, ``NULL`` is SQL null, a quoted token is
    kept as a string, a bare integer/decimal is a number (so a RANGE bound is
    not rendered as a quoted string), and anything else is a string literal.
    """
    word = text.strip()
    if not word:
        raise _UsageError("empty partition boundary value")
    if word.upper() == "MAXVALUE":
        return MySQLPartitionMaxValue(dialect)
    if word.upper() == "NULL":
        return MySQLPartitionValue(dialect, None)
    if len(word) >= 2 and word[0] == word[-1] and word[0] in "'\"":
        return MySQLPartitionValue(dialect, word[1:-1])
    kind = _number_kind(word)
    if kind == "int":
        return MySQLPartitionValue(dialect, int(word))
    if kind == "decimal":
        return MySQLPartitionValue(dialect, Decimal(word))
    return MySQLPartitionValue(dialect, word)


class MySQLPartitionCliAdapter:
    """What the shared partition command needs from the MySQL backend."""

    def add_connection_args(self, parser: argparse.ArgumentParser) -> None:
        """Add MySQL connection flags to *parser*."""
        add_connection_args(parser)

    def open_backend(self, args: argparse.Namespace) -> Any:
        """Return a connected, introspected MySQL backend for *args*."""
        if getattr(args, "is_async", False):
            raise _UsageError("the partition command is synchronous; drop --async")
        return create_backend(args)

    def resolve_table(self, backend: Any, args: argparse.Namespace) -> Table:
        """Return the ``Table`` named by ``--table``/``--catalog``.

        MySQL has exactly one namespace level -- the database, carried in the
        ``catalog_name`` slot -- so ``--schema`` is refused by name instead of
        being silently reinterpreted. A dotted ``--table`` is split into
        database and table, matching the qualified name a user already writes
        in SQL.
        """
        if getattr(args, "schema", None):
            raise _UsageError(
                "MySQL has no schema level: pass --catalog (the database) instead of --schema"
            )
        catalog = getattr(args, "catalog", None)
        name = args.table
        if catalog is None and "." in name:
            catalog, _, name = name.partition(".")
        return Table(backend.dialect, name, catalog_name=catalog)

    def state_schema(self, table):
        """MySQL's database is the catalog slot the introspector calls schema."""
        return getattr(table, "catalog_name", None) or getattr(table, "schema_name", None)

    def make_definition(self, dialect: Any, text: str) -> PartitionDefinitionExpression:
        """Turn ``NAME=VALUE`` into a MySQL partition definition node.

        ``VALUE`` is one boundary token (``100``, ``MAXVALUE``, ``'abc'``).
        A parenthesised tuple ``NAME=(1, 2)`` becomes a multi-column
        ``VALUES LESS THAN`` bound, and a comma-separated list ``NAME=1, 2``
        becomes ``VALUES IN`` -- the LIST spelling. One token remains the
        ordinary ``VALUES LESS THAN`` definition.
        """
        name, separator, raw = text.partition("=")
        name = name.strip()
        raw = raw.strip()
        if not separator or not name or not raw:
            raise _UsageError(f"partition definition {text!r} is not NAME=VALUE")
        if raw.startswith("(") and raw.endswith(")"):
            values = [_parse_value(dialect, item) for item in raw[1:-1].split(",")]
            return PartitionDefinitionExpression(dialect, name, less_than=values)
        if "," in raw:
            values = [_parse_value(dialect, item) for item in raw.split(",")]
            return PartitionDefinitionExpression(dialect, name, in_values=values)
        return PartitionDefinitionExpression(dialect, name, less_than=[_parse_value(dialect, raw)])

    def make_subpartition(self, dialect: Any, text: str) -> Optional[PartitionSubpartition]:
        """Turn ``STRATEGY:KEYS:COUNT`` into a ``PartitionSubpartition``.

        ``KEYS`` is a comma-separated column list and ``COUNT`` may be
        omitted. The strategy word is kept in the shared vocabulary; the
        build suggestion refuses RANGE/LIST subpartitioning by name, because
        MySQL only spells HASH/KEY (and their LINEAR variants).
        """
        parts = text.split(":")
        if len(parts) not in (2, 3) or not parts[1].strip():
            raise _UsageError(f"subpartition {text!r} is not STRATEGY:KEYS[:COUNT]")
        try:
            strategy = PartitionStrategy(parts[0].strip().upper())
        except ValueError as error:
            raise _UsageError(f"{parts[0]!r} is not a partition strategy") from error
        keys = tuple(Column(dialect, key.strip()) for key in parts[1].split(",") if key.strip())
        count = None
        if len(parts) == 3 and parts[2].strip():
            try:
                count = int(parts[2])
            except ValueError as error:
                raise _UsageError(f"subpartition count {parts[2]!r} is not an integer") from error
        return PartitionSubpartition(strategy=strategy, keys=keys, count=count)


ADAPTER = MySQLPartitionCliAdapter()


def _add_table_args(parser: argparse.ArgumentParser) -> None:
    """Add the table flags the shared command also accepts."""
    parser.add_argument("--table", required=True, help="Table name, optionally qualified")
    parser.add_argument("--schema", default=None, help="Schema override (refused by MySQL)")
    parser.add_argument("--catalog", default=None, help="Database override")


def _register_extra(verbs: Any, adapter: MySQLPartitionCliAdapter) -> None:
    """Register MySQL-only verbs under the shared ``partition`` group."""
    reorganize = verbs.add_parser(
        "reorganize",
        help="ALTER TABLE ... REORGANIZE PARTITION (MySQL-only mechanism)",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog="""Examples:
  # Rewrite one partition into two, printing the statement
  %(prog)s --table events --source p0 --into p0a=100 --into p0b=MAXVALUE

  # Execute it after reviewing the SQL
  %(prog)s --table events --source p0 --into p0a=100 --into p0b=MAXVALUE --yes
""",
    )
    _add_table_args(reorganize)
    reorganize.add_argument(
        "--source",
        required=True,
        help="Existing partition name to reorganize",
    )
    reorganize.add_argument(
        "--into",
        action="append",
        default=[],
        required=True,
        metavar="NAME=VALUE",
        help="Replacement partition definition; repeat for each new partition",
    )
    reorganize.add_argument("--format", choices=("table", "json"), default="table")
    reorganize.add_argument("--yes", action="store_true", help="Confirm execution")
    adapter.add_connection_args(reorganize)


def create_parser(subparsers: Any) -> None:
    """Register the ``partition`` group and MySQL's extension verbs."""
    partition_cli.register(subparsers, ADAPTER, extra=_register_extra)


def _table_label(table: Table) -> str:
    parts = [table.catalog_name, table.schema_name, table.name]
    return ".".join(str(part) for part in parts if part)


def _run_reorganize(args: argparse.Namespace, out: Optional[TextIO] = None) -> int:
    """Handle the MySQL-only ``reorganize`` verb."""
    if out is None:
        out = sys.stdout
    backend = ADAPTER.open_backend(args)
    try:
        dialect = backend.dialect
        try:
            backend.introspect_and_adapt()
            dialect = backend.dialect
        except Exception:  # noqa: BLE001 -- an unadapted dialect still renders
            pass
        table = ADAPTER.resolve_table(backend, args)
        into = [ADAPTER.make_definition(dialect, text) for text in args.into]
        expression = MySQLReorganizePartitionExpression(dialect, table, args.source, into)
        sql, params = expression.to_sql()
        if args.format == "json":
            print(
                json.dumps(
                    {
                        "operation": "reorganize",
                        "table": _table_label(table),
                        "source": args.source,
                        "sql": sql,
                        "params": list(params),
                    },
                    indent=2,
                ),
                file=out,
            )
        else:
            print(f"reorganize: {sql}", file=out)
            if params:
                print(f"  params: {tuple(params)}", file=out)
        if not args.yes:
            print("not applied: pass --yes to execute the statement", file=out)
            return partition_cli.EXIT_USAGE
        backend.execute(sql, params)
        return partition_cli.EXIT_ACTION
    finally:
        backend.disconnect()


def handle(args: argparse.Namespace) -> None:
    """Handle one ``partition`` invocation.

    Shared verbs go through :func:`partition_cli.run`; MySQL's extension
    verbs dispatch here because the shared runner does not know them. A
    non-zero exit code is raised, so ``__main__`` propagates it.
    """
    try:
        if args.partition_command == "reorganize":
            code = _run_reorganize(args)
        else:
            code = partition_cli.run(args, ADAPTER)
    except _UsageError as error:
        print(f"Error: {error}", file=sys.stderr)
        raise SystemExit(partition_cli.EXIT_USAGE) from None
    except (ConnectionError, QueryError) as error:
        print(f"Error: {error}", file=sys.stderr)
        raise SystemExit(partition_cli.EXIT_EXECUTION) from None
    if code:
        raise SystemExit(code)


__all__ = [
    "ADAPTER",
    "MySQLPartitionCliAdapter",
    "create_parser",
    "handle",
]
