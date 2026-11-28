# rhosocial/activerecord/backend/impl/mysql/expression/functions/__init__.py
"""MySQL-specific function expressions.

Public names are re-exported lazily (PEP 562), declared by each concrete
submodule in its ``__all__``. Importing this namespace never imports the
submodules, so a module may import a sibling namespace without an import cycle."""

import importlib

# Public name -> defining module. Private names here stay reachable
# through this package but are not part of __all__.
_EXPORTS = {
    'AliasableMixin': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.json',
    'Any': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.json',
    'ComparisonMixin': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.json',
    'Dict': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.json',
    'List': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.json',
    'MySQLCreateSpatialIndexStatement': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.spatial',
    'MySQLFindInSetExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.set_type',
    'MySQLJSONArrayExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.json',
    'MySQLJSONContainsExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.json',
    'MySQLJSONExtractExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.json',
    'MySQLJSONObjectExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.json',
    'MySQLJSONRemoveExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.json',
    'MySQLJSONSearchExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.json',
    'MySQLJSONSetExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.json',
    'MySQLJSONTypeExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.json',
    'MySQLJSONUnquoteExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.json',
    'MySQLJSONValidExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.json',
    'MySQLSTAsGeoJSONExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.spatial',
    'MySQLSTAsTextExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.spatial',
    'MySQLSTContainsExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.spatial',
    'MySQLSTDistanceExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.spatial',
    'MySQLSTGeomFromTextExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.spatial',
    'MySQLSTGeomFromWKBExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.spatial',
    'MySQLSTWithinExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.spatial',
    'MySQLSetContainsExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.set_type',
    'MySQLSpatialLiteralExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.spatial',
    'Optional': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.json',
    'SQLValue': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.json',
    'TYPE_CHECKING': 'rhosocial.activerecord.backend.impl.mysql.expression.functions.json',
}

__all__ = [
    'AliasableMixin',
    'Any',
    'ComparisonMixin',
    'Dict',
    'List',
    'MySQLCreateSpatialIndexStatement',
    'MySQLFindInSetExpression',
    'MySQLJSONArrayExpression',
    'MySQLJSONContainsExpression',
    'MySQLJSONExtractExpression',
    'MySQLJSONObjectExpression',
    'MySQLJSONRemoveExpression',
    'MySQLJSONSearchExpression',
    'MySQLJSONSetExpression',
    'MySQLJSONTypeExpression',
    'MySQLJSONUnquoteExpression',
    'MySQLJSONValidExpression',
    'MySQLSTAsGeoJSONExpression',
    'MySQLSTAsTextExpression',
    'MySQLSTContainsExpression',
    'MySQLSTDistanceExpression',
    'MySQLSTGeomFromTextExpression',
    'MySQLSTGeomFromWKBExpression',
    'MySQLSTWithinExpression',
    'MySQLSetContainsExpression',
    'MySQLSpatialLiteralExpression',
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
