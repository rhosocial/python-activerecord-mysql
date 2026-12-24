# EXPLAIN Support

## Overview

The MySQL backend provides comprehensive support for the `EXPLAIN` statement, enabling query performance analysis and execution plan inspection. This feature integrates with the ActiveRecord query builder through a unified API while exposing MySQL-specific behaviors.

Key capabilities:
- Basic `EXPLAIN` for execution plan visualization
- `EXPLAIN ANALYZE` for actual runtime statistics (MySQL 8.0.18+)
- Multiple output formats: `TEXT`, `JSON` (5.6.5+), `TREE` (8.0.16+)
- Structured result parsing with `MySQLExplainResult`
- Structured JSON plan parsing for both JSON schema families (`json_plan`)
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

`rows` holds the 12-column tabular report. `FORMAT=JSON` and `FORMAT=TREE` answer
with a single text cell instead, so both leave `rows` empty; the JSON document is
parsed into `result.json_plan` (see [Structured JSON Plans](#structured-json-plans)),
and `plan_format` says which shape a result holds.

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
- `TEXT` is the default output, not a format name MySQL parses: on 9.0+ the formatter emits `FORMAT=TRADITIONAL` explicitly so the classic table stays selected.

## Structured JSON Plans

`EXPLAIN FORMAT=JSON` returns neither the 12 tabular columns nor a text tree:
the server answers with one row, one column (`EXPLAIN`), whose value is the
whole plan as a JSON document. The backend parses that document, so a JSON
answer is never silently reduced to an empty `rows` list.

`plan_format` records which of the three shapes arrived:

| `plan_format` | Server answer | Result contents |
|---|---|---|
| `"tabular"` | the 12-column report | one `MySQLExplainRow` per row in `rows` |
| `"json"` | one `EXPLAIN` cell holding a JSON document | `json_plan` filled, `rows` empty |
| `"tree"` | one `EXPLAIN` cell holding the TREE text | `rows` empty, `json_plan` is `None` |

```python
result = User.query().explain(format=ExplainFormat.JSON).all()

print(result.plan_format)                # "json"
plan = result.json_plan                  # MySQLExplainJsonPlan
print(plan.schema, plan.schema_version)  # legacy/None or modern/"2.1"
print(plan.supported)                    # False only for an unknown schema

for table in plan.tables:                # one entry per real base-table access
    print(table.table_name, table.access_type, table.analyze_index_usage())
```

### Two JSON schema families

MySQL's JSON output comes in two families whose property names do not overlap:

| Family | Root object | Chosen index | Coverage marker | Observed on |
|---|---|---|---|---|
| legacy | `query_block` | `key` | `using_index`, `using_index_for_group_by`, ... | 5.6.5 – 9.x |
| `json_schema_version` 2.x | `query` / `query_plan` | `index_name` | `covering` | 26.x (`"2.1"`) |

Dispatch is decided by the document, never by the server version: the 8.4
manual documents the legacy property names only, while a server of that version
may already answer with the other family. A `json_schema_version` this backend
does not recognise yields `schema == "unsupported"`, `supported is False`,
`tables == []` and a plan verdict of `"unknown"`; reading it with guessed
property names would invent an answer. A document that declares neither
`json_schema_version` nor `query_block` raises the backend's `DatabaseError`.

### Which nodes become plan tables

`json_plan.tables` holds one entry per **real base-table access**; wrappers are
only descended into:

- **Legacy** (`query_block`): the walk is generic depth-first over objects and
  arrays and carries the enclosing `query_block.select_id` onto every table it
  meets, so `nested_loop`, `ordering_operation`, `grouping_operation`,
  `duplicates_removal`, the `*_subqueries` wrappers and `union_result` are all
  reached without being named. Synthetic nodes (`<union1,2>`, `<derived2>`,
  `<subquery2>`, ...) and nodes carrying `materialized_from_subquery` are not
  collected; the materialised subquery is walked instead. Message-only nodes
  such as `"message": "No tables used"` have no `access_type`, so they are not
  tables.
- **Modern** (`json_schema_version` 2.x): a node is a base table when it names
  one and its `access_type` is not a wrapper step (`join`, `sort`, `filter`,
  `aggregate`, `materialize`, `temp_table_aggregate`,
  `rows_fetched_before_execution`). `<temporary>` and `<union temporary>` are
  not tables, but their `inputs` are walked. An access type the backend has
  never seen is still collected, so a future plan cannot vanish: it simply
  classifies as `"unknown"`.

### Classification precedence for JSON nodes

`MySQLExplainJsonTableAccess.analyze_index_usage()` applies these lists in
order, first match winning. Legacy nodes:

| # | Condition | Verdict |
|---|---|---|
| 1 | `access_type` missing or blank | `"unknown"` |
| 2 | `access_type == "ALL"` (even with a `key`, which is only a candidate then) | `"full_scan"` |
| 3 | `using_index == true` | `"covering_index"` |
| 4 | `using_index_for_group_by == true` (loose index scan reads no rows) | `"covering_index"` |
| 5 | `access_type == "index"`, `key == "PRIMARY"` and `using_index` not `false` (InnoDB clustered key) | `"covering_index"` |
| 6 | `access_type == "index_merge"` (decided by the type, not by `key` presence) | `"index_with_lookup"` |
| 7 | `using_index_condition == true` (ICP still reads full rows) | `"index_with_lookup"` |
| 8 | `using_index_for_skip_scan == true` | `"index_with_lookup"` |
| 9 | a non-empty `key` (a list for `index_merge`) | `"index_with_lookup"` |
| 10 | otherwise | `"full_scan"` |

Modern nodes:

| # | Condition | Verdict |
|---|---|---|
| 1 | `access_type` missing or blank | `"unknown"` |
| 2 | `access_type == "table"` | `"full_scan"` |
| 3 | `access_type` is `"index"` or `"index_merge"`, `covering == true` | `"covering_index"` |
| 4 | same, `covering == false` | `"index_with_lookup"` |
| 5 | same, `covering` absent | `"unknown"` |
| 6 | any other access type | `"unknown"` |

`using_filesort` and `using_temporary_table` never change a verdict, whether
they are recorded on the table node or on an enclosing wrapper. Coverage is
never inferred from a `used_columns` subset (legacy) or a `key_columns` list
(modern): an InnoDB secondary index implicitly appends the primary key, so a
narrow column list does not prove that no row is read. Only the family's own
markers decide.

Two consequences of the lists are worth stating plainly:

- legacy rule 1 is only reachable on a node built by hand: a plan node with no
  `access_type` is never collected (it is a wrapper or a message), and
  `union_result` itself is not a table;
- the legacy family has no "unrecognised access" bucket, so a legacy node with
  a non-blank `access_type` never yields `"unknown"` -- rule 10 settles it as
  `"full_scan"`. Only the modern family, where MySQL states coverage itself,
  can report `"unknown"` for a table it did name.

### Plan-level aggregation

`json_plan.analyze_index_usage()` and `result.analyze_index_usage()` prefer the
JSON plan when there is one, and aggregate more conservatively than the tabular
aggregator:

1. `supported is False` (unknown schema) → `"unknown"`.
2. `json_plan.tables` empty → `"unknown"`: a plan that reads no base table
   (`SELECT 1`) says nothing about index usage.
3. Any node is `"full_scan"` → `"full_scan"`.
4. Else any node is `"unknown"` → `"unknown"`: it may be the scan or the lookup
   that decides the plan.
5. Else any node is `"index_with_lookup"` → `"index_with_lookup"`.
6. Else every node is `"covering_index"` → `"covering_index"`.

The tabular aggregator discards `"unknown"` rows before deciding; the JSON path
does not, because the node it could not read is exactly the one that might
matter.

### Errors

Invalid plan text is a dialect error rather than a partial result:

- text that does not parse, a non-object root, or a recognised document that
  fails model validation raise the backend's `DatabaseError`, with the original
  error chained;
- `FORMAT=JSON` in the SQL whose single plan cell is not a JSON object also
  raises `DatabaseError`: the server accepted the request and answered with
  something else, so the caller never receives a silently empty result.

## EXPLAIN ANALYZE (MySQL 8.0.18+)

`EXPLAIN ANALYZE` actually executes the query and returns real runtime statistics alongside cost estimates. Use it to compare estimated vs. actual row counts and timing.

```python
# Basic ANALYZE
result = User.query().explain(analyze=True).all()
# Generates: EXPLAIN ANALYZE SELECT ...

# ANALYZE never carries FORMAT=JSON
result = User.query().explain(analyze=True, format=ExplainFormat.JSON).all()
# Generates: EXPLAIN ANALYZE SELECT ...   (the FORMAT clause is dropped)
```

**Important Notes:**
- `EXPLAIN ANALYZE` **executes the query** against the database. Avoid using it on write statements in production without understanding the side effects.
- `EXPLAIN ANALYZE` requires MySQL 8.0.18+. On earlier versions the server will return an error.
- `ANALYZE` has its own TREE report and MySQL refuses `FORMAT=JSON` alongside it, so this backend never emits that combination. A JSON request that arrives with `analyze=True` (the dialect's recommended default, not a caller requirement) is dropped rather than sent, and the answer reads as `plan_format == "tree"`. `EXPLAIN ANALYZE FORMAT=TRADITIONAL` is refused by name (`UnsupportedFeatureError`).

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
# → EXPLAIN ANALYZE SELECT ...   (ANALYZE's own report, no FORMAT clause)
```

## Index Usage Analysis

`MySQLExplainResult` provides helpers for a quick index usage assessment based on heuristic rules derived from the `type` and `key` columns and `extra` text. These are the tabular rules; a JSON answer is judged by `json_plan` instead, whose precedence lists are stated in [Structured JSON Plans](#structured-json-plans).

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

Joins and subqueries produce one EXPLAIN row per table, so `analyze_index_usage()` aggregates all rows that have a `type` deterministically, worst case first (a JSON plan aggregates over its collected nodes instead, with `"unknown"` outranking `"index_with_lookup"`):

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

    for row in result.rows:            # tabular answers only
        print(row.table, row.type, row.key)

    # FORMAT=JSON has no rows: read the parsed plan instead
    print(result.plan_format, result.json_plan.analyze_index_usage())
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
| `EXPLAIN ANALYZE FORMAT=JSON` | Never emitted: `ANALYZE` has its own TREE report, so no `FORMAT` clause is rendered alongside it |
| JSON plan, legacy `query_block` schema | 5.6.5 – 9.x |
| JSON plan, `json_schema_version` 2.x schema | 26.x (observed `"2.1"`); the document declares its own family, so no server-version gate applies |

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
| `rows` | `List[MySQLExplainRow]` — parsed tabular rows; empty for JSON and TREE answers |
| `json_plan` | `Optional[MySQLExplainJsonPlan]` — parsed JSON document; `None` unless `plan_format == "json"` |
| `plan_format` | `"tabular"`, `"json"` or `"tree"` — which shape the server answered with |
| `sql` | The full SQL string that was explained |
| `duration` | Query execution time in seconds |
| `raw_rows` | Raw rows as returned by the driver |
| `from_raw_rows(raw_rows, sql, duration)` | Classmethod that detects the shape and builds the typed result |
| `extract_plan_text(raw_rows)` | Static method returning the single `EXPLAIN` cell's text, or `None` for tabular rows |
| `analyze_row_index_usage(row)` | Static classifier for a single tabular row: returns the shared `IndexUsage` member |
| `analyze_index_usage()` | Uses `json_plan` when present, else aggregates the tabular rows: returns the shared `IndexUsage` member (`IndexUsage.FULL_SCAN`, `IndexUsage.INDEX_WITH_LOOKUP`, `IndexUsage.COVERING_INDEX`, or `IndexUsage.UNKNOWN`) |
| `is_full_scan` | `True` if `analyze_index_usage()` is `IndexUsage.FULL_SCAN` |
| `is_index_used` | `True` if any index is used |
| `is_covering_index` | `True` if a covering index is used |

### `MySQLExplainJsonPlan` Attributes

| Attribute / Method | Description |
|---|---|
| `schema` | `"legacy"`, `"modern"` or `"unsupported"` |
| `schema_version` | The document's `json_schema_version` as text, `None` for the legacy family |
| `supported` | `False` only when the schema version is unrecognised |
| `tables` | `List[MySQLExplainJsonTableAccess]`, one per real base-table access |
| `raw_plan` | The parsed JSON document, unchanged |
| `from_text(text)` / `from_document(document)` | Classmethods that parse and dispatch on the schema marker |
| `analyze_index_usage()` | Plan-level verdict, aggregated conservatively over `tables` |

`MySQLExplainJsonTableAccess` projects both families onto one model; its
`key_names()` returns the reported index names (a list for legacy
`index_merge`), `is_primary_key()` whether exactly one index named `PRIMARY` is
read, and `analyze_index_usage()` the per-node verdict. Properties this model
does not declare are preserved in `model_extra` and never used for
classification.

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

- **Use JSON format for programmatic analysis.** `FORMAT=JSON` provides a structured tree that is easier to parse than plain text -- and the backend already parses it, so read `result.json_plan` instead of re-parsing `raw_rows`.
- **Check `plan_format` before reading `rows`.** JSON and TREE answers return one text cell, so `rows` is empty for both; `plan_format` tells you which shape you hold.
- **Treat `"unknown"` from a JSON plan as a real answer.** It means a node used an access type or schema version this backend does not know; look at `json_plan.tables` instead of assuming the worst or the best.
- **Reserve `EXPLAIN ANALYZE` for development.** The statement executes the query, so use it only when you need actual row counts and timing figures.
- **Check format support before use.** Always call `dialect.supports_explain_format_tree()` (or the matching `supports_explain_format_*()` switch) when targeting mixed MySQL version environments.
- **Combine with index analysis.** Use `result.is_full_scan` as a quick smoke test in integration tests to catch inadvertent full-table scans.

💡 *AI Prompt: Explain how to use EXPLAIN ANALYZE with JSON format on MySQL 8.0 to diagnose slow queries in rhosocial-activerecord.*
