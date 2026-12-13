# src/rhosocial/activerecord/backend/impl/mysql/suggestion/table_reshape_suggestion.py
"""MySQL's answer to table reshape, table swap and row copy.

MySQL can spell an atomic swap with one ``RENAME TABLE old TO backup, staging
TO old`` statement, and it can copy rows with ``INSERT ... SELECT`` batches the
ActiveRecord layer builds from a chunk key and a batch size.  A structural
reshape therefore takes the shadow route: create the staging table from the
caller's declaration, copy the rows in batches, then swap names atomically.

MySQL cannot spell a whole structural reshape as one native ``ALTER TABLE``
from the facts this request carries (no old declaration is supplied to diff),
so ``NATIVE`` is refused rather than guessed.  Split and merge reuse the shadow
route with one copy/swap group per target; they are refused when the caller
did not supply the split/merge rules the ActiveRecord layer needs.

Dependent objects are never silently claimed as rebuilt.  A request that names
dependents is blocked, because MySQL's rename carries triggers and foreign-key
metadata but does not recreate a view or any object whose statement this
backend does not have.
"""

from __future__ import annotations

from dataclasses import replace
from typing import List, Tuple

from ....expression import BaseExpression
from ....expression.objects import Table
from ....expression.statements.ddl_table import (
    ColumnPrimaryKeyConstraint,
    CreateTableLikeStatement,
    CreateTableStatement,
    TablePrimaryKeyConstraint,
)
from ....suggestion import (
    ChangePointFallback,
    DataCopyRequest,
    DataCopyRoute,
    DataCopySuggestion,
    DependentsPolicy,
    IdentityPolicy,
    ReshapeMode,
    ReshapeRoute,
    ReshapeStep,
    ReshapeStepRole,
    ReshapeStrategy,
    SuggestionAnswerStatus,
    SuggestionValueState,
    SwapStrategy,
    TableReshapeRequest,
    TableReshapeSuggestion,
    TableSwapRequest,
    TableSwapSuggestion,
    suggestion_property_reports,
)
from ..expression.query_parts.partition import MySQLExchangePartitionExpression
from ..expression.statements.rename_table import MySQLRenameTableStatement

__all__ = ["MySQLTableReshapeSuggestionMixin"]


