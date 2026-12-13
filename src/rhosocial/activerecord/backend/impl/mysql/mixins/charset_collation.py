# src/rhosocial/activerecord/backend/impl/mysql/mixins/charset_collation.py
"""MySQL charset / collation / storage-engine dialect support.

Implements :class:`~...mysql.protocols.MySQLCharsetCollationSupport`: a
version-aware whitelist of character sets, collations and storage engines,
plus the ``validate_*`` interface used by table/column expressions at
construction time.

The whitelists and their version gates are implementation details of this
dialect mixin; callers go through the dialect methods.
"""

from enum import Enum
from typing import FrozenSet, Optional, Tuple, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.expression.functions import CollateFunction

__all__ = [
    "MySQLCharset",
    "MySQLStorageEngine",
    "MySQLCollation",
    "MySQLCharsetCollationMixin",
]


class MySQLCharset(str, Enum):
    """MySQL character sets for table/column ``CHARACTER SET``."""
    #: A member *is* the word it carries; see `SortDirection.__str__`.
    __str__ = str.__str__


    ARMSCII8 = "armscii8"
    ASCII = "ascii"
    BIG5 = "big5"
    BINARY = "binary"
    CP1250 = "cp1250"
    CP1251 = "cp1251"
    CP1256 = "cp1256"
    CP1257 = "cp1257"
    CP850 = "cp850"
    CP852 = "cp852"
    CP866 = "cp866"
    CP932 = "cp932"
    DEC8 = "dec8"
    EUCJPMS = "eucjpms"
    EUCKR = "euckr"
    GB18030 = "gb18030"
    GB2312 = "gb2312"
    GBK = "gbk"
    GEOSTD8 = "geostd8"
    GREEK = "greek"
    HEBREW = "hebrew"
    HP8 = "hp8"
    KEYBCS2 = "keybcs2"
    KOI8R = "koi8r"
    KOI8U = "koi8u"
    LATIN1 = "latin1"
    LATIN2 = "latin2"
    LATIN5 = "latin5"
    LATIN7 = "latin7"
    MACCE = "macce"
    MACROMAN = "macroman"
    SJIS = "sjis"
    SWE7 = "swe7"
    TIS620 = "tis620"
    UCS2 = "ucs2"
    UJIS = "ujis"
    UTF8 = "utf8"
    UTF8MB3 = "utf8mb3"
    UTF8MB4 = "utf8mb4"
    UTF16 = "utf16"
    UTF16LE = "utf16le"
    UTF32 = "utf32"


class MySQLStorageEngine(str, Enum):
    """Built-in MySQL storage engines for ``ENGINE=<name>``."""
    #: A member *is* the word it carries; see `SortDirection.__str__`.
    __str__ = str.__str__


    INNODB = "InnoDB"
    MYISAM = "MyISAM"
    MEMORY = "MEMORY"
    CSV = "CSV"
    ARCHIVE = "ARCHIVE"
    BLACKHOLE = "BLACKHOLE"
    MRG_MYISAM = "MRG_MyISAM"
    FEDERATED = "FEDERATED"
    NDB = "NDB"
    NDBCLUSTER = "NDBCLUSTER"
    EXAMPLE = "EXAMPLE"
    PERFORMANCE_SCHEMA = "PERFORMANCE_SCHEMA"
    TEMPORARY = "TEMPORARY"


