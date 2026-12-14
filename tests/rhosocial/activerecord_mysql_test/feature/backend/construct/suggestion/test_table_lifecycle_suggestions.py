# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/suggestion/test_table_lifecycle_suggestions.py
"""MySQL's CREATE/DROP TABLE plans: what stays inline and what is ordered.

MySQL inlines indexes, comments, foreign keys and the partition clause in
CREATE TABLE, and its DDL autocommits. A multi-step chain is therefore still
returned, but with the non-transactional advisories instead of an atomicity
promise. Offline only: a dialect and expression references, no connection.
"""

from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.suggestion import (
    CommentShape,
    ConstraintKind,
    ConstraintShape,
    CreateTableLayoutRequest,
    CreateTableLayoutStrategy,
    CreateTableLayoutSuggestion,
    CreateTableProperty,
    CreateTableRequest,
    DropTableProperty,
    DropTableRequest,
    FailurePolicy,
    IndexShape,
    PartitionBuildRequest,
    PartitionProperty,
    PartitionStrategy,
    SequenceDisposition,
    SuggestionAnswerStatus,
    SuggestionValueState,
    TableAdvisory,
    TableStepRole,
)

from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect

#: One immutable default: the request is frozen, so sharing it is safe.
_DEFAULT_LAYOUT_REQUEST = CreateTableLayoutRequest()


class _SplitLayoutDialect(MySQLDialect):
    """MySQL grammar with indexes/comments forced out of CREATE TABLE."""

    def suggest_create_table_layout(
        self, request: CreateTableLayoutRequest = _DEFAULT_LAYOUT_REQUEST
    ) -> CreateTableLayoutSuggestion:
        return CreateTableLayoutSuggestion(
            SuggestionAnswerStatus.SATISFIED,
            SuggestionValueState.VALUED,
            strategy=CreateTableLayoutStrategy.SPLIT,
            inline_index=False,
            inline_comment=False,
        )


def _dialect(version=(8, 0, 0)) -> MySQLDialect:
    return MySQLDialect(version)


def _table(dialect) -> Table:
    return Table(dialect, "orders")


class TestCreatePlan:
    def test_plain_request_keeps_the_historical_answer(self):
        dialect = _dialect()
        answer = dialect.suggest_create_table(CreateTableRequest(table=_table(dialect)))

        assert answer.status is SuggestionAnswerStatus.SATISFIED
        assert answer.state is SuggestionValueState.ABSORBED
        assert answer.inline is True
        assert answer.statements == ()
        assert answer.steps == ()
        assert answer.transactional_ddl is False

    def test_inline_layout_keeps_index_and_comment_with_the_table(self):
        dialect = _dialect()
        answer = dialect.suggest_create_table(
            CreateTableRequest(
                table=_table(dialect),
                indexes=(IndexShape(name="ix_orders_no", columns=("number",)),),
                comments=CommentShape(table=True, columns=("number",)),
            )
        )

        assert answer.layout.strategy == "single"
        assert answer.step_roles == (TableStepRole.TABLE,)
        assert answer.inline is True

    def test_split_layout_orders_index_and_comment_after_the_table(self):
        dialect = _SplitLayoutDialect()
        answer = dialect.suggest_create_table(
            CreateTableRequest(
                table=_table(dialect),
                indexes=(IndexShape(name="ix_orders_no", columns=("number",)),),
                comments=CommentShape(table=True, columns=("number",)),
            )
        )

        assert answer.step_roles == (
            TableStepRole.TABLE,
            TableStepRole.INDEX,
            TableStepRole.COMMENT,
            TableStepRole.COMMENT,
        )
        assert answer.inline is False

    def test_foreign_key_stays_in_the_table_statement(self):
        dialect = _dialect()
        answer = dialect.suggest_create_table(
            CreateTableRequest(
                table=_table(dialect),
                constraints=(
                    ConstraintShape(
                        kind=ConstraintKind.FOREIGN_KEY, name="fk_orders_user"
                    ),
                ),
            )
        )

        assert answer.step_roles == (TableStepRole.TABLE,)
        assert TableStepRole.CONSTRAINT not in answer.step_roles

    def test_partition_clause_is_inline_not_a_child_step(self):
        dialect = _dialect()
        partition = PartitionBuildRequest(
            PartitionStrategy.RANGE,
            keys=("id",),
            requested=(PartitionProperty.TABLE,),
        )
        answer = dialect.suggest_create_table(
            CreateTableRequest(table=_table(dialect), partition=partition)
        )

        assert answer.partition is partition
        assert answer.step_roles == (TableStepRole.TABLE,)
        assert TableStepRole.PARTITION_CHILD not in answer.step_roles

    def test_reports_cover_every_requested_property(self):
        dialect = _dialect()
        request = CreateTableRequest(
            table=_table(dialect),
            requested=(
                CreateTableProperty.TABLE,
                CreateTableProperty.INDEXES,
                CreateTableProperty.PARTITION,
            ),
        )
        answer = dialect.suggest_create_table(request)

        assert answer.reports_cover(request.requested)
        reports = {report.name: report for report in answer.property_reports}
        assert reports["table"].honoured is True
        assert reports["indexes"].honoured is False
        assert reports["partition"].honoured is False


