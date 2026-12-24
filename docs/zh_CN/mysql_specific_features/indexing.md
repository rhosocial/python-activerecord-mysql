# 索引与性能优化

## 概述

正确的索引设计是 MySQL 性能优化的关键。

## 索引类型

### 主键索引

```sql
-- 自动创建主键索引
CREATE TABLE users (
    id INT PRIMARY KEY
);
```

### 唯一索引

```sql
CREATE UNIQUE INDEX idx_email ON users(email);
```

### 普通索引

```sql
CREATE INDEX idx_name ON users(name);
```

### 复合索引

```sql
CREATE INDEX idx_name_status ON users(name, status);
```

## 最佳实践

### 1. 为 WHERE 条件创建索引

```python
# 经常用于查询的字段应建立索引
User.query().where(User.c.email == 'test@example.com')
# 应该在 email 字段上建立索引
```

### 2. 遵循最左前缀原则

```sql
-- 复合索引 (a, b, c) 支持:
-- WHERE a = 1
-- WHERE a = 1 AND b = 2
-- WHERE a = 1 AND b = 2 AND c = 3
-- 不支持: WHERE b = 2
```

### 3. 控制索引数量

索引并非越多越好，每个索引都会增加写操作的开销。

### 4. 使用 EXPLAIN 分析

```sql
EXPLAIN SELECT * FROM users WHERE email = 'test@example.com';
```

## 索引内省

`backend.introspector.list_indexes(table)` 与 `get_index_info(table, name)` 读取
`information_schema.STATISTICS`，一个键部分一行；每个 `IndexColumnInfo` 报告该部分实际
存储的内容：

| 字段 | `STATISTICS` 来源 | 含义 |
|------|------------------|------|
| `name` | `COLUMN_NAME` | 被索引的列。表达式键没有列，因此为空字符串 |
| `ordinal_position` | `SEQ_IN_INDEX` | 该部分在键中的位置（从 1 开始） |
| `prefix_length` | `SUB_PART` | 索引存储的字符数（二进制列为字节数）；`None` 表示存了整个值 |
| `expression` | `EXPRESSION`（8.0.13+） | 函数键部分的键表达式文本；`None` 表示是普通列 |
| `is_descending` | `COLLATION = 'D'` | 该部分是否以降序存储（8.0+） |
| `is_included` | -- | 恒为 `False`：MySQL 没有 `INCLUDE` 子句 |
| `is_visible`（在 `IndexInfo` 上） | `IS_VISIBLE`（8.0+） | 不可见索引（优化器不会自行选择）为 `NO` |

```python
from rhosocial.activerecord.backend.introspection.types import IndexType

# CREATE TABLE articles (
#     id INT PRIMARY KEY,
#     title VARCHAR(200),
#     n INT,
#
#     KEY idx_title_prefix (title(20)),   -- 前缀键
#     KEY idx_n_double ((n * 2)),         -- 函数键部分
#     KEY idx_created_desc (id DESC),     -- 降序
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

投影按服务器版本从已记录的 `information_schema` 表面中挑选，因此较早的服务器不会被问到
它将以 `1054 unknown column` 拒绝的列：

| 版本 | 读取的索引列 |
|------|-------------|
| 5.6、5.7 | `INDEX_NAME`、`NON_UNIQUE`、`SEQ_IN_INDEX`、`COLUMN_NAME`、`INDEX_TYPE`、`SUB_PART`、`NULLABLE`、`COLLATION` |
| 8.0.0 起 | 上述列加上 `IS_VISIBLE` |
| 8.0.13 起 | 上述列再加上 `EXPRESSION` |

尚未执行 `introspect_and_adapt()` 的 dialect 读取的是 5.6/5.7 表面：未经确认的版本不能
假定它会回答较新的列。缺失的列也不做猜测：在这些版本上解析器报告 `prefix_length=None`
（没有值被截断）、`is_descending=False`、`is_visible=True`（无法隐藏索引的服务器上没有
隐藏索引）、`expression=None`（不能存储函数键的服务器上没有表达式键）。`filter_condition`
同样恒为 `None`：MySQL 没有部分索引（partial index），因此没有谓词可报告。

这些事实现在被如实报告而不是丢弃，静态覆盖分析因此能看清它在看的形状：`IndexCoverageAnalyzer`
对前缀键（索引只存了值的一段）与函数键部分（存储的值不是查询点名的列）回答 `UNKNOWN`，
而不是靠"列名恰好相同"猜成 `COVERING`。不可见索引仍保留其已核实的形状——判定描述的是索引
存了什么，报告会注明优化器不会自行选择它。

MariaDB 不是本后端，它对这些列的回答方式不同（它把隐藏索引写成 `IGNORED`），因此以上内容
对它不作任何承诺。

## 索引提示（Index Hints）

MySQL 的旧式索引提示挂在表引用之后，告诉优化器在连接、`ORDER BY` 阶段或
`GROUP BY` 阶段应考虑哪些索引：

```sql
tbl_name [[AS] alias] [index_hint_list]

USE|FORCE|IGNORE {INDEX|KEY} [FOR {JOIN|ORDER BY|GROUP BY}] (index_list)
```

本后端用 `MySQLIndexHint` 表达一条提示，并通过 `MySQLIndexHintedRelationRef`
把它挂到表引用上：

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

`MySQLIndexHint.for_every_scope("USE", ("idx_name_status",))` 一次返回覆盖
`JOIN`、`ORDER BY`、`GROUP BY` 三条提示。

需要了解的事项：

- **`FOR` 作用域总是显式写出。** MySQL 把不带 `FOR` 子句的提示理解为作用于全部
  三个作用域，MariaDB 则把它理解为只作用于 `FOR JOIN`。两个服务器对"省略"的含义
  并不一致，因此本后端始终渲染显式作用域，也不提供"全部作用域"或无作用域的写法。
  请写出你真正想要的作用域。
- **`PRIMARY` 是保留字，不是索引名。** 传 `primary_key=True`，它会被直接写成
  `(PRIMARY)`，绝不加引号；在 `indexes` 里写 `PRIMARY` 会被拒绝。
- **`USE INDEX ()` 无法表达。** MySQL 把空的索引列表文档化为"不使用任何索引"，
  MariaDB 则没有这项文档，因此一条提示至少要写一个索引名，或设 `primary_key=True`。
- **`USE` 与 `FORCE` 互斥**（同一张表，服务器错误 1221）。`USE` 配 `IGNORE`、
  `FORCE` 配 `IGNORE` 都被接受，同一个索引名也可以出现在多条提示中。
- **单表 `DELETE` 不接受索引提示。** MySQL 对 `SELECT`、`UPDATE` 以及多表 `DELETE`
  应用索引提示；单表 `DELETE ... USE INDEX (...)` 是语法错误（错误 1064），
  因此只在接受提示的语句形式里挂提示。
- **这一形式正在退场。** MySQL 8.4 把索引级优化器提示（`JOIN_INDEX`、
  `GROUP_INDEX`、`ORDER_INDEX`、`INDEX` 以及对应的 `NO_*`）文档化为与
  `FORCE INDEX`、`IGNORE INDEX` 等价并计划取代它们，并预期旧形式将被废弃。
  本后端目前尚未建模这些索引级提示。

💡 *AI 提示词：* "如何设计高效的数据库索引？"
