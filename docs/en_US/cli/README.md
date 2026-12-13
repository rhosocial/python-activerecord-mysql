# Command-Line Interface

## Overview

The MySQL backend ships a command-line interface for running SQL, reading the
server's catalogue, inspecting the dialect and maintaining partitions without
writing Python code. Ten subcommands are registered, in two groups:

| Group | Commands |
|-------|----------|
| Backend-specific | `info`, `query`, `introspect`, `status`, `partition` |
| Core inherited | `named-expression`, `named-procedure`, `named-procedure-graph`, `named-migration`, `named-connection` |

The first group talks to MySQL (or, for `info`, to the dialect object alone).
The second group is the shared named-object framework from the core library:
each backend ships the same five commands, and only the connection factory
behind them differs.

`info` and `introspect` answer different questions: `info` reports what the
**dialect** can do, `introspect` reports what the **connected server** holds.
The distinction and the capability-surface output are covered in
[Inspecting Dialect Support](../cli.md).

## Invocation

Installing the package registers the `rhosocial-activerecord-mysql` console
script (declared in `pyproject.toml`). The module entry point is equivalent and
does not need the script on `PATH`:

```bash
rhosocial-activerecord-mysql --help
python -m rhosocial.activerecord.backend.impl.mysql --help
```

Both forms take a subcommand and its options:

```bash
python -m rhosocial.activerecord.backend.impl.mysql <command> [options]
```

Running with no subcommand prints the command list to stderr and exits with
code 1. Every subcommand has its own `--help` with examples.

## Common arguments

Commands that accept connection flags share the same set. Defaults and
environment variables come from the argument definitions, not from the help
string alone.

| Argument | Default | Environment variable |
|----------|---------|----------------------|
| `--host` | `localhost` | `MYSQL_HOST` |
| `--port` | `3306` | `MYSQL_PORT` |
| `--database` | none | `MYSQL_DATABASE` |
| `--user` | `root` | `MYSQL_USER` |
| `--password` | empty string | `MYSQL_PASSWORD` |
| `--charset` | `utf8mb4` | `MYSQL_CHARSET` |
| `--ssl` | `auto` | not read from the environment |
| `--async` | off | — |
| `--named-connection QUALIFIED_NAME` | none | — |
| `--conn-param KEY=VALUE` | none; repeatable | — |
| `-o`, `--output` | `table` | — |
| `--rich-ascii` | off | — |

Notes:

- `--ssl` accepts `auto`, `require`, `verify-ca`, `verify-full`, `disabled`.
  Only `disabled` is mapped onto the connection config (`ssl_disabled=True`);
  the other four modes leave the backend's default SSL behaviour in place.
- `--async` switches the command to `AsyncMySQLBackend`. It exists on the
  connection-taking commands; `named-connection` does not connect and does not
  accept it, and `info` accepts it for argument uniformity but does not switch
  backends.
- `--conn-param` is an override for a named connection. Without
  `--named-connection` the parsed pairs are not used to build the config.
- `--database` is optional in general, but `introspect` and `status` require it
  (or a named connection) and exit with code 1 when neither is given.

### Output formats

`-o` selects the renderer. The available set depends on the command:

| Format | `query`, `introspect`, `status`, `named-*` | `info` | Behaviour |
|--------|--------------------------------------------|--------|-----------|
| `table` | yes (default) | yes (default) | Requires `rich`; without it the run falls back to `json` |
| `json` | yes | yes | Structured output |
| `csv` | yes | no | Record rows |
| `tsv` | yes | no | Record rows |

Two shape exceptions matter when scripting:

- `info` offers only `table` and `json`, because its payload is a nested
  report rather than a row set.
- `status all` produces a nested overview; asking for `csv` or `tsv` there
  falls back to `json`.

Do not parse the `table` rendering. Request `-o json` when another program
reads the result.

## Backend-specific commands

### info — environment and capability report

