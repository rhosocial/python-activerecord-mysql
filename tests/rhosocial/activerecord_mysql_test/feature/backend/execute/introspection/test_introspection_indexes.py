# tests/rhosocial/activerecord_mysql_test/feature/backend/execute/introspection/test_introspection_indexes.py
"""
Tests for MySQL index introspection.

This module tests the list_indexes, get_index_info, and get_primary_key methods
for retrieving index metadata.
"""

import pytest

from rhosocial.activerecord.backend.introspection.types import (
    IndexInfo,
    IndexType,
)


class TestListIndexes:
    """Tests for list_indexes method."""

    def test_list_indexes_returns_index_info(self, backend_with_tables):
        """Test that list_indexes returns IndexInfo objects."""
        indexes = backend_with_tables.introspector.list_indexes("users")

        assert isinstance(indexes, list)
        assert len(indexes) > 0

        for idx in indexes:
            assert isinstance(idx, IndexInfo)

    def test_list_indexes_all_indexes_present(self, backend_with_tables):
        """Test that all indexes are returned."""
        indexes = backend_with_tables.introspector.list_indexes("users")
        index_names = [i.name for i in indexes]

        # PRIMARY key is always present
        assert "PRIMARY" in index_names
        # Unique index on email
        assert "idx_users_email" in index_names
        # Composite index on name, age
        assert "idx_users_name_age" in index_names

    def test_list_indexes_nonexistent_table(self, backend_with_tables):
        """Test list_indexes for non-existent table."""
        indexes = backend_with_tables.introspector.list_indexes("nonexistent")

        # Should return empty list for non-existent table
        assert isinstance(indexes, list)
        assert len(indexes) == 0

    def test_list_indexes_caching(self, backend_with_tables):
        """Test that index list is cached."""
        indexes1 = backend_with_tables.introspector.list_indexes("users")
        indexes2 = backend_with_tables.introspector.list_indexes("users")

        # Should return the same cached list
        assert indexes1 is indexes2


class TestGetIndexInfo:
    """Tests for get_index_info method."""

    def test_get_index_info_existing(self, backend_with_tables):
        """Test get_index_info for existing index."""
        idx = backend_with_tables.introspector.get_index_info("users", "idx_users_email")

        assert idx is not None
        assert isinstance(idx, IndexInfo)
        assert idx.name == "idx_users_email"
        assert idx.table_name == "users"

    def test_get_index_info_nonexistent(self, backend_with_tables):
        """Test get_index_info for non-existent index."""
        idx = backend_with_tables.introspector.get_index_info("users", "nonexistent")

        assert idx is None


class TestGetPrimaryKey:
    """Tests for get_primary_key method."""

    def test_get_primary_key_single(self, backend_with_tables):
        """Test get_primary_key for table with single-column PK."""
        pk = backend_with_tables.introspector.get_primary_key("users")

        assert pk is not None
        assert pk.is_primary is True
        assert len(pk.columns) >= 1
        assert pk.columns[0].name == "id"

    def test_get_primary_key_composite(self, backend_with_tables):
        """Test get_primary_key for table with composite PK."""
        pk = backend_with_tables.introspector.get_primary_key("post_tags")

        assert pk is not None
        assert pk.is_primary is True
        assert len(pk.columns) == 2

        column_names = [c.name for c in pk.columns]
        assert "post_id" in column_names
        assert "tag_id" in column_names


