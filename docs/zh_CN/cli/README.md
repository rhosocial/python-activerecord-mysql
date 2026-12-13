# 命令行界面

## 概述

MySQL 后端自带命令行界面，用于在不写 Python 代码的情况下执行 SQL、读取服务器目录
（catalogue）、查看方言信息以及维护分区。共注册十个子命令，分为两组：

| 分组 | 命令 |
|------|------|
| 后端专有 | `info`、`query`、`introspect`、`status`、`partition` |
| 核心继承 | `named-expression`、`named-procedure`、`named-procedure-graph`、`named-migration`、`named-connection` |

第一组面向 MySQL（`info` 则只面向方言对象本身）；第二组来自核心库的命名对象框架，
每个后端都提供这五个命令，差别只在命令背后构造连接的后端工厂。

`info` 与 `introspect` 回答的不是同一个问题：`info` 报告**方言**能做什么，
`introspect` 报告**已连接的服务器**里有什么。两者的区分及能力面输出见
[命令行：查看方言支持情况](../cli.md)。

## 入口

安装本包会注册 `rhosocial-activerecord-mysql` 控制台脚本（声明于 `pyproject.toml`）。
模块入口与之等价，且不要求脚本位于 `PATH` 中：

```bash
rhosocial-activerecord-mysql --help
python -m rhosocial.activerecord.backend.impl.mysql --help
```

两种形式都接受子命令及其选项：

```bash
python -m rhosocial.activerecord.backend.impl.mysql <command> [options]
```

不指定子命令时，命令列表会打印到 stderr 并以退出码 1 结束。每个子命令都有自己的
`--help` 与示例。

## 通用参数

接受连接参数的命令共用同一组连接参数。默认值与环境变量以参数定义本身为准，而不只是
帮助文本。

| 参数 | 默认值 | 环境变量 |
|------|--------|----------|
| `--host` | `localhost` | `MYSQL_HOST` |
| `--port` | `3306` | `MYSQL_PORT` |
| `--database` | 无 | `MYSQL_DATABASE` |
| `--user` | `root` | `MYSQL_USER` |
| `--password` | 空字符串 | `MYSQL_PASSWORD` |
| `--charset` | `utf8mb4` | `MYSQL_CHARSET` |
| `--ssl` | `auto` | 不从环境变量读取 |
| `--async` | 关闭 | — |
| `--named-connection QUALIFIED_NAME` | 无 | — |
| `--conn-param KEY=VALUE` | 无；可重复 | — |
| `-o`、`--output` | `table` | — |
| `--rich-ascii` | 关闭 | — |

说明：

- `--ssl` 接受 `auto`、`require`、`verify-ca`、`verify-full`、`disabled`。
  其中只有 `disabled` 会写入连接配置（`ssl_disabled=True`）；另外四种模式保留
  后端默认的 SSL 行为。
- `--async` 让命令改用 `AsyncMySQLBackend`。需要连接的命令都带这个开关；
  `named-connection` 不连接数据库，因此不接受它；`info` 为保持参数整齐也接受它，
  但不会切换后端。
- `--conn-param` 是对命名连接的覆盖参数。没有 `--named-connection` 时，解析出的
  键值对不会用于构造连接配置。
- `--database` 在一般情况下可选，但 `introspect` 与 `status` 要求它（或一个命名
  连接），两者都没有时以退出码 1 结束。

### 输出格式

`-o` 选择渲染器，可用集合因命令而异：

| 格式 | `query`、`introspect`、`status`、`named-*` | `info` | 行为 |
|------|--------------------------------------------|--------|------|
| `table` | 是（默认） | 是（默认） | 需要 `rich`；未安装时回退为 `json` |
| `json` | 是 | 是 | 结构化输出 |
| `csv` | 是 | 否 | 记录行 |
| `tsv` | 是 | 否 | 记录行 |

写脚本时要注意两处形状例外：

- `info` 只提供 `table` 与 `json`，因为它的载荷是一份嵌套报告，而不是行集。
- `status all` 产生嵌套概览；对它请求 `csv` 或 `tsv` 会回退为 `json`。

不要解析 `table` 的渲染结果。由其他程序读取结果时，请显式请求 `-o json`。

## 后端子命令

### info —— 环境与能力报告