`info` does not require a database. With no `--database` and no
`--named-connection` it builds `MySQLDialect` from `--version` (default
`8.0.0`) and reports the capability surface offline. If a database is given it
connects, runs `introspect_and_adapt()`, reads the server version and, through
the status introspector, `SHOW VARIABLES`; if the connection fails it logs a
warning and falls back to the constructed dialect.

```bash
python -m rhosocial.activerecord.backend.impl.mysql info
python -m rhosocial.activerecord.backend.impl.mysql info --version 5.7.8
python -m rhosocial.activerecord.backend.impl.mysql info -v
python -m rhosocial.activerecord.backend.impl.mysql info -vv -o json
python -m rhosocial.activerecord.backend.impl.mysql info --database mydb --host 127.0.0.1 --user root
```

`-v` adds the per-family detail and the difference list; `-vv` adds one line
per member. The JSON report has these keys:

| Key | Content |
|-----|---------|
| `database` | `type`, `version`, `version_tuple`, `connected` |
| `server` | `version`, `variables`, `source`, `connected` |
| `features` | Reserved for backend-specific extras (currently empty) |
| `capabilities` | support matrix grouped by protocol family |
| `capability_surface` | group-level provenance view; member detail only at `-vv` |
| `suggestions` | the suggestion-support protocols the dialect implements |
| `protocols` | compatibility alias of `capabilities` |

`--version` only affects the offline fallback; once connected, the server's
reported version is used.

### query — execute one SQL statement

`query` connects, executes, renders the result and disconnects. The statement
may be the positional `sql`, a file passed with `-f/--file`, or standard input
when stdin is not a terminal.

```bash
python -m rhosocial.activerecord.backend.impl.mysql query \
  --host 127.0.0.1 --port 3306 --database mydb --user root --password secret \
  "SELECT 1"

python -m rhosocial.activerecord.backend.impl.mysql query \
  --database mydb -f query.sql

python -m rhosocial.activerecord.backend.impl.mysql query --database mydb -o json \
  "SHOW TABLES"
```

Only one statement is accepted. A `;` anywhere except a single trailing
semicolon is rejected with `Error: Multiple SQL statements are not supported.`
Both SELECT and DML/DDL are executed; there is no `--force` on this command,
unlike `named-expression`.

Command-specific options:

| Option | Default | Meaning |
|--------|---------|---------|
| `--log-level` | `INFO` | Python logging level; applied to stderr |
| `-f`, `--file` | none | Read SQL from a file instead of the positional argument |

`--rich-ascii` applies to the table renderer. `--async` runs the statement
through `AsyncMySQLBackend`.

### introspect — read the catalogue

`introspect` asks a live server what it holds. It is read-only: it creates,
alters and drops nothing. Every question runs through the backend's own
introspector, so the CLI sees the same objects and parsing the library sees.

```bash
python -m rhosocial.activerecord.backend.impl.mysql introspect tables --database mydb
python -m rhosocial.activerecord.backend.impl.mysql introspect columns orders --database mydb
python -m rhosocial.activerecord.backend.impl.mysql introspect ddl orders --database mydb -o json
python -m rhosocial.activerecord.backend.impl.mysql introspect routines --database mydb
```

There is no `--schema` flag. MySQL has one namespace level and calls it a
database, so `--database` both selects the connection and names what is read.
`--database` (or `--named-connection`) is required; otherwise the command
prints an error and exits 1.

#### Introspection types

`TYPE` is a required positional argument. These are the twenty types, in
`--help` order:

