# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/cli/test_cli.py
"""
Tests for MySQL backend CLI (cli/ subpackage).

Tests argument parsing, help output, and basic CLI functionality.
"""

import pytest
import sys
from unittest.mock import patch


class TestCLIParseArgs:
    """Tests for CLI argument parsing."""

    def test_parse_args_default_values(self):
        """Test default argument values for info subcommand."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "info"]):
            args = parse_args()

            assert args.command == "info"
            assert args.host == "localhost"
            assert args.port == 3306
            assert args.user == "root"
            assert args.password == ""
            assert args.charset == "utf8mb4"
            assert args.format == "table"
            assert args.sections == []
            assert args.is_async is False
            assert args.verbose == 0

    def test_parse_args_custom_values(self):
        """Test custom argument values for query subcommand."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(
            sys,
            "argv",
            [
                "mysql",
                "query",
                "--host",
                "db.example.com",
                "--port",
                "3307",
                "--user",
                "admin",
                "--password",
                "secret",
                "--database",
                "testdb",
                "--charset",
                "latin1",
                "--output",
                "json",
                "--log-level",
                "DEBUG",
                "SELECT 1",
            ],
        ):
            args = parse_args()

            assert args.command == "query"
            assert args.host == "db.example.com"
            assert args.port == 3307
            assert args.user == "admin"
            assert args.password == "secret"
            assert args.database == "testdb"
            assert args.charset == "latin1"
            assert args.output == "json"
            assert args.log_level == "DEBUG"

    def test_parse_args_query_subcommand(self):
        """Test query subcommand parsing."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "query", "SELECT 1"]):
            args = parse_args()

            assert args.command == "query"
            assert args.sql == "SELECT 1"

    def test_parse_args_query_with_file(self):
        """Test query subcommand with file option."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "query", "-f", "test.sql"]):
            args = parse_args()

            assert args.command == "query"
            assert args.file == "test.sql"
            assert args.sql is None

    def test_parse_args_introspect_subcommand(self):
        """Test introspect subcommand parsing."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "introspect", "tables"]):
            args = parse_args()

            assert args.command == "introspect"
            assert args.type == "tables"

    def test_parse_args_introspect_with_name(self):
        """Test introspect subcommand with an object name."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "introspect", "columns", "users"]):
            args = parse_args()

            assert args.command == "introspect"
            assert args.type == "columns"
            assert args.name == "users"

    def test_parse_args_introspect_valid_types(self):
        """Test all valid introspect types."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args
        from rhosocial.activerecord.backend.impl.mysql.cli.introspect import INTROSPECT_TYPES

        for introspect_type in INTROSPECT_TYPES:
            with patch.object(sys, "argv", ["mysql", "introspect", introspect_type]):
                args = parse_args()
                assert args.type == introspect_type

    def test_parse_args_use_async(self):
        """Test --async flag in query subcommand."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "query", "--async", "SELECT 1"]):
            args = parse_args()

            assert args.command == "query"
            assert args.is_async is True

    def test_parse_args_verbose(self):
        """Test verbose flags with subcommand."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "info", "-v"]):
            args = parse_args()
            assert args.verbose == 1

        with patch.object(sys, "argv", ["mysql", "info", "-vv"]):
            args = parse_args()
            assert args.verbose == 2

    def test_parse_args_info_command(self):
        """Test info subcommand."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "info"]):
            args = parse_args()

            assert args.command == "info"

    def test_parse_args_version(self):
        """Test --version option in info subcommand."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "info", "--version", "5.7.0"]):
            args = parse_args()

            assert args.command == "info"
            assert args.version == "5.7.0"


class TestCLISerialization:
    """Tests for CLI output serialization."""

    def test_serialize_none(self):
        """Test serializing None."""
        from rhosocial.activerecord.backend.impl.mysql.cli.introspect import _serialize_for_output

        assert _serialize_for_output(None) is None

    def test_serialize_string(self):
        """Test serializing string."""
        from rhosocial.activerecord.backend.impl.mysql.cli.introspect import _serialize_for_output

        assert _serialize_for_output("test") == "test"

    def test_serialize_int(self):
        """Test serializing integer."""
        from rhosocial.activerecord.backend.impl.mysql.cli.introspect import _serialize_for_output

        assert _serialize_for_output(42) == 42

    def test_serialize_float(self):
        """Test serializing float."""
        from rhosocial.activerecord.backend.impl.mysql.cli.introspect import _serialize_for_output

        assert _serialize_for_output(3.14) == 3.14

    def test_serialize_bool(self):
        """Test serializing boolean."""
        from rhosocial.activerecord.backend.impl.mysql.cli.introspect import _serialize_for_output

        assert _serialize_for_output(True) is True
        assert _serialize_for_output(False) is False

    def test_serialize_list(self):
        """Test serializing list."""
        from rhosocial.activerecord.backend.impl.mysql.cli.introspect import _serialize_for_output

        result = _serialize_for_output([1, "two", None])
        assert result == [1, "two", None]

    def test_serialize_dict(self):
        """Test serializing dict."""
        from rhosocial.activerecord.backend.impl.mysql.cli.introspect import _serialize_for_output

        result = _serialize_for_output({"key": "value", "num": 42})
        assert result == {"key": "value", "num": 42}

    def test_serialize_nested(self):
        """Test serializing nested structures."""
        from rhosocial.activerecord.backend.impl.mysql.cli.introspect import _serialize_for_output

        result = _serialize_for_output({"list": [1, 2, 3], "nested": {"a": "b"}})
        assert result == {"list": [1, 2, 3], "nested": {"a": "b"}}

    def test_serialize_enum(self):
        """Test serializing Enum."""
        from rhosocial.activerecord.backend.impl.mysql.cli.introspect import _serialize_for_output
        from enum import Enum

        class Color(Enum):
            RED = "red"
            BLUE = "blue"

        assert _serialize_for_output(Color.RED) == "red"
        assert _serialize_for_output(Color.BLUE) == "blue"

    def test_serialize_fallback(self):
        """Test fallback serialization for unknown types."""
        from rhosocial.activerecord.backend.impl.mysql.cli.introspect import _serialize_for_output

        class CustomObject:
            def __str__(self):
                return "custom"

        result = _serialize_for_output(CustomObject())
        assert result == "custom"


class TestCLIHelp:
    """Tests for CLI help output."""

    def test_main_help(self, capsys):
        """Test main help output doesn't crash."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "--help"]):
            with pytest.raises(SystemExit):
                parse_args()

        captured = capsys.readouterr()
        assert "Execute SQL queries" in captured.out or "usage:" in captured.out.lower()

    def test_query_help(self, capsys):
        """Test query subcommand help."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "query", "--help"]):
            with pytest.raises(SystemExit):
                parse_args()

        captured = capsys.readouterr()
        assert "query" in captured.out.lower() or "sql" in captured.out.lower()

    def test_introspect_help(self, capsys):
        """Test introspect subcommand help."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "introspect", "--help"]):
            with pytest.raises(SystemExit):
                parse_args()

        captured = capsys.readouterr()
        assert "introspect" in captured.out.lower() or "type" in captured.out.lower()


