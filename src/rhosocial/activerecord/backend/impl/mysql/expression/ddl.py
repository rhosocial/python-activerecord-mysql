# src/rhosocial/activerecord/backend/impl/mysql/expression/ddl.py
"""MySQL migration-facing DDL surface.

Re-exports base DDL statements/actions and MySQL-specific DDL statements.
Import migration DDL from this module (or from ``...impl.mysql.expression``)
so migrations stay bound to the MySQL backend's own expression namespace.
"""

from rhosocial.activerecord.backend.expression.statements.ddl_table import (
    CreateTableStatement,
    DropTableStatement,
)
from rhosocial.activerecord.backend.expression.statements.ddl_alter import (
    AlterTableStatement,
    AlterTableAction,
    AlterTableActionType,
    AddColumnAction,
    DropColumnAction,
    AlterColumnAction,
    AddTableConstraintAction,
    DropTableConstraintAction,
    AlterConstraintAction,
    RenameTableAction,
    RenameColumnAction,
    AddIndexAction,
    DropIndexAction,
    ModifyColumnAction,
    ChangeColumnAction,
    ColumnAlterOperation,
)
from rhosocial.activerecord.backend.expression.statements.ddl_index import (
    CreateIndexStatement,
    DropIndexStatement,
)
from rhosocial.activerecord.backend.expression.statements.ddl_view import (
    CreateViewStatement,
    DropViewStatement,
)
from rhosocial.activerecord.backend.expression.statements.ddl_schema import (
    CreateSchemaStatement,
    DropSchemaStatement,
)
from rhosocial.activerecord.backend.expression.statements.ddl_trigger import (
    CreateTriggerStatement,
    DropTriggerStatement,
)
from rhosocial.activerecord.backend.expression.statements.ddl_function import (
    CreateFunctionStatement,
    DropFunctionStatement,
)
from rhosocial.activerecord.backend.expression.statements.ddl_database import (
    CreateDatabaseStatement,
    DropDatabaseStatement,
    AlterDatabaseStatement,
)
from rhosocial.activerecord.backend.expression.statements.ddl_truncate import (
    TruncateStatement,
)

# MySQL-specific DDL / migration-relevant statements
from .statements.alter_table_options import (
    MySQLAlterTableConvertToCharsetStatement,
    MySQLAlterTableOptionsStatement,
)
from .statements.alter_table_modifiers import MySQLAlterTableStatement
from .statements.alter_column import MySQLAddColumn
from .statements.alter_index import MySQLRenameIndexAction
from .statements.alter_table_actions import (
    MySQLAlterTableDiscardTablespaceAction,
    MySQLAlterTableForceAction,
    MySQLAlterTableImportTablespaceAction,
    MySQLAlterTableOrderByAction,
)
from .statements.rename_table import MySQLRenameTableStatement
from .column_types.column import (
    MySQLColumnDefinition,
    MySQLColumnOptions,
    MySQLColumnFormat,
    MySQLColumnStorage,
)
from .statements.fulltext import MySQLFulltextIndexOptionsExpression
from .statements.table_expr import MySQLInlineIndexExpression, MySQLStorageOptionsExpression
from .query_parts.table_options import MySQLCreateTableOptions
from .value_types.table_options import MySQLRowFormat
from .query_parts.partition import (
    MySQLPartitionClause,
    MySQLPartitionByRange,
    MySQLPartitionByRangeColumns,
    MySQLPartitionByList,
    MySQLPartitionByListColumns,
    MySQLPartitionByHash,
    MySQLPartitionByKey,
    MySQLPartitionTableExpression,
    MySQLAddPartitionExpression,
    MySQLDropPartitionExpression,
    MySQLReorganizePartitionExpression,
    MySQLRemovePartitioningExpression,
    MySQLCoalescePartitionExpression,
    MySQLTruncatePartitionExpression,
    MySQLExchangePartitionExpression,
    MySQLAnalyzePartitionExpression,
    MySQLCheckPartitionExpression,
    MySQLOptimizePartitionExpression,
    MySQLRebuildPartitionExpression,
    MySQLRepairPartitionExpression,
    MySQLPartitionMaxValue,
    MySQLPartitionValue,
    MySQLSubpartitionStrategy,
    MySQLSubpartitionClause,
)
from .statements.partition_lifecycle import (
    MySQLAddPartitionHelper,
    MySQLAddSubpartitionHelper,
    MySQLDropOldestPartitionHelper,
    MySQLReorganizePartitionHelper,
    MySQLCoalescePartitionHelper,
)
from .functions.spatial import MySQLCreateSpatialIndexStatement
from .statements.vector import MySQLCreateVectorIndexStatement
from .statements.routine import (
    MySQLCreateFunctionStatement,
    MySQLDropFunctionStatement,
    MySQLCreateProcedureStatement,
    MySQLDropProcedureStatement,
)
from .statements.json_duality_view import (
    MySQLCreateJsonDualityViewStatement,
    MySQLDropJsonDualityViewStatement,
)

