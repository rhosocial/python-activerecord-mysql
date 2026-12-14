# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/cli/test_partition_cli.py
"""Offline tests for the MySQL ``partition`` backend CLI.

The shared runner is exercised through this backend's adapter with a fake
backend, so no server is needed. Every operation MySQL implements is planned
once in each output format, the structurally absent ones are named, refused and
no-action answers are pinned, and ``apply --yes`` is checked to execute a
valued chain and to leave a non-valued one untouched.
"""

import argparse
import io
import json
from typing import NamedTuple

import pytest
from rhosocial.activerecord.backend.cli import partition as partition_cli
from rhosocial.activerecord.backend.suggestion import PartitionOperation

from rhosocial.activerecord.backend.impl.mysql.cli import partition as mod
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect


class _Bound:
    def __init__(self, name):
        self.name = name


class _State:
    def __init__(self, names):
        self.bounds = [_Bound(name) for name in names]


class _Introspector:
    """The two introspector calls the shared runner makes."""

    def __init__(self, backend):
        self._backend = backend

    def clear_cache(self):
        pass

    def get_partition_state(self, name, schema=None, include_stats=False):
        if not self._backend.partitions:
            return None
        return _State(self._backend.partitions)


class _Backend:
    """A connected-backend stand-in: dialect, introspector and execute log."""

    def __init__(self):
        self.dialect = MySQLDialect(version=(8, 0, 35))
        self.partitions = []
        self.introspector = _Introspector(self)
        self.executed = []
        self.disconnected = False

    def introspect_and_adapt(self):
        pass

    def execute(self, sql, params=()):
        self.executed.append((sql, params))
        # The fake consumes the listed partitions so ``apply`` sees a change.
        self.partitions = []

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


class PlanCase(NamedTuple):
    """One ``partition plan`` invocation and the answer it must render."""

    name: str
    operation: str
    argv: tuple
    exit_code: int
    status: str
    state: str
    markers: tuple = ()
    alternatives: tuple = ()


