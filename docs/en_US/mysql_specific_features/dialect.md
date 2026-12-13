# MySQL Dialect Expressions

## Overview

MySQL has some specific SQL syntax and functions. This section covers commonly used MySQL-specific expressions.

## DDL Statements

### CREATE TABLE ... LIKE

MySQL supports copying table structure using the `LIKE` clause. This is useful for creating table backups or test tables with identical structure.

```python
from rhosocial.activerecord.backend.expression import CreateTableStatement
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect

# Basic usage - copy table structure
create_expr = CreateTableStatement(
    dialect=MySQLDialect(),
    table_name="users_copy",
    columns=[],
    dialect_options={'like_table': 'users'}
)
# Generates: CREATE TABLE `users_copy` LIKE `users`

# With schema-qualified source table
create_expr = CreateTableStatement(
    dialect=MySQLDialect(),
    table_name="users_copy",
    columns=[],
    dialect_options={'like_table': ('production', 'users')}
)
# Generates: CREATE TABLE `users_copy` LIKE `production`.`users`

# With TEMPORARY and IF NOT EXISTS
create_expr = CreateTableStatement(
    dialect=MySQLDialect(),
    table_name="temp_users",
    columns=[],
    temporary=True,
    if_not_exists=True,
    dialect_options={'like_table': 'users'}
)
# Generates: CREATE TABLE TEMPORARY IF NOT EXISTS `temp_users` LIKE `users`
```

**Important Notes:**
- When `like_table` is specified in `dialect_options`, it takes highest priority
- All other parameters (columns, indexes, constraints, etc.) are IGNORED
- Only `temporary` and `if_not_exists` flags are considered
- MySQL's LIKE copies: columns, indexes, constraints, defaults, auto_increment settings

### Statement-Level Constants and DEFAULT Values

MySQL DDL `DEFAULT` clauses frequently require SQL statement-level constants such as `CURRENT_TIMESTAMP`, `NOW()`, `CURRENT_DATE`, etc. These are SQL keywords or function calls, **not string literals**, so they must be passed as expression instances rather than Python strings.

```python
from rhosocial.activerecord.backend.expression.functions.datetime import (
    current_timestamp, now,
)
from rhosocial.activerecord.backend.expression.statements import (
    ColumnDefinition, ColumnConstraint, ColumnDefaultConstraint,
)

# Correct: Use factory functions for SQL:2003 niladic functions
ColumnDefinition(
    name='created_at',
    data_type='TIMESTAMP',
    constraints=[
        ColumnConstraint(dialect,
                         branch=ColumnDefaultConstraint(dialect, current_timestamp(dialect))),
        # Generates: `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        # (no parentheses — SQL:2003 niladic form)
    ],
)

# Correct: Use NOW() function (not niladic, always has parentheses)
ColumnDefinition(
    name='updated_at',
    data_type='DATETIME',
    constraints=[
        ColumnConstraint(dialect,
                         branch=ColumnDefaultConstraint(dialect, now(dialect))),
        # Generates: `updated_at` DATETIME DEFAULT NOW()
    ],
)

# Correct: Numeric literals use Python native types
ColumnDefinition(
    name='is_active',
    data_type='TINYINT(1)',
    constraints=[
        ColumnConstraint(dialect, branch=ColumnDefaultConstraint(dialect, 1)),
        # Generates: `is_active` TINYINT(1) DEFAULT 1
    ],
)