class MySQLTableReshapeSuggestionMixin:
    """Answer the three table-reshape decision points for MySQL."""

    def suggest_table_swap(self, request: TableSwapRequest) -> TableSwapSuggestion:
        """Answer with one atomic multi-table ``RENAME TABLE`` statement.

        A replace (``table`` is the old table) renames the old table to the
        backup and the staging table to the final name in one statement.  A
        new-name swap (a split branch or merged target) has no old table to
        back up and only renames the staging table.
        """
        if request.table is not None and not isinstance(request.table, Table):
            return TableSwapSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                strategy=SwapStrategy.UNSUPPORTED,
                reason="a replace swap needs the old table as an expression Table reference",
                alternatives=(ChangePointFallback.SUPPLY_DECLARATION,),
            )
        final_name = request.resolved_final_name
        if request.staging_name == final_name or (
            request.backup_name is not None and request.backup_name == final_name
        ):
            return TableSwapSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                strategy=SwapStrategy.UNSUPPORTED,
                reason="staging, backup and the final table must all have distinct names",
                alternatives=(ChangePointFallback.SUPPLY_FIELD,),
            )
        if not self.supports_rename_table() or not self.supports_multi_table_rename():
            return TableSwapSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                strategy=SwapStrategy.UNSUPPORTED,
                reason="this server cannot rename more than one table in one statement",
                alternatives=(ChangePointFallback.MIGRATION,),
            )

        old = request.table
        if old is not None:
            backup = Table(
                self,
                request.backup_name,
                catalog_name=old.catalog_name,
                schema_name=old.schema_name,
            )
            staging = Table(
                self,
                request.staging_name,
                catalog_name=old.catalog_name,
                schema_name=old.schema_name,
            )
            target = Table(
                self,
                final_name,
                catalog_name=old.catalog_name,
                schema_name=old.schema_name,
            )
            statement = MySQLRenameTableStatement(self, [(old, backup), (staging, target)])
            rollback = MySQLRenameTableStatement(self, [(target, staging), (backup, old)])
        else:
            staging = Table(self, request.staging_name)
            target = Table(self, final_name)
            statement = MySQLRenameTableStatement(self, [(staging, target)])
            rollback = MySQLRenameTableStatement(self, [(target, staging)])
        step = ReshapeStep(ReshapeStepRole.SWAP_AFTER, statement, target=final_name)
        return TableSwapSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            strategy=SwapStrategy.ATOMIC_MULTI_RENAME,
            atomic=True,
            window="one atomic rename statement while the old table is quiescent",
            steps=(step,),
            statements=(statement,),
            rollback_statements=(rollback,),
        )

    def suggest_data_copy(self, request: DataCopyRequest) -> DataCopySuggestion:
        """Answer with a batch plan or the exchange statement it can spell."""
        if not isinstance(request.source, Table) or not isinstance(request.target, Table):
            return DataCopySuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                route=DataCopyRoute.UNSUPPORTED,
                reason="a copy needs expression Table references on both sides",
                alternatives=(ChangePointFallback.SUPPLY_DECLARATION,),
            )
        if request.online:
            return DataCopySuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                route=DataCopyRoute.UNSUPPORTED,
                reason=(
                    "MySQL has no change-capture stream to keep a table writable "
                    "while its rows are copied"
                ),
                alternatives=(
                    ChangePointFallback.AUTHORISED_PLAN,
                    ChangePointFallback.MIGRATION,
                ),
            )
        identity = (
            IdentityPolicy.PRESERVE if request.preserve_identity else IdentityPolicy.RESET
        )
        if request.target_partition is not None:
            if not isinstance(request.target_partition, str) or not request.target_partition.strip():
                return DataCopySuggestion(
                    status=SuggestionAnswerStatus.REFUSED,
                    state=SuggestionValueState.ABSENT,
                    route=DataCopyRoute.UNSUPPORTED,
                    reason="the target partition must be named by a non-empty string",
                    alternatives=(ChangePointFallback.SUPPLY_FIELD,),
                )
            if not self.supports_exchange_partition():
                return DataCopySuggestion(
                    status=SuggestionAnswerStatus.REFUSED,
                    state=SuggestionValueState.ABSENT,
                    route=DataCopyRoute.UNSUPPORTED,
                    reason="this server does not support EXCHANGE PARTITION",
                    alternatives=(ChangePointFallback.MIGRATION,),
                )
            with_validation = bool(self.supports_exchange_partition_with_validation())
            statement = MySQLExchangePartitionExpression(
                self,
                request.target,
                request.target_partition,
                request.source,
                with_validation=with_validation,
                without_validation=not with_validation,
            )
            return DataCopySuggestion(
                status=SuggestionAnswerStatus.SATISFIED,
                state=SuggestionValueState.VALUED,
                route=DataCopyRoute.PARTITION_EXCHANGE,
                identity_policy=identity,
                copy_statements=(statement,),
                requires_quiesce=False,
                requires_data=True,
            )

        if not request.chunk_key:
            return DataCopySuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                route=DataCopyRoute.UNSUPPORTED,
                reason=(
                    "a batched copy needs a chunk key; the caller supplies one that "
                    "identifies each batch"
                ),
                alternatives=(ChangePointFallback.SUPPLY_FIELD,),
            )
        return DataCopySuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            route=DataCopyRoute.INSERT_SELECT,
            chunk_key=request.chunk_key,
            batch_limit=request.batch_size,
            order_key=request.order_key or request.chunk_key,
            identity_policy=identity,
            requires_quiesce=True,
            requires_data=True,
        )

    def suggest_table_reshape(self, request: TableReshapeRequest) -> TableReshapeSuggestion:
        """Answer with the shadow chain, or refuse what MySQL cannot route."""
        route = (
            ReshapeRoute.SHADOW
            if request.mode is ReshapeMode.RESHAPE
            else ReshapeRoute.SPLIT_MERGE
        )
        requested = tuple(str(item) for item in request.requested)

        if not all(isinstance(item, Table) for item in request.sources) or not all(
            isinstance(item, Table) for item in request.targets
        ):
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=route,
                reason="a reshape needs expression Table references for sources and targets",
                alternatives=(ChangePointFallback.SUPPLY_DECLARATION,),
                property_reports=suggestion_property_reports(requested, ()),
            )
        if request.strategy is ReshapeStrategy.NATIVE:
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=ReshapeRoute.NATIVE,
                reason=(
                    "MySQL cannot spell a structural reshape as one native in-place "
                    "rewrite from the facts supplied; a shadow rebuild is executable"
                ),
                alternatives=(
                    ChangePointFallback.MIGRATION,
                    ChangePointFallback.REBUILD,
                ),
                property_reports=suggestion_property_reports(
                    requested,
                    (),
                    {name: "the native route was not taken" for name in requested},
                ),
            )
        if request.online:
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=route,
                reason=(
                    "MySQL cannot keep a table writable while a shadow copy runs "
                    "without a change-capture stream"
                ),
                alternatives=(
                    ChangePointFallback.AUTHORISED_PLAN,
                    ChangePointFallback.MIGRATION,
                ),
                property_reports=suggestion_property_reports(
                    requested,
                    (),
                    {name: "the online route was not taken" for name in requested},
                ),
            )
        if request.dependents:
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=route,
                dependents_policy=DependentsPolicy.BLOCK,
                reason=(
                    "dependent objects were named but no view, trigger or foreign-key "
                    "rebuild statement was supplied; MySQL's rename does not recreate them"
                ),
                alternatives=(
                    ChangePointFallback.AUTHORISED_PLAN,
                    ChangePointFallback.SEPARATE_STATEMENT,
                ),
                property_reports=suggestion_property_reports(
                    requested,
                    ("dependents",),
                    {name: "the reshape was blocked by the dependents policy" for name in requested},
                ),
            )
        if not request.staging_names or len(request.staging_names) != len(request.targets):
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=route,
                reason="the shadow route needs one staging name per target",
                alternatives=(ChangePointFallback.SUPPLY_FIELD,),
                property_reports=suggestion_property_reports(requested, ()),
            )
        if not request.backup_names or len(request.backup_names) != len(request.sources):
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=route,
                reason="the shadow route needs one backup name per source",
                alternatives=(ChangePointFallback.SUPPLY_FIELD,),
                property_reports=suggestion_property_reports(requested, ()),
            )
        if request.mode is ReshapeMode.SPLIT and not request.split_rules:
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=route,
                reason="a split needs the per-target split rules that route each target's rows",
                alternatives=(ChangePointFallback.SUPPLY_DECLARATION,),
                property_reports=suggestion_property_reports(requested, ()),
            )
        if request.mode is ReshapeMode.MERGE and not request.merge_rules:
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=route,
                reason="a merge needs the per-source merge rules that map each source's rows",
                alternatives=(ChangePointFallback.SUPPLY_DECLARATION,),
                property_reports=suggestion_property_reports(requested, ()),
            )

        if request.target_partition is not None and not request.target_declarations:
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=route,
                reason=(
                    "a target partition needs the full target declaration so the staging "
                    "table can be created with that partition; carrying the old structure "
                    "forward would copy the old scheme"
                ),
                alternatives=(ChangePointFallback.SUPPLY_DECLARATION,),
                property_reports=suggestion_property_reports(requested, ()),
            )

        # The staging table is declared by the caller as a full CREATE TABLE
        # expression (so its columns, keys and partition are exact); a missing
        # declaration means the structure is unchanged and CREATE TABLE LIKE
        # carries the old structure forward.
        for declaration in request.target_declarations:
            if declaration is not None and not isinstance(declaration, CreateTableStatement):
                return TableReshapeSuggestion(
                    status=SuggestionAnswerStatus.REFUSED,
                    state=SuggestionValueState.ABSENT,
                    mode=request.mode,
                    route=route,
                    reason=(
                        "the target declaration must be a CreateTableStatement expression "
                        "so the staging table can be created exactly"
                    ),
                    alternatives=(ChangePointFallback.SUPPLY_DECLARATION,),
                    property_reports=suggestion_property_reports(requested, ()),
                )

        chunk_keys: List[Tuple[str, ...]] = []
        for position in range(len(request.targets)):
            declaration = (
                request.target_declarations[position]
                if request.target_declarations
                else None
            )
            key: Tuple[str, ...] = ()
            if declaration is not None:
                for column in declaration.columns:
                    for constraint in getattr(column, "constraints", ()):
                        if isinstance(getattr(constraint, "branch", None), ColumnPrimaryKeyConstraint):
                            key = (column.name,)
                            break
                    if key:
                        break
                if not key:
                    for constraint in declaration.table_constraints:
                        branch = getattr(constraint, "branch", None)
                        if isinstance(branch, TablePrimaryKeyConstraint):
                            key = tuple(branch.columns)
                            break
            elif request.column_mappings and request.column_mappings[position]:
                key = (request.column_mappings[position][0][0],)
            chunk_keys.append(key)
        if any(not key for key in chunk_keys):
            return TableReshapeSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                mode=request.mode,
                route=route,
                reason=(
                    "a batched copy needs a declared primary key to use as the chunk "
                    "key; supply the target declaration with a primary key"
                ),
                alternatives=(
                    ChangePointFallback.SUPPLY_DECLARATION,
                    ChangePointFallback.SUPPLY_FIELD,
                ),
                property_reports=suggestion_property_reports(
                    requested,
                    (),
                    {name: "the copy route has no chunk key" for name in requested},
                ),
            )

        create_steps = []
        create_statements = []
        staging_tables: List[Table] = []
        for position, target in enumerate(request.targets):
            staging = Table(
                self,
                request.staging_names[position],
                catalog_name=target.catalog_name,
                schema_name=target.schema_name,
            )
            staging_tables.append(staging)
            declaration = (
                request.target_declarations[position]
                if request.target_declarations
                else None
            )
            if declaration is None:
                statement = CreateTableLikeStatement(self, staging, request.sources[0])
            else:
                statement = CreateTableStatement(
                    self,
                    staging,
                    declaration.columns,
                    indexes=declaration.indexes,
                    table_constraints=declaration.table_constraints,
                    temporary=declaration.temporary,
                    if_not_exists=False,
                    inherits=declaration.inherits,
                    tablespace=declaration.tablespace,
                    storage_options=declaration.storage_options,
                    partition=declaration.partition,
                    table_options=declaration.table_options,
                )
            create_steps.append(ReshapeStep(ReshapeStepRole.CREATE_STAGING, statement, target=staging.name))
            create_statements.append(statement)

        copies = []
        if request.mode is ReshapeMode.SPLIT:
            for position in range(len(request.targets)):
                copies.append(
                    DataCopySuggestion(
                        status=SuggestionAnswerStatus.SATISFIED,
                        state=SuggestionValueState.VALUED,
                        route=DataCopyRoute.INSERT_SELECT,
                        chunk_key=chunk_keys[position],
                        batch_limit=None,
                        order_key=chunk_keys[position],
                        source_filter=(
                            request.split_rules[position]
                            if request.split_rules
                            and isinstance(request.split_rules[position], BaseExpression)
                            else None
                        ),
                        identity_policy=IdentityPolicy.PRESERVE,
                        requires_quiesce=True,
                        requires_data=True,
                    )
                )
        elif request.mode is ReshapeMode.MERGE:
            for position in range(len(request.sources)):
                copies.append(
                    DataCopySuggestion(
                        status=SuggestionAnswerStatus.SATISFIED,
                        state=SuggestionValueState.VALUED,
                        route=DataCopyRoute.INSERT_SELECT,
                        chunk_key=chunk_keys[0],
                        batch_limit=None,
                        order_key=chunk_keys[0],
                        source_filter=(
                            request.merge_rules[position]
                            if request.merge_rules
                            and isinstance(request.merge_rules[position], BaseExpression)
                            else None
                        ),
                        identity_policy=IdentityPolicy.PRESERVE,
                        requires_quiesce=True,
                        requires_data=True,
                    )
                )
        else:
            copies.append(
                DataCopySuggestion(
                    status=SuggestionAnswerStatus.SATISFIED,
                    state=SuggestionValueState.VALUED,
                    route=DataCopyRoute.INSERT_SELECT,
                    chunk_key=chunk_keys[0],
                    batch_limit=None,
                    order_key=chunk_keys[0],
                    identity_policy=IdentityPolicy.PRESERVE,
                    requires_quiesce=True,
                    requires_data=True,
                )
            )

        backup_steps = []
        backup_statements = []
        backup_rollbacks = []
        replace_swap = request.mode is ReshapeMode.RESHAPE and (
            request.targets[0].identity() == request.sources[0].identity()
        )
        if not replace_swap:
            for position, source in enumerate(request.sources):
                backup = Table(
                    self,
                    request.backup_names[position],
                    catalog_name=source.catalog_name,
                    schema_name=source.schema_name,
                )
                statement = MySQLRenameTableStatement(self, [(source, backup)])
                backup_statements.append(statement)
                backup_rollbacks.append(
                    MySQLRenameTableStatement(self, [(backup, source)])
                )
                backup_steps.append(
                    ReshapeStep(ReshapeStepRole.SWAP_BEFORE, statement, target=source.name)
                )

        swaps = []
        for position, target in enumerate(request.targets):
            swap_request = TableSwapRequest(
                staging_name=staging_tables[position].name,
                final_name=target.name,
                table=(
                    target if replace_swap else None
                ),
                backup_name=(
                    request.backup_names[0] if replace_swap else None
                ),
            )
            swap = self.suggest_table_swap(swap_request)
            if not swap.is_actionable:
                return TableReshapeSuggestion(
                    status=SuggestionAnswerStatus.REFUSED,
                    state=SuggestionValueState.ABSENT,
                    mode=request.mode,
                    route=route,
                    reason=swap.reason,
                    alternatives=swap.alternatives,
                    property_reports=suggestion_property_reports(requested, ()),
                )
            if position == 0 and backup_statements:
                # The source backups belong to the first swap that publishes a
                # target, so the executor (which drives swaps, not raw steps)
                # never leaves a source table behind under its old name.
                swap = replace(
                    swap,
                    steps=tuple(backup_steps) + swap.steps,
                    statements=tuple(backup_statements) + swap.statements,
                    rollback_statements=swap.rollback_statements
                    + tuple(backup_rollbacks),
                )
            swaps.append(swap)

        steps = tuple(create_steps)
        statements = tuple(create_statements)
        rollback_statements = ()
        for swap in swaps:
            steps += swap.steps
            statements += swap.statements
            rollback_statements = swap.rollback_statements + rollback_statements

        honoured = ["route", "swap", "copy", "dependents", "identity"]
        reasons = {
            "native": "the native route was not taken",
            "validation": "no validation statement was supplied",
        }
        return TableReshapeSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            mode=request.mode,
            route=route,
            swaps=tuple(swaps),
            copies=tuple(copies),
            steps=steps,
            statements=statements,
            window=(
                "copy into the staging tables, then one atomic multi-table rename per swap"
            ),
            rollback_statements=rollback_statements,
            requires_quiesce=True,
            requires_data=True,
            dependents_policy=DependentsPolicy.FOLLOW,
            property_reports=suggestion_property_reports(requested, honoured, reasons),
        )