`info` 不要求数据库。既没有 `--database` 也没有 `--named-connection` 时，它按
`--version`（默认 `8.0.0`）构造 `MySQLDialect`，离线报告能力面。给定数据库时它会
连接、执行 `introspect_and_adapt()`、读取服务器版本，并通过状态内省器执行
`SHOW VARIABLES`；连接失败则记录警告并回退到构造出的方言。

```bash
python -m rhosocial.activerecord.backend.impl.mysql info
python -m rhosocial.activerecord.backend.impl.mysql info --version 5.7.8
python -m rhosocial.activerecord.backend.impl.mysql info -v
python -m rhosocial.activerecord.backend.impl.mysql info -vv -o json
python -m rhosocial.activerecord.backend.impl.mysql info --database mydb --host 127.0.0.1 --user root
```

`-v` 追加按能力组的明细与差异清单；`-vv` 再追加每个成员一行。JSON 报告的键如下：

| 键 | 内容 |
|----|------|
| `database` | `type`、`version`、`version_tuple`、`connected` |
| `server` | `version`、`variables`、`source`、`connected` |
| `features` | 预留给后端专有的附加信息（当前为空） |
| `capabilities` | 按协议族分组的能力支持矩阵 |
| `capability_surface` | 组级别的来由视图；成员明细仅在 `-vv` 时携带 |
| `suggestions` | 方言实现的 suggestion 支持协议 |
| `protocols` | `capabilities` 的兼容别名 |

`--version` 只影响离线回退；一旦连上服务器，就采用服务器报告的版本。

### query —— 执行单条 SQL

`query` 连接、执行、渲染结果并断开。语句可以来自位置参数 `sql`、`-f/--file`
指定的文件，或 stdin 不是终端时读入的标准输入。

```bash
python -m rhosocial.activerecord.backend.impl.mysql query \
  --host 127.0.0.1 --port 3306 --database mydb --user root --password secret \
  "SELECT 1"

python -m rhosocial.activerecord.backend.impl.mysql query \
  --database mydb -f query.sql

python -m rhosocial.activerecord.backend.impl.mysql query --database mydb -o json \
  "SHOW TABLES"
```

只接受一条语句。除单个结尾分号外，语句中出现 `;` 都会以
`Error: Multiple SQL statements are not supported.` 拒绝。SELECT 与 DML/DDL 都可
执行；与 `named-expression` 不同，本命令没有 `--force`。

本命令专有选项：

| 选项 | 默认值 | 含义 |
|------|--------|------|
| `--log-level` | `INFO` | Python 日志级别；作用于 stderr |
| `-f`、`--file` | 无 | 从文件读取 SQL，而非使用位置参数 |

`--rich-ascii` 作用于表格渲染器。`--async` 通过 `AsyncMySQLBackend` 执行语句。

### introspect —— 读取目录

`introspect` 向在线服务器询问它持有什么。它是只读的：不创建、不修改、不删除任何
对象。每个问题都走后端自己的内省器，因此 CLI 看到的对象与解析结果和库中一致。

```bash
python -m rhosocial.activerecord.backend.impl.mysql introspect tables --database mydb
python -m rhosocial.activerecord.backend.impl.mysql introspect columns orders --database mydb
python -m rhosocial.activerecord.backend.impl.mysql introspect ddl orders --database mydb -o json
python -m rhosocial.activerecord.backend.impl.mysql introspect routines --database mydb
```

没有 `--schema` 参数。MySQL 只有一层命名空间，且称之为 database，因此 `--database`
既选择连接，也指明要读取的对象。`--database`（或 `--named-connection`）是必需的；
否则命令会打印错误并以退出码 1 结束。

#### 自省类型

`TYPE` 是必需的位置参数。以下为全部二十种类型，顺序与 `--help` 一致：

