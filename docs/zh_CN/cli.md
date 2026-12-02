# 命令行：查看方言支持情况

MySQL 后端自带一个 CLI，用于在不写代码的情况下查看"这个方言答什么、与共有词汇差在哪"，
以及在连上服务器之后读取真实的库结构。

```bash
python -m rhosocial.activerecord.backend.impl.mysql --help
```

子命令：`info`、`query`、`introspect`、`status`、`named-expression`、`named-procedure`、
`named-procedure-graph`、`named-migration`、`named-connection`。

## `info`：不需要数据库

`info` 只构造方言类，不连接任何服务器：

```bash
python -m rhosocial.activerecord.backend.impl.mysql info
python -m rhosocial.activerecord.backend.impl.mysql info -v
python -m rhosocial.activerecord.backend.impl.mysql info -vv
python -m rhosocial.activerecord.backend.impl.mysql info -o json
```

这是判断"框架认为这个引擎能做什么"的入口。它回答的是**能力面**，不是"服务器此刻有什么"。

### 读输出

末尾会多出一节：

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

四个数字是**来由**，不是开关值：

| 词 | 含义 |
|---|---|
| `reuse` | 通用层的实现在生效 |
| `override` | 本后端替换了通用层的 |
| `proprietary` | 通用层从未声明的词汇，本引擎自有 |
| `absent` | 无人声明 |

开关另有一行统计：`yes=… no=…`。若出现 `unresolved=…`，表示那个探针抛了异常——
通常是服务器版本或编译期扩展不足，**不是**"拒绝"。

`-v` 会在末尾展开"差异清单"：哪些 `generic:` 组被本后端改写了哪些成员，以及哪些
`<backend>:` 组整体属于自有词汇。

### `-vv`：诊断视图

`-vv` 会为每个成员追加一行，给出**答案、来由、以及生效声明的类**：

```text
    constraint                  27 members  (22 override, 5 proprietary)  yes=9 no=14
        format_alter_constraint_action           -           override  <- MySQLConstraintMixin
        supports_add_constraint                  True        override  <- MySQLConstraintMixin
        supports_alter_constraint                True        proprietary <- MySQLConstraintMixin
    types                      106 members  (106 proprietary)  yes=53 no=0
        format_data_type_bigint                  -           proprietary <- MySQLTypeSupportMixin
        ...
```

`<-` 右边那一列最值得看：

- 提供者是某个**域 mixin** → 正常，答案属于它所在的域。
- 提供者是**方言类自身** → 答案写在了组合骨架上，而那里不是能力域；这通常意味着
  某个组会从解析面上消失。
- 开关显示 `unresolved(…)` → 依赖服务器状态，不可当作拒绝。

### `-o json`

JSON 里同一个结构位于 `capability_surface` 键下，含 `totals`、`groups`、`differences`。
成员的逐项细节**默认不携带**——它按成员重复一个全限定类名，会占掉绝大部分体积；
只有 `-vv` 时才带上。

## `rich` 是可选依赖

装了就渲染成表格与彩色排版；没装则同一命令输出 JSON。两者都是正常结果，不是降级错误：

```bash
pip install rich          # 想要表格
```

程序化调用时不要依赖输出格式，用 `-o json` 明确请求。

## 连上服务器之后：`status` 与 `introspect`

`info` 说的是**方言类**的答案；要判断**这台服务器**的真实情况，需要先连接。

### `status`：服务器此刻的配置与状态

```bash
python -m rhosocial.activerecord.backend.impl.mysql status --host 127.0.0.1 --port 3306 \
  --user root --password secret --database app
```

它返回的是活值（版本、变量、状态计数），与 `info` 的静态答案互补。

### `introspect`：库结构

```bash
python -m rhosocial.activerecord.backend.impl.mysql introspect tables -o json
python -m rhosocial.activerecord.backend.impl.mysql introspect columns orders -o json
python -m rhosocial.activerecord.backend.impl.mysql introspect indexes orders -o json
```

这一步读的是 catalogue：真实存在哪些表、列、索引、约束、视图、例程。它与能力面是
两个不同的问题——能力面说"我能渲染什么语句"，内省说"库里实际有什么"。

### 版本会改变答案

后端连上服务器后会执行 `introspect_and_adapt()`，把服务器的真实版本写回方言。此后
`supports_*()` 的回答才反映**这台服务器**，而不是类上的默认值。所以同一个后端：

- 在 `info` 里答的是"类能做什么"（版本未知时的保守答案）；
- 在连接并适配之后，同一个问题的答案可能不同。

要判断一个版本相关的特性到底能不能用，正确顺序是：

```bash
# 1) 连接后适配，再问
python -m rhosocial.activerecord.backend.impl.mysql status --host ... --user ... 
python -m rhosocial.activerecord.backend.impl.mysql info -vv
```

若某探针在未连接时显示 `unresolved(…)`，连上之后再问通常会得到明确的是/否。

## 与代码里调用同一份实现

CLI 与程序用的是同一套内核：

```python
from rhosocial.activerecord.backend.dialect import describe_dialect
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect

surface = describe_dialect(MySQLDialect())                    # 摘要
detailed = describe_dialect(MySQLDialect(), include_member_detail=True)  # 诊断视图
```

`describe_dialect` 只需要方言类，不需要连接——这与 `info` 离线可用的原因是同一个。

## 相关文档

- **[CLI 用法](cli/README.md)** —— 连接参数与其余子命令
- **[方言](mysql_specific_features/dialect.md)** —— MySQL 方言自身的实现与差异
- **[内省](mysql_specific_features/introspection.md)** —— 后端提供的内省能力
- **[通用层与具体层](https://github.com/Rhosocial/python-activerecord/blob/main/docs/zh_CN/backend/capability-surface.md)** —— 能力组、来由状态与组合策略
