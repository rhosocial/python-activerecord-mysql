# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/cli/test_explain_cli.py
"""Offline tests for the MySQL ``explain`` backend CLI.

The shared runner is exercised through this backend's adapter with fake backends,
so no server is needed: parser registration and help surface, the MySQL adapter's
backend factories, sync and async dispatch through ``backend.execute``, and the
MySQL-specific refusal of an option word its grammar does not parse.
"""

import argparse
import io
import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from rhosocial.activerecord.backend.cli import explain as explain_cli
from rhosocial.activerecord.backend.schema import StatementType

from rhosocial.activerecord.backend.impl.mysql.cli import explain as mod
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect
from support.rich_env import no_rich

pytestmark = no_rich


class _Backend:
    """A connected-backend stand-in: dialect, lifecycle and execute log."""

    def __init__(self):
        self.dialect = MySQLDialect(version=(8, 0, 35))
        self._connection = object()
        self.executed = []
        self.disconnected = False

    def connect(self):
        pass

    def introspect_and_adapt(self):
        pass

    def execute(self, sql, params=None, *, options=None):
        self.executed.append((sql, params, options))
        return SimpleNamespace(
            data=[{"id": 1, "select_type": "SIMPLE", "table": "users"}],
            duration=0.01,
        )

    def disconnect(self):
        self.disconnected = True
        self._connection = None


class _AsyncBackend(_Backend):
    """The same stand-in with the async lifecycle the shared runner awaits."""

    async def connect(self):
        pass

    async def introspect_and_adapt(self):
        pass

    async def execute(self, sql, params=None, *, options=None):
        self.executed.append((sql, params, options))
        return SimpleNamespace(
            data=[{"id": 1, "select_type": "SIMPLE", "table": "users"}],
            duration=0.01,
        )

    async def disconnect(self):
        self.disconnected = True
        self._connection = None


@pytest.fixture
def parser():
    root = argparse.ArgumentParser(prog="mysql")
    subparsers = root.add_subparsers(dest="command", required=True)
    mod.create_parser(subparsers)
    return root


def _run(parser, argv):
    """Parse *argv* and run the shared command against the patched backend."""
    args = parser.parse_args(argv)
    out = io.StringIO()
    code = explain_cli.run(args, mod._ADAPTER, out=out)
    return code, out.getvalue()


def _patch_sync(monkeypatch, backend):
    monkeypatch.setattr(mod._ADAPTER, "open_sync_backend", lambda args: backend)


def _patch_async(monkeypatch, backend):
    monkeypatch.setattr(mod._ADAPTER, "open_async_backend", lambda args: backend)


# ---------------------------------------------------------------------------
# parser registration and help
# ---------------------------------------------------------------------------


class TestCreateParser:
    def test_registers_explain(self, parser):
        args = parser.parse_args(["explain", "SELECT 1"])
        assert args.command == "explain"
        assert args.sql == "SELECT 1"
        assert args.named_query is None
        assert args.file is None
        assert args.output == "table"
        assert args.analyze is False
        assert args.plan_format is None
        assert args.is_async is False

    def test_shared_flags_are_available(self, parser):
        args = parser.parse_args(
            [
                "explain",
                "--analyze",
                "--verbose",
                "--costs",
                "off",
                "--buffers",
                "--timing",
                "--settings",
                "--wal",
                "--plan-format",
                "json",
                "--dry-run",
                "--force",
                "--param",
                "limit=1",
                "--named-query",
                "myapp.queries.users",
                "--async",
                "SELECT 1",
            ]
        )
        assert args.analyze is True
        assert args.verbose is True
        assert args.costs == "off"
        assert args.buffers is True
        assert args.timing is True
        assert args.settings is True
        assert args.wal is True
        assert args.plan_format == "json"
        assert args.dry_run is True
        assert args.force is True
        assert args.params == ["limit=1"]
        assert args.named_query == "myapp.queries.users"
        assert args.is_async is True

    def test_help_lists_the_command_surface(self, parser, capsys):
        with pytest.raises(SystemExit) as excinfo:
            parser.parse_args(["explain", "--help"])
        assert excinfo.value.code == 0
        output = capsys.readouterr().out
        for flag in (
            "--analyze",
            "--plan-format",
            "--named-query",
            "--dry-run",
            "--host",
            "--async",
        ):
            assert flag in output

    def test_main_parser_accepts_explain(self):
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        args = parse_args(["explain", "--costs", "off", "SELECT 1"])
        assert args.command == "explain"
        assert args.costs == "off"


# ---------------------------------------------------------------------------
# adapter factories
# ---------------------------------------------------------------------------


