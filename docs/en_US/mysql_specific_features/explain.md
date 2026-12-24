# EXPLAIN Support

## Overview

The MySQL backend provides comprehensive support for the `EXPLAIN` statement, enabling query performance analysis and execution plan inspection. This feature integrates with the ActiveRecord query builder through a unified API while exposing MySQL-specific behaviors.

Key capabilities:
- Basic `EXPLAIN` for execution plan visualization
- `EXPLAIN ANALYZE` for actual runtime statistics (MySQL 8.0.18+)
- Multiple output formats: `TEXT`, `JSON` (5.6.5+), `TREE` (8.0.16+)
- Structured result parsing with `MySQLExplainResult`
- Index usage analysis helpers
- Full sync and async support

## Basic Usage

### Accessing EXPLAIN via Query Builder

```python
from rhosocial.activerecord.backend.expression.statements import ExplainFormat

# Simple EXPLAIN — returns MySQLExplainResult
result = User.query().explain().all()

# Inspect the generated SQL prefix
print(result.sql)  # EXPLAIN SELECT ...

# Print the execution time (seconds)
print(result.duration)
```

### Reading the Result Rows

```python
result = User.query().explain().all()

for row in result.rows:
    print(row.id, row.select_type, row.table, row.type)
    print("  key:", row.key, "rows:", row.rows, "extra:", row.extra)
```