| Type | `NAME` | Answers |
|------|--------|---------|
| `tables` | refused | Base tables; `--include-system` adds MySQL's own metadata databases |
| `views` | optional: the view | Views, including their definitions |
| `columns` | required: a table | One table's columns |
| `indexes` | required: a table | One table's indexes, including the primary key |
| `foreign-keys` | required: a table | One table's foreign keys |
| `triggers` | optional: a table | Triggers, narrowed to one table when named |
| `routines` | optional: a routine | Stored procedures and functions, with arguments and return type |
| `constraints` | optional: a table | Table constraints; CHECK constraints exist from 8.0.16 on |
| `table-options` | optional: a table | Engine, row format, collation, auto-increment, comment and reported sizes |
| `partitions` | required: a table | Partitions and subpartitions; an empty answer means the table is not partitioned |
| `unused-indexes` | refused | Indexes with no recorded use |
| `table-stats` | refused | Per-table usage counters |
| `runtime` | refused | Live runtime metrics |
| `index-stats` | refused | Per-index usage counters |
| `dependencies` | optional: an object | Object dependency graph |
| `ddl` | required: a table | The engine's own DDL for the table |
| `column-profiles` | required: a table | Exact per-column profiles, paid for with a full scan per column |
| `value-samples` | required: a table | Sampled values; `--column` is required, `--limit` optional |
| `join-coverage` | refused | How much two columns' value domains overlap; the four join flags are required |
| `database` | refused | Server and database information |

#### NAME rules and exit codes

`NAME` is one optional positional argument whose meaning is fixed per type:

- **required** — the type asks about one table and cannot be answered
  without a name. `tables` is deliberately not in this group: a single
  table's report would be the aggregate this command dropped.
- **optional** — a catalogue family that can also answer for one member. A
  name narrows it; for `views`, `routines` and `table-options` a name that
  matches nothing is an error.
- **refused** — the family answers for the whole database. Passing a name is
  an error, never a silently ignored argument.

Exit codes:

| Code | Cause |
|------|-------|
| 1 | Missing `--database` / `--named-connection`, missing required `NAME`, missing required option, or an object that does not exist (`views`, `routines`, `table-options`, `ddl`) |
| 2 | A `NAME` given to a type that refuses it, an option the type does not read, or a type the connected server's dialect does not support |

Every type is gated on its dialect `supports_*` switch. The gate is checked
against the dialect after `introspect_and_adapt()`, so it answers for the
server in front of you. A family the server cannot answer exits 2 before a
statement is sent, rather than printing an empty listing.

#### Per-type options

| Option | Read by | Meaning |
|--------|---------|---------|
| `--include-system` | `tables` | Include system tables |
| `--column` | `value-samples` | Column to sample (required for that type) |
| `--limit` | `value-samples` | Maximum values; when omitted the introspector's own default applies |
| `--left-table` | `join-coverage` | Left table (required) |
| `--left-column` | `join-coverage` | Left column (required) |
| `--right-table` | `join-coverage` | Right table (required) |
| `--right-column` | `join-coverage` | Right column (required) |

An option supplied to a type that does not read it is refused with exit 2,
just like a `NAME` the type cannot use.

### status — server configuration and state

`status` connects, runs `introspect_and_adapt()`, and reports the server's live
configuration and state. `--database` (or `--named-connection`) is required.

```bash
python -m rhosocial.activerecord.backend.impl.mysql status all --database mydb
python -m rhosocial.activerecord.backend.impl.mysql status performance --database mydb -v
python -m rhosocial.activerecord.backend.impl.mysql status users --database mydb -o json
```

`TYPE` defaults to `all`. The seven values are:

| Type | Reports |
|------|---------|
| `all` (default) | The complete overview, as a nested report |
| `config` | Configuration parameters |
| `performance` | Performance-related parameters |
| `connections` | Connection information |
| `storage` | Storage information |
| `databases` | Database list |
| `users` | User list |

`-v/--verbose` adds columns to the tabular view. For `all`, `csv` and `tsv`
fall back to `json` because the overview is not a flat row set.

### partition -- plans, the table lifecycle and the capability matrix

