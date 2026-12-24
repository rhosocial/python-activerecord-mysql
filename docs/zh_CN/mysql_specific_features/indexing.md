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