class TestDropPlan:
    def test_plain_request_keeps_the_historical_answer(self):
        dialect = _dialect()
        answer = dialect.suggest_drop_table(DropTableRequest(table=_table(dialect)))

        assert answer.status is SuggestionAnswerStatus.SATISFIED
        assert answer.state is SuggestionValueState.VALUED
        assert answer.inline is True
        assert answer.steps == ()
        assert len(answer.statements) == 1
        assert answer.statements[0].to_sql()[0] == "DROP TABLE `orders`"

    def test_dependent_constraint_precedes_the_table_and_warns(self):
        dialect = _dialect()
        answer = dialect.suggest_drop_table(
            DropTableRequest(
                table=_table(dialect),
                inbound_foreign_keys=("order_items.order_id",),
            )
        )

        assert answer.step_roles == (
            TableStepRole.DEPENDENT_CONSTRAINT,
            TableStepRole.TABLE,
        )
        assert answer.steps[0].target == "order_items.order_id"
        assert answer.steps[0].statement.to_sql() == (
            "ALTER TABLE `order_items` DROP CONSTRAINT `order_id`",
            (),
        )
        assert answer.inline is False
        assert answer.failure_policy is FailurePolicy.STOP_AND_REPORT
        assert TableAdvisory.NON_TRANSACTIONAL_CHAIN in answer.advisories
        assert TableAdvisory.EXTERNAL_INTERFERENCE in answer.advisories
        assert TableAdvisory.NO_SUCCESS_GUARANTEE in answer.advisories
        # The chain still runs.
        assert len(answer.statements) == 2

    def test_no_standalone_sequence_step_exists(self):
        dialect = _dialect()
        answer = dialect.suggest_drop_table(
            DropTableRequest(
                table=_table(dialect),
                owned_sequences=("orders_id_seq",),
                external_sequences=("orders_audit_seq",),
            )
        )

        assert answer.step_roles == (TableStepRole.TABLE,)
        assert answer.inline is True
        assert answer.sequence_dispositions == (
            ("orders_id_seq", SequenceDisposition.KEPT),
            ("orders_audit_seq", SequenceDisposition.EXTERNAL_OWNER),
        )

    def test_drop_modifiers_reach_the_statement(self):
        dialect = _dialect()
        answer = dialect.suggest_drop_table(
            DropTableRequest(table=_table(dialect), if_exists=True, cascade=True)
        )

        assert answer.statements[0].to_sql()[0] == "DROP TABLE IF EXISTS `orders` CASCADE"

    def test_reports_cover_every_requested_property(self):
        dialect = _dialect()
        request = DropTableRequest(
            table=_table(dialect),
            requested=(
                DropTableProperty.TABLE,
                DropTableProperty.DEPENDENTS,
                DropTableProperty.SEQUENCE,
            ),
        )
        answer = dialect.suggest_drop_table(request)

        assert answer.reports_cover(request.requested)
        reports = {report.name: report for report in answer.property_reports}
        assert reports["table"].honoured is True
        assert reports["dependents"].honoured is False
        assert reports["sequence"].honoured is False
