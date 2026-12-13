# 目录

* [rhosocial-activerecord MySQL 后端文档](README.md)

## 简介

* [简介](introduction/README.md)
* [与核心库的关系](introduction/relationship.md)
* [支持版本](introduction/supported_versions.md)

## 安装与配置

* [安装与配置](installation_and_configuration/README.md)
* [安装指南](installation_and_configuration/installation.md)
* [连接配置](installation_and_configuration/configuration.md)
* [SSL/TLS 配置](installation_and_configuration/ssl.md)
* [连接管理](installation_and_configuration/pool.md)
* [BackendGroup 与 BackendManager](installation_and_configuration/backend_group.md)
* [字符集与排序规则](installation_and_configuration/charset.md)

## MySQL 专属特性

* [MySQL 特性](mysql_specific_features/README.md)
* [MySQL 特定字段类型](mysql_specific_features/field_types.md)
* [MySQL Dialect 表达式](mysql_specific_features/dialect.md)
* [存储引擎](mysql_specific_features/storage_engine.md)
* [索引与性能优化](mysql_specific_features/indexing.md)
* [EXPLAIN 支持](mysql_specific_features/explain.md)
* [数据库内省](mysql_specific_features/introspection.md)
* [MySQL 分区](mysql_specific_features/partition.md)

## DDL 操作

* [MySQL DDL 操作](ddl/README.md)
* [DDL Example Code](../examples/chapter_04_ddl/ddl.py)

## 命令行

* [CLI 用法](cli/README.md)
* [命令行：查看方言支持情况](cli.md)

## 迁移

* [MySQL 中的迁移](migration/README.md)
* [MySQL Migration Examples](../examples/migration/README.md)

## 事务支持

* [事务支持](transaction_support/README.md)
* [事务隔离级别](transaction_support/isolation_level.md)
* [Savepoint 支持](transaction_support/savepoint.md)
* [自动重试与死锁处理](transaction_support/deadlock.md)

## 类型适配器

* [类型适配器](type_adapters/README.md)
* [MySQL 到 Python 类型映射](type_adapters/mapping.md)
* [自定义类型适配器](type_adapters/custom.md)
* [时区处理](type_adapters/timezone.md)

## 测试

* [测试](testing/README.md)
* [测试配置](testing/configuration.md)
* [Using testsuite for Testing](https://github.com/Rhosocial/python-activerecord-testsuite/blob/main/docs/en_US/README.md)
* [本地 MySQL 测试](testing/local.md)

## 故障排查

* [故障排除](troubleshooting/README.md)
* [常见连接错误](troubleshooting/connection.md)
* [性能问题](troubleshooting/performance.md)

## 场景

* [场景实战](scenarios/README.md)
* [并行 Worker 场景下的正确用法（MySQL）](scenarios/parallel_workers.md)

## Worker 隔离实验

* [Worker Isolation Experiment](../examples/chapter_05_worker_isolation/README.md)
