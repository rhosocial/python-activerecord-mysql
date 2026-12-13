# Command Line: Inspecting Dialect Support

The MySQL backend ships a CLI for answering, without writing code, what this dialect
answers and where it differs from the shared vocabulary — and, once connected, what
the server's own catalogue actually holds.

```bash
python -m rhosocial.activerecord.backend.impl.mysql --help
```

Subcommands: `info`, `query`, `introspect`, `status`, `named-expression`,
`named-procedure`, `named-procedure-graph`, `named-migration`, `named-connection`.

## `info`: no database needed

`info` builds the dialect class and connects to nothing:

```bash
python -m rhosocial.activerecord.backend.impl.mysql info
python -m rhosocial.activerecord.backend.impl.mysql info -v
python -m rhosocial.activerecord.backend.impl.mysql info -vv
python -m rhosocial.activerecord.backend.impl.mysql info -o json
```

This is the entry point for "what does the framework believe this engine can do".
It answers the **capability surface**, not "what the server currently has".

### Reading the output

The command ends with a section like this:

```text
Capability Groups (support degree):
  87 groups (43 generic, 44 specific); 1065 members:
  475 reuse, 187 override, 403 proprietary; 590 answers differ from the shared vocabulary

  Shared vocabulary (generic layer)
    advanced_grouping        3 members  (3 reuse)  yes=0 no=2
    cte                      2 members  (2 reuse)  yes=0 no=0
    ...
  This backend's own vocabulary (specific layer)
    types                  106 members  (106 proprietary)  yes=53 no=0
    partition               61 members  (11 override, 50 proprietary)  yes=27 no=3
    ...
```

The four counts are **provenance**, not switch values:

| Word | Means |
|------|-------|
| `reuse` | generic's implementation is in force |
| `override` | this backend replaced generic's |
| `proprietary` | vocabulary generic never declared — this engine's own |
| `absent` | nothing declares it |

Switches get their own tally, `yes=… no=…`. An `unresolved=…` entry means that probe
raised — usually an insufficient server version or a missing compile-time extension,
and **not** a refusal.

`-v` appends the difference list: which `generic:` groups this backend has rewritten,
member by member, and which `<backend>:` groups are its own vocabulary entirely.

### `-vv`: the diagnostic view

`-vv` adds a line per member with the **answer, the provenance, and the class whose
declaration is in force**:

```text
    constraint                  27 members  (22 override, 5 proprietary)  yes=9 no=14
        format_alter_constraint_action           -           override  <- MySQLConstraintMixin
        supports_add_constraint                  True        override  <- MySQLConstraintMixin
        supports_alter_constraint                True        proprietary <- MySQLConstraintMixin
    types                      106 members  (106 proprietary)  yes=53 no=0
        format_data_type_bigint                  -           proprietary <- MySQLTypeSupportMixin
        ...
```

The column after `<-` is the one worth reading:

- provider is a **domain mixin** → normal; the answer belongs to the domain it is about.
- provider is the **dialect class itself** → the answer was written in the composition
  skeleton, which is not a capability domain; a group usually disappears from the
  resolved surface when that happens.
- a switch shows `unresolved(…)` → it depends on the server, and must not be read as a
  refusal.

### `-o json`

The same structure appears under the `capability_surface` key: `totals`, `groups`,
`differences`. Per-member detail is **not** carried by default — it repeats a
fully-qualified class name per member and dominates the payload — and is present only
at `-vv`.

## `rich` is optional

With it installed the same command renders a table; without it, JSON. Both are correct
outcomes rather than a degradation:

```bash
pip install rich          # if you want the table
```

When calling the CLI from a script, do not depend on the format — ask with `-o json`.

## After connecting: `status` and `introspect`

`info` reports what the **dialect class** answers. To learn what **this server** does,
connect first.

### `status`: the server's live configuration and state

```bash
python -m rhosocial.activerecord.backend.impl.mysql status --host 127.0.0.1 --port 3306 \
  --user root --password secret --database app
```

Live values — version, variables, status counters — complementing `info`'s static answers.

### `introspect`: the catalogue

```bash
python -m rhosocial.activerecord.backend.impl.mysql introspect tables -o json
python -m rhosocial.activerecord.backend.impl.mysql introspect columns orders -o json
python -m rhosocial.activerecord.backend.impl.mysql introspect indexes orders -o json
```

This reads the catalogue: which tables, columns, indexes, constraints, views and
routines really exist. It is a different question from the capability surface —
the surface says "which statements can I render", introspection says "what the
database actually holds".

### The version changes the answers

After connecting, the backend runs `introspect_and_adapt()`, writing the server's real
version into the dialect. Only then do `supports_*()` answers reflect **that server**
rather than the class's defaults. So the same backend:

- answers "what the class can do" in `info` (the conservative answer when the version is
  unknown);
- may answer differently for the same question once connected and adapted.

To decide whether a version-gated feature is usable, the order matters: connect, adapt,
then ask.

```bash
python -m rhosocial.activerecord.backend.impl.mysql status --host ... --user ...
python -m rhosocial.activerecord.backend.impl.mysql info -vv
```

A probe that reads `unresolved(…)` offline usually becomes a definite yes or no once
connected.

## The same implementation, from code

The CLI and your code use one kernel:

```python
from rhosocial.activerecord.backend.dialect import describe_dialect
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect

surface = describe_dialect(MySQLDialect())                               # summary
detailed = describe_dialect(MySQLDialect(), include_member_detail=True)  # diagnostic
```

`describe_dialect` needs only the dialect class, never a connection — the same reason
`info` works offline.

## See also

- **[CLI usage](cli/README.md)** — connection flags and the other subcommands
- **[Dialect](mysql_specific_features/dialect.md)** — this backend's own implementation
- **[Introspection](mysql_specific_features/introspection.md)** — the capabilities it exposes
- **[The Generic and Specific Layers](https://github.com/Rhosocial/python-activerecord/blob/main/docs/en_US/backend/capability-surface.md)** — groups,
  provenance states and composition strategies
