# Indexing and Performance Optimization

## Overview

Proper index design is key to MySQL performance optimization.

## Index Types

### Primary Key Index

```sql
-- Automatically created primary key index
CREATE TABLE users (
    id INT PRIMARY KEY
);
```

### Unique Index

```sql
CREATE UNIQUE INDEX idx_email ON users(email);
```

### Regular Index

```sql
CREATE INDEX idx_name ON users(name);
```

### Composite Index

```sql
CREATE INDEX idx_name_status ON users(name, status);
```

## Best Practices

### 1. Create Indexes for WHERE Conditions

```python
# Fields frequently used in queries should have indexes
User.query().where(User.c.email == 'test@example.com')
# Should have an index on the email field
```

### 2. Follow the Leftmost Prefix Principle

```sql
-- Composite index (a, b, c) supports:
-- WHERE a = 1
-- WHERE a = 1 AND b = 2
-- WHERE a = 1 AND b = 2 AND c = 3
-- Does not support: WHERE b = 2
```

### 3. Control the Number of Indexes

More indexes are not always better. Each index increases overhead for write operations.

### 4. Use EXPLAIN for Analysis

```sql
EXPLAIN SELECT * FROM users WHERE email = 'test@example.com';
```

## Index Introspection

`backend.introspector.list_indexes(table)` and
`get_index_info(table, name)` read `information_schema.STATISTICS`, one row per
key part, and each `IndexColumnInfo` reports what that part actually stores:

| Field | `STATISTICS` source | Meaning |
|-------|---------------------|---------|
| `name` | `COLUMN_NAME` | The indexed column. Empty for an expression key, which has no column |
| `ordinal_position` | `SEQ_IN_INDEX` | The part's position in the key, 1-based |
| `prefix_length` | `SUB_PART` | Characters (bytes for binary columns) the index stores; `None` means the whole value |
| `expression` | `EXPRESSION` (8.0.13+) | The key text of a functional key part; `None` means a plain column |
| `is_descending` | `COLLATION = 'D'` | Whether the part is stored descending (8.0+) |
| `is_included` | -- | Always `False`: MySQL has no `INCLUDE` clause |
| `is_visible` (on `IndexInfo`) | `IS_VISIBLE` (8.0+) | `NO` for an index the optimizer will not choose on its own |

```python
from rhosocial.activerecord.backend.introspection.types import IndexType

# CREATE TABLE articles (
#     id INT PRIMARY KEY,
#     title VARCHAR(200),
#     n INT,
#
#     KEY idx_title_prefix (title(20)),   -- prefix key
#     KEY idx_n_double ((n * 2)),         -- functional key part
#     KEY idx_created_desc (id DESC),     -- descending
#     KEY idx_n (n)
# ) ENGINE=InnoDB;
# ALTER TABLE articles ALTER INDEX idx_n INVISIBLE;

for index in backend.introspector.list_indexes("articles"):
    print(index.name, "visible" if index.is_visible else "invisible")
    for part in index.columns:
        print(
            " ", part.ordinal_position,
            part.name or "<expression>",
            part.expression,
            part.prefix_length,
            "DESC" if part.is_descending else "ASC",
        )
```

The projection is chosen per release from the recorded `information_schema`
surface, so an older server is never asked a column it would refuse with
`1054 unknown column`:

| Release | Index columns read |
|---------|--------------------|
| 5.6, 5.7 | `INDEX_NAME`, `NON_UNIQUE`, `SEQ_IN_INDEX`, `COLUMN_NAME`, `INDEX_TYPE`, `SUB_PART`, `NULLABLE`, `COLLATION` |
| 8.0.0 and later | the above plus `IS_VISIBLE` |
| 8.0.13 and later | the above plus `EXPRESSION` |

A dialect that has not run `introspect_and_adapt()` reads the 5.6/5.7 surface,
because a version nobody confirmed cannot be assumed to answer a newer column.
The absent columns are not guessed at either: on those releases the parser
reports `prefix_length=None` (nothing is truncated), `is_descending=False` and
`is_visible=True` (a server that cannot hide an index has no hidden one), and
`expression=None` (a server that cannot store a functional key has no expression
key). `filter_condition` is always `None` as well: MySQL has no partial index,
so there is no predicate to report.

Because these facts are now reported rather than dropped, a static coverage
analysis can tell the shape it is looking at: `IndexCoverageAnalyzer` answers
`UNKNOWN` for a prefix key (the index stores only a fragment of the value) and
for a functional key part (the stored value is not a column a query names),
instead of guessing `COVERING` from a column name that happens to match. A
hidden index keeps its verified shape -- the verdict describes what the index
stores, and the report notes that the optimizer will not pick it on its own.

MariaDB is not this backend and does not answer these columns the same way (it
spells a hidden index `IGNORED`), so nothing above is a promise about it.

## Index Hints

MySQL's old-style index hints attach to a table reference and tell the optimizer
which indexes to consider for the join, the `ORDER BY` phase or the `GROUP BY`
phase:

```sql
tbl_name [[AS] alias] [index_hint_list]

USE|FORCE|IGNORE {INDEX|KEY} [FOR {JOIN|ORDER BY|GROUP BY}] (index_list)
```

The backend models the hint list with `MySQLIndexHint` and attaches it through
`MySQLIndexHintedRelationRef`:

```python
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.impl.mysql.expression import (
    MySQLIndexHint,
    MySQLIndexHintedRelationRef,
)

hint = MySQLIndexHint("USE", "JOIN", ("idx_name_status",))
source = MySQLIndexHintedRelationRef(
    dialect, Table(dialect, "users"), alias="u", index_hints=[hint]
)
# FROM `users` AS `u` USE INDEX FOR JOIN (`idx_name_status`)
```

`MySQLIndexHint.for_every_scope("USE", ("idx_name_status",))` returns the three
hints that cover `JOIN`, `ORDER BY` and `GROUP BY` in one call.

Points worth knowing:

- **The `FOR` scope is always written.** MySQL reads a hint with no `FOR` clause
  as applying to all three scopes; MariaDB reads the same hint as `FOR JOIN`
  only. Because the two servers disagree about the meaning of the omission, this
  backend always renders an explicit scope and has no "all scopes" or scope-less
  form. Spell the scope you mean.
- **`PRIMARY` is a reserved word, not an index name.** Pass
  `primary_key=True`; the name is written bare (`(PRIMARY)`), never quoted, and
  a name spelled `PRIMARY` in `indexes` is refused.
- **`USE INDEX ()` is not expressible.** MySQL documents an empty index list as
  "use no indexes" while MariaDB does not document it at all, so a hint must
  name at least one index or set `primary_key=True`.
- **`USE` and `FORCE` are mutually exclusive** for the same table (server error
  1221). `USE` with `IGNORE`, and `FORCE` with `IGNORE`, are accepted, and the
  same index may be named in several hints.
- **Single-table `DELETE` rejects index hints.** MySQL applies hints to
  `SELECT` and `UPDATE`, and to multi-table `DELETE`; a single-table
  `DELETE ... USE INDEX (...)` is a syntax error (error 1064), so attach hints
  only to a reference in a statement form that accepts them.
- **The form is on its way out.** MySQL 8.4 documents the index-level optimizer
  hints (`JOIN_INDEX`, `GROUP_INDEX`, `ORDER_INDEX`, `INDEX` and their `NO_*`
  counterparts) as equivalent to and intended to supersede `FORCE INDEX` and
  `IGNORE INDEX`, and expects the old form to be deprecated. Those index-level
  hints are not modelled here yet.

💡 *AI Prompt:* "How to design efficient database indexes?"
