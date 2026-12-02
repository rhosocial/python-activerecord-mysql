# Table of Contents

* [rhosocial-activerecord MySQL Backend Documentation](README.md)

## Introduction

* [MySQL Backend Overview](introduction/README.md)
* [Relationship with Core Library](introduction/relationship.md)
* [Supported Versions](introduction/supported_versions.md)

## Installation & Configuration

* [Installation & Configuration](installation_and_configuration/README.md)
* [Installation Guide](installation_and_configuration/installation.md)
* [Connection Configuration](installation_and_configuration/configuration.md)
* [SSL/TLS Configuration](installation_and_configuration/ssl.md)
* [Connection Management](installation_and_configuration/pool.md)
* [BackendGroup and BackendManager](installation_and_configuration/backend_group.md)
* [Character Set and Collation](installation_and_configuration/charset.md)

## MySQL Specific Features

* [MySQL Specific Features](mysql_specific_features/README.md)
* [MySQL-Specific Field Types](mysql_specific_features/field_types.md)
* [MySQL Dialect Expressions](mysql_specific_features/dialect.md)
* [Storage Engines](mysql_specific_features/storage_engine.md)
* [Indexing and Performance Optimization](mysql_specific_features/indexing.md)
* [EXPLAIN Support](mysql_specific_features/explain.md)
* [Database Introspection](mysql_specific_features/introspection.md)
* [MySQL Partitioning](mysql_specific_features/partition.md)

## DDL Operations

* [MySQL DDL Overview](ddl/README.md)
* [DDL Example Code](../examples/chapter_04_ddl/ddl.py)

## Command Line

* [CLI usage](cli/README.md)
* [Inspecting Dialect Support](cli.md)

## Migrations

* [Migrations on MySQL](migration/README.md)
* [Migration Examples](../examples/migration/README.md)

## Transaction Support

* [Transaction Support](transaction_support/README.md)
* [Transaction Isolation Levels](transaction_support/isolation_level.md)
* [Savepoint Support](transaction_support/savepoint.md)
* [Auto-Retry and Deadlock Handling](transaction_support/deadlock.md)

## Type Adapters

* [Type Adapters](type_adapters/README.md)
* [MySQL to Python Type Mapping](type_adapters/mapping.md)
* [Custom Type Adapters](type_adapters/custom.md)
* [Timezone Handling](type_adapters/timezone.md)

## Testing

* [Testing](testing/README.md)
* [Test Configuration](testing/configuration.md)
* [Using testsuite for Testing](https://github.com/Rhosocial/python-activerecord-testsuite/blob/main/docs/en_US/README.md)
* [Local MySQL Testing](testing/local.md)

## Troubleshooting

* [Troubleshooting](troubleshooting/README.md)
* [Common Connection Errors](troubleshooting/connection.md)
* [Performance Issues](troubleshooting/performance.md)

## Scenarios

* [Scenarios](scenarios/README.md)
* [Parallel Worker Processing](scenarios/parallel_workers.md)

## Worker Isolation Experiment

* [Worker Connection Isolation](../examples/chapter_05_worker_isolation/README.md)
