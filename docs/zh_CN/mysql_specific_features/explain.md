# EXPLAIN 支持

## 概述

MySQL 后端提供对 `EXPLAIN` 语句的完整支持，可用于分析查询性能并查看执行计划。该功能通过统一的 API 与 ActiveRecord 查询构建器集成，同时暴露 MySQL 特有的行为。

主要能力：
- 基础 `EXPLAIN`，用于查看执行计划
- `EXPLAIN ANALYZE`，返回实际运行时统计数据（需要 MySQL 8.0.18+）
- 多种输出格式：`TEXT`、`JSON`（5.6.5+）、`TREE`（8.0.16+）
- 结构化结果解析，通过 `MySQLExplainResult` 访问
- 两种 JSON schema 家族的结构化计划解析（`json_plan`）
- 索引使用分析辅助方法
- 同步与异步双模式支持

## 基本用法

### 通过查询构建器使用 EXPLAIN

```python
from rhosocial.activerecord.backend.expression.statements import ExplainFormat

# 简单 EXPLAIN — 返回 MySQLExplainResult
result = User.query().explain().all()

# 查看生成的 SQL 前缀
print(result.sql)  # EXPLAIN SELECT ...

# 打印执行耗时（秒）
print(result.duration)
```

### 读取结果行

```python
result = User.query().explain().all()

for row in result.rows:
    print(row.id, row.select_type, row.table, row.type)
    print("  key:", row.key, "rows:", row.rows, "extra:", row.extra)
```

每行是一个 `MySQLExplainRow`，对应 MySQL 12 列固定格式输出：

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | `Optional[int]` | 查询块标识符 |
| `select_type` | `Optional[str]` | 查询类型（`SIMPLE`、`PRIMARY`、`SUBQUERY` 等） |
| `table` | `Optional[str]` | 表名 |
| `partitions` | `Optional[str]` | 匹配的分区 |
| `type` | `Optional[str]` | 连接类型（`ALL`、`index`、`ref`、`eq_ref`、`const` 等） |
| `possible_keys` | `Optional[str]` | 候选索引 |
| `key` | `Optional[str]` | 实际选用的索引 |
| `key_len` | `Optional[str]` | 所选索引的长度 |
| `ref` | `Optional[str]` | 与索引进行比较的列 |
| `rows` | `Optional[int]` | 预估检查的行数 |
| `filtered` | `Optional[float]` | 表条件过滤后剩余行的百分比 |
| `extra` | `Optional[str]` | 附加信息（字段别名为 `Extra`） |