class TestCLIUtilityFunctions:
    """Tests for CLI utility functions."""

    def test_serialize_pydantic_model(self):
        """Test serializing Pydantic model."""
        from rhosocial.activerecord.backend.impl.mysql.cli.introspect import _serialize_for_output
        from pydantic import BaseModel

        class TestModel(BaseModel):
            name: str
            value: int

        result = _serialize_for_output(TestModel(name="test", value=42))
        assert result == {"name": "test", "value": 42}

    def test_serialize_dataclass(self):
        """Test serializing dataclass."""
        from rhosocial.activerecord.backend.impl.mysql.cli.introspect import _serialize_for_output
        from dataclasses import dataclass

        @dataclass
        class TestData:
            name: str
            value: int

        result = _serialize_for_output(TestData(name="test", value=42))
        assert result == {"name": "test", "value": 42}

    def test_serialize_tuple(self):
        """Test serializing tuple."""
        from rhosocial.activerecord.backend.impl.mysql.cli.introspect import _serialize_for_output

        result = _serialize_for_output((1, 2, 3))
        assert result == [1, 2, 3]


class TestCLIProviderFactory:
    """Tests for CLI output provider factory."""

    def test_get_provider_json(self):
        """Test create_provider returns JsonOutputProvider for json output."""
        from rhosocial.activerecord.backend.impl.mysql.cli.output import create_provider

        provider = create_provider("json")
        assert provider.__class__.__name__ == "JsonOutputProvider"

    def test_get_provider_csv(self):
        """Test create_provider returns CsvOutputProvider for csv output."""
        from rhosocial.activerecord.backend.impl.mysql.cli.output import create_provider

        provider = create_provider("csv")
        assert provider.__class__.__name__ == "CsvOutputProvider"

    def test_get_provider_tsv(self):
        """Test create_provider returns TsvOutputProvider for tsv output."""
        from rhosocial.activerecord.backend.impl.mysql.cli.output import create_provider

        provider = create_provider("tsv")
        assert provider.__class__.__name__ == "TsvOutputProvider"