| 类型 | `NAME` | 回答什么 |
|------|--------|----------|
| `tables` | 拒绝 | 基表；`--include-system` 会加入 MySQL 自身的元数据库 |
| `views` | 可选：视图名 | 视图及其定义 |
| `columns` | 必需：表名 | 一张表的列 |
| `indexes` | 必需：表名 | 一张表的索引，含主键 |
| `foreign-keys` | 必需：表名 | 一张表的外键 |
| `triggers` | 可选：表名 | 触发器；给出名称时收窄到一张表 |
| `routines` | 可选：例程名 | 存储过程与函数，含参数和返回类型 |
| `constraints` | 可选：表名 | 表约束；CHECK 约束从 8.0.16 起存在 |
| `table-options` | 可选：表名 | 引擎、行格式、排序规则、自增值、注释与报告的大小 |
| `partitions` | 必需：表名 | 分区与子分区；结果为空表示该表未分区 |
| `unused-indexes` | 拒绝 | 没有使用记录的索引 |
| `table-stats` | 拒绝 | 每张表的使用计数 |
| `runtime` | 拒绝 | 实时运行时指标 |
| `index-stats` | 拒绝 | 每个索引的使用计数 |
| `dependencies` | 可选：对象名 | 对象依赖图 |
| `ddl` | 必需：表名 | 引擎给出的该表 DDL |
| `column-profiles` | 必需：表名 | 精确的逐列数据画像，代价是每列一次全表扫描 |
| `value-samples` | 必需：表名 | 采样值；`--column` 必需，`--limit` 可选 |
| `join-coverage` | 拒绝 | 两列值域的重叠程度；四个 join 参数均必需 |
| `database` | 拒绝 | 服务器与数据库信息 |

#### NAME 规则与退出码

`NAME` 是一个可选的位置参数，含义按类型固定：

- **必需** —— 该类型询问一张表，没有名字就无法回答。`tables`
  有意不在此列：单张表的报告正是本命令刻意舍弃的聚合结果。
- **可选** —— 这类目录族也可以针对单个成员作答。给出名字会收窄范围；对 `views`、
  `routines`、`table-options` 而言，名字不存在会报错。
- **拒绝** —— 该族为整个数据库作答。传入名字是错误，而不是被静默忽略的参数。

退出码：

| 退出码 | 原因 |
|--------|------|
| 1 | 缺少 `--database` / `--named-connection`、缺少必需的 `NAME`、缺少必需选项，或对象不存在（`views`、`routines`、`table-options`、`ddl`） |
| 2 | 向拒绝名字的类型传入 `NAME`、传入该类型不读取的选项，或所连服务器的方言不支持该类型 |

每种类型都受其方言 `supports_*` 开关门禁。门禁在 `introspect_and_adapt()` 之后
检查，因此回答针对眼前的服务器。服务器无法回答的族会在发送语句之前以退出码 2
结束，而不是打印一份空列表。

#### 按类型生效的选项

| 选项 | 生效类型 | 含义 |
|------|----------|------|
| `--include-system` | `tables` | 包含系统表 |
| `--column` | `value-samples` | 要采样的列（该类型必需） |
| `--limit` | `value-samples` | 最大值上限；省略时使用内省器自身的默认值 |
| `--left-table` | `join-coverage` | 左表（必需） |
| `--left-column` | `join-coverage` | 左列（必需） |
| `--right-table` | `join-coverage` | 右表（必需） |
| `--right-column` | `join-coverage` | 右列（必需） |

向不读取某选项的类型传入该选项会以退出码 2 拒绝，规则与类型无法使用的 `NAME`
相同。

### status —— 服务器配置与状态

`status` 连接、执行 `introspect_and_adapt()`，并报告服务器的实时配置与状态。
`--database`（或 `--named-connection`）是必需的。

```bash
python -m rhosocial.activerecord.backend.impl.mysql status all --database mydb
python -m rhosocial.activerecord.backend.impl.mysql status performance --database mydb -v
python -m rhosocial.activerecord.backend.impl.mysql status users --database mydb -o json
```

`TYPE` 默认为 `all`。七个取值如下：

| 类型 | 报告内容 |
|------|----------|
| `all`（默认） | 完整概览，嵌套报告 |
| `config` | 配置参数 |
| `performance` | 性能相关参数 |
| `connections` | 连接信息 |
| `storage` | 存储信息 |
| `databases` | 数据库列表 |
| `users` | 用户列表 |

`-v/--verbose` 会为表格视图追加列。对 `all` 而言，`csv` 与 `tsv` 会回退为 `json`，
因为概览不是扁平的行集。

### partition —— 计划、表生命周期与能力矩阵

`partition` 暴露后端的各类分区建议以及 CREATE/DROP TABLE 计划。`status` 打印能力
矩阵（操作、探针、探针值、本方言是否实现该操作的协议）：