class TestIndexInfoDetails:
    """Tests for detailed index information."""

    def test_index_is_unique(self, backend_with_tables):
        """Test unique index detection."""
        indexes = backend_with_tables.introspector.list_indexes("users")

        email_idx = next((i for i in indexes if i.name == "idx_users_email"), None)
        assert email_idx is not None
        assert email_idx.is_unique is True

    def test_index_is_non_unique(self, backend_with_tables):
        """Test non-unique index detection."""
        indexes = backend_with_tables.introspector.list_indexes("posts")

        user_idx = next((i for i in indexes if i.name == "idx_posts_user_id"), None)
        assert user_idx is not None
        assert user_idx.is_unique is False

    def test_index_type_btree(self, backend_with_tables):
        """Test BTREE index type detection."""
        indexes = backend_with_tables.introspector.list_indexes("users")

        for idx in indexes:
            # MySQL default is BTREE
            assert idx.index_type in (IndexType.BTREE, IndexType.HASH)

    def test_index_columns(self, backend_with_tables):
        """Test index column information."""
        indexes = backend_with_tables.introspector.list_indexes("users")

        name_age_idx = next(i for i in indexes if i.name == "idx_users_name_age")
        assert len(name_age_idx.columns) == 2

        column_names = [c.name for c in name_age_idx.columns]
        assert "name" in column_names
        assert "age" in column_names

    def test_index_column_ordinal_positions(self, backend_with_tables):
        """Test index column ordinal positions."""
        indexes = backend_with_tables.introspector.list_indexes("users")

        name_age_idx = next(i for i in indexes if i.name == "idx_users_name_age")
        positions = [c.ordinal_position for c in name_age_idx.columns]

        assert positions[0] == 1
        assert positions[1] == 2

    def test_primary_key_detection_in_indexes(self, backend_with_tables):
        """Test that primary key is detected in index list."""
        indexes = backend_with_tables.introspector.list_indexes("users")

        pk_indexes = [i for i in indexes if i.is_primary]

        # MySQL uses 'PRIMARY' as the name for primary key index
        assert len(pk_indexes) == 1
        assert pk_indexes[0].name == "PRIMARY"

    def test_multi_table_indexes(self, backend_with_tables):
        """Test indexes for multiple tables."""
        users_indexes = backend_with_tables.introspector.list_indexes("users")
        posts_indexes = backend_with_tables.introspector.list_indexes("posts")

        assert len(users_indexes) > 0
        assert len(posts_indexes) > 0

        # Verify index names are different (except PRIMARY)
        users_idx_names = {i.name for i in users_indexes}
        posts_idx_names = {i.name for i in posts_indexes}

        # PRIMARY exists in both, but other indexes should be unique per table
        non_pk_users = users_idx_names - {"PRIMARY"}
        non_pk_posts = posts_idx_names - {"PRIMARY"}
        assert not non_pk_users.intersection(non_pk_posts)


class TestFulltextIndex:
    """Tests for FULLTEXT index introspection."""

    def test_fulltext_index_detection(self, backend_with_tables):
        """Test FULLTEXT index type detection."""
        backend_with_tables.executescript("""
            DROP TABLE IF EXISTS articles;
            CREATE TABLE articles (
                id INT AUTO_INCREMENT PRIMARY KEY,
                title VARCHAR(255),
                content TEXT,
                FULLTEXT INDEX idx_fulltext_content (content)
            ) ENGINE=InnoDB;
        """)

        indexes = backend_with_tables.introspector.list_indexes("articles")

        fulltext_idx = next((i for i in indexes if i.name == "idx_fulltext_content"), None)
        assert fulltext_idx is not None
        assert fulltext_idx.index_type == IndexType.FULLTEXT

        backend_with_tables.executescript("DROP TABLE IF EXISTS articles;")


class TestAsyncIndexIntrospection:
    """Async tests for index introspection."""

    @pytest.mark.asyncio
    async def test_async_list_indexes(self, async_backend_with_tables):
        """Test async list_indexes returns IndexInfo objects."""
        indexes = await async_backend_with_tables.introspector.list_indexes("users")

        assert isinstance(indexes, list)
        assert len(indexes) > 0

        for idx in indexes:
            assert isinstance(idx, IndexInfo)

    @pytest.mark.asyncio
    async def test_async_get_index_info(self, async_backend_with_tables):
        """Test async get_index_info for existing index."""
        idx = await async_backend_with_tables.introspector.get_index_info("users", "idx_users_email")

        assert idx is not None
        assert isinstance(idx, IndexInfo)
        assert idx.name == "idx_users_email"

    @pytest.mark.asyncio
    async def test_async_get_primary_key(self, async_backend_with_tables):
        """Test async get_primary_key for table with single-column PK."""
        pk = await async_backend_with_tables.introspector.get_primary_key("users")

        assert pk is not None
        assert pk.is_primary is True
        assert len(pk.columns) >= 1

    @pytest.mark.asyncio
    async def test_async_list_indexes_caching(self, async_backend_with_tables):
        """Test that async index list is cached."""
        indexes1 = await async_backend_with_tables.introspector.list_indexes("users")
        indexes2 = await async_backend_with_tables.introspector.list_indexes("users")

        # Should return the same cached list
        assert indexes1 is indexes2