`partition` exposes the backend's partition suggestions and its CREATE/DROP
TABLE plans. `status` prints the capability matrix (operation, probe, probe
value, whether this dialect implements the operation's protocol):

```bash
python -m rhosocial.activerecord.backend.impl.mysql partition status
```

`plan` asks for one operation and prints the decision without running DDL;
`apply` runs the chain after confirmation with `--yes`:

```bash
# CREATE side: the PARTITION BY clause the CREATE TABLE carries (a clause, not a statement)
python -m rhosocial.activerecord.backend.impl.mysql partition plan \
  --table orders --op build --strategy 'RANGE COLUMNS' --key created_at \
  --definition p2026_01=2026-02-01 --definition p2026_02=2026-03-01

# DROP side: the whole-table plan
python -m rhosocial.activerecord.backend.impl.mysql partition plan \
  --table orders --op table_drop
python -m rhosocial.activerecord.backend.impl.mysql partition apply \
  --table orders --op table_drop --yes
```

The operation vocabulary is core's `PartitionOperation`; `--op` names the
intent, not the SQL verb, so a backend mechanism that serves several intents
is named in the answer instead of becoming an operation. `--requested` names
the properties to report, and each report says honoured or refused with a
reason. `-o json` returns the same payload as one object.

Two fields tell direct from equivalent support:

- `direct_support` repeats the engine probe. It is `null` when the operation
  has no probe of its own (`build`, `retention`, `table_drop`).
- `equivalent_support` is true when the probe says there is no direct
  statement but the backend still returns a chain through an equivalent
  mechanism -- for example a RANGE `split` expressed as `REORGANIZE
  PARTITION`. The table output then prints:
  `note: this backend has no direct statement for the operation; the chain uses an equivalent mechanism`.

`plan/apply` exit codes:

| Code | Meaning |
|------|---------|
| 0 | Valued answer (and, for `apply --yes`, the chain ran) |
| 1 | Refused |
| 2 | No action |
| 3 | Structurally absent: this dialect has no protocol for the operation |
| 4 | Usage: no strategy, or `apply` without `--yes` (the chain is printed, not run) |
| 5 | Execution failed after `apply --yes` |

A multi-step DROP TABLE chain is non-transactional on MySQL
(`transactional_ddl=False`), so it carries `non_transactional_chain`,
`external_interference` and `no_success_guarantee` advisories and reports
`stop_and_report`; `apply` still runs it. The plan fields and the DROP order
are described in
[MySQL Partitioning](../mysql_specific_features/partition.md#table-lifecycle-plans-create-and-drop).

## Core inherited commands

The five `named-*` commands are **not reimplemented here**. Each backend module
under `cli/` is a thin adapter: it builds a parser from the core helper and
passes a backend factory that connects with this backend's connection config.
Argument parsing, name resolution, execution and output come from the core
library, so the five commands behave the same across backends. This backend
adds a connection factory, and `named-expression` adds one extra option,
`--dialect-version`.

Entries are Python objects addressed by a fully qualified name, not SQL
stored routines. `named-procedure` in particular is unrelated to MySQL's own
`CREATE PROCEDURE` / `CALL`.

### named-connection — manage connection profiles

This command never connects to a database and takes no connection flags or
`-o`; its output is plain text.

```bash
# List the connections defined in a module
python -m rhosocial.activerecord.backend.impl.mysql named-connection --list myapp.connections

# Show one connection, without sensitive values
python -m rhosocial.activerecord.backend.impl.mysql named-connection --show myapp.connections.prod_db

# Preview the resolved config
python -m rhosocial.activerecord.backend.impl.mysql named-connection --describe myapp.connections.prod_db --param charset=utf8mb4
```

Options: `--list`, `--show QUALIFIED_NAME`, `--describe QUALIFIED_NAME`,
`--param KEY=VALUE` (repeatable). The positional `qualified_name` is required
for `--show` and `--describe` and optional for `--list`.

### named-expression — run a named query

```bash
python -m rhosocial.activerecord.backend.impl.mysql named-expression \
  myapp.queries.high_value_orders --database mydb --param threshold=5000
```

Options: `-e/--example NAME`, `--param KEY=VALUE` (repeatable), `--describe`,
`--dry-run`, `--list`, `--force` (allow non-SELECT statements), `--explain`,
`--dialect-version` (dialect version used for capability probing, e.g.
`8.0.0`).

### named-procedure — run a named procedure

```bash
python -m rhosocial.activerecord.backend.impl.mysql named-procedure \
  myapp.procedures.monthly_report --database mydb \
  --param month=2026-03 --transaction step
```

Options: `--param KEY=VALUE` (repeatable), `--describe`, `--dry-run`,
`--list`, `--transaction {auto,step,none}` (`auto` is the default).

### named-procedure-graph — run a procedure graph

```bash
python -m rhosocial.activerecord.backend.impl.mysql named-procedure-graph \
  myapp.graphs.monthly_close --database mydb --params '{"month": "2026-03"}'
```

Options: `--params JSON`, `--describe`, `--dry-run`, `--list`, `--validate`,
`--waves`, `--format {json,table,text}`, `--trace`. `--format` is a separate
format switch for the graph report; `-o` still selects how record results are
rendered.

### named-migration — run a migration

```bash
python -m rhosocial.activerecord.backend.impl.mysql named-migration \
  myapp.migrations.v001.CreateUsersTable --database mydb --direction up

python -m rhosocial.activerecord.backend.impl.mysql named-migration \
  myapp.migrations --all --record-store ./migrations.json
```

Options: `--direction {up,down}` (default `up`), `--record-store PATH_OR_FQN`,
`--dry-run`, `--describe`, `--list`, `--param KEY=VALUE` (repeatable),
`--all`, `--single-transaction`. `--all` runs every pending migration in the
module, requires `--record-store`, and is mutually exclusive with `--list` and
`--describe`.

## Connection parameter resolution

When a command builds a backend, the config is resolved in this order:

1. `--named-connection` (with `--conn-param` overrides), when given;
2. explicit `--host`, `--port`, `--database`, `--user`, `--password`,
   `--charset` and `--ssl`;
3. defaults (`localhost`, `3306`, `root`, empty password, `utf8mb4`).

A named connection is a Python attribute, so its module must be importable in
the process (`PYTHONPATH` applies). Connection profiles are also documented
under [Connection Configuration](../installation_and_configuration/configuration.md).

## Global options

| Option | Commands | Meaning |
|--------|----------|---------|
| `-h`, `--help` | all | Show help and exit |
| `--rich-ascii` | `info`, `query`, `introspect`, `status`, `named-expression`, `named-procedure`, `named-procedure-graph`, `named-migration` | ASCII borders for the rich table |
| `-v`, `--verbose` | `info`, `status` | Increase detail; `info` takes it twice |
| `--version` | `info` | Version to simulate when offline (default `8.0.0`) |
| `--log-level` | `query` | Logging level (default `INFO`) |
| `-f`, `--file` | `query` | SQL file to execute |

## Architecture

```
backend/impl/mysql/
├── __main__.py              # parser, dispatch, no-command error
└── cli/
    ├── __init__.py          # COMMAND_NAMES and register_commands()
    ├── connection.py        # connection flags, config resolution, backend factory
    ├── output.py            # table/json/csv/tsv provider factory
    ├── info.py              # backend-specific commands
    ├── query.py
    ├── introspect.py
    ├── status.py
    ├── partition.py         # partition plans, table lifecycle, capability matrix
    └── named_*.py           # thin adapters over the core helpers
```

The nine names live in one `COMMAND_NAMES` list, and `register_commands()`
registers each parser in that order. Backend-specific commands own their
argument definitions; the `named-*` adapters only add a connection parent
parser (or an empty one, for `named-connection`) and the backend factory.

## See Also

- [Inspecting Dialect Support](../cli.md) — the capability surface behind `info`
- [Database Introspection](../mysql_specific_features/introspection.md) — the introspection families
- [Connection Configuration](../installation_and_configuration/configuration.md) — profiles, SSL and charset