```bash
python -m rhosocial.activerecord.backend.impl.mysql partition status
```

`plan` 只询问一个操作并打印决策，不执行 DDL；`apply` 在带 `--yes` 确认后执行语句链：

```bash
# CREATE 侧：CREATE TABLE 将携带的 PARTITION BY 子句（是子句，不是语句）
python -m rhosocial.activerecord.backend.impl.mysql partition plan \
  --table orders --op build --strategy 'RANGE COLUMNS' --key created_at \
  --definition p2026_01=2026-02-01 --definition p2026_02=2026-03-01

# DROP 侧：整表计划
python -m rhosocial.activerecord.backend.impl.mysql partition plan \
  --table orders --op table_drop
python -m rhosocial.activerecord.backend.impl.mysql partition apply \
  --table orders --op table_drop --yes
```

操作词汇是核心库的 `PartitionOperation`；`--op` 命名的是意图而非 SQL 动词，
因此一个能服务多种意图的后端机制会写在答案里，而不会变成新的操作。`--requested`
指定要报告的属性，每份报告都会说明是已兑现还是被拒绝，并给出原因。`-o json`
以单个对象返回同样的内容。

两个字段区分直接支持与等价支持：

- `direct_support` 重复引擎探针的结果。操作本身没有探针时（`build`、`retention`、
  `table_drop`）为 `null`。
- `equivalent_support` 在“探针说没有直接语句、但后端仍通过等价机制给出语句链”时为
  真——例如以 `REORGANIZE PARTITION` 表达的 RANGE `split`。表格输出此时会打印：
  `note: this backend has no direct statement for the operation; the chain uses an equivalent mechanism`。

`plan/apply` 退出码：

| 退出码 | 含义 |
|--------|------|
| 0 | 有值答案（`apply --yes` 时语句链已执行） |
| 1 | 被拒绝 |
| 2 | 无需操作 |
| 3 | 结构上不存在：本方言没有该操作的协议 |
| 4 | 用法问题：缺少策略，或 `apply` 未带 `--yes`（只打印语句链，不执行） |
| 5 | `apply --yes` 后执行失败 |

在 MySQL 上多步 DROP TABLE 语句链是非事务性的（`transactional_ddl=False`），因此会
携带 `non_transactional_chain`、`external_interference` 与
`no_success_guarantee` 警告并报告 `stop_and_report`；`apply` 仍会执行它。计划字段与
DROP 次序见 [MySQL 分区](../mysql_specific_features/partition.md)。

## 核心继承命令

五个 `named-*` 命令**不在本后端重新实现**。`cli/` 下的每个后端模块都是薄适配器：
它从核心助手构造解析器，并传入一个用本后端连接配置建连的后端工厂。参数解析、
名称解析、执行与输出都来自核心库，因此五个命令在各后端行为一致。
本后端只补上连接工厂；`named-expression` 另加一个 `--dialect-version` 选项。

这些条目是按全限定名寻址的 Python 对象，不是 SQL 存储例程。`named-procedure`
尤其与 MySQL 自身的 `CREATE PROCEDURE` / `CALL` 无关。

### named-connection —— 管理连接配置

本命令从不连接数据库，也不接受连接参数或 `-o`；输出为纯文本。

```bash
# 列出模块内定义的连接
python -m rhosocial.activerecord.backend.impl.mysql named-connection --list myapp.connections

# 查看某个连接（不显示敏感值）
python -m rhosocial.activerecord.backend.impl.mysql named-connection --show myapp.connections.prod_db

# 预览解析后的配置
python -m rhosocial.activerecord.backend.impl.mysql named-connection --describe myapp.connections.prod_db --param charset=utf8mb4
```

选项：`--list`、`--show QUALIFIED_NAME`、`--describe QUALIFIED_NAME`、
`--param KEY=VALUE`（可重复）。位置参数 `qualified_name` 对 `--show` 与
`--describe` 必需，对 `--list` 可选。

### named-expression —— 执行命名表达式

```bash
python -m rhosocial.activerecord.backend.impl.mysql named-expression \
  myapp.queries.high_value_orders --database mydb --param threshold=5000
```