`rows` 保存 12 列的表格化报告。`FORMAT=JSON` 与 `FORMAT=TREE` 则改为返回单个文本
单元格，因此两者都让 `rows` 为空：JSON 文档会被解析为 `result.json_plan`（见
[结构化 JSON 计划](#结构化-json-计划)），而 `plan_format` 指明结果属于哪种形态。

## 输出格式

### TEXT 格式（默认）

```python
# 默认情况下不生成 FORMAT 子句
result = User.query().explain().all()
# 生成: EXPLAIN SELECT ...
```

### JSON 格式（MySQL 5.6.5+）

```python
result = User.query().explain(format=ExplainFormat.JSON).all()
# 生成: EXPLAIN FORMAT=JSON SELECT ...
```

### TREE 格式（MySQL 8.0.16+）

```python
result = User.query().explain(format=ExplainFormat.TREE).all()
# 生成: EXPLAIN FORMAT=TREE SELECT ...
```

**重要说明：**
- 格式化器会拒绝当前配置版本不接受的格式（抛出 `UnsupportedFeatureError`），而不是把它发送给服务器。
- 使用前可通过 `backend.dialect.supports_explain_format_tree()` 检查可用性。
- `TEXT` 是默认输出，而不是 MySQL 能解析的格式名：在 9.0+ 上格式化器会显式生成 `FORMAT=TRADITIONAL`，以保证仍选中经典表格。

## 结构化 JSON 计划

`EXPLAIN FORMAT=JSON` 既不返回 12 列表格，也不返回文本树：服务器返回一行一列
（列名 `EXPLAIN`），单元格的值就是整份 JSON 计划文档。后端会解析该文档，因此 JSON
结果不会被静默降级成空的 `rows`。

`plan_format` 记录服务器实际返回的是三种形态中的哪一种：

| `plan_format` | 服务器返回 | 结果内容 |
|---|---|---|
| `"tabular"` | 12 列报告 | `rows` 中每行一个 `MySQLExplainRow` |
| `"json"` | 单列 `EXPLAIN` 单元格，内容是 JSON 文档 | `json_plan` 已填充，`rows` 为空 |
| `"tree"` | 单列 `EXPLAIN` 单元格，内容是 TREE 文本 | `rows` 为空，`json_plan` 为 `None` |

```python
result = User.query().explain(format=ExplainFormat.JSON).all()

print(result.plan_format)                # "json"
plan = result.json_plan                  # MySQLExplainJsonPlan
print(plan.schema, plan.schema_version)  # legacy/None 或 modern/"2.1"
print(plan.supported)                    # 只有 schema 未知时才为 False

for table in plan.tables:                # 每个真实基表访问一个条目
    print(table.table_name, table.access_type, table.analyze_index_usage())
```

### 两个 JSON schema 家族

MySQL 的 JSON 输出存在两个属性名互不重叠的家族：

| 家族 | 根对象 | 实际选用的索引 | 覆盖标记 | 观察到的版本 |
|---|---|---|---|---|
| legacy | `query_block` | `key` | `using_index`、`using_index_for_group_by` 等 | 5.6.5 – 9.x |
| `json_schema_version` 2.x | `query` / `query_plan` | `index_name` | `covering` | 26.x（`"2.1"`） |

分派依据是文档本身，而非服务器版本：8.4 手册只记录了 legacy 的属性名，而该版本的
服务器可能已经改用另一个家族。遇到本后端无法识别的 `json_schema_version` 时，结果为
`schema == "unsupported"`、`supported is False`、`tables == []`、计划判定为
`"unknown"`；若按猜测的属性名去读，就是在凭空捏造答案。若文档既没有
`json_schema_version` 也没有 `query_block`，则抛出后端的 `DatabaseError`。

### 哪些节点会被收集为计划表

`json_plan.tables` 中每个条目对应一次**真实基表访问**；包装节点只作为遍历路径：

- **Legacy**（`query_block`）：遍历是对对象与数组的通用深度优先，并把外层的
  `query_block.select_id` 带到遇到的每张表上，因此 `nested_loop`、
  `ordering_operation`、`grouping_operation`、`duplicates_removal`、各类
  `*_subqueries` 包装以及 `union_result` 都无需逐个点名即可到达。合成节点
  （`<union1,2>`、`<derived2>`、`<subquery2>` 等）以及带
  `materialized_from_subquery` 的节点不会被收集；后者会转而遍历其物化子查询。
  仅有 `"message": "No tables used"` 一类消息的节点没有 `access_type`，因此不是表。
- **Modern**（`json_schema_version` 2.x）：当节点带有表名，且 `access_type` 不是包装
  步骤（`join`、`sort`、`filter`、`aggregate`、`materialize`、
  `temp_table_aggregate`、`rows_fetched_before_execution`）时，它是一个基表。
  `<temporary>` 与 `<union temporary>` 不是表，但会继续遍历它们的 `inputs`。本后端
  从未见过的访问类型仍会被收集，因此未来的计划不会凭空消失：它只是判定为
  `"unknown"`。

### JSON 节点的判定优先级

`MySQLExplainJsonTableAccess.analyze_index_usage()` 按下列顺序逐条判断，先命中者生效。
Legacy 节点：

| # | 条件 | 判定 |
|---|---|---|
| 1 | `access_type` 缺失或为空 | `"unknown"` |
| 2 | `access_type == "ALL"`（即使有 `key`，此时它只是候选） | `"full_scan"` |
| 3 | `using_index == true` | `"covering_index"` |
| 4 | `using_index_for_group_by == true`（松散索引扫描不读行） | `"covering_index"` |
| 5 | `access_type == "index"`、`key == "PRIMARY"` 且 `using_index` 不为 `false`（InnoDB 聚集索引） | `"covering_index"` |
| 6 | `access_type == "index_merge"`（由类型决定，不看是否有 `key`） | `"index_with_lookup"` |
| 7 | `using_index_condition == true`（ICP 仍读整行） | `"index_with_lookup"` |
| 8 | `using_index_for_skip_scan == true` | `"index_with_lookup"` |
| 9 | `key` 非空（`index_merge` 时为列表） | `"index_with_lookup"` |
| 10 | 其余情况 | `"full_scan"` |

Modern 节点：

| # | 条件 | 判定 |
|---|---|---|
| 1 | `access_type` 缺失或为空 | `"unknown"` |
| 2 | `access_type == "table"` | `"full_scan"` |
| 3 | `access_type` 为 `"index"` 或 `"index_merge"`，且 `covering == true` | `"covering_index"` |
| 4 | 同上，且 `covering == false` | `"index_with_lookup"` |
| 5 | 同上，且 `covering` 缺失 | `"unknown"` |
| 6 | 其它任何访问类型 | `"unknown"` |

无论 `using_filesort` 与 `using_temporary_table` 记录在表节点还是外层包装上，都不会
改变判定。覆盖性也绝不从 `used_columns` 子集（legacy）或 `key_columns` 列表（modern）
推断：InnoDB 的二级索引会隐式附加主键，因此列列表再窄也不能证明没有回表。判定只听
该家族自己的标记。

这两张表有两点值得明确说明：

- legacy 规则 1 只在手工构建节点时可达：没有 `access_type` 的计划节点根本不会被收集
  （它是包装或消息），而 `union_result` 本身也不是表；
- legacy 家族没有"无法识别的访问类型"这一栏，因此 `access_type` 非空的 legacy 节点
  永远不会得到 `"unknown"`——规则 10 会把它定为 `"full_scan"`。只有在 MySQL 自己声明
  覆盖性的 modern 家族里，被点名的表才可能报 `"unknown"`。

### 计划级聚合

`json_plan.analyze_index_usage()` 与 `result.analyze_index_usage()` 在存在 JSON 计划时
优先使用它，并且比表格化聚合更保守：

1. `supported is False`（schema 未知）→ `"unknown"`。
2. `json_plan.tables` 为空 → `"unknown"`：不读任何基表的计划（如 `SELECT 1`）对索引
   使用没有表态。
3. 任一节点为 `"full_scan"` → `"full_scan"`。
4. 否则任一节点为 `"unknown"` → `"unknown"`：它可能正是决定该计划的全表扫描或回表。
5. 否则任一节点为 `"index_with_lookup"` → `"index_with_lookup"`。
6. 否则所有节点都是 `"covering_index"` → `"covering_index"`。

表格化聚合会先丢弃 `"unknown"` 行再判定，JSON 路径不这样做：读不出来的那个节点恰恰
可能是关键的那个。

### 错误处理

非法计划文本按方言错误处理，而不是给出部分结果：

- 无法解析的文本、根不是对象、或已识别文档未通过模型校验，都会抛出后端的
  `DatabaseError`，并链上原始错误；
- SQL 要求 `FORMAT=JSON`，但单个计划单元格不是 JSON 对象，同样抛
  `DatabaseError`：服务器接受了请求却给了别的东西，调用方不会收到静默的空结果。

## EXPLAIN ANALYZE（MySQL 8.0.18+）

`EXPLAIN ANALYZE` 会实际执行查询，并在代价估算的基础上同时返回真实的运行时统计数据，可用于对比预估行数与实际行数及耗时。

```python
# 基础 ANALYZE
result = User.query().explain(analyze=True).all()
# 生成: EXPLAIN ANALYZE SELECT ...

# ANALYZE 不会带上 FORMAT=JSON
result = User.query().explain(analyze=True, format=ExplainFormat.JSON).all()
# 生成: EXPLAIN ANALYZE SELECT ...   （FORMAT 子句被丢弃）
```

**重要说明：**
- `EXPLAIN ANALYZE` **会真正执行查询**。在生产环境中对写操作使用时请谨慎评估副作用。
- 需要 MySQL 8.0.18+，在低版本上服务器将返回错误。
- `ANALYZE` 有自己的 TREE 报告，MySQL 拒绝与 `FORMAT=JSON` 同时使用，因此本后端从不
  生成该组合。`analyze=True` 时到来的 JSON 请求（那是本方言的推荐默认值，而不是调用方
  的明确要求）会被丢弃而非发送，结果读取为 `plan_format == "tree"`。
  `EXPLAIN ANALYZE FORMAT=TRADITIONAL` 会被按名拒绝（`UnsupportedFeatureError`）。

## 生成的 SQL 语法

MySQL 使用平铺式（无括号）选项语法，与 PostgreSQL 的括号式语法不同：

```
EXPLAIN [ANALYZE] [FORMAT=TEXT|JSON|TREE] <语句>
```

`ANALYZE` 关键字始终在 `FORMAT` 之前：

```python
# 仅 analyze=True
# → EXPLAIN ANALYZE SELECT ...

# 仅指定 format
# → EXPLAIN FORMAT=JSON SELECT ...

# 同时指定两者
# → EXPLAIN ANALYZE SELECT ...   （ANALYZE 自己的报告，无 FORMAT 子句）
```

## 索引使用分析

`MySQLExplainResult` 提供基于启发式规则的索引使用快速评估，规则依赖 `type` 列、`key` 列及 `extra` 字段文本。本节描述的是表格化路径；JSON 结果改由 `json_plan` 判定，其优先级清单见上文[结构化 JSON 计划](#结构化-json-计划)。

两个判定方法都返回共享 `IndexUsage` 枚举的成员（`IndexUsage.FULL_SCAN`、`IndexUsage.INDEX_WITH_LOOKUP`、`IndexUsage.COVERING_INDEX` 或 `IndexUsage.UNKNOWN`），与 SQLite 后端使用同一套词汇。该枚举继承自 `str`，因此历史上的字符串字面量（如 `"full_scan"`）仍然比较相等，`print(usage)` 仍然输出小写词。

```python
result = User.query().where(User.c.email == "alice@example.com").explain().all()

usage = result.analyze_index_usage()
print(usage)  # IndexUsage.FULL_SCAN | INDEX_WITH_LOOKUP | COVERING_INDEX | UNKNOWN

# 便捷属性
if result.is_full_scan:
    print("警告：检测到全表扫描")

if result.is_covering_index:
    print("最优：正在使用覆盖索引")

if result.is_index_used:
    print("索引已被使用")

# 直接判定单行 EXPLAIN 结果
row_usage = MySQLExplainResult.analyze_row_index_usage(result.rows[0])
```

### 索引使用判断规则

`extra` 按 `;` 拆分为去除首尾空白、大小写不敏感的 token，并做精确匹配而非子串匹配。单行判定（由 `analyze_row_index_usage(row)` 实现）规则如下：

| 条件 | 单行结果 |
|---|---|
| `type` 缺失或为空 | `"unknown"` |
| `type == "ALL"` | `"full_scan"` |
| `type == "index_merge"`（通常 `key` 为 `NULL`；Extra 含 `Using union(...)`、`Using intersect(...)` 或 `Using sort_union(...)`） | 存在覆盖 token 时为 `"covering_index"`，否则 `"index_with_lookup"` |
| `key` 为 `None`（非 `ALL`、非 `index_merge`） | `"full_scan"` |
| Extra 含精确 token `Using index` 或 `Using index for group-by`（且 `key` 已设置） | `"covering_index"` |
| `type == "index"` 且 `key == "PRIMARY"`（InnoDB 用户自定义聚集索引，即使没有 `Using index`） | `"covering_index"` |
| `key` 已设置，且不满足上述覆盖条件 | `"index_with_lookup"` |

Extra token 说明：

- `Using index` 是常见的覆盖索引标志。
- `Using index for group-by` 是松散索引扫描，可无需额外访问表数据即取出 `GROUP BY` 或 `DISTINCT` 查询的全部列，因此视为覆盖。
- `Using index condition` 是索引条件下推（ICP），仍会读取完整行，因此除非同时存在覆盖 token，否则视为回表（lookup）。
- `Using index for skip scan` 视为回表（lookup），而非覆盖。
- `Using where`、`Using filesort`、`Using temporary`、`Using MRR` 不改变覆盖与否。

`type == "index"` 且 `key == "PRIMARY"` 的覆盖规则假设存储引擎为 MySQL 默认的 InnoDB：此时 `PRIMARY` 是包含所有表列的用户自定义聚集索引。对于非 InnoDB 存储引擎，`PRIMARY` 不是聚集索引，该行仍可能需要回表。

### 多行结果聚合

JOIN 与子查询会为每张表生成一行 EXPLAIN 结果，因此 `analyze_index_usage()` 会对所有带 `type` 的行按最坏情况优先的顺序做确定性聚合（JSON 计划改为对其收集到的节点聚合，且 `"unknown"` 的优先级高于 `"index_with_lookup"`）：

1. 没有有效行 → `"unknown"`。
2. 任意一行为 `"full_scan"` → `"full_scan"`。
3. 否则任意一行为 `"index_with_lookup"` → `"index_with_lookup"`。
4. 否则所有有效行均为覆盖 → `"covering_index"`。

## 异步 API

异步后端提供相同接口，在终止方法处使用 `await`：

```python
async def analyze_queries():
    # 简单异步 EXPLAIN
    result = await User.query().explain().all()

    # 带 JSON 格式的 ANALYZE
    result = await User.query().explain(
        analyze=True,
        format=ExplainFormat.JSON
    ).all()

    for row in result.rows:            # 仅表格化结果
        print(row.table, row.type, row.key)

    # FORMAT=JSON 没有 rows：改为读取已解析的计划
    print(result.plan_format, result.json_plan.analyze_index_usage())
```

## 运行时检查格式支持

使用 `dialect` 方法在调用前检查版本相关选项：

```python
dialect = backend.dialect

# 检查 ANALYZE 支持
if dialect.supports_explain_analyze():
    result = User.query().explain(analyze=True).all()

# 检查特定格式
if dialect.supports_explain_format_tree():
    result = User.query().explain(format=ExplainFormat.TREE).all()
else:
    result = User.query().explain(format=ExplainFormat.TEXT).all()
```

## 与复杂查询组合使用

EXPLAIN 可与完整的查询构建器链式调用配合：

```python
# JOIN 查询
result = (
    User.query()
    .join(Order, User.c.id == Order.c.user_id)
    .where(User.c.status == "active")
    .explain(format=ExplainFormat.JSON)
    .all()
)

# GROUP BY / 聚合
result = (
    Order.query()
    .group_by(Order.c.user_id)
    .explain(analyze=True)
    .count(Order.c.id)
)

# 子查询
result = (
    User.query()
    .where(User.c.id.in_(Order.query().select(Order.c.user_id)))
    .explain()
    .all()
)
```

## 版本兼容性

| 功能 | 最低 MySQL 版本 |
|---|---|
| 基础 `EXPLAIN` | 所有支持版本 |
| `EXPLAIN FORMAT=JSON` | 5.6.5 |
| `EXPLAIN FORMAT=TREE` | 8.0.16 |
| `EXPLAIN ANALYZE` | 8.0.18 |
| `EXPLAIN ANALYZE FORMAT=JSON` | 从不生成：`ANALYZE` 有自己的 TREE 报告，不会同时渲染 `FORMAT` 子句 |
| JSON 计划，legacy `query_block` schema | 5.6.5 – 9.x |
| JSON 计划，`json_schema_version` 2.x schema | 26.x（观察到 `"2.1"`）；家族由文档自行声明，不设服务器版本门槛 |

## API 参考

### MySQL 使用的 `ExplainOptions` 字段

| 字段 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `analyze` | `bool` | `False` | 生成 `ANALYZE` 关键字（需要 8.0.18+） |
| `format` | `Optional[ExplainFormat]` | `None` | 输出格式（`TEXT`/`JSON`/`TREE`/`TRADITIONAL`） |

其他 `ExplainOptions` 字段（`verbose`、`costs=False`、`buffers`、`timing`、`settings`、`wal`）是 MySQL 语法不接受的 PostgreSQL 选项词；请求其中任何一个时，格式化器会抛出 `UnsupportedFeatureError`，而不是静默丢弃。

### `MySQLExplainResult` 方法与属性

| 方法 / 属性 | 说明 |
|---|---|
| `rows` | `List[MySQLExplainRow]`，解析后的表格化行；JSON 与 TREE 结果为空 |
| `json_plan` | `Optional[MySQLExplainJsonPlan]`，解析后的 JSON 文档；仅当 `plan_format == "json"` 时存在 |
| `plan_format` | `"tabular"`、`"json"` 或 `"tree"`，表示服务器实际返回的形态 |
| `sql` | 被 EXPLAIN 的完整 SQL 字符串 |
| `duration` | 查询执行耗时（秒） |
| `raw_rows` | 驱动返回的原始行数据 |
| `from_raw_rows(raw_rows, sql, duration)` | 类方法：识别形态并构建类型化结果 |
| `extract_plan_text(raw_rows)` | 静态方法：返回单个 `EXPLAIN` 单元格文本，表格化行返回 `None` |
| `analyze_row_index_usage(row)` | 单行静态判定方法：返回共享 `IndexUsage` 成员 |
| `analyze_index_usage()` | 存在 `json_plan` 时优先使用它，否则聚合表格化行：返回共享 `IndexUsage` 成员（`IndexUsage.FULL_SCAN`、`IndexUsage.INDEX_WITH_LOOKUP`、`IndexUsage.COVERING_INDEX` 或 `IndexUsage.UNKNOWN`） |
| `is_full_scan` | `analyze_index_usage()` 为 `IndexUsage.FULL_SCAN` 时为 `True` |
| `is_index_used` | 有任意索引被使用时为 `True` |
| `is_covering_index` | 使用了覆盖索引时为 `True` |

### `MySQLExplainJsonPlan` 属性

| 属性 / 方法 | 说明 |
|---|---|
| `schema` | `"legacy"`、`"modern"` 或 `"unsupported"` |
| `schema_version` | 文档的 `json_schema_version` 文本；legacy 家族为 `None` |
| `supported` | 仅在 schema 版本无法识别时为 `False` |
| `tables` | `List[MySQLExplainJsonTableAccess]`，每个真实基表访问一个条目 |
| `raw_plan` | 原样保留的 JSON 文档 |
| `from_text(text)` / `from_document(document)` | 类方法：解析并按 schema 标记分派 |
| `analyze_index_usage()` | 计划级判定，对 `tables` 做保守聚合 |

`MySQLExplainJsonTableAccess` 把两个家族投影到同一模型上：`key_names()` 返回报告的
索引名（legacy `index_merge` 时是列表）、`is_primary_key()` 表示是否恰好读取一个名为
`PRIMARY` 的索引、`analyze_index_usage()` 给出单节点判定。模型未声明的属性保留在
`model_extra` 中，从不参与判定。

### `MySQLDialect` 方法

| 方法 | 返回值 | 说明 |
|---|---|---|
| `supports_explain_analyze()` | `bool` | 服务器版本 ≥ 8.0.18 时为 `True` |
| `supports_explain_format_text/json/tree/traditional()` | `bool` | 服务器接受该格式词时为 `True`；XML/YAML 恒为 `False` |
| `format_explain_statement(expr)` | `str` | 构建 `EXPLAIN [ANALYZE] [FORMAT=X]` 前缀 |

## 最佳实践

- **程序化分析推荐使用 JSON 格式。** `FORMAT=JSON` 提供结构化的计划树，比纯文本更易解析——而且后端已替你解析好，直接读 `result.json_plan`，不要再去解析 `raw_rows`。
- **读 `rows` 之前先看 `plan_format`。** JSON 与 TREE 结果都只返回一个文本单元格，因此两者 `rows` 均为空；`plan_format` 告诉当前持有的是哪种形态。
- **JSON 计划的 `"unknown"` 是有效答案。** 它表示某个节点使用了本后端不认识的访问类型或 schema 版本；此时应查看 `json_plan.tables`，而不是假定最好或最坏。
- **`EXPLAIN ANALYZE` 仅用于开发阶段。** 该语句会真正执行查询，仅在需要实际行数和耗时数据时使用。
- **混合版本环境中使用前检查格式支持。** 在多版本 MySQL 环境下，始终调用 `dialect.supports_explain_format_tree()` 进行检查。
- **结合索引分析。** 在集成测试中使用 `result.is_full_scan` 作为快速冒烟测试，及时发现意外的全表扫描。

💡 *AI 提示词：说明如何在 rhosocial-activerecord 中使用 MySQL 8.0 的 EXPLAIN ANALYZE FORMAT=JSON 诊断慢查询。*