class TestCLIMain:
    """Tests for main function."""

    def test_main_no_command(self):
        """Test main with no command exits with error."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import main

        with patch.object(sys, "argv", ["mysql"]):
            with pytest.raises(SystemExit) as exc_info:
                main()
            assert exc_info.value.code == 1

    def test_main_info_command(self, capsys):
        """Test main with info command."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import main

        with patch.object(sys, "argv", ["mysql", "info", "-o", "json"]):
            main()

        captured = capsys.readouterr()
        import json

        output = json.loads(captured.out)
        assert output["backend"] == "MySQL"
        assert "connection" in output


class TestCLINamedExpressionAdapters:
    """Tests for MySQL named-expression CLI adapters."""

    def test_named_expression_parser_adds_dialect_version(self):
        from unittest.mock import MagicMock, patch

        from rhosocial.activerecord.backend.impl.mysql.cli import named_expression

        parser = MagicMock()
        subparsers = MagicMock()

        with patch(
            "rhosocial.activerecord.backend.named_expression.cli.create_named_expression_parser",
            return_value=parser,
        ) as create_parser:
            result = named_expression.create_parser(subparsers)

        assert result is parser
        create_parser.assert_called_once()
        parser.add_argument.assert_called_once_with(
            "--dialect-version",
            default=None,
            help="MySQL dialect version for capability probing (e.g., 8.0.0, 5.7.8).",
        )

    def test_named_expression_handle_sync_passes_callbacks(self):
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch

        from rhosocial.activerecord.backend.impl.mysql.cli import named_expression

        provider = MagicMock()
        args = SimpleNamespace(
            output="table",
            rich_ascii=False,
            dialect_version="8.0.0",
            is_async=False,
        )

        with patch.object(named_expression, "create_provider", return_value=provider), patch(
            "rhosocial.activerecord.backend.named_expression.cli.handle_named_expression"
        ) as handle_ne:
            named_expression.handle(args)

        handle_ne.assert_called_once()
        call_args = handle_ne.call_args
        assert call_args.args == (args, provider)
        assert {
            "backend_factory",
            "get_dialect",
            "execute_query",
            "disconnect",
            "create_dialect",
        } <= set(call_args.kwargs)
        dialect = call_args.kwargs["create_dialect"]()
        assert dialect.version == (8, 0, 0)

    def test_named_expression_handle_async_passes_async_callbacks(self):
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch

        from rhosocial.activerecord.backend.impl.mysql.cli import named_expression

        provider = MagicMock()
        args = SimpleNamespace(
            output="table",
            rich_ascii=False,
            dialect_version=None,
            is_async=True,
        )

        with patch.object(named_expression, "create_provider", return_value=provider), patch(
            "rhosocial.activerecord.backend.named_expression.cli.handle_named_expression"
        ) as handle_ne:
            named_expression.handle(args)

        handle_ne.assert_called_once()
        call_args = handle_ne.call_args
        assert call_args.args == (args, provider)
        assert {
            "backend_factory",
            "get_dialect",
            "execute_query",
            "disconnect",
            "backend_async_factory",
            "get_dialect_async",
            "execute_query_async",
            "disconnect_async",
            "create_dialect",
        } <= set(call_args.kwargs)
        dialect = call_args.kwargs["create_dialect"]()
        assert dialect._version is None

    def test_named_procedure_graph_parser_uses_shared_parser(self):
        from unittest.mock import MagicMock, patch

        from rhosocial.activerecord.backend.impl.mysql.cli import named_procedure_graph

        parser = MagicMock()
        subparsers = MagicMock()

        with patch(
            "rhosocial.activerecord.backend.named_expression.cli_procedure_graph.create_named_procedure_graph_parser",
            return_value=parser,
        ) as create_parser:
            result = named_procedure_graph.create_parser(subparsers)

        assert result is parser
        create_parser.assert_called_once()
        assert create_parser.call_args.args[0] is subparsers

    def test_named_procedure_graph_handle_sync_passes_callbacks(self):
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch

        from rhosocial.activerecord.backend.impl.mysql.cli import named_procedure_graph

        provider = MagicMock()
        args = SimpleNamespace(output="table", rich_ascii=False, is_async=False)

        with patch.object(named_procedure_graph, "create_provider", return_value=provider), patch(
            "rhosocial.activerecord.backend.named_expression.cli_procedure_graph.handle_named_procedure_graph"
        ) as handle_npg:
            named_procedure_graph.handle(args)

        handle_npg.assert_called_once()
        call_args = handle_npg.call_args
        assert call_args.args == (args, provider)
        assert {"backend_factory", "disconnect"} <= set(call_args.kwargs)
        assert "backend_async_factory" not in call_args.kwargs
        assert "disconnect_async" not in call_args.kwargs

    def test_named_procedure_graph_handle_async_passes_async_callbacks(self):
        from types import SimpleNamespace
        from unittest.mock import MagicMock, patch

        from rhosocial.activerecord.backend.impl.mysql.cli import named_procedure_graph

        provider = MagicMock()
        args = SimpleNamespace(output="table", rich_ascii=False, is_async=True)

        with patch.object(named_procedure_graph, "create_provider", return_value=provider), patch(
            "rhosocial.activerecord.backend.named_expression.cli_procedure_graph.handle_named_procedure_graph"
        ) as handle_npg:
            named_procedure_graph.handle(args)

        handle_npg.assert_called_once()
        call_args = handle_npg.call_args
        assert call_args.args == (args, provider)
        assert {
            "backend_factory",
            "disconnect",
            "backend_async_factory",
            "disconnect_async",
        } <= set(call_args.kwargs)