选项：`-e/--example NAME`、`--param KEY=VALUE`（可重复）、`--describe`、
`--dry-run`、`--list`、`--force`（允许非 SELECT 语句）、`--explain`、
`--dialect-version`（方言用于能力探测的版本，如 `8.0.0`）。

### named-procedure —— 执行命名过程

```bash
python -m rhosocial.activerecord.backend.impl.mysql named-procedure \
  myapp.procedures.monthly_report --database mydb \
  --param month=2026-03 --transaction step
```

选项：`--param KEY=VALUE`（可重复）、`--describe`、`--dry-run`、`--list`、
`--transaction {auto,step,none}`（默认为 `auto`）。

### named-procedure-graph —— 执行命名过程图

```bash
python -m rhosocial.activerecord.backend.impl.mysql named-procedure-graph \
  myapp.graphs.monthly_close --database mydb --params '{"month": "2026-03"}'
```

选项：`--params JSON`、`--describe`、`--dry-run`、`--list`、`--validate`、
`--waves`、`--format {json,table,text}`、`--trace`。`--format` 是过程图报告
单独的格式开关；`-o` 仍负责记录结果的渲染方式。

### named-migration —— 执行命名迁移

```bash
python -m rhosocial.activerecord.backend.impl.mysql named-migration \
  myapp.migrations.v001.CreateUsersTable --database mydb --direction up

python -m rhosocial.activerecord.backend.impl.mysql named-migration \
  myapp.migrations --all --record-store ./migrations.json
```

选项：`--direction {up,down}`（默认 `up`）、`--record-store PATH_OR_FQN`、
`--dry-run`、`--describe`、`--list`、`--param KEY=VALUE`（可重复）、`--all`、
`--single-transaction`。`--all` 按依赖顺序执行模块内所有待执行迁移，要求
`--record-store`，且与 `--list`、`--describe` 互斥。

## 连接参数解析

命令构造后端时，配置按以下顺序解析：

1. 给定 `--named-connection` 时，使用该命名连接（并叠加 `--conn-param` 覆盖）；
2. 显式的 `--host`、`--port`、`--database`、`--user`、`--password`、`--charset`
   与 `--ssl`；
3. 默认值（`localhost`、`3306`、`root`、空密码、`utf8mb4`）。

命名连接是一个 Python 属性，因此其模块必须能在当前进程中导入（`PYTHONPATH`
会生效）。连接配置的更多内容见
[连接配置](../installation_and_configuration/configuration.md)。

## 全局选项

| 选项 | 适用命令 | 含义 |
|------|----------|------|
| `-h`、`--help` | 全部 | 显示帮助并退出 |
| `--rich-ascii` | `info`、`query`、`introspect`、`status`、`named-expression`、`named-procedure`、`named-procedure-graph`、`named-migration` | rich 表格使用 ASCII 边框 |
| `-v`、`--verbose` | `info`、`status` | 增加细节；`info` 可叠加两次 |
| `--version` | `info` | 离线时模拟的版本（默认 `8.0.0`） |
| `--log-level` | `query` | 日志级别（默认 `INFO`） |
| `-f`、`--file` | `query` | 要执行的 SQL 文件 |

## 架构

```
backend/impl/mysql/
├── __main__.py              # 解析器、分发、无子命令时的错误
└── cli/
    ├── __init__.py          # COMMAND_NAMES 与 register_commands()
    ├── connection.py        # 连接参数、配置解析、后端工厂
    ├── output.py            # table/json/csv/tsv 提供器工厂
    ├── info.py              # 后端子命令
    ├── query.py
    ├── introspect.py
    ├── status.py
    ├── partition.py         # 分区计划、表生命周期、能力矩阵
    └── named_*.py           # 核心助手的薄适配器
```

十个名称集中在同一个 `COMMAND_NAMES` 列表中，`register_commands()` 按该顺序注册
各自的解析器。后端子命令自带参数定义；`named-*` 适配器只补充一个连接父解析器
（`named-connection` 补的是空解析器）与后端工厂。

## 相关文档

- **[命令行：查看方言支持情况](../cli.md)** —— `info` 背后的能力面
- **[数据库内省](../mysql_specific_features/introspection.md)** —— 各内省族
- **[连接配置](../installation_and_configuration/configuration.md)** —— 配置、SSL 与字符集