__all__ = [
    # Base DDL
    "CreateTableStatement",
    "DropTableStatement",
    "TruncateStatement",
    "AlterTableStatement",
    "AlterTableAction",
    "AlterTableActionType",
    "AddColumnAction",
    "DropColumnAction",
    "AlterColumnAction",
    "AddTableConstraintAction",
    "DropTableConstraintAction",
    "AlterConstraintAction",
    "RenameTableAction",
    "RenameColumnAction",
    "AddIndexAction",
    "DropIndexAction",
    "ModifyColumnAction",
    "ChangeColumnAction",
    "ColumnAlterOperation",
    "CreateIndexStatement",
    "DropIndexStatement",
    "CreateViewStatement",
    "DropViewStatement",
    "CreateSchemaStatement",
    "DropSchemaStatement",
    "CreateTriggerStatement",
    "DropTriggerStatement",
    "CreateFunctionStatement",
    "DropFunctionStatement",
    "CreateDatabaseStatement",
    "DropDatabaseStatement",
    "AlterDatabaseStatement",
    # MySQL-specific DDL
    "MySQLAlterTableConvertToCharsetStatement",
    "MySQLAlterTableOptionsStatement",
    "MySQLAlterTableStatement",
    "MySQLAddColumn",
    "MySQLRenameIndexAction",
    "MySQLAlterTableDiscardTablespaceAction",
    "MySQLAlterTableForceAction",
    "MySQLAlterTableImportTablespaceAction",
    "MySQLAlterTableOrderByAction",
    "MySQLRenameTableStatement",
    "MySQLColumnDefinition",
    "MySQLColumnOptions",
    "MySQLColumnFormat",
    "MySQLColumnStorage",
    "MySQLFulltextIndexOptionsExpression",
    "MySQLInlineIndexExpression",
    "MySQLStorageOptionsExpression",
    "MySQLCreateTableOptions",
    "MySQLRowFormat",
    "MySQLPartitionClause",
    "MySQLPartitionByRange",
    "MySQLPartitionByRangeColumns",
    "MySQLPartitionByList",
    "MySQLPartitionByListColumns",
    "MySQLPartitionByHash",
    "MySQLPartitionByKey",
    "MySQLPartitionTableExpression",
    "MySQLAddPartitionExpression",
    "MySQLDropPartitionExpression",
    "MySQLReorganizePartitionExpression",
    "MySQLRemovePartitioningExpression",
    "MySQLCoalescePartitionExpression",
    "MySQLTruncatePartitionExpression",
    "MySQLExchangePartitionExpression",
    "MySQLAnalyzePartitionExpression",
    "MySQLCheckPartitionExpression",
    "MySQLOptimizePartitionExpression",
    "MySQLRebuildPartitionExpression",
    "MySQLRepairPartitionExpression",
    "MySQLPartitionMaxValue",
    "MySQLPartitionValue",
    "MySQLSubpartitionStrategy",
    "MySQLSubpartitionClause",
    "MySQLAddPartitionHelper",
    "MySQLAddSubpartitionHelper",
    "MySQLDropOldestPartitionHelper",
    "MySQLReorganizePartitionHelper",
    "MySQLCoalescePartitionHelper",
    "MySQLCreateSpatialIndexStatement",
    "MySQLCreateVectorIndexStatement",
    "MySQLCreateFunctionStatement",
    "MySQLDropFunctionStatement",
    "MySQLCreateProcedureStatement",
    "MySQLDropProcedureStatement",
    "MySQLCreateJsonDualityViewStatement",
    "MySQLDropJsonDualityViewStatement",
]
