# rhosocial/activerecord/backend/impl/mysql/expression/value_types/__init__.py
"""MySQL-specific value-node expressions.

Public names are re-exported lazily (PEP 562), declared by each concrete
submodule in its ``__all__``. Importing this namespace never imports the
submodules, so a module may import a sibling namespace without an import cycle."""

import importlib

# Public name -> defining module. Private names here stay reachable
# through this package but are not part of __all__.
_EXPORTS = {
    'AliasableMixin': 'rhosocial.activerecord.backend.impl.mysql.expression.value_types.set_type',
    'ComparisonMixin': 'rhosocial.activerecord.backend.impl.mysql.expression.value_types.set_type',
    'Enum': 'rhosocial.activerecord.backend.impl.mysql.expression.value_types.table_options',
    'List': 'rhosocial.activerecord.backend.impl.mysql.expression.value_types.set_type',
    'MySQLRowFormat': 'rhosocial.activerecord.backend.impl.mysql.expression.value_types.table_options',
    'MySQLSetLiteralExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.value_types.set_type',
    'Optional': 'rhosocial.activerecord.backend.impl.mysql.expression.value_types.set_type',
    'SQLValue': 'rhosocial.activerecord.backend.impl.mysql.expression.value_types.set_type',
    'TYPE_CHECKING': 'rhosocial.activerecord.backend.impl.mysql.expression.value_types.set_type',
}

__all__ = [
    'AliasableMixin',
    'ComparisonMixin',
    'Enum',
    'List',
    'MySQLRowFormat',
    'MySQLSetLiteralExpression',
    'Optional',
    'SQLValue',
    'TYPE_CHECKING',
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