class TestCLIIntrospectArgParsing:
    """Tests for introspect argument parsing edge cases."""

    def test_introspect_has_no_namespace_flag(self):
        """MySQL has one namespace level and calls it a database.

        ``--schema`` named the same level under a word MySQL does not
        use, so it is gone: the run connects to a database with
        ``--database`` and asks about that database. The flag must not
        come back as an alias, because an alias lets a caller believe it
        named a level that does not exist here.
        """
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(
            sys, "argv", ["mysql", "introspect", "tables", "--schema", "mydb"]
        ), pytest.raises(SystemExit):
            parse_args()

    def test_introspect_with_include_system(self):
        """Test introspect with --include-system flag."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "introspect", "tables", "--include-system"]):
            args = parse_args()

            assert args.command == "introspect"
            assert args.include_system is True

    def test_introspect_all_types_with_name(self):
        """Test introspect types that require name parameter."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args


        # columns type with name
        with patch.object(sys, "argv", ["mysql", "introspect", "columns", "orders"]):
            args = parse_args()
            assert args.type == "columns"
            assert args.name == "orders"

        # indexes type with name
        with patch.object(sys, "argv", ["mysql", "introspect", "indexes", "products"]):
            args = parse_args()
            assert args.type == "indexes"
            assert args.name == "products"

        # foreign-keys type with name
        with patch.object(sys, "argv", ["mysql", "introspect", "foreign-keys", "items"]):
            args = parse_args()
            assert args.type == "foreign-keys"
            assert args.name == "items"


class TestCLIQueryArgParsing:
    """Tests for query argument parsing edge cases."""

    def test_query_with_all_connection_options(self):
        """Test query with all connection options."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(
            sys,
            "argv",
            [
                "mysql",
                "query",
                "--host",
                "db.example.com",
                "--port",
                "3307",
                "--user",
                "admin",
                "--password",
                "secret",
                "--database",
                "testdb",
                "--charset",
                "utf8mb4",
                "--output",
                "json",
                "--log-level",
                "DEBUG",
                "--async",
                "--rich-ascii",
                "SELECT 1",
            ],
        ):
            args = parse_args()

            assert args.command == "query"
            assert args.host == "db.example.com"
            assert args.port == 3307
            assert args.user == "admin"
            assert args.password == "secret"
            assert args.database == "testdb"
            assert args.charset == "utf8mb4"
            assert args.output == "json"
            assert args.log_level == "DEBUG"
            assert args.is_async is True
            assert args.rich_ascii is True
            assert args.sql == "SELECT 1"

    def test_query_output_formats(self):
        """Test query with different output formats."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        for output_format in ["table", "json", "csv", "tsv"]:
            with patch.object(sys, "argv", ["mysql", "query", "-o", output_format, "SELECT 1"]):
                args = parse_args()
                assert args.output == output_format


