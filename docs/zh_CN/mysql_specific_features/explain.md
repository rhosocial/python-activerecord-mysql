# EXPLAIN 支持

## 概述

MySQL 后端提供对 `EXPLAIN` 语句的完整支持，可用于分析查询性能并查看执行计划。该功能通过统一的 API 与 ActiveRecord 查询构建器集成，同时暴露 MySQL 特有的行为。

主要能力：
- 基础 `EXPLAIN`，用于查看执行计划
- `EXPLAIN ANALYZE`，返回实际运行时统计数据（需要 MySQL 8.0.18+）
- 多种输出格式：`TEXT`、`JSON`（5.6.5+）、`TREE`（8.0.16+）
- 结构化结果解析，通过 `MySQLExplainResult` 访问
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

## EXPLAIN ANALYZE（MySQL 8.0.18+）

`EXPLAIN ANALYZE` 会实际执行查询，并在代价估算的基础上同时返回真实的运行时统计数据，可用于对比预估行数与实际行数及耗时。

```python
# 基础 ANALYZE
result = User.query().explain(analyze=True).all()
# 生成: EXPLAIN ANALYZE SELECT ...

# 带 JSON 格式的 ANALYZE（MySQL 8.0.21+）
result = User.query().explain(analyze=True, format=ExplainFormat.JSON).all()
# 生成: EXPLAIN ANALYZE FORMAT=JSON SELECT ...
```

**重要说明：**
- `EXPLAIN ANALYZE` **会真正执行查询**。在生产环境中对写操作使用时请谨慎评估副作用。
- 需要 MySQL 8.0.18+，在低版本上服务器将返回错误。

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
# → EXPLAIN ANALYZE FORMAT=JSON SELECT ...
```

## 索引使用分析

`MySQLExplainResult` 提供基于启发式规则的索引使用快速评估，规则依赖 `type` 列、`key` 列及 `extra` 字段文本：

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

JOIN 与子查询会为每张表生成一行 EXPLAIN 结果，因此 `analyze_index_usage()` 会对所有带 `type` 的行按最坏情况优先的顺序做确定性聚合：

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

    for row in result.rows:
        print(row.table, row.type, row.key)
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
| `EXPLAIN ANALYZE FORMAT=JSON` | 8.0.21 |

## API 参考

### MySQL 使用的 `ExplainOptions` 字段

| 字段 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `analyze` | `bool` | `False` | 生成 `ANALYZE` 关键字（需要 8.0.18+） |
| `format` | `Optional[ExplainFormat]` | `None` | 输出格式（`TEXT`/`JSON`/`TREE`/`TRADITIONAL`） |

其他 `ExplainOptions` 字段（`verbose`、`costs=False`、`buffers`、`timing`、`settings`、`wal`）是 MySQL 语法不接受的 PostgreSQL 选项词；请求其中任何一个时，格式化器会抛出 `UnsupportedFeatureError`，而不是静默丢弃。

### `MySQLExplainResult` 方法

| 方法 / 属性 | 说明 |
|---|---|
| `rows` | `List[MySQLExplainRow]`，解析后的结果行 |
| `sql` | 被 EXPLAIN 的完整 SQL 字符串 |
| `duration` | 查询执行耗时（秒） |
| `raw_rows` | 驱动返回的原始行数据 |
| `analyze_row_index_usage(row)` | 单行静态判定方法：返回共享 `IndexUsage` 成员（`IndexUsage.FULL_SCAN`、`IndexUsage.INDEX_WITH_LOOKUP`、`IndexUsage.COVERING_INDEX` 或 `IndexUsage.UNKNOWN`） |
| `analyze_index_usage()` | 聚合所有有效行：返回共享 `IndexUsage` 成员（`IndexUsage.FULL_SCAN`、`IndexUsage.INDEX_WITH_LOOKUP`、`IndexUsage.COVERING_INDEX` 或 `IndexUsage.UNKNOWN`） |
| `is_full_scan` | `analyze_index_usage()` 为 `IndexUsage.FULL_SCAN` 时为 `True` |
| `is_index_used` | 有任意索引被使用时为 `True` |
| `is_covering_index` | 使用了覆盖索引时为 `True` |

### `MySQLDialect` 方法

| 方法 | 返回值 | 说明 |
|---|---|---|
| `supports_explain_analyze()` | `bool` | 服务器版本 ≥ 8.0.18 时为 `True` |
| `supports_explain_format_text/json/tree/traditional()` | `bool` | 服务器接受该格式词时为 `True`；XML/YAML 恒为 `False` |
| `format_explain_statement(expr)` | `str` | 构建 `EXPLAIN [ANALYZE] [FORMAT=X]` 前缀 |

## 最佳实践

- **程序化分析推荐使用 JSON 格式。** `FORMAT=JSON` 提供结构化的计划树，比纯文本更易解析。
- **`EXPLAIN ANALYZE` 仅用于开发阶段。** 该语句会真正执行查询，仅在需要实际行数和耗时数据时使用。
- **混合版本环境中使用前检查格式支持。** 在多版本 MySQL 环境下，始终调用 `dialect.supports_explain_format_tree()` 进行检查。
- **结合索引分析。** 在集成测试中使用 `result.is_full_scan` 作为快速冒烟测试，及时发现意外的全表扫描。

💡 *AI 提示词：说明如何在 rhosocial-activerecord 中使用 MySQL 8.0 的 EXPLAIN ANALYZE FORMAT=JSON 诊断慢查询。*
