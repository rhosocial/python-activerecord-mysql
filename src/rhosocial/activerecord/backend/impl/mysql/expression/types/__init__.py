# rhosocial/activerecord/backend/impl/mysql/expression/types/__init__.py
"""MySQL-specific data-type expressions.

Public names are re-exported lazily (PEP 562), declared by each concrete
submodule in its ``__all__``. Importing this namespace never imports the
submodules, so a module may import a sibling namespace without an import cycle."""

import importlib

# Public name -> defining module. Private names here stay reachable
# through this package but are not part of __all__.
_EXPORTS = {
    'BigIntType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'BinaryType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'BlobType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'DataType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'EnumType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'IntegerType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'List': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLBigIntType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLBinaryType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLBitType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLBlobType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLEnumType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLGeometryCollectionType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLGeometryType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLIntType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLLineStringType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLLongBlobType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLLongTextType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLMediumBlobType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLMediumIntType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLMediumTextType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLMultiLineStringType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLMultiPointType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLMultiPolygonType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLPointType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLPolygonType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLSetType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLSignedType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLSmallIntType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLTextType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLTinyBlobType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLTinyIntType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLTinyTextType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLUUIDType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLUnsignedType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLVarBinaryType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLVectorType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'MySQLYearType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'Optional': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'SmallIntType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'TextType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'TinyIntType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'Tuple': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'UUIDType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'VarBinaryType': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
    'annotations': 'rhosocial.activerecord.backend.impl.mysql.expression.types.types',
}

__all__ = [
    'BigIntType',
    'BinaryType',
    'BlobType',
    'DataType',
    'EnumType',
    'IntegerType',
    'List',
    'MySQLBigIntType',
    'MySQLBinaryType',
    'MySQLBitType',
    'MySQLBlobType',
    'MySQLEnumType',
    'MySQLGeometryCollectionType',
    'MySQLGeometryType',
    'MySQLIntType',
    'MySQLLineStringType',
    'MySQLLongBlobType',
    'MySQLLongTextType',
    'MySQLMediumBlobType',
    'MySQLMediumIntType',
    'MySQLMediumTextType',
    'MySQLMultiLineStringType',
    'MySQLMultiPointType',
    'MySQLMultiPolygonType',
    'MySQLPointType',
    'MySQLPolygonType',
    'MySQLSetType',
    'MySQLSignedType',
    'MySQLSmallIntType',
    'MySQLTextType',
    'MySQLTinyBlobType',
    'MySQLTinyIntType',
    'MySQLTinyTextType',
    'MySQLUUIDType',
    'MySQLUnsignedType',
    'MySQLVarBinaryType',
    'MySQLVectorType',
    'MySQLYearType',
    'Optional',
    'SmallIntType',
    'TextType',
    'TinyIntType',
    'Tuple',
    'UUIDType',
    'VarBinaryType',
    'annotations',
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