class TestCLINamedExpressionArgs:
    """Tests for named-expression subcommand argument parsing."""

    def test_parse_args_named_expression_basic(self):
        """Test basic named-expression parsing."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "named-expression", "myapp.queries.users.active_users"]):
            args = parse_args()

            assert args.command == "named-expression"
            assert args.qualified_name == "myapp.queries.users.active_users"

    def test_parse_args_named_expression_with_params(self):
        """Test named-expression with parameters."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(
            sys,
            "argv",
            [
                "mysql",
                "named-expression",
                "myapp.queries.users.active_users",
                "--param",
                "limit=50",
                "--param",
                "status=active",
            ],
        ):
            args = parse_args()

            assert args.command == "named-expression"
            assert args.params == ["limit=50", "status=active"]

    def test_parse_args_named_expression_dry_run(self):
        """Test named-expression with --dry-run."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "named-expression", "myapp.queries.test", "--dry-run"]):
            args = parse_args()

            assert args.command == "named-expression"
            assert args.dry_run is True

    def test_parse_args_named_expression_describe(self):
        """Test named-expression with --describe."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "named-expression", "myapp.queries.test", "--describe"]):
            args = parse_args()

            assert args.command == "named-expression"
            assert args.describe is True

    def test_parse_args_named_expression_list(self):
        """Test named-expression with --list."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "named-expression", "myapp.queries", "--list"]):
            args = parse_args()

            assert args.command == "named-expression"
            assert args.list_queries is True

    def test_parse_args_named_expression_async(self):
        """Test named-expression with --async."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "named-expression", "myapp.queries.test", "--async"]):
            args = parse_args()

            assert args.command == "named-expression"
            assert args.is_async is True


class TestCLINamedProcedureArgs:
    """Tests for named-procedure subcommand argument parsing."""

    def test_parse_args_named_procedure_basic(self):
        """Test basic named-procedure parsing."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "named-procedure", "myapp.procedures.monthly_cleanup"]):
            args = parse_args()

            assert args.command == "named-procedure"
            assert args.qualified_name == "myapp.procedures.monthly_cleanup"

    def test_parse_args_named_procedure_with_params(self):
        """Test named-procedure with parameters."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(
            sys,
            "argv",
            [
                "mysql",
                "named-procedure",
                "myapp.procedures.monthly_cleanup",
                "--param",
                "month=2026-03",
            ],
        ):
            args = parse_args()

            assert args.command == "named-procedure"
            assert args.params == ["month=2026-03"]

    def test_parse_args_named_procedure_transaction_auto(self):
        """Test named-procedure with --transaction auto."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "named-procedure", "myapp.procedures.test", "--transaction", "auto"]):
            args = parse_args()

            assert args.command == "named-procedure"
            assert args.transaction == "auto"

    def test_parse_args_named_procedure_transaction_step(self):
        """Test named-procedure with --transaction step."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "named-procedure", "myapp.procedures.test", "--transaction", "step"]):
            args = parse_args()

            assert args.command == "named-procedure"
            assert args.transaction == "step"

    def test_parse_args_named_procedure_transaction_none(self):
        """Test named-procedure with --transaction none."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "named-procedure", "myapp.procedures.test", "--transaction", "none"]):
            args = parse_args()

            assert args.command == "named-procedure"
            assert args.transaction == "none"

    def test_parse_args_named_procedure_dry_run(self):
        """Test named-procedure with --dry-run."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "named-procedure", "myapp.procedures.test", "--dry-run"]):
            args = parse_args()

            assert args.command == "named-procedure"
            assert args.dry_run is True

    def test_parse_args_named_procedure_describe(self):
        """Test named-procedure with --describe."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "named-procedure", "myapp.procedures.test", "--describe"]):
            args = parse_args()

            assert args.command == "named-procedure"
            assert args.describe is True

    def test_parse_args_named_procedure_list(self):
        """Test named-procedure with --list."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "named-procedure", "myapp.procedures", "--list"]):
            args = parse_args()

            assert args.command == "named-procedure"
            assert args.list_procedures is True

    def test_parse_args_named_procedure_async(self):
        """Test named-procedure with --async."""
        from rhosocial.activerecord.backend.impl.mysql.__main__ import parse_args

        with patch.object(sys, "argv", ["mysql", "named-procedure", "myapp.procedures.test", "--async"]):
            args = parse_args()

            assert args.command == "named-procedure"
            assert args.is_async is True
