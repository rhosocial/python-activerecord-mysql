# rhosocial/activerecord/backend/impl/mysql/expression/introspection/__init__.py
"""MySQL-specific introspection expressions.

Public names are re-exported lazily (PEP 562), declared by each concrete
submodule in its ``__all__``. Importing this namespace never imports the
submodules, so a module may import a sibling namespace without an import cycle."""

import importlib

# Public name -> defining module. Private names here stay reachable
# through this package but are not part of __all__.
_EXPORTS = {
    'BaseExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.introspection.system',
    'FunctionCall': 'rhosocial.activerecord.backend.impl.mysql.expression.introspection.system',
    'IntrospectionExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.introspection.introspection',
    'MySQLConstraintListQueryStatement': 'rhosocial.activerecord.backend.impl.mysql.expression.introspection.introspection',
    'MySQLPartitionStateQueryStatement': 'rhosocial.activerecord.backend.impl.mysql.expression.introspection.introspection',
    'MySQLRoutineInfoQueryStatement': 'rhosocial.activerecord.backend.impl.mysql.expression.introspection.introspection',
    'MySQLRoutineListQueryStatement': 'rhosocial.activerecord.backend.impl.mysql.expression.introspection.introspection',
    'MySQLTableOptionsInfoQueryStatement': 'rhosocial.activerecord.backend.impl.mysql.expression.introspection.introspection',
    'MySQLTableOptionsListQueryStatement': 'rhosocial.activerecord.backend.impl.mysql.expression.introspection.introspection',
    'Optional': 'rhosocial.activerecord.backend.impl.mysql.expression.introspection.introspection',
    'Parameter': 'rhosocial.activerecord.backend.impl.mysql.expression.introspection.system',
    'QueryStatement': 'rhosocial.activerecord.backend.impl.mysql.expression.introspection.system',
    'TYPE_CHECKING': 'rhosocial.activerecord.backend.impl.mysql.expression.introspection.introspection',
    'current_user_query': 'rhosocial.activerecord.backend.impl.mysql.expression.introspection.system',
    'ping_query': 'rhosocial.activerecord.backend.impl.mysql.expression.introspection.system',
    'version_query': 'rhosocial.activerecord.backend.impl.mysql.expression.introspection.system',
}

__all__ = [
    'BaseExpression',
    'FunctionCall',
    'IntrospectionExpression',
    'MySQLConstraintListQueryStatement',
    'MySQLPartitionStateQueryStatement',
    'MySQLRoutineInfoQueryStatement',
    'MySQLRoutineListQueryStatement',
    'MySQLTableOptionsInfoQueryStatement',
    'MySQLTableOptionsListQueryStatement',
    'Optional',
    'Parameter',
    'QueryStatement',
    'TYPE_CHECKING',
    'current_user_query',
    'ping_query',
    'version_query',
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