class MySQLCollation(str, Enum):
    """MySQL collations for expression-level COLLATE."""
    #: A member *is* the word it carries; see `SortDirection.__str__`.
    __str__ = str.__str__


    # Built-in pseudo collation
    BINARY = "binary"

    # MySQL 5.7 and earlier character set collations
    ARMSCII8_BIN = "armscii8_bin"
    ARMSCII8_GENERAL_CI = "armscii8_general_ci"
    ASCII_BIN = "ascii_bin"
    ASCII_GENERAL_CI = "ascii_general_ci"
    BIG5_BIN = "big5_bin"
    BIG5_CHINESE_CI = "big5_chinese_ci"
    CP1250_BIN = "cp1250_bin"
    CP1250_CROATIAN_CI = "cp1250_croatian_ci"
    CP1250_CZECH_CS = "cp1250_czech_cs"
    CP1250_GENERAL_CI = "cp1250_general_ci"
    CP1250_POLISH_CI = "cp1250_polish_ci"
    CP1251_BIN = "cp1251_bin"
    CP1251_BULGARIAN_CI = "cp1251_bulgarian_ci"
    CP1251_GENERAL_CI = "cp1251_general_ci"
    CP1251_GENERAL_CS = "cp1251_general_cs"
    CP1251_UKRAINIAN_CI = "cp1251_ukrainian_ci"
    CP1256_BIN = "cp1256_bin"
    CP1256_GENERAL_CI = "cp1256_general_ci"
    CP1257_BIN = "cp1257_bin"
    CP1257_GENERAL_CI = "cp1257_general_ci"
    CP1257_LITHUANIAN_CI = "cp1257_lithuanian_ci"
    CP850_BIN = "cp850_bin"
    CP850_GENERAL_CI = "cp850_general_ci"
    CP852_BIN = "cp852_bin"
    CP852_GENERAL_CI = "cp852_general_ci"
    CP866_BIN = "cp866_bin"
    CP866_GENERAL_CI = "cp866_general_ci"
    CP932_BIN = "cp932_bin"
    CP932_JAPANESE_CI = "cp932_japanese_ci"
    DEC8_BIN = "dec8_bin"
    DEC8_SWEDISH_CI = "dec8_swedish_ci"
    EUCJPMS_BIN = "eucjpms_bin"
    EUCJPMS_JAPANESE_CI = "eucjpms_japanese_ci"
    EUCKR_BIN = "euckr_bin"
    EUCKR_KOREAN_CI = "euckr_korean_ci"
    GB2312_BIN = "gb2312_bin"
    GB2312_CHINESE_CI = "gb2312_chinese_ci"
    GBK_BIN = "gbk_bin"
    GBK_CHINESE_CI = "gbk_chinese_ci"
    GEOSTD8_BIN = "geostd8_bin"
    GEOSTD8_GENERAL_CI = "geostd8_general_ci"
    GREEK_BIN = "greek_bin"
    GREEK_GENERAL_CI = "greek_general_ci"
    HEBREW_BIN = "hebrew_bin"
    HEBREW_GENERAL_CI = "hebrew_general_ci"
    HP8_BIN = "hp8_bin"
    HP8_ENGLISH_CI = "hp8_english_ci"
    KEYBCS2_BIN = "keybcs2_bin"
    KEYBCS2_GENERAL_CI = "keybcs2_general_ci"
    KOI8R_BIN = "koi8r_bin"
    KOI8R_GENERAL_CI = "koi8r_general_ci"
    KOI8U_BIN = "koi8u_bin"
    KOI8U_GENERAL_CI = "koi8u_general_ci"
    LATIN1_BIN = "latin1_bin"
    LATIN1_DANISH_CI = "latin1_danish_ci"
    LATIN1_GENERAL_CI = "latin1_general_ci"
    LATIN1_GENERAL_CS = "latin1_general_cs"
    LATIN1_GERMAN1_CI = "latin1_german1_ci"
    LATIN1_GERMAN2_CI = "latin1_german2_ci"
    LATIN1_SPANISH_CI = "latin1_spanish_ci"
    LATIN1_SWEDISH_CI = "latin1_swedish_ci"
    LATIN2_BIN = "latin2_bin"
    LATIN2_CROATIAN_CI = "latin2_croatian_ci"
    LATIN2_CZECH_CS = "latin2_czech_cs"
    LATIN2_GENERAL_CI = "latin2_general_ci"
    LATIN2_HUNGARIAN_CI = "latin2_hungarian_ci"
    LATIN5_BIN = "latin5_bin"
    LATIN5_TURKISH_CI = "latin5_turkish_ci"
    LATIN7_BIN = "latin7_bin"
    LATIN7_ESTONIAN_CS = "latin7_estonian_cs"
    LATIN7_GENERAL_CI = "latin7_general_ci"
    LATIN7_GENERAL_CS = "latin7_general_cs"
    MACCE_BIN = "macce_bin"
    MACCE_GENERAL_CI = "macce_general_ci"
    MACROMAN_BIN = "macroman_bin"
    MACROMAN_GENERAL_CI = "macroman_general_ci"
    SJIS_BIN = "sjis_bin"
    SJIS_JAPANESE_CI = "sjis_japanese_ci"
    SWE7_BIN = "swe7_bin"
    SWE7_SWEDISH_CI = "swe7_swedish_ci"
    TIS620_BIN = "tis620_bin"
    TIS620_THAI_CI = "tis620_thai_ci"
    UCS2_BIN = "ucs2_bin"
    UCS2_CROATIAN_CI = "ucs2_croatian_ci"
    UCS2_CZECH_CI = "ucs2_czech_ci"
    UCS2_DANISH_CI = "ucs2_danish_ci"
    UCS2_ESPERANTO_CI = "ucs2_esperanto_ci"
    UCS2_ESTONIAN_CI = "ucs2_estonian_ci"
    UCS2_GENERAL_CI = "ucs2_general_ci"
    UCS2_GENERAL_MYSQL500_CI = "ucs2_general_mysql500_ci"
    UCS2_GERMAN2_CI = "ucs2_german2_ci"
    UCS2_HUNGARIAN_CI = "ucs2_hungarian_ci"
    UCS2_ICELANDIC_CI = "ucs2_icelandic_ci"
    UCS2_LATVIAN_CI = "ucs2_latvian_ci"
    UCS2_LITHUANIAN_CI = "ucs2_lithuanian_ci"
    UCS2_PERSIAN_CI = "ucs2_persian_ci"
    UCS2_POLISH_CI = "ucs2_polish_ci"
    UCS2_ROMAN_CI = "ucs2_roman_ci"
    UCS2_ROMANIAN_CI = "ucs2_romanian_ci"
    UCS2_SINHALA_CI = "ucs2_sinhala_ci"
    UCS2_SLOVAK_CI = "ucs2_slovak_ci"
    UCS2_SLOVENIAN_CI = "ucs2_slovenian_ci"
    UCS2_SPANISH2_CI = "ucs2_spanish2_ci"
    UCS2_SPANISH_CI = "ucs2_spanish_ci"
    UCS2_SWEDISH_CI = "ucs2_swedish_ci"
    UCS2_TURKISH_CI = "ucs2_turkish_ci"
    UCS2_UNICODE_520_CI = "ucs2_unicode_520_ci"
    UCS2_UNICODE_CI = "ucs2_unicode_ci"
    UCS2_VIETNAMESE_CI = "ucs2_vietnamese_ci"
    UJIS_BIN = "ujis_bin"
    UJIS_JAPANESE_CI = "ujis_japanese_ci"
    UTF16_BIN = "utf16_bin"
    UTF16_CROATIAN_CI = "utf16_croatian_ci"
    UTF16_CZECH_CI = "utf16_czech_ci"
    UTF16_DANISH_CI = "utf16_danish_ci"
    UTF16_ESPERANTO_CI = "utf16_esperanto_ci"
    UTF16_ESTONIAN_CI = "utf16_estonian_ci"
    UTF16_GENERAL_CI = "utf16_general_ci"
    UTF16_GERMAN2_CI = "utf16_german2_ci"
    UTF16_HUNGARIAN_CI = "utf16_hungarian_ci"
    UTF16_ICELANDIC_CI = "utf16_icelandic_ci"
    UTF16_LATVIAN_CI = "utf16_latvian_ci"
    UTF16_LITHUANIAN_CI = "utf16_lithuanian_ci"
    UTF16_PERSIAN_CI = "utf16_persian_ci"
    UTF16_POLISH_CI = "utf16_polish_ci"
    UTF16_ROMAN_CI = "utf16_roman_ci"
    UTF16_ROMANIAN_CI = "utf16_romanian_ci"
    UTF16_SINHALA_CI = "utf16_sinhala_ci"
    UTF16_SLOVAK_CI = "utf16_slovak_ci"
    UTF16_SLOVENIAN_CI = "utf16_slovenian_ci"
    UTF16_SPANISH2_CI = "utf16_spanish2_ci"
    UTF16_SPANISH_CI = "utf16_spanish_ci"
    UTF16_SWEDISH_CI = "utf16_swedish_ci"
    UTF16_TURKISH_CI = "utf16_turkish_ci"
    UTF16_UNICODE_520_CI = "utf16_unicode_520_ci"
    UTF16_UNICODE_CI = "utf16_unicode_ci"
    UTF16_VIETNAMESE_CI = "utf16_vietnamese_ci"
    UTF16LE_BIN = "utf16le_bin"
    UTF16LE_GENERAL_CI = "utf16le_general_ci"
    UTF32_BIN = "utf32_bin"
    UTF32_CROATIAN_CI = "utf32_croatian_ci"
    UTF32_CZECH_CI = "utf32_czech_ci"
    UTF32_DANISH_CI = "utf32_danish_ci"
    UTF32_ESPERANTO_CI = "utf32_esperanto_ci"
    UTF32_ESTONIAN_CI = "utf32_estonian_ci"
    UTF32_GENERAL_CI = "utf32_general_ci"
    UTF32_GERMAN2_CI = "utf32_german2_ci"
    UTF32_HUNGARIAN_CI = "utf32_hungarian_ci"
    UTF32_ICELANDIC_CI = "utf32_icelandic_ci"
    UTF32_LATVIAN_CI = "utf32_latvian_ci"
    UTF32_LITHUANIAN_CI = "utf32_lithuanian_ci"
    UTF32_PERSIAN_CI = "utf32_persian_ci"
    UTF32_POLISH_CI = "utf32_polish_ci"
    UTF32_ROMAN_CI = "utf32_roman_ci"
    UTF32_ROMANIAN_CI = "utf32_romanian_ci"
    UTF32_SINHALA_CI = "utf32_sinhala_ci"
    UTF32_SLOVAK_CI = "utf32_slovak_ci"
    UTF32_SLOVENIAN_CI = "utf32_slovenian_ci"
    UTF32_SPANISH2_CI = "utf32_spanish2_ci"
    UTF32_SPANISH_CI = "utf32_spanish_ci"
    UTF32_SWEDISH_CI = "utf32_swedish_ci"
    UTF32_TURKISH_CI = "utf32_turkish_ci"
    UTF32_UNICODE_520_CI = "utf32_unicode_520_ci"
    UTF32_UNICODE_CI = "utf32_unicode_ci"
    UTF32_VIETNAMESE_CI = "utf32_vietnamese_ci"
    UTF8MB3_BIN = "utf8mb3_bin"
    UTF8MB3_CROATIAN_CI = "utf8mb3_croatian_ci"
    UTF8MB3_CZECH_CI = "utf8mb3_czech_ci"
    UTF8MB3_DANISH_CI = "utf8mb3_danish_ci"
    UTF8MB3_ESPERANTO_CI = "utf8mb3_esperanto_ci"
    UTF8MB3_ESTONIAN_CI = "utf8mb3_estonian_ci"
    UTF8MB3_GENERAL_CI = "utf8mb3_general_ci"
    UTF8MB3_GENERAL_MYSQL500_CI = "utf8mb3_general_mysql500_ci"
    UTF8MB3_GERMAN2_CI = "utf8mb3_german2_ci"
    UTF8MB3_HUNGARIAN_CI = "utf8mb3_hungarian_ci"
    UTF8MB3_ICELANDIC_CI = "utf8mb3_icelandic_ci"
    UTF8MB3_LATVIAN_CI = "utf8mb3_latvian_ci"
    UTF8MB3_LITHUANIAN_CI = "utf8mb3_lithuanian_ci"
    UTF8MB3_PERSIAN_CI = "utf8mb3_persian_ci"
    UTF8MB3_POLISH_CI = "utf8mb3_polish_ci"
    UTF8MB3_ROMAN_CI = "utf8mb3_roman_ci"
    UTF8MB3_ROMANIAN_CI = "utf8mb3_romanian_ci"
    UTF8MB3_SINHALA_CI = "utf8mb3_sinhala_ci"
    UTF8MB3_SLOVAK_CI = "utf8mb3_slovak_ci"
    UTF8MB3_SLOVENIAN_CI = "utf8mb3_slovenian_ci"
    UTF8MB3_SPANISH2_CI = "utf8mb3_spanish2_ci"
    UTF8MB3_SPANISH_CI = "utf8mb3_spanish_ci"
    UTF8MB3_SWEDISH_CI = "utf8mb3_swedish_ci"
    UTF8MB3_TURKISH_CI = "utf8mb3_turkish_ci"
    UTF8MB3_UNICODE_520_CI = "utf8mb3_unicode_520_ci"
    UTF8MB3_UNICODE_CI = "utf8mb3_unicode_ci"
    UTF8MB3_VIETNAMESE_CI = "utf8mb3_vietnamese_ci"
    UTF8MB4_BIN = "utf8mb4_bin"
    UTF8MB4_CROATIAN_CI = "utf8mb4_croatian_ci"
    UTF8MB4_CZECH_CI = "utf8mb4_czech_ci"
    UTF8MB4_DANISH_CI = "utf8mb4_danish_ci"
    UTF8MB4_ESPERANTO_CI = "utf8mb4_esperanto_ci"
    UTF8MB4_ESTONIAN_CI = "utf8mb4_estonian_ci"
    UTF8MB4_GENERAL_CI = "utf8mb4_general_ci"
    UTF8MB4_GERMAN2_CI = "utf8mb4_german2_ci"
    UTF8MB4_HUNGARIAN_CI = "utf8mb4_hungarian_ci"
    UTF8MB4_ICELANDIC_CI = "utf8mb4_icelandic_ci"
    UTF8MB4_LATVIAN_CI = "utf8mb4_latvian_ci"
    UTF8MB4_LITHUANIAN_CI = "utf8mb4_lithuanian_ci"
    UTF8MB4_PERSIAN_CI = "utf8mb4_persian_ci"
    UTF8MB4_POLISH_CI = "utf8mb4_polish_ci"
    UTF8MB4_ROMAN_CI = "utf8mb4_roman_ci"
    UTF8MB4_ROMANIAN_CI = "utf8mb4_romanian_ci"
    UTF8MB4_SINHALA_CI = "utf8mb4_sinhala_ci"
    UTF8MB4_SLOVAK_CI = "utf8mb4_slovak_ci"
    UTF8MB4_SLOVENIAN_CI = "utf8mb4_slovenian_ci"
    UTF8MB4_SPANISH2_CI = "utf8mb4_spanish2_ci"
    UTF8MB4_SPANISH_CI = "utf8mb4_spanish_ci"
    UTF8MB4_SWEDISH_CI = "utf8mb4_swedish_ci"
    UTF8MB4_TURKISH_CI = "utf8mb4_turkish_ci"
    UTF8MB4_UNICODE_520_CI = "utf8mb4_unicode_520_ci"
    UTF8MB4_UNICODE_CI = "utf8mb4_unicode_ci"
    UTF8MB4_VIETNAMESE_CI = "utf8mb4_vietnamese_ci"

    # MySQL 5.7+ GB18030 collations
    GB18030_BIN = "gb18030_bin"
    GB18030_CHINESE_CI = "gb18030_chinese_ci"
    GB18030_UNICODE_520_CI = "gb18030_unicode_520_ci"

    # MySQL 8.0 Unicode 9.0 utf8mb4_0900 collations
    UTF8MB4_0900_AI_CI = "utf8mb4_0900_ai_ci"
    UTF8MB4_0900_AS_CI = "utf8mb4_0900_as_ci"
    UTF8MB4_0900_AS_CS = "utf8mb4_0900_as_cs"
    UTF8MB4_0900_BIN = "utf8mb4_0900_bin"

    # MySQL 8.0 language-specific utf8mb4_0900 collations
    UTF8MB4_BG_0900_AI_CI = "utf8mb4_bg_0900_ai_ci"
    UTF8MB4_BG_0900_AS_CS = "utf8mb4_bg_0900_as_cs"
    UTF8MB4_BS_0900_AI_CI = "utf8mb4_bs_0900_ai_ci"
    UTF8MB4_BS_0900_AS_CS = "utf8mb4_bs_0900_as_cs"
    UTF8MB4_CS_0900_AI_CI = "utf8mb4_cs_0900_ai_ci"
    UTF8MB4_CS_0900_AS_CS = "utf8mb4_cs_0900_as_cs"
    UTF8MB4_DA_0900_AI_CI = "utf8mb4_da_0900_ai_ci"
    UTF8MB4_DA_0900_AS_CS = "utf8mb4_da_0900_as_cs"
    UTF8MB4_DE_PB_0900_AI_CI = "utf8mb4_de_pb_0900_ai_ci"
    UTF8MB4_DE_PB_0900_AS_CS = "utf8mb4_de_pb_0900_as_cs"
    UTF8MB4_EO_0900_AI_CI = "utf8mb4_eo_0900_ai_ci"
    UTF8MB4_EO_0900_AS_CS = "utf8mb4_eo_0900_as_cs"
    UTF8MB4_ES_0900_AI_CI = "utf8mb4_es_0900_ai_ci"
    UTF8MB4_ES_0900_AS_CS = "utf8mb4_es_0900_as_cs"
    UTF8MB4_ET_0900_AI_CI = "utf8mb4_et_0900_ai_ci"
    UTF8MB4_ET_0900_AS_CS = "utf8mb4_et_0900_as_cs"
    UTF8MB4_HR_0900_AI_CI = "utf8mb4_hr_0900_ai_ci"
    UTF8MB4_HR_0900_AS_CS = "utf8mb4_hr_0900_as_cs"
    UTF8MB4_HU_0900_AI_CI = "utf8mb4_hu_0900_ai_ci"
    UTF8MB4_HU_0900_AS_CS = "utf8mb4_hu_0900_as_cs"
    UTF8MB4_IS_0900_AI_CI = "utf8mb4_is_0900_ai_ci"
    UTF8MB4_IS_0900_AS_CS = "utf8mb4_is_0900_as_cs"
    UTF8MB4_JA_0900_AS_CS = "utf8mb4_ja_0900_as_cs"
    UTF8MB4_JA_0900_AS_CS_KS = "utf8mb4_ja_0900_as_cs_ks"
    UTF8MB4_LA_0900_AI_CI = "utf8mb4_la_0900_ai_ci"
    UTF8MB4_LA_0900_AS_CS = "utf8mb4_la_0900_as_cs"
    UTF8MB4_LT_0900_AI_CI = "utf8mb4_lt_0900_ai_ci"
    UTF8MB4_LT_0900_AS_CS = "utf8mb4_lt_0900_as_cs"
    UTF8MB4_LV_0900_AI_CI = "utf8mb4_lv_0900_ai_ci"
    UTF8MB4_LV_0900_AS_CS = "utf8mb4_lv_0900_as_cs"
    UTF8MB4_PL_0900_AI_CI = "utf8mb4_pl_0900_ai_ci"
    UTF8MB4_PL_0900_AS_CS = "utf8mb4_pl_0900_as_cs"
    UTF8MB4_RO_0900_AI_CI = "utf8mb4_ro_0900_ai_ci"
    UTF8MB4_RO_0900_AS_CS = "utf8mb4_ro_0900_as_cs"
    UTF8MB4_RU_0900_AI_CI = "utf8mb4_ru_0900_ai_ci"
    UTF8MB4_RU_0900_AS_CS = "utf8mb4_ru_0900_as_cs"
    UTF8MB4_SK_0900_AI_CI = "utf8mb4_sk_0900_ai_ci"
    UTF8MB4_SK_0900_AS_CS = "utf8mb4_sk_0900_as_cs"
    UTF8MB4_SL_0900_AI_CI = "utf8mb4_sl_0900_ai_ci"
    UTF8MB4_SL_0900_AS_CS = "utf8mb4_sl_0900_as_cs"
    UTF8MB4_SV_0900_AI_CI = "utf8mb4_sv_0900_ai_ci"
    UTF8MB4_SV_0900_AS_CS = "utf8mb4_sv_0900_as_cs"
    UTF8MB4_TR_0900_AI_CI = "utf8mb4_tr_0900_ai_ci"
    UTF8MB4_TR_0900_AS_CS = "utf8mb4_tr_0900_as_cs"
    UTF8MB4_VI_0900_AI_CI = "utf8mb4_vi_0900_ai_ci"
    UTF8MB4_VI_0900_AS_CS = "utf8mb4_vi_0900_as_cs"
    UTF8MB4_ZH_0900_AS_CS = "utf8mb4_zh_0900_as_cs"