#: One case per operation MySQL implements, plus the branches of the same
#: operation that answer differently (add via reorganize, drop without names,
#: drop on HASH, retention with no candidates and with no cutoff).
PLAN_CASES = [
    PlanCase(
        "build-valued",
        "build",
        ("--op", "build", "--strategy", "RANGE", "--key", "id", "--definition", "p0=100"),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("PARTITION BY RANGE", "VALUES LESS THAN (100)"),
    ),
    PlanCase(
        "add-valued",
        "add",
        ("--op", "add", "--strategy", "RANGE", "--definition", "p0=100"),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("ADD PARTITION", "VALUES LESS THAN (100)"),
    ),
    PlanCase(
        "add-reorganize",
        "add",
        ("--op", "add", "--strategy", "RANGE", "--source", "p0", "--target", "p0a=100"),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("REORGANIZE PARTITION",),
    ),
    PlanCase(
        "drop-valued",
        "drop",
        ("--op", "drop", "--strategy", "RANGE", "--name", "p0"),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("DROP PARTITION `p0`",),
    ),
    PlanCase(
        "drop-no-names",
        "drop",
        ("--op", "drop", "--strategy", "RANGE"),
        partition_cli.EXIT_NO_ACTION,
        "satisfied",
        "absent",
    ),
    PlanCase(
        "drop-hash-refused",
        "drop",
        ("--op", "drop", "--strategy", "HASH", "--name", "p0"),
        partition_cli.EXIT_REFUSED,
        "refused",
        "absent",
        alternatives=("coalesce",),
    ),
    PlanCase(
        "truncate-valued",
        "truncate",
        ("--op", "truncate", "--strategy", "RANGE", "--name", "p0"),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("TRUNCATE PARTITION `p0`",),
    ),
    PlanCase(
        "detach-valued",
        "detach",
        ("--op", "detach", "--strategy", "RANGE", "--name", "p0", "--target-table", "archive"),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("EXCHANGE PARTITION `p0` WITH TABLE `archive`", "DROP PARTITION `p0`"),
    ),
    PlanCase(
        "attach-refused",
        "attach",
        ("--op", "attach", "--strategy", "RANGE", "--name", "p0"),
        partition_cli.EXIT_REFUSED,
        "refused",
        "absent",
        alternatives=("add", "exchange"),
    ),
    PlanCase(
        "exchange-valued",
        "exchange",
        ("--op", "exchange", "--strategy", "RANGE", "--name", "p0", "--target-table", "archive"),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("EXCHANGE PARTITION `p0` WITH TABLE `archive`",),
    ),
    PlanCase(
        "split-valued",
        "split",
        ("--op", "split", "--strategy", "RANGE", "--source", "p0", "--target", "p0a=100"),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("REORGANIZE PARTITION `p0` INTO",),
    ),
    PlanCase(
        "coalesce-valued",
        "coalesce",
        ("--op", "coalesce", "--strategy", "HASH", "--count", "2"),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("COALESCE PARTITION 2",),
    ),
    PlanCase(
        "remove-partitioning-valued",
        "remove_partitioning",
        ("--op", "remove_partitioning", "--strategy", "RANGE"),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("REMOVE PARTITIONING",),
    ),
    PlanCase(
        "move-refused",
        "move",
        ("--op", "move", "--strategy", "RANGE", "--name", "p0"),
        partition_cli.EXIT_REFUSED,
        "refused",
        "absent",
        alternatives=("rebuild",),
    ),
    PlanCase(
        "analyze-valued",
        "analyze",
        ("--op", "analyze", "--strategy", "RANGE", "--name", "p0"),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("ANALYZE PARTITION `p0`",),
    ),
    PlanCase(
        "check-valued",
        "check",
        ("--op", "check", "--strategy", "RANGE", "--name", "p0"),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("CHECK PARTITION `p0`",),
    ),
    PlanCase(
        "optimize-valued",
        "optimize",
        ("--op", "optimize", "--strategy", "RANGE", "--name", "p0"),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("OPTIMIZE PARTITION `p0`",),
    ),
    PlanCase(
        "rebuild-valued",
        "rebuild",
        ("--op", "rebuild", "--strategy", "RANGE", "--name", "p0"),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("REBUILD PARTITION `p0`",),
    ),
    PlanCase(
        "repair-valued",
        "repair",
        ("--op", "repair", "--strategy", "RANGE", "--name", "p0"),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("REPAIR PARTITION `p0`",),
    ),
    PlanCase(
        "retention-valued",
        "retention",
        (
            "--op",
            "retention",
            "--strategy",
            "RANGE",
            "--definition",
            "p0=2025-01-01",
            "--definition",
            "p1=2026-06-01",
            "--cutoff",
            "2026-01-01",
        ),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("DROP PARTITION `p0`",),
    ),
    PlanCase(
        "retention-no-candidates",
        "retention",
        (
            "--op",
            "retention",
            "--strategy",
            "RANGE",
            "--definition",
            "p0=2025-01-01",
            "--cutoff",
            "2020-01-01",
        ),
        partition_cli.EXIT_NO_ACTION,
        "satisfied",
        "absent",
    ),
    PlanCase(
        "retention-no-cutoff-refused",
        "retention",
        ("--op", "retention", "--strategy", "RANGE", "--definition", "p0=2025-01-01"),
        partition_cli.EXIT_REFUSED,
        "refused",
        "absent",
        alternatives=("retention",),
    ),
    PlanCase(
        "table-drop-valued",
        "table_drop",
        ("--op", "table_drop"),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("DROP TABLE `events`",),
    ),
    PlanCase(
        "sub-split-valued",
        "sub_split",
        ("--op", "sub_split", "--strategy", "RANGE", "--source", "p0", "--target", "p0a=100"),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("REORGANIZE PARTITION `p0` INTO",),
    ),
    PlanCase(
        "sub-merge-valued",
        "sub_merge",
        (
            "--op",
            "sub_merge",
            "--strategy",
            "RANGE",
            "--name",
            "p0",
            "--name",
            "p1",
            "--target",
            "p0=200",
        ),
        partition_cli.EXIT_ACTION,
        "satisfied",
        "valued",
        ("REORGANIZE PARTITION `p0`, `p1` INTO",),
    ),
]

#: Operations in the shared vocabulary that MySQL's suggestion layer does not
#: implement at all; the CLI reports them as structurally absent.
STRUCTURALLY_ABSENT = (
    "merge",
    "sub_add",
    "sub_drop",
    "sub_move",
    "sub_exchange",
    "sub_coalesce",
)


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


def test_the_audit_covers_every_shared_operation():
    assert len(PartitionOperation) == 26
    planned = {case.operation for case in PLAN_CASES}
    assert planned | set(STRUCTURALLY_ABSENT) == {
        operation.value for operation in PartitionOperation
    }
    assert planned.isdisjoint(STRUCTURALLY_ABSENT)


