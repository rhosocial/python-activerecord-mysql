# rhosocial/activerecord/backend/impl/mysql/expression/predicates/__init__.py
"""MySQL-specific predicate expressions.

Public names are re-exported lazily (PEP 562), declared by each concrete
submodule in its ``__all__``. Importing this namespace never imports the
submodules, so a module may import a sibling namespace without an import cycle."""

import importlib

# Public name -> defining module. Private names here stay reachable
# through this package but are not part of __all__.
_EXPORTS = {
    'AliasableMixin': 'rhosocial.activerecord.backend.impl.mysql.expression.predicates.match_against',
    'ComparisonMixin': 'rhosocial.activerecord.backend.impl.mysql.expression.predicates.match_against',
    'List': 'rhosocial.activerecord.backend.impl.mysql.expression.predicates.match_against',
    'MatchAgainstMode': 'rhosocial.activerecord.backend.impl.mysql.expression.predicates.match_against',
    'MySQLMatchAgainstExpression': 'rhosocial.activerecord.backend.impl.mysql.expression.predicates.match_against',
    'Optional': 'rhosocial.activerecord.backend.impl.mysql.expression.predicates.match_against',
    'SQLValue': 'rhosocial.activerecord.backend.impl.mysql.expression.predicates.match_against',
    'TYPE_CHECKING': 'rhosocial.activerecord.backend.impl.mysql.expression.predicates.match_against',
}

__all__ = [
    'AliasableMixin',
    'ComparisonMixin',
    'List',
    'MatchAgainstMode',
    'MySQLMatchAgainstExpression',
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
