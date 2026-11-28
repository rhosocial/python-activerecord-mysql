# rhosocial/activerecord/backend/impl/mysql/expression/column_types/__init__.py
"""MySQL-specific column-type expressions.

Public names are re-exported lazily (PEP 562), declared by each concrete
submodule in its ``__all__``. Importing this namespace never imports the
submodules, so a module may import a sibling namespace without an import cycle."""

import importlib

# Public name -> defining module. Private names here stay reachable
# through this package but are not part of __all__.
_EXPORTS = {
    'ColumnDefinition': 'rhosocial.activerecord.backend.impl.mysql.expression.column_types.column',
    'ColumnOptions': 'rhosocial.activerecord.backend.impl.mysql.expression.column_types.column',
    'Enum': 'rhosocial.activerecord.backend.impl.mysql.expression.column_types.column',
    'GeometryColumn': 'rhosocial.activerecord.backend.impl.mysql.expression.column_types.column_types',
    'MySQLColumnDefinition': 'rhosocial.activerecord.backend.impl.mysql.expression.column_types.column',
    'MySQLColumnFormat': 'rhosocial.activerecord.backend.impl.mysql.expression.column_types.column',
    'MySQLColumnOptions': 'rhosocial.activerecord.backend.impl.mysql.expression.column_types.column',
    'MySQLColumnStorage': 'rhosocial.activerecord.backend.impl.mysql.expression.column_types.column',
    'MySQLGeometryColumn': 'rhosocial.activerecord.backend.impl.mysql.expression.column_types.column_types',
    'Optional': 'rhosocial.activerecord.backend.impl.mysql.expression.column_types.column',
    'TYPE_CHECKING': 'rhosocial.activerecord.backend.impl.mysql.expression.column_types.column',
    'UnsupportedFeatureError': 'rhosocial.activerecord.backend.impl.mysql.expression.column_types.column_types',
    '_CAPABILITY_PROBES': 'rhosocial.activerecord.backend.impl.mysql.expression.column_types.column_types',
    '_require': 'rhosocial.activerecord.backend.impl.mysql.expression.column_types.column_types',
}

__all__ = [
    'ColumnDefinition',
    'ColumnOptions',
    'Enum',
    'GeometryColumn',
    'MySQLColumnDefinition',
    'MySQLColumnFormat',
    'MySQLColumnOptions',
    'MySQLColumnStorage',
    'MySQLGeometryColumn',
    'Optional',
    'TYPE_CHECKING',
    'UnsupportedFeatureError',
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
