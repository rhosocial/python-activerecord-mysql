# rhosocial/activerecord/backend/impl/mysql/expression/sources/__init__.py
"""MySQL-specific query-source expressions.

Public names are re-exported lazily (PEP 562), declared by each concrete
submodule in its ``__all__``. Importing this namespace never imports the
submodules, so a module may import a sibling namespace without an import cycle."""

import importlib

# Public name -> defining module. Private names here stay reachable
# through this package but are not part of __all__.
_EXPORTS = {
    'Any': 'rhosocial.activerecord.backend.impl.mysql.expression.sources.json_table',
    'BaseExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.sources.json_table',
    'JSONTableColumn': 'rhosocial.activerecord.backend.impl.mysql.expression.sources.json_table',
    'List': 'rhosocial.activerecord.backend.impl.mysql.expression.sources.json_table',
    'MySQLIndexHint': 'rhosocial.activerecord.backend.impl.mysql.expression.sources.index_hint',
    'MySQLIndexHintAction': 'rhosocial.activerecord.backend.impl.mysql.expression.sources.index_hint',
    'MySQLIndexHintScope': 'rhosocial.activerecord.backend.impl.mysql.expression.sources.index_hint',
    'MySQLIndexHintedRelationRef': 'rhosocial.activerecord.backend.impl.mysql.expression.sources.index_hint',
    'MySQLJSONTableExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.sources.json_table',
    'NestedPath': 'rhosocial.activerecord.backend.impl.mysql.expression.sources.json_table',
    'Optional': 'rhosocial.activerecord.backend.impl.mysql.expression.sources.json_table',
    'TYPE_CHECKING': 'rhosocial.activerecord.backend.impl.mysql.expression.sources.json_table',
    'Union': 'rhosocial.activerecord.backend.impl.mysql.expression.sources.json_table',
    'dataclass': 'rhosocial.activerecord.backend.impl.mysql.expression.sources.json_table',
}

__all__ = [
    'Any',
    'BaseExpression',
    'JSONTableColumn',
    'List',
    'MySQLIndexHint',
    'MySQLIndexHintAction',
    'MySQLIndexHintScope',
    'MySQLIndexHintedRelationRef',
    'MySQLJSONTableExpression',
    'NestedPath',
    'Optional',
    'TYPE_CHECKING',
    'Union',
    'dataclass',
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