_CHARSET_BY_VALUE = {member.value: member for member in MySQLCharset}
_ENGINE_BY_LOWER = {member.value.lower(): member for member in MySQLStorageEngine}
_COLLATION_VALUES = {member.value for member in MySQLCollation}

# Introduced-in server versions for version-gated values.
_CHARSET_MIN_VERSIONS: dict = {
    "utf8mb4": (5, 5, 3),
    "utf8mb3": (8, 0, 28),
}
_ENGINE_MIN_VERSIONS: dict = {}
_COLLATION_MIN_VERSIONS: dict = {
    member.value: (8, 0, 0)
    for member in MySQLCollation
    if "_0900_" in member.value or member.value.endswith("_0900_bin")
}


class MySQLCharsetCollationMixin:
    """Version-aware charset / collation / storage-engine dialect support."""

    #: Two families live here -- collation naming and storage-engine probes --
    #: so the group answers no single capability question.
    __capability_kind__ = "container"

    def _mysql_capability_version(self) -> Optional[Tuple[int, ...]]:
        # Read the private attribute: the public ``version`` property raises
        # ``DialectNotAdaptedException`` when no version was supplied, but
        # validation only needs the version *if* it is known.
        return getattr(self, "_version", None)

    # --- expression-level COLLATE ---------------------------------------
    def supports_collate_expression(self) -> bool:
        """MySQL supports expression-level COLLATE."""
        return True

    def validate_collation_name(self, expr: "CollateFunction") -> bool:
        """One check: a MySQL ``CollateFunction`` has an acceptable name.

        The node's options bag is gone: core made schema qualification the
        one named parameter, so there is no ``collation_options`` to read any
        more (the old read raised ``AttributeError`` from inside the
        renderer). MySQL's ``COLLATE`` grammar takes a single collation
        identifier -- a schema-qualified request is not a spelling this
        server parses, so it is refused by name here rather than silently
        dropped.
        """
        from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

        if expr.schema is not None:
            raise UnsupportedFeatureError(
                self.name,
                "COLLATE schema qualification",
                suggestion=(
                    "MySQL's COLLATE takes a single collation name, e.g. "
                    "COLLATE utf8mb4_bin; a schema-qualified collation is "
                    "not part of this server's grammar"
                ),
            )
        self.validate_collation_by_name(expr.collation_name)
        return True

    def format_collation_name(self, expr: "CollateFunction") -> str:
        """Spell a validated MySQL collation name, folded to lowercase."""
        return self.validate_collation_by_name(expr.collation_name)

    # --- charset ---------------------------------------------------------
    def supported_charsets(self) -> FrozenSet[str]:
        """Charset names available on the configured server version."""
        version = self._mysql_capability_version()
        return frozenset(
            member.value
            for member in MySQLCharset
            if version is None
            or _CHARSET_MIN_VERSIONS.get(member.value) is None
            or version >= _CHARSET_MIN_VERSIONS[member.value]
        )

    def validate_charset_name(self, name: object) -> str:
        version = self._mysql_capability_version()
        if isinstance(name, MySQLCharset):
            normalized = name.value
        elif isinstance(name, str):
            normalized = name.lower()
        else:
            raise TypeError(
                f"character set must be MySQLCharset or str, got {type(name).__name__}"
            )
        if normalized not in _CHARSET_BY_VALUE:
            raise ValueError(f"Unsupported MySQL character set: {name!r}")
        min_version = _CHARSET_MIN_VERSIONS.get(normalized)
        if version is not None and min_version is not None and version < min_version:
            formatted = ".".join(str(part) for part in min_version[:2])
            raise ValueError(f"MySQL character set requires MySQL {formatted}+: {name!r}")
        return normalized

    # --- collation -------------------------------------------------------
    def supported_collations(self, charset: Optional[str] = None) -> FrozenSet[str]:
        """Collation names available on the configured server version."""
        version = self._mysql_capability_version()
        names = set()
        for name in _COLLATION_VALUES:
            min_version = _COLLATION_MIN_VERSIONS.get(name)
            if version is not None and min_version is not None and version < min_version:
                continue
            if charset is not None:
                prefix = charset.lower() + "_"
                if not (
                    name.startswith(prefix)
                    or (charset.lower() == "binary" and name == "binary")
                ):
                    continue
            names.add(name)
        return frozenset(names)

    def validate_collation_by_name(self, name: str) -> str:
        version = self._mysql_capability_version()
        if not isinstance(name, str):
            raise TypeError(f"collation must be str, got {type(name).__name__}")
        normalized = name.lower()
        if normalized not in _COLLATION_VALUES:
            raise ValueError(f"Unsupported MySQL collation: {name!r}")
        min_version = _COLLATION_MIN_VERSIONS.get(normalized)
        if version is not None and min_version is not None and version < min_version:
            formatted = ".".join(str(part) for part in min_version[:2])
            raise ValueError(f"MySQL collation requires MySQL {formatted}+: {name!r}")
        return normalized

    # --- storage engine --------------------------------------------------
    def supported_storage_engines(self) -> FrozenSet[str]:
        """Storage engine names available on the configured server version."""
        version = self._mysql_capability_version()
        return frozenset(
            member.value
            for member in MySQLStorageEngine
            if version is None
            or _ENGINE_MIN_VERSIONS.get(member.value) is None
            or version >= _ENGINE_MIN_VERSIONS[member.value]
        )

    def supports_storage_engine_innodb(self) -> bool:
        """Whether the InnoDB engine is available on this server version."""
        return self._has_storage_engine(MySQLStorageEngine.INNODB)

    def supports_storage_engine_myisam(self) -> bool:
        """Whether the MyISAM engine is available on this server version."""
        return self._has_storage_engine(MySQLStorageEngine.MYISAM)

    def supports_storage_engine_memory(self) -> bool:
        """Whether the MEMORY engine is available on this server version."""
        return self._has_storage_engine(MySQLStorageEngine.MEMORY)

    def supports_storage_engine_csv(self) -> bool:
        """Whether the CSV engine is available on this server version."""
        return self._has_storage_engine(MySQLStorageEngine.CSV)

    def supports_storage_engine_archive(self) -> bool:
        """Whether the ARCHIVE engine is available on this server version."""
        return self._has_storage_engine(MySQLStorageEngine.ARCHIVE)

    def supports_storage_engine_blackhole(self) -> bool:
        """Whether the BLACKHOLE engine is available on this server version."""
        return self._has_storage_engine(MySQLStorageEngine.BLACKHOLE)

    def supports_storage_engine_mrg_myisam(self) -> bool:
        """Whether the MRG_MyISAM (MERGE) engine is available on this server version."""
        return self._has_storage_engine(MySQLStorageEngine.MRG_MYISAM)

    def supports_storage_engine_federated(self) -> bool:
        """Whether the FEDERATED engine is available on this server version."""
        return self._has_storage_engine(MySQLStorageEngine.FEDERATED)

    def supports_storage_engine_ndb(self) -> bool:
        """Whether the NDB engine is available on this server version."""
        return self._has_storage_engine(MySQLStorageEngine.NDB)

    def supports_storage_engine_ndbcluster(self) -> bool:
        """Whether the NDBCLUSTER engine is available on this server version."""
        return self._has_storage_engine(MySQLStorageEngine.NDBCLUSTER)

    def supports_storage_engine_example(self) -> bool:
        """Whether the EXAMPLE engine is available on this server version."""
        return self._has_storage_engine(MySQLStorageEngine.EXAMPLE)

    def supports_storage_engine_performance_schema(self) -> bool:
        """Whether PERFORMANCE_SCHEMA is available as a storage engine."""
        return self._has_storage_engine(MySQLStorageEngine.PERFORMANCE_SCHEMA)

    def supports_storage_engine_temporary(self) -> bool:
        """Whether the TEMPORARY engine is available on this server version."""
        return self._has_storage_engine(MySQLStorageEngine.TEMPORARY)

    def _has_storage_engine(self, engine: MySQLStorageEngine) -> bool:
        """Membership in the version-gated engine set (the one gate)."""
        return engine.value in self.supported_storage_engines()

    def validate_storage_engine_name(self, name: object) -> str:
        version = self._mysql_capability_version()
        if isinstance(name, MySQLStorageEngine):
            canonical = name.value
        elif isinstance(name, str):
            member = _ENGINE_BY_LOWER.get(name.lower())
            if member is None:
                raise ValueError(f"Unsupported MySQL storage engine: {name!r}")
            canonical = member.value
        else:
            raise TypeError(
                f"storage engine must be MySQLStorageEngine or str, "
                f"got {type(name).__name__}"
            )
        min_version = _ENGINE_MIN_VERSIONS.get(canonical)
        if version is not None and min_version is not None and version < min_version:
            formatted = ".".join(str(part) for part in min_version[:2])
            raise ValueError(f"MySQL storage engine requires MySQL {formatted}+: {name!r}")
        return canonical