class TestTheIndexShapeTheCatalogueReports:
    """What a live server says about prefix, descending, invisible and functional keys.

    The suite runs on 5.6 and 5.7 as well, where a descending or invisible index
    cannot be stored at all, and 8.0.13 is the first release that can hold a
    functional one. Each test therefore gates on the release the dialect reports
    rather than on a scenario name: the same answer has to hold on 8.0, 8.4, 9.x
    and 26.x.

    The table is created and dropped by the test itself, so it cannot collide
    with the fixture tables the other tests in this module read.
    """

    _CREATE = """
        DROP TABLE IF EXISTS idx_shape_probe;
        CREATE TABLE idx_shape_probe (
            id INT PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            n INT NOT NULL,
            KEY idx_shape_probe_prefix (name(10))%s
        ) ENGINE=InnoDB;
    """

    _DROP = "DROP TABLE IF EXISTS idx_shape_probe;"

    def test_a_prefix_index_reports_the_fragment_it_stores(self, backend_with_tables):
        """``SUB_PART`` is the prefix length, and a full column reports none."""
        backend = backend_with_tables
        backend.executescript(self._CREATE % "")
        backend.introspector.clear_cache()
        try:
            index = next(
                i
                for i in backend.introspector.list_indexes("idx_shape_probe")
                if i.name == "idx_shape_probe_prefix"
            )
            part = index.columns[0]

            assert part.name == "name"
            assert part.prefix_length == 10
            assert part.expression is None
            assert part.is_descending is False
            assert part.is_included is False
        finally:
            backend.executescript(self._DROP)
            backend.introspector.clear_cache()

    def test_a_full_column_reports_no_prefix(self, backend_with_tables):
        """The primary key indexes every byte of its column, so it reports none."""
        backend = backend_with_tables
        backend.executescript(self._CREATE % "")
        backend.introspector.clear_cache()
        try:
            index = next(
                i for i in backend.introspector.list_indexes("idx_shape_probe") if i.is_primary
            )

            assert index.columns[0].prefix_length is None
        finally:
            backend.executescript(self._DROP)
            backend.introspector.clear_cache()

    def test_a_descending_and_invisible_index_report_their_shape(self, backend_with_tables):
        """Both arrive with 8.0, so a server below it is asked nothing about them."""
        backend = backend_with_tables
        if not backend.dialect.supports_descending_index():
            pytest.skip("descending indexes arrive in MySQL 8.0")

        backend.executescript(
            self._CREATE
            % (
                ",\n"
                "            KEY idx_shape_probe_desc (name DESC),\n"
                "            KEY idx_shape_probe_hidden (n)"
            )
        )
        backend.executescript(
            "ALTER TABLE idx_shape_probe ALTER INDEX idx_shape_probe_hidden INVISIBLE;"
        )
        backend.introspector.clear_cache()
        try:
            indexes = {
                i.name: i for i in backend.introspector.list_indexes("idx_shape_probe")
            }
            descending = indexes["idx_shape_probe_desc"]
            hidden = indexes["idx_shape_probe_hidden"]

            assert descending.columns[0].is_descending is True
            assert descending.is_visible is True
            assert hidden.is_visible is False

            states = {
                s.name: s
                for s in backend.introspector.list_index_states("idx_shape_probe")
            }
            assert states["idx_shape_probe_hidden"].visible is False
            assert states["idx_shape_probe_desc"].visible is True
        finally:
            backend.executescript(self._DROP)
            backend.introspector.clear_cache()

    def test_a_functional_index_reports_an_expression_and_no_column(self, backend_with_tables):
        """8.0.13 is the floor: below it the key text would have no column to read."""
        backend = backend_with_tables
        if not backend.dialect.version_at_least((8, 0, 13)):
            pytest.skip("functional key parts arrive in MySQL 8.0.13")

        backend.executescript(
            self._CREATE
            % (",\n            KEY idx_shape_probe_func ((n * 2))")
        )
        backend.introspector.clear_cache()
        try:
            index = next(
                i
                for i in backend.introspector.list_indexes("idx_shape_probe")
                if i.name == "idx_shape_probe_func"
            )
            part = index.columns[0]

            assert part.name == ""
            assert part.expression is not None
            assert "n" in part.expression
            assert part.prefix_length is None
        finally:
            backend.executescript(self._DROP)
            backend.introspector.clear_cache()