Each row is a `MySQLExplainRow` with the following fields (corresponding to MySQL's 12-column output):

| Field | Type | Description |
|---|---|---|
| `id` | `Optional[int]` | Query block identifier |
| `select_type` | `Optional[str]` | Query type (`SIMPLE`, `PRIMARY`, `SUBQUERY`, etc.) |
| `table` | `Optional[str]` | Table name |
| `partitions` | `Optional[str]` | Matching partitions |
| `type` | `Optional[str]` | Join type (`ALL`, `index`, `ref`, `eq_ref`, `const`, etc.) |
| `possible_keys` | `Optional[str]` | Candidate indexes |
| `key` | `Optional[str]` | Index actually chosen |
| `key_len` | `Optional[str]` | Length of chosen key |
| `ref` | `Optional[str]` | Columns compared with the index |
| `rows` | `Optional[int]` | Estimated rows examined |
| `filtered` | `Optional[float]` | Percentage of rows filtered by table condition |
| `extra` | `Optional[str]` | Additional information (alias `Extra`) |

## Output Formats

### TEXT Format (Default)

```python
# Default — no FORMAT clause emitted
result = User.query().explain().all()
# Generates: EXPLAIN SELECT ...
```

### JSON Format (MySQL 5.6.5+)

```python
result = User.query().explain(format=ExplainFormat.JSON).all()
# Generates: EXPLAIN FORMAT=JSON SELECT ...
```

### TREE Format (MySQL 8.0.16+)

```python
result = User.query().explain(format=ExplainFormat.TREE).all()
# Generates: EXPLAIN FORMAT=TREE SELECT ...
```

**Important Notes:**
- The formatter refuses a format the configured version does not accept (`UnsupportedFeatureError`) instead of sending it to the server.
- Use `backend.dialect.supports_explain_format_tree()` to check availability before use.

## EXPLAIN ANALYZE (MySQL 8.0.18+)

`EXPLAIN ANALYZE` actually executes the query and returns real runtime statistics alongside cost estimates. Use it to compare estimated vs. actual row counts and timing.

```python
# Basic ANALYZE
result = User.query().explain(analyze=True).all()
# Generates: EXPLAIN ANALYZE SELECT ...

# ANALYZE with JSON format (MySQL 8.0.21+)
result = User.query().explain(analyze=True, format=ExplainFormat.JSON).all()
# Generates: EXPLAIN ANALYZE FORMAT=JSON SELECT ...
```

**Important Notes:**
- `EXPLAIN ANALYZE` **executes the query** against the database. Avoid using it on write statements in production without understanding the side effects.
- `EXPLAIN ANALYZE` requires MySQL 8.0.18+. On earlier versions the server will return an error.

## SQL Syntax Generated

MySQL uses a flat (non-parenthesized) option syntax, distinct from PostgreSQL's bracketed syntax:

```
EXPLAIN [ANALYZE] [FORMAT=TEXT|JSON|TREE] <statement>
```

The `ANALYZE` keyword always precedes `FORMAT`:

```python
# analyze=True only
# → EXPLAIN ANALYZE SELECT ...

# format only
# → EXPLAIN FORMAT=JSON SELECT ...

# both
# → EXPLAIN ANALYZE FORMAT=JSON SELECT ...
```

## Index Usage Analysis

`MySQLExplainResult` provides helpers for a quick index usage assessment based on heuristic rules derived from the `type` and `key` columns and `extra` text:

Both classifiers return a member of the shared `IndexUsage` enum (`IndexUsage.FULL_SCAN`, `IndexUsage.INDEX_WITH_LOOKUP`, `IndexUsage.COVERING_INDEX`, or `IndexUsage.UNKNOWN`), the same vocabulary the SQLite backend uses. The enum inherits from `str`, so the historical string literals (`"full_scan"` etc.) still compare equal and `print(usage)` still prints the lowercase word.

```python
result = User.query().where(User.c.email == "alice@example.com").explain().all()

usage = result.analyze_index_usage()
print(usage)  # IndexUsage.FULL_SCAN | INDEX_WITH_LOOKUP | COVERING_INDEX | UNKNOWN

# Convenience properties
if result.is_full_scan:
    print("Warning: full table scan detected")

if result.is_covering_index:
    print("Optimal: covering index in use")

if result.is_index_used:
    print("An index is being used")

# Classify one EXPLAIN row directly
row_usage = MySQLExplainResult.analyze_row_index_usage(result.rows[0])
```

### Index Usage Rules

`extra` is split on `;` into trimmed, case-insensitive tokens; tokens are
matched exactly, never as substrings. Per-row classification (implemented by
`analyze_row_index_usage(row)`) uses the following rules:

| Condition | Row result |
|---|---|
| `type` is missing or blank | `"unknown"` |
| `type == "ALL"` | `"full_scan"` |
| `type == "index_merge"` (normally `key` is `NULL`; Extra has `Using union(...)`, `Using intersect(...)`, or `Using sort_union(...)`) | `"index_with_lookup"` unless a covering token is present |
| `key` is `None` (non-`ALL`, non-`index_merge`) | `"full_scan"` |
| Extra has exact token `Using index` or `Using index for group-by` (and `key` is set) | `"covering_index"` |
| `type == "index"` and `key == "PRIMARY"` (InnoDB user-defined clustered index, even without `Using index`) | `"covering_index"` |
| `key` is set, no covering condition above | `"index_with_lookup"` |

Extra token notes:

- `Using index` is the usual covering-index marker.
- `Using index for group-by` is a loose index scan that retrieves all columns of a `GROUP BY` or `DISTINCT` query without extra table disk access, so it counts as covering.
- `Using index condition` is Index Condition Pushdown (ICP) and still reads full rows, so it is a lookup unless a covering token is also present.
- `Using index for skip scan` is a lookup, not covering.
- `Using where`, `Using filesort`, `Using temporary`, and `Using MRR` do not change covering-ness.

The `type == "index"` + `key == "PRIMARY"` covering rule assumes InnoDB, MySQL's default storage engine, where `PRIMARY` is the clustered index containing all table columns. For non-InnoDB storage engines `PRIMARY` is not clustered and the row can still need a lookup.

### Multi-row Results

Joins and subqueries produce one EXPLAIN row per table, so `analyze_index_usage()` aggregates all rows that have a `type` deterministically, worst case first:

1. No meaningful rows → `"unknown"`.
2. Any row is `"full_scan"` → `"full_scan"`.
3. Else any row is `"index_with_lookup"` → `"index_with_lookup"`.
4. Else every meaningful row is covered → `"covering_index"`.

## Async API

The async backend provides the same interface. Use `await` for the terminal method:

```python
async def analyze_queries():
    # Simple async EXPLAIN
    result = await User.query().explain().all()

    # ANALYZE with JSON format
    result = await User.query().explain(
        analyze=True,
        format=ExplainFormat.JSON
    ).all()

    for row in result.rows:
        print(row.table, row.type, row.key)
```

## Checking Format Support at Runtime

Use `dialect` methods to guard version-dependent options:

```python
dialect = backend.dialect

# Check ANALYZE support
if dialect.supports_explain_analyze():
    result = User.query().explain(analyze=True).all()

# Check a specific format
if dialect.supports_explain_format_tree():
    result = User.query().explain(format=ExplainFormat.TREE).all()
else:
    result = User.query().explain(format=ExplainFormat.TEXT).all()
```

## Combining EXPLAIN with Complex Queries

EXPLAIN works with the full query builder chain:

```python
# JOIN query
result = (
    User.query()
    .join(Order, User.c.id == Order.c.user_id)
    .where(User.c.status == "active")
    .explain(format=ExplainFormat.JSON)
    .all()
)

# GROUP BY / aggregate
result = (
    Order.query()
    .group_by(Order.c.user_id)
    .explain(analyze=True)
    .count(Order.c.id)
)

# Subquery
result = (
    User.query()
    .where(User.c.id.in_(Order.query().select(Order.c.user_id)))
    .explain()
    .all()
)
```

## Version Compatibility

| Feature | Minimum MySQL Version |
|---|---|
| Basic `EXPLAIN` | All supported versions |
| `EXPLAIN FORMAT=JSON` | 5.6.5 |
| `EXPLAIN FORMAT=TREE` | 8.0.16 |
| `EXPLAIN ANALYZE` | 8.0.18 |
| `EXPLAIN ANALYZE FORMAT=JSON` | 8.0.21 |

## API Reference

### `ExplainOptions` Fields Used by MySQL

| Field | Type | Default | Description |
|---|---|---|---|
| `analyze` | `bool` | `False` | Emit `ANALYZE` keyword (8.0.18+) |
| `format` | `Optional[ExplainFormat]` | `None` | Output format (`TEXT`/`JSON`/`TREE`/`TRADITIONAL`) |

Other `ExplainOptions` fields (`verbose`, `costs=False`, `buffers`, `timing`, `settings`, `wal`) are PostgreSQL option words MySQL's grammar does not parse; the formatter raises `UnsupportedFeatureError` when one is requested rather than dropping it silently.

### `MySQLExplainResult` Methods

| Method / Property | Description |
|---|---|
| `rows` | `List[MySQLExplainRow]` — parsed result rows |
| `sql` | The full SQL string that was explained |
| `duration` | Query execution time in seconds |
| `raw_rows` | Raw rows as returned by the driver |
| `analyze_row_index_usage(row)` | Static classifier for a single row: returns the shared `IndexUsage` member (`IndexUsage.FULL_SCAN`, `IndexUsage.INDEX_WITH_LOOKUP`, `IndexUsage.COVERING_INDEX`, or `IndexUsage.UNKNOWN`) |
| `analyze_index_usage()` | Aggregates all meaningful rows: returns the shared `IndexUsage` member (`IndexUsage.FULL_SCAN`, `IndexUsage.INDEX_WITH_LOOKUP`, `IndexUsage.COVERING_INDEX`, or `IndexUsage.UNKNOWN`) |
| `is_full_scan` | `True` if `analyze_index_usage()` is `IndexUsage.FULL_SCAN` |
| `is_index_used` | `True` if any index is used |
| `is_covering_index` | `True` if a covering index is used |

### `MySQLDialect` Methods

| Method | Return | Description |
|---|---|---|
| `supports_explain_analyze()` | `bool` | `True` if server version ≥ 8.0.18 |
| `supports_explain_format_text()` | `bool` | `True` on every MySQL version |
| `supports_explain_format_json()` | `bool` | `True` if server version ≥ 5.6.5 |
| `supports_explain_format_tree()` | `bool` | `True` if server version ≥ 8.0.16 |
| `supports_explain_format_traditional()` | `bool` | `True` if server version ≥ 8.0.16 |
| `supports_explain_format_xml()` / `_yaml()` | `bool` | Always `False`: MySQL has no such format |
| `format_explain_statement(expr)` | `str` | Builds `EXPLAIN [ANALYZE] [FORMAT=X]` prefix |

## Best Practices

- **Use JSON format for programmatic analysis.** `FORMAT=JSON` provides a structured tree that is easier to parse than plain text.
- **Reserve `EXPLAIN ANALYZE` for development.** The statement executes the query, so use it only when you need actual row counts and timing figures.
- **Check format support before use.** Always call `dialect.supports_explain_format_tree()` (or the matching `supports_explain_format_*()` switch) when targeting mixed MySQL version environments.
- **Combine with index analysis.** Use `result.is_full_scan` as a quick smoke test in integration tests to catch inadvertent full-table scans.

💡 *AI Prompt: Explain how to use EXPLAIN ANALYZE with JSON format on MySQL 8.0 to diagnose slow queries in rhosocial-activerecord.*
