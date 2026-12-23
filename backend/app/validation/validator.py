import re
from typing import Any

from app.models.domain import (
    Project,
    SchemaModel,
    ValidationIssue,
    ValidationResult,
)


def validate_generated_data(project: Project) -> ValidationResult:
    if not project.db_schema or not project.generated_data:
        return ValidationResult(passed=False, issues=[
            ValidationIssue(table="", issue_type="missing_data", message="No generated data to validate")
        ])

    issues: list[ValidationIssue] = []
    schema = project.db_schema
    data = project.generated_data

    issues.extend(_validate_foreign_keys(schema, data))
    issues.extend(_validate_unique(schema, data))
    issues.extend(_validate_not_null(schema, data))
    issues.extend(_validate_emails(schema, data))

    return ValidationResult(passed=len(issues) == 0, issues=issues)


def _validate_foreign_keys(schema: SchemaModel, data: dict[str, list[dict[str, Any]]]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    for table in schema.tables:
        rows = data.get(table.name, [])
        for fk in table.foreign_keys:
            parent_rows = data.get(fk.referenced_table, [])
            parent_ids = {r.get(fk.referenced_column) for r in parent_rows}
            invalid = sum(
                1 for r in rows
                if r.get(fk.column) is not None and r.get(fk.column) not in parent_ids
            )
            if invalid:
                issues.append(ValidationIssue(
                    table=table.name,
                    column=fk.column,
                    issue_type="foreign_key",
                    message=f"{invalid} rows reference non-existent {fk.referenced_table}.{fk.referenced_column}",
                    count=invalid,
                ))

    return issues


def _validate_unique(schema: SchemaModel, data: dict[str, list[dict[str, Any]]]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    for table in schema.tables:
        rows = data.get(table.name, [])
        for col in table.columns:
            if not col.unique:
                continue
            values = [r.get(col.name) for r in rows if r.get(col.name) is not None]
            duplicates = len(values) - len(set(values))
            if duplicates:
                issues.append(ValidationIssue(
                    table=table.name,
                    column=col.name,
                    issue_type="unique",
                    message=f"{duplicates} duplicate values for UNIQUE column",
                    count=duplicates,
                ))

    return issues


def _validate_not_null(schema: SchemaModel, data: dict[str, list[dict[str, Any]]]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    for table in schema.tables:
        rows = data.get(table.name, [])
        for col in table.columns:
            if col.nullable or col.auto_increment:
                continue
            null_count = sum(1 for r in rows if r.get(col.name) is None)
            if null_count:
                issues.append(ValidationIssue(
                    table=table.name,
                    column=col.name,
                    issue_type="not_null",
                    message=f"{null_count} NULL values in required column",
                    count=null_count,
                ))

    return issues


def _validate_emails(schema: SchemaModel, data: dict[str, list[dict[str, Any]]]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    email_pattern = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

    for table in schema.tables:
        rows = data.get(table.name, [])
        for col in table.columns:
            if "email" not in col.name.lower():
                continue
            invalid = sum(
                1 for r in rows
                if r.get(col.name) and not email_pattern.match(str(r[col.name]))
            )
            if invalid:
                issues.append(ValidationIssue(
                    table=table.name,
                    column=col.name,
                    issue_type="email_format",
                    message=f"{invalid} invalid email addresses",
                    count=invalid,
                ))

    return issues