# Correct: String literals use Python strings (auto-quoted)
ColumnDefinition(
    name='status',
    data_type='VARCHAR(20)',
    constraints=[
        ColumnConstraint(dialect, branch=ColumnDefaultConstraint(dialect, 'active')),
        # Generates: `status` VARCHAR(20) DEFAULT 'active'
    ],
)
```

**Incorrect approach:**

```python
# WRONG: Passing SQL keywords as Python strings
# This would generate DEFAULT 'CURRENT_TIMESTAMP' (quoted, treated as string literal)
ColumnConstraint(dialect, branch=ColumnDefaultConstraint(dialect, 'CURRENT_TIMESTAMP'))
```

**Common statement-level constants reference:**

| SQL Constant | Expression API | Description |
| ------------ | ---------------------------------------------- | ----------- |
| `CURRENT_TIMESTAMP` | `current_timestamp(dialect)` | Current timestamp (SQL:2003 niladic, no parentheses) |
| `CURRENT_TIMESTAMP(6)` | `current_timestamp(dialect, 6)` | Timestamp with precision (has parentheses) |
| `NOW()` | `now(dialect)` | Current date and time (regular function) |
| `CURRENT_DATE` | `current_date(dialect)` | Current date (SQL:2003 niladic) |
| `CURRENT_TIME` | `current_time(dialect)` | Current time (SQL:2003 niladic) |
| `UUID()` | `FunctionCall(dialect, 'UUID')` | Generate UUID (MySQL 8.0+) |

> **Core rule**: For SQL:2003 niladic functions (`CURRENT_TIMESTAMP`, `CURRENT_DATE`, `CURRENT_TIME`, `CURRENT_USER`, etc.), use the dedicated factory functions which generate the standard form without parentheses. For other SQL functions and constants (i.e., should NOT be quoted in the generated SQL), use `FunctionCall`. Literal values that need quoting should use Python native types (strings, numbers, booleans).

## Generated keys and DML read-back

MySQL has no `RETURNING` on any DML statement. The dialect's
`suggest_dml_returning` answers per operation:

- `INSERT`:
  - an immediate scalar identity for a single, integer, database-generated
    primary key: `IMMEDIATE` with a `SCALAR` result and `KEY_ONLY` columns. The
    write path reads `QueryResult.last_insert_id`, backed by `LAST_INSERT_ID()`.
  - `FOLLOW_UP` when a caller-supplied key or a natural key can identify the row
    for a read after the write.
  - `NONE` otherwise — the row is writable, but its generated key cannot be read
    back.
- `UPDATE`: always `FOLLOW_UP`, reading after the write (refreshing trigger and
  default changes) by the caller key or the write predicate.
- `DELETE`: always `FOLLOW_UP`, reading before the write, because the row no
  longer exists afterwards.

Every `FOLLOW_UP` answer carries a `FollowUpReadPlan` that states the timing
(`AFTER_WRITE` / `BEFORE_WRITE`), the key source (`PRIMARY_KEY` /
`NATURAL_KEY` / `WRITE_PREDICATE`) and the lock (`NONE` / `ROW`, taken by the
before-write delete pre-read). The read always runs in the write's transaction,
so there is no separate consistency field.

For `bulk_create`, the identity answer's scope is `BATCH_SCALAR`: only the
first id of the batch is reliable, and the write path assigns `first + j` only
under the model's contiguous-id policy. A bulk insert that needs every id
should supply caller keys or run per-row inserts. See the core
[DML write-back](https://github.com/rhosocial/python-activerecord/blob/main/docs/en_US/backend/dml_returning.md)
chapter for the full decision flow.

## Specific Operators

### LIKE Expression

```python
# Search for records starting with specified character
User.query().where(User.c.name.like('%test%'))

# REGEXP regular expression
User.query().where(User.c.name.regexp('^A.*'))
```

## Specific Functions

### GROUP_CONCAT

```python
# Concatenate strings in a group
# SELECT GROUP_CONCAT(name SEPARATOR ',') FROM users GROUP BY role
from rhosocial.activerecord.backend.expression import FunctionExpression


class GroupConcat(FunctionExpression):
    def __init__(self, column, separator=','):
        super().__init__(
            'GROUP_CONCAT',
            column,
            separator=f"SEPARATOR '{separator}'"
        )
```

### ON DUPLICATE KEY UPDATE

```python
# Insert or update
# INSERT INTO users (id, name) VALUES (1, 'Tom') ON DUPLICATE KEY UPDATE name = 'Tom'
```

### REPLACE INTO

```python
# Replace insert (delete then insert)
# REPLACE INTO users (id, name) VALUES (1, 'Tom')
```

💡 *AI Prompt:* "What is the difference between MySQL's REPLACE INTO and INSERT ... ON DUPLICATE KEY UPDATE?"

### Signed seconds between two timestamps

`date_diff` counts whole units; `seconds_between` answers `end - start` in
signed, fractional seconds:

```python
from rhosocial.activerecord.backend.expression import Column
from rhosocial.activerecord.backend.expression.functions import seconds_between
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect

