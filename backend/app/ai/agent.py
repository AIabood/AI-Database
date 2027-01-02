import json

from openai import OpenAI

from app.config import settings
from app.models.domain import (
    DomainEntity,
    DomainUnderstanding,
    GenerationPlan,
    GenerationStep,
    Project,
    SchemaAgentReport,
    SchemaFinding,
    SchemaProposal,
    SchemaModel,
    VolumeConfig,
)


class AIAgent:
    def __init__(self) -> None:
        self.client = OpenAI(api_key=settings.openai_api_key) if settings.openai_api_key else None
        self.model = settings.openai_model

    def understand_domain(self, project: Project) -> DomainUnderstanding:
        if not self.client or not project.db_schema:
            return self._fallback_understanding(project)

        table_names = [t.name for t in project.db_schema.tables]
        prompt = f"""Analyze this database project and infer the domain.

Project Name: {project.name}
Description: {project.description}
Project Type: {project.project_type.value}
Tables: {', '.join(table_names)}

Return JSON with:
- domain: short domain label (e.g. "E-Commerce")
- summary: one sentence summary in Arabic
- entities: array of {{name, mapped_tables[], description}}
- scenarios: array of realistic usage scenario strings

Map table names to logical entities. Respond with valid JSON only."""

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
        )

        data = json.loads(response.choices[0].message.content or "{}")
        return DomainUnderstanding(
            domain=data.get("domain", "Unknown"),
            summary=data.get("summary", project.description),
            entities=[DomainEntity(**e) for e in data.get("entities", [])],
            scenarios=data.get("scenarios", []),
        )

    def build_plan(self, project: Project) -> GenerationPlan:
        schema = project.db_schema
        volume = project.volume or VolumeConfig()
        if not schema:
            return GenerationPlan()

        steps: list[GenerationStep] = []
        total = 0

        for i, table_name in enumerate(schema.dependency_order):
            row_count = volume.counts.get(table_name, self._default_row_count(table_name, volume))
            table = next((t for t in schema.tables if t.name == table_name), None)
            desc = self._step_description(table_name, table, project)
            steps.append(
                GenerationStep(
                    order=i + 1,
                    table=table_name,
                    description=desc,
                    estimated_rows=row_count,
                )
            )
            total += row_count

        return GenerationPlan(steps=steps, total_estimated_rows=total)

    def analyze_schema(self, project: Project) -> SchemaAgentReport:
        if not project.db_schema:
            raise ValueError("No schema imported")
        if not self.client:
            return SchemaAgentReport(
                mode="rule-based",
                findings=self._rule_based_findings(project.db_schema),
            )

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "user",
                    "content": (
                        "Analyze this database schema. Return JSON with a findings array. "
                        "Each finding must include title, category, severity (info, low, "
                        "medium, or high), affected_table, affected_column, description, "
                        "impact, recommendation, and proposal. proposal must be null or an "
                        "object with operation='add_index', table, and column. Only reference "
                        "existing tables and columns. Do not apply schema changes. "
                        "Do not invent tables or columns. Return valid JSON only.\n"
                        f"Project: {project.name}\n"
                        f"Description: {project.description}\n"
                        f"Dialect: {project.dbms_type or 'unknown'}\n"
                        f"Schema: {project.db_schema.model_dump_json()}"
                    ),
                }
            ],
            response_format={"type": "json_object"},
        )
        data = json.loads(response.choices[0].message.content or "{}")
        findings = []
        for index, finding in enumerate(data.get("findings", []), start=1):
            finding = dict(finding)
            finding.pop("id", None)
            findings.append(
                SchemaFinding(id=f"ai-{index}", proposal=None, **finding)
            )
        tables = {table.name: table for table in project.db_schema.tables}
        for finding in findings:
            if finding.affected_table and finding.affected_table not in tables:
                raise ValueError("AI finding references a table outside the schema")
            if finding.affected_column:
                affected_tables = (
                    [tables[finding.affected_table]]
                    if finding.affected_table
                    else list(tables.values())
                )
                if not any(
                    column.name == finding.affected_column
                    for table in affected_tables
                    for column in table.columns
                ):
                    raise ValueError("AI finding references a column outside the schema")
            proposal = finding.proposal
            if proposal and (
                proposal.table not in tables
                or not any(
                    column.name == proposal.column
                    for column in tables[proposal.table].columns
                )
            ):
                raise ValueError("AI proposal references a table or column outside the schema")
        return SchemaAgentReport(mode="generative", findings=findings)

    @staticmethod
    def _rule_based_findings(schema: SchemaModel) -> list[SchemaFinding]:
        findings: list[SchemaFinding] = []
        table_names = {table.name for table in schema.tables}
        for table in schema.tables:
            if not any(column.primary_key for column in table.columns):
                findings.append(
                    SchemaFinding(
                        id=f"missing-primary-key:{table.name}",
                        title="الجدول بلا مفتاح أساسي",
                        category="integrity",
                        severity="medium",
                        affected_table=table.name,
                        description=f"الجدول {table.name} لا يحتوي على مفتاح أساسي.",
                        impact="قد يصعب تمييز الصفوف وربطها وتحديثها بأمان.",
                        recommendation="أضف مفتاحًا أساسيًا مناسبًا بعد مراجعة بنية الجدول.",
                    )
                )
            indexed_columns = {index.casefold() for index in table.indexes}
            for foreign_key in table.foreign_keys:
                if foreign_key.referenced_table not in table_names:
                    findings.append(
                        SchemaFinding(
                            id=f"invalid-reference:{table.name}:{foreign_key.column}",
                            title="مرجع علاقة غير موجود",
                            category="relationship",
                            severity="high",
                            affected_table=table.name,
                            affected_column=foreign_key.column,
                            description=(
                                f"العلاقة تشير إلى جدول غير موجود: "
                                f"{foreign_key.referenced_table}."
                            ),
                            impact="قد يفشل إنشاء المخطط أو تتعارض سلامة البيانات المرجعية.",
                            recommendation="تحقق من اسم الجدول والعمود المشار إليهما.",
                        )
                    )
                if foreign_key.column.casefold() not in indexed_columns:
                    findings.append(
                        SchemaFinding(
                            id=f"foreign-key-index:{table.name}:{foreign_key.column}",
                            title="فهرسة عمود العلاقة",
                            category="performance",
                            severity="low",
                            affected_table=table.name,
                            affected_column=foreign_key.column,
                            description=(
                                f"عمود المفتاح الخارجي {table.name}.{foreign_key.column} "
                                "لا يظهر ضمن الفهارس المعرفة."
                            ),
                            impact="قد تصبح عمليات الربط والتصفية على هذا العمود أبطأ مع نمو البيانات.",
                            recommendation="أضف فهرسًا للعمود بعد مراجعة نمط الاستعلامات.",
                            proposal=SchemaProposal(
                                operation="add_index",
                                table=table.name,
                                column=foreign_key.column,
                            ),
                        )
                    )
        return findings

    def _fallback_understanding(self, project: Project) -> DomainUnderstanding:
        tables = [t.name for t in (project.db_schema.tables if project.db_schema else [])]
        entities = [
            DomainEntity(name=t.replace("_", " ").title(), mapped_tables=[t])
            for t in tables[:10]
        ]
        return DomainUnderstanding(
            domain=project.project_type.value.title(),
            summary=project.description or f"Project: {project.name}",
            entities=entities,
            scenarios=["User registration and data creation"],
        )

    def _default_row_count(self, table_name: str, volume: VolumeConfig) -> int:
        presets = {"small": 10, "medium": 100, "large": 1000}
        base = presets.get(volume.preset.value, 100)
        name = table_name.lower()
        if any(k in name for k in ("user", "customer", "member")):
            return base
        if any(k in name for k in ("order", "transaction", "payment")):
            return base * 4
        if any(k in name for k in ("item", "detail", "line")):
            return base * 8
        if any(k in name for k in ("role", "type", "status", "category")):
            return max(5, base // 10)
        return base

    def _step_description(self, table_name: str, table, project: Project) -> str:
        if table and any(c.auto_increment and c.primary_key for c in table.columns):
            return f"Generate records for {table_name}"
        return f"Populate {table_name} with related data"


def infer_column_semantics(column_name: str, data_type: str) -> str:
    """Infer generator type from column name and SQL type."""
    name = column_name.lower()
    dtype = data_type.lower()

    if "email" in name:
        return "email"
    if any(k in name for k in ("phone", "mobile", "tel")):
        return "phone"
    if any(k in name for k in ("password", "passwd", "pwd")):
        return "password"
    if any(k in name for k in ("first_name", "firstname", "fname")):
        return "first_name"
    if any(k in name for k in ("last_name", "lastname", "lname")):
        return "last_name"
    if "name" in name and "user" not in name:
        return "name"
    if any(k in name for k in ("address", "street", "city", "country")):
        return "address"
    if any(k in name for k in ("price", "amount", "total", "cost")):
        return "decimal"
    if any(k in name for k in ("date", "created", "updated", "birth")):
        return "datetime"
    if any(k in name for k in ("url", "image", "photo", "avatar")):
        return "url"
    if any(k in name for k in ("description", "bio", "content", "body")):
        return "text"
    if "enum" in dtype:
        return "enum"
    if any(k in dtype for k in ("int", "bigint", "smallint", "tinyint")):
        return "integer"
    if any(k in dtype for k in ("decimal", "float", "double")):
        return "decimal"
    if any(k in dtype for k in ("date", "time", "timestamp")):
        return "datetime"
    return "string"