class TestAdapterFactories:
    def test_sync_factory_uses_resolved_config(self, monkeypatch):
        config = object()
        backend_cls = MagicMock()
        monkeypatch.setattr(mod, "resolve_connection_config_from_args", lambda args: config)
        monkeypatch.setattr(mod, "MySQLBackend", backend_cls)

        backend = mod._ADAPTER.open_sync_backend(argparse.Namespace())

        backend_cls.assert_called_once_with(connection_config=config)
        assert backend is backend_cls.return_value

    def test_async_factory_uses_resolved_config(self, monkeypatch):
        config = object()
        backend_cls = MagicMock()
        monkeypatch.setattr(mod, "resolve_connection_config_from_args", lambda args: config)
        monkeypatch.setattr(mod, "AsyncMySQLBackend", backend_cls)

        backend = mod._ADAPTER.open_async_backend(argparse.Namespace())

        backend_cls.assert_called_once_with(connection_config=config)
        assert backend is backend_cls.return_value


# ---------------------------------------------------------------------------
# dispatch through the shared runner
# ---------------------------------------------------------------------------


class TestDispatch:
    def test_sync_sql_is_explained_through_execute(self, parser, monkeypatch):
        backend = _Backend()
        _patch_sync(monkeypatch, backend)

        code, output = _run(parser, ["explain", "-o", "json", "SELECT * FROM users"])

        assert code == explain_cli.EXIT_ACTION
        assert len(backend.executed) == 1
        sql, params, options = backend.executed[0]
        assert sql == "EXPLAIN SELECT * FROM users"
        assert params == ()
        assert options.stmt_type is StatementType.EXPLAIN
        assert backend.disconnected is True
        payload = json.loads(output)
        assert payload[0]["table"] == "users"

    def test_plan_format_json_is_rendered(self, parser, monkeypatch):
        backend = _Backend()
        _patch_sync(monkeypatch, backend)

        code, _ = _run(parser, ["explain", "--plan-format", "json", "SELECT 1"])

        assert code == explain_cli.EXIT_ACTION
        assert backend.executed[0][0] == "EXPLAIN FORMAT=JSON SELECT 1"

    def test_dry_run_prints_sql_without_executing(self, parser, monkeypatch):
        backend = _Backend()
        _patch_sync(monkeypatch, backend)

        code, output = _run(parser, ["explain", "--dry-run", "SELECT 1"])

        assert code == explain_cli.EXIT_ACTION
        assert backend.executed == []
        assert "EXPLAIN SELECT 1" in output
        assert "Params: ()" in output

    def test_async_sql_is_explained_through_execute(self, parser, monkeypatch):
        backend = _AsyncBackend()
        _patch_async(monkeypatch, backend)

        code, _ = _run(parser, ["explain", "--async", "-o", "json", "SELECT 1"])

        assert code == explain_cli.EXIT_ACTION
        assert backend.executed[0][0] == "EXPLAIN SELECT 1"
        assert backend.disconnected is True

    def test_handle_translates_usage_error_to_exit(self, parser, monkeypatch):
        backend = _Backend()
        _patch_sync(monkeypatch, backend)

        args = parser.parse_args(["explain", "EXPLAIN SELECT 1"])
        with pytest.raises(SystemExit) as excinfo:
            mod.handle(args)
        assert excinfo.value.code == explain_cli.EXIT_USAGE


# ---------------------------------------------------------------------------
# MySQL-specific refusals
# ---------------------------------------------------------------------------


class TestUnsupportedOptions:
    def test_costs_off_is_refused_by_the_dialect(self, parser, monkeypatch, capsys):
        backend = _Backend()
        _patch_sync(monkeypatch, backend)

        code, _ = _run(parser, ["explain", "--costs", "off", "SELECT 1"])

        assert code == explain_cli.EXIT_REFUSED
        assert backend.executed == []
        assert "EXPLAIN COSTS OFF" in capsys.readouterr().err

    def test_verbose_is_refused_by_the_dialect(self, parser, monkeypatch, capsys):
        backend = _Backend()
        _patch_sync(monkeypatch, backend)

        code, _ = _run(parser, ["explain", "--verbose", "SELECT 1"])

        assert code == explain_cli.EXIT_REFUSED
        assert backend.executed == []
        assert "EXPLAIN VERBOSE" in capsys.readouterr().err

    def test_plan_format_xml_is_refused_by_the_dialect(self, parser, monkeypatch, capsys):
        backend = _Backend()
        _patch_sync(monkeypatch, backend)

        code, _ = _run(parser, ["explain", "--plan-format", "xml", "SELECT 1"])

        assert code == explain_cli.EXIT_REFUSED
        assert backend.executed == []
        assert "EXPLAIN FORMAT=XML" in capsys.readouterr().err