dialect = MySQLDialect()
elapsed = seconds_between(
    dialect,
    Column(dialect, "queued_at"),
    Column(dialect, "started_at"),
).as_("queue_seconds")
sql, params = elapsed.to_sql()
# sql: '(TIMESTAMPDIFF(MICROSECOND, `queued_at`, `started_at`) / 1000000) AS `queue_seconds`'
# params: ()
```

The result is `end - start` in seconds:

| Case | Result |
|------|--------|
| `end` later than `start` | positive |
| `end` earlier than `start` | negative |
| same instant | `0` |
| a fraction present in either value | kept by the division |

`TIMESTAMPDIFF(MICROSECOND, ...)` counts the interval in whole microseconds and
keeps its sign. The `/` operator is MySQL's decimal division, not integer
division, so the sub-second part is not truncated. MySQL's default
`div_precision_increment` gives the result at least four fractional digits;
round explicitly if you need a particular scale.

Bind parameters follow the SQL: the dialect writes `start` first, so
`start`'s parameters come before `end`'s. `.as_("...")` is applied after the
parenthesised expression, so the alias survives in a `SELECT` list.

## Querying Runtime Functions and Constants

MySQL supports querying runtime functions without a data source, such as `SELECT CURRENT_TIMESTAMP`, `SELECT NOW()`, `SELECT VERSION()`. Use `QueryStatement` without specifying `from_` to achieve this.

```python
from rhosocial.activerecord.backend.expression import QueryStatement
from rhosocial.activerecord.backend.expression.functions.function_call import FunctionCall
from rhosocial.activerecord.backend.expression.value_types.parameter import Parameter
from rhosocial.activerecord.backend.expression.functions.datetime import (
    current_timestamp, now, current_date, current_time,
)

# SELECT CURRENT_TIMESTAMP (niladic — no parentheses)
query = QueryStatement(
    dialect=dialect,
    select=[current_timestamp(dialect)],
)
sql, params = query.to_sql()
# Generates: SELECT CURRENT_TIMESTAMP

# SELECT NOW()
query = QueryStatement(
    dialect=dialect,
    select=[now(dialect)],
)
# Generates: SELECT NOW()

# SELECT CURRENT_DATE, CURRENT_TIME (niladic — no parentheses)
query = QueryStatement(
    dialect=dialect,
    select=[
        current_date(dialect),
        current_time(dialect),
    ],
)
# Generates: SELECT CURRENT_DATE, CURRENT_TIME

# Multi-function query with aliases
query = QueryStatement(
    dialect=dialect,
    select=[
        now(dialect).as_('current_time'),
        FunctionCall(dialect, 'DATABASE').as_('db_name'),
        FunctionCall(dialect, 'VERSION').as_('db_version'),
    ],
)
# Generates: SELECT NOW() AS `current_time`, DATABASE() AS `db_name`, VERSION() AS `db_version`

# Function calls with arguments
query = QueryStatement(
    dialect=dialect,
    select=[
        FunctionCall(dialect, 'DATE_FORMAT',
                     now(dialect),
                     Parameter(dialect, '%Y-%m-%d')).as_('formatted_date'),
    ],
)
# Generates: SELECT DATE_FORMAT(NOW(), %s) AS `formatted_date`
```

**Common MySQL information functions:**

| Function | Expression API | Returns |
| -------- | ---------------------------------------------- | ------- |
| `CURRENT_TIMESTAMP` | `current_timestamp(dialect)` | Current timestamp (niladic) |
| `CURRENT_TIMESTAMP(6)` | `current_timestamp(dialect, 6)` | Timestamp with precision |
| `NOW()` | `now(dialect)` | Current date and time |
| `CURRENT_DATE` | `current_date(dialect)` | Current date (niladic) |
| `CURRENT_TIME` | `current_time(dialect)` | Current time (niladic) |
| `DATABASE()` | `FunctionCall(dialect, 'DATABASE')` | Current database name |
| `VERSION()` | `FunctionCall(dialect, 'VERSION')` | MySQL version string |
| `USER()` | `FunctionCall(dialect, 'USER')` | Current user |
| `UUID()` | `FunctionCall(dialect, 'UUID')` | Generate UUID (8.0+) |
| `CONNECTION_ID()` | `FunctionCall(dialect, 'CONNECTION_ID')` | Connection ID |

> **Note**: SQL:2003 niladic functions (`CURRENT_TIMESTAMP`, `CURRENT_DATE`, `CURRENT_TIME`, etc.) generate the standard form without parentheses when called without arguments. MySQL also accepts the form with parentheses (e.g., `CURRENT_TIMESTAMP()`) — both are valid in DDL DEFAULT and SELECT contexts. Use the dedicated factory functions (`current_timestamp()`, `current_date()`, etc.) which automatically handle the niladic form.
