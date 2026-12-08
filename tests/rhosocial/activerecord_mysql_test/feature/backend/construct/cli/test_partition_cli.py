# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/cli/test_partition_cli.py
"""Offline tests for the MySQL ``partition`` backend CLI.

The shared runner is exercised through this backend's adapter with a fake
backend, so no server is needed: parser registration, the capability matrix,
a valued plan, a structurally absent plan, the JSON envelope, apply without
confirmation, and the MySQL-only ``reorganize`` verb.
"""

import argparse
import io
import json

import pytest
from rhosocial.activerecord.backend.cli import partition as partition_cli
from rhosocial.activerecord.backend.suggestion import PartitionOperation

from rhosocial.activerecord.backend.impl.mysql.cli import partition as mod
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect


class _Introspector:
    """The two introspector calls the shared runner makes."""

    def clear_cache(self):
        pass

    def get_partition_state(self, name, schema=None):
        return None


class _Backend:
    """A connected-backend stand-in: dialect, introspector and execute log."""

    def __init__(self):
        self.dialect = MySQLDialect(version=(8, 0, 35))
        self.introspector = _Introspector()
        self.executed = []
        self.disconnected = False

    def introspect_and_adapt(self):
        pass

    def execute(self, sql, params=()):
        self.executed.append((sql, params))

    def disconnect(self):
        self.disconnected = True


@pytest.fixture
def backend(monkeypatch):
    fake = _Backend()
    monkeypatch.setattr(mod, "create_backend", lambda args: fake)
    return fake


@pytest.fixture
def parser():
    root = argparse.ArgumentParser()
    subparsers = root.add_subparsers(dest="command", required=True)
    mod.create_parser(subparsers)
    return root


def _run(parser, argv):
    args = parser.parse_args(argv)
    out = io.StringIO()
    code = partition_cli.run(args, mod.ADAPTER, out=out)
    return code, out.getvalue()


def test_parser_registers_partition(parser):
    args = parser.parse_args(["partition", "status"])
    assert args.command == "partition"
    assert args.partition_command == "status"


def test_status_lists_every_operation(parser, backend):
    code, output = _run(parser, ["partition", "status"])
    assert code == partition_cli.EXIT_ACTION
    assert "dialect: MySQL" in output
    for operation in PartitionOperation:
        assert operation.value in output


def test_valued_plan_renders_drop_sql(parser, backend):
    code, output = _run(
        parser,
        [
            "partition",
            "plan",
            "--table",
            "events",
            "--op",
            "drop",
            "--strategy",
            "RANGE",
            "--name",
            "p0",
        ],
    )
    assert code == partition_cli.EXIT_ACTION
    assert "DROP PARTITION" in output
    assert "`p0`" in output


def test_structurally_absent_plan(parser, backend):
    code, output = _run(
        parser,
        [
            "partition",
            "plan",
            "--table",
            "events",
            "--op",
            "merge",
            "--strategy",
            "RANGE",
        ],
    )
    assert code == partition_cli.EXIT_ABSENT
    assert "structurally absent" in output


def test_plan_json_keeps_the_common_envelope(parser, backend):
    code, output = _run(
        parser,
        [
            "partition",
            "plan",
            "--table",
            "events",
            "--op",
            "drop",
            "--strategy",
            "RANGE",
            "--name",
            "p0",
            "--format",
            "json",
        ],
    )
    assert code == partition_cli.EXIT_ACTION
    payload = json.loads(output)
    assert payload["operation"] == "drop"
    assert payload["table"] == "events"
    assert payload["implemented"] is True
    assert payload["sql"][0]["sql"].startswith("ALTER TABLE `events` DROP PARTITION")


def test_apply_without_confirmation_does_not_execute(parser, backend):
    code, output = _run(
        parser,
        [
            "partition",
            "apply",
            "--table",
            "events",
            "--op",
            "table_drop",
            "--strategy",
            "RANGE",
        ],
    )
    assert code == partition_cli.EXIT_USAGE
    assert "pass --yes" in output
    assert backend.executed == []


def test_make_definition_reads_maxvalue_and_numbers():
    dialect = MySQLDialect(version=(8, 0, 35))
    definition = mod.ADAPTER.make_definition(dialect, "p1=MAXVALUE")
    sql, _ = definition.to_sql()
    assert "MAXVALUE" in sql

    numeric = mod.ADAPTER.make_definition(dialect, "p0=100")
    sql, _ = numeric.to_sql()
    assert "VALUES LESS THAN (100)" in sql

    listing = mod.ADAPTER.make_definition(dialect, "p0=1, 2")
    sql, _ = listing.to_sql()
    assert "VALUES IN (1, 2)" in sql


def test_reorganize_extension_verb(parser, backend, capsys):
    args = parser.parse_args(
        [
            "partition",
            "reorganize",
            "--table",
            "events",
            "--source",
            "p0",
            "--into",
            "p0a=100",
            "--into",
            "p0b=MAXVALUE",
        ]
    )
    with pytest.raises(SystemExit) as excinfo:
        mod.handle(args)
    assert excinfo.value.code == partition_cli.EXIT_USAGE
    output = capsys.readouterr().out
    assert "REORGANIZE PARTITION `p0` INTO" in output
    assert "pass --yes" in output
    assert backend.executed == []
