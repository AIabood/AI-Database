import random
import string
from datetime import datetime, timedelta
from typing import Any

from faker import Faker

from app.ai.agent import infer_column_semantics
from app.models.domain import (
    Language,
    OperatingMode,
    Project,
    SchemaModel,
    TableModel,
    VolumeConfig,
)


class DataGenerator:
    def __init__(self, language: Language = Language.ENGLISH, mode: OperatingMode = OperatingMode.DEVELOPMENT):
        locale = "ar_SA" if language == Language.ARABIC else "en_US"
        self.faker = Faker([locale, "en_US"])
        self.language = language
        self.mode = mode
        self.generated_ids: dict[str, list[Any]] = {}
        self.seen_unique: dict[str, set[Any]] = {}

    def generate_table(
        self,
        table: TableModel,
        row_count: int,
        schema: SchemaModel,
    ) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        pk_col = next((c.name for c in table.columns if c.primary_key), None)

        for i in range(row_count):
            row: dict[str, Any] = {}
            for col in table.columns:
                if col.auto_increment:
                    continue
                row[col.name] = self._generate_value(col, table, schema, i)

            if pk_col and pk_col not in row:
                row[pk_col] = i + 1

            rows.append(row)

        if pk_col:
            self.generated_ids[table.name] = [r[pk_col] for r in rows if pk_col in r]

        return rows

    def _generate_value(self, col, table: TableModel, schema: SchemaModel, index: int) -> Any:
        fk = next((f for f in table.foreign_keys if f.column == col.name), None)
        if fk:
            parent_ids = self.generated_ids.get(fk.referenced_table, [])
            if parent_ids:
                return random.choice(parent_ids)
            return 1

        semantics = infer_column_semantics(col.name, col.data_type)

        if self.mode.value == "qa" and col.nullable and random.random() < 0.1:
            return None

        value = self._generate_by_semantics(semantics, col, index)

        if col.unique:
            key = f"{table.name}.{col.name}"
            seen = self.seen_unique.setdefault(key, set())
            attempts = 0
            while value in seen and attempts < 100:
                value = self._generate_by_semantics(semantics, col, index + attempts)
                attempts += 1
            seen.add(value)

        if col.max_length and isinstance(value, str):
            value = value[: col.max_length]

        if col.enum_values:
            return random.choice(col.enum_values)

        return value

    def _generate_by_semantics(self, semantics: str, col, index: int) -> Any:
        if semantics == "email":
            if self.mode.value == "qa" and random.random() < 0.05:
                return "invalid-email"
            return self.faker.email()
        if semantics == "phone":
            return self.faker.phone_number()
        if semantics == "password":
            return self.faker.password(length=12)
        if semantics == "first_name":
            return self.faker.first_name()
        if semantics == "last_name":
            return self.faker.last_name()
        if semantics == "name":
            return self.faker.name()
        if semantics == "address":
            return self.faker.address().replace("\n", ", ")
        if semantics == "decimal":
            return round(random.uniform(1, 9999), 2)
        if semantics == "datetime":
            return (datetime.now() - timedelta(days=random.randint(0, 365))).strftime("%Y-%m-%d %H:%M:%S")
        if semantics == "url":
            return self.faker.image_url()
        if semantics == "text":
            return self.faker.paragraph(nb_sentences=2)
        if semantics == "integer":
            return random.randint(1, 10000)
        if semantics == "enum" and col.enum_values:
            return random.choice(col.enum_values)
        if self.mode.value == "qa" and random.random() < 0.03:
            return "x" * 500
        return self.faker.word() + str(index)


def generate_all(project: Project) -> dict[str, list[dict[str, Any]]]:
    if not project.db_schema or not project.plan:
        return {}

    volume = project.volume or VolumeConfig()
    generator = DataGenerator(language=project.language, mode=project.mode)
    result: dict[str, list[dict[str, Any]]] = {}

    for step in project.plan.steps:
        table = next((t for t in project.db_schema.tables if t.name == step.table), None)
        if not table:
            continue
        count = volume.counts.get(step.table, step.estimated_rows)
        result[step.table] = generator.generate_table(table, count, project.db_schema)

    return result
