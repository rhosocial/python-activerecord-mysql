# rhosocial/activerecord/backend/impl/mysql/expression/query_parts/__init__.py
"""MySQL-specific query-part expressions.

Public names are re-exported lazily (PEP 562), declared by each concrete
submodule in its ``__all__``. Importing this namespace never imports the
submodules, so a module may import a sibling namespace without an import cycle."""

import importlib

# Public name -> defining module. Private names here stay reachable
# through this package but are not part of __all__.
_EXPORTS = {
    'Any': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'BaseExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.optimizer_hint',
    'CreateTableOptions': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.table_options',
    'Decimal': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'Enum': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.optimizer_hint',
    'List': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.optimizer_hint',
    'MYSQL_PARTITION_WORDS': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLAddPartitionExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLAnalyzePartitionExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLCheckPartitionExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLCoalescePartitionExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLCreateTableOptions': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.table_options',
    'MySQLDropPartitionExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLExchangePartitionExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLGetPartitionsExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLOptimizePartitionExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLOptimizerHintExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.optimizer_hint',
    'MySQLPartitionByHash': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLPartitionByKey': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLPartitionByList': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLPartitionByListColumns': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLPartitionByRange': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLPartitionByRangeColumns': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLPartitionClause': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLPartitionMaxValue': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLPartitionTableExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLPartitionValue': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLRebuildPartitionExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLRemovePartitioningExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLReorganizePartitionExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLRepairPartitionExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLRowFormat': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.table_options',
    'MySQLSubpartitionClause': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLSubpartitionStrategy': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'MySQLTruncatePartitionExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'OptimizerHintType': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.optimizer_hint',
    'Optional': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'PartitionClause': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'PartitionDefinitionExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'Sequence': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'SetVarHint': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.optimizer_hint',
    'SubpartitionDefinitionExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'TYPE_CHECKING': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.optimizer_hint',
    'Table': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'UnsupportedFeatureError': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    '_normalize_subpartition_strategy': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
    'annotations': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.optimizer_hint',
    'dataclass': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.optimizer_hint',
    'isfinite': 'rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition',
}

__all__ = [
    'Any',
    'BaseExpression',
    'CreateTableOptions',
    'Decimal',
    'Enum',
    'List',
    'MYSQL_PARTITION_WORDS',
    'MySQLAddPartitionExpression',
    'MySQLAnalyzePartitionExpression',
    'MySQLCheckPartitionExpression',
    'MySQLCoalescePartitionExpression',
    'MySQLCreateTableOptions',
    'MySQLDropPartitionExpression',
    'MySQLExchangePartitionExpression',
    'MySQLGetPartitionsExpression',
    'MySQLOptimizePartitionExpression',
    'MySQLOptimizerHintExpression',
    'MySQLPartitionByHash',
    'MySQLPartitionByKey',
    'MySQLPartitionByList',
    'MySQLPartitionByListColumns',
    'MySQLPartitionByRange',
    'MySQLPartitionByRangeColumns',
    'MySQLPartitionClause',
    'MySQLPartitionMaxValue',
    'MySQLPartitionTableExpression',
    'MySQLPartitionValue',
    'MySQLRebuildPartitionExpression',
    'MySQLRemovePartitioningExpression',
    'MySQLReorganizePartitionExpression',
    'MySQLRepairPartitionExpression',
    'MySQLRowFormat',
    'MySQLSubpartitionClause',
    'MySQLSubpartitionStrategy',
    'MySQLTruncatePartitionExpression',
    'OptimizerHintType',
    'Optional',
    'PartitionClause',
    'PartitionDefinitionExpression',
    'Sequence',
    'SetVarHint',
    'SubpartitionDefinitionExpression',
    'TYPE_CHECKING',
    'Table',
    'UnsupportedFeatureError',
    'annotations',
    'dataclass',
    'isfinite',
]


def __getattr__(name):
    """Resolve a public name from this namespace lazily (no import cycles)."""
    module_name = _EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module = importlib.import_module(module_name)
    value = vars(module)[name]
    globals()[name] = value
    return value