@pytest.mark.parametrize("output_format", ["table", "json"])
@pytest.mark.parametrize("case", PLAN_CASES, ids=[case.name for case in PLAN_CASES])
def test_plan_answers_each_operation(parser, backend, case, output_format):
    code, output = _run(
        parser,
        ["partition", "plan", "--table", "events", *case.argv, "--format", output_format],
    )
    assert code == case.exit_code
    if output_format == "json":
        payload = json.loads(output)
        assert payload["operation"] == case.operation
        assert payload["status"] == case.status
        assert payload["state"] == case.state
        assert payload["alternatives"] == list(case.alternatives)
        rendered = " ".join(statement["sql"] for statement in payload["sql"])
    else:
        assert f"{case.operation}: {case.status} / {case.state}" in output
        if case.alternatives:
            assert "alternatives: " + ", ".join(case.alternatives) in output
        rendered = output
    for marker in case.markers:
        assert marker in rendered


@pytest.mark.parametrize("output_format", ["table", "json"])
@pytest.mark.parametrize("operation", STRUCTURALLY_ABSENT)
def test_structurally_absent_operations(parser, backend, operation, output_format):
    code, output = _run(
        parser,
        [
            "partition",
            "plan",
            "--table",
            "events",
            "--op",
            operation,
            "--strategy",
            "RANGE",
            "--format",
            output_format,
        ],
    )
    assert code == partition_cli.EXIT_ABSENT
    if output_format == "json":
        payload = json.loads(output)
        assert payload["operation"] == operation
        assert payload["implemented"] is False
    else:
        assert f"{operation}: structurally absent" in output


@pytest.mark.parametrize("output_format", ["table", "json"])
def test_apply_yes_executes_a_valued_chain(parser, backend, output_format):
    backend.partitions = ["p0"]
    code, output = _run(
        parser,
        [
            "partition",
            "apply",
            "--table",
            "events",
            "--op",
            "drop",
            "--strategy",
            "RANGE",
            "--name",
            "p0",
            "--yes",
            "--format",
            output_format,
        ],
    )
    assert code == partition_cli.EXIT_ACTION
    assert backend.executed == [("ALTER TABLE `events` DROP PARTITION `p0`", ())]
    if output_format == "json":
        payload = json.loads(output)
        assert payload["applied"] is True
        assert payload["partitions_before"] == ["p0"]
        assert payload["partitions_after"] == []
    else:
        assert "applied: partitions before=['p0'] after=[]" in output


@pytest.mark.parametrize("output_format", ["table", "json"])
@pytest.mark.parametrize(
    "argv, expected",
    [
        pytest.param(
            ("--op", "analyze", "--strategy", "RANGE"),
            partition_cli.EXIT_NO_ACTION,
            id="no-action",
        ),
        pytest.param(
            ("--op", "attach", "--strategy", "RANGE", "--name", "p0"),
            partition_cli.EXIT_REFUSED,
            id="refused",
        ),
        pytest.param(
            ("--op", "merge", "--strategy", "RANGE"),
            partition_cli.EXIT_ABSENT,
            id="absent",
        ),
    ],
)
def test_apply_yes_does_not_execute_without_a_value(parser, backend, argv, expected, output_format):
    code, output = _run(
        parser,
        ["partition", "apply", "--table", "events", *argv, "--yes", "--format", output_format],
    )
    assert code == expected
    assert backend.executed == []
    if output_format == "json":
        assert "applied" not in json.loads(output)
    else:
        assert "applied:" not in output


@pytest.mark.parametrize("output_format", ["table", "json"])
def test_apply_without_confirmation_does_not_execute(parser, backend, output_format):
    code, output = _run(
        parser,
        [
            "partition",
            "apply",
            "--table",
            "events",
            "--op",
            "table_drop",
            "--format",
            output_format,
        ],
    )
    assert code == partition_cli.EXIT_USAGE
    assert backend.executed == []
    if output_format == "json":
        payload = json.loads(output)
        assert payload["applied"] is False
        assert "pass --yes" in payload["note"]
    else:
        assert "pass --yes" in output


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


@pytest.mark.parametrize("output_format", ["table", "json"])
def test_reorganize_extension_executes_with_yes(parser, backend, capsys, output_format):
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
            "--yes",
            "--format",
            output_format,
        ]
    )
    mod.handle(args)
    assert len(backend.executed) == 1
    sql, params = backend.executed[0]
    assert "REORGANIZE PARTITION `p0` INTO" in sql
    assert params == ()
    output = capsys.readouterr().out
    if output_format == "json":
        payload = json.loads(output)
        assert payload["operation"] == "reorganize"
        assert payload["source"] == "p0"
        assert payload["sql"].startswith("ALTER TABLE `events` REORGANIZE PARTITION")
    else:
        assert "reorganize: ALTER TABLE `events` REORGANIZE PARTITION" in output
