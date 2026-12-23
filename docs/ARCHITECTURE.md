# SeedForge — Technical Architecture

## Overview

SeedForge follows a **modular monolith** architecture for MVP, split into a Python FastAPI backend and a Next.js frontend. The AI agent is orchestrated server-side with clear separation between schema parsing, planning, generation, and export.

```
┌─────────────────────────────────────────────────────────────┐
│                     Frontend (Next.js)                       │
│  Wizard UI · RTL/LTR · Progress · Reports                   │
└─────────────────────────┬───────────────────────────────────┘
                          │ REST / SSE
┌─────────────────────────▼───────────────────────────────────┐
│                   Backend (FastAPI)                          │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐   │
│  │ Projects │ │  Schema  │ │    AI    │ │  Generation  │   │
│  │   API    │ │  Parser  │ │  Agent   │ │   Engine     │   │
│  └──────────┘ └──────────┘ └──────────┘ └──────────────┘   │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐                    │
│  │Validator │ │  Export  │ │  Report  │                    │
│  │          │ │  Engine  │ │ Generator│                    │
│  └──────────┘ └──────────┘ └──────────┘                    │
└─────────────────────────┬───────────────────────────────────┘
                          │
              ┌───────────┴───────────┐
              │                       │
        ┌─────▼─────┐          ┌──────▼──────┐
        │   MySQL   │          │  LLM API    │
        │  (target) │          │ (OpenAI etc)│
        └───────────┘          └─────────────┘
```

## Backend Modules

### `schema/`
- **SQL Parser:** Parse DDL from uploaded `.sql` files (sqlparse / sqlglot)
- **MySQL Introspector:** Read `INFORMATION_SCHEMA` for live connections
- **Model Builder:** Produce internal `SchemaModel` JSON
- **Relationship Detector:** Infer 1:1, 1:N, N:M, self-ref
- **Dependency Graph:** Topological sort for insert order

### `ai/`
- **Domain Analyzer:** Map project description + schema → entity semantics
- **Plan Builder:** Generate ordered seed plan with AI assistance
- **Column Semantics:** Infer that `email` → email generator, `price` → decimal, etc.

### `generation/`
- **Orchestrator:** Execute plan table-by-table in dependency order
- **Generators:** Pluggable per-type generators (name, email, phone, address, price, date, enum, fk-ref)
- **Scenario Engine:** Link rows into realistic journeys (user → order → payment → review)
- **Batch Processor:** Stress mode chunked inserts

### `validation/`
- FK integrity check
- UNIQUE duplicate detection
- Email/date format validation
- NOT NULL verification

### `export/`
- SQL script writer
- CSV per-table exporter
- JSON exporter
- Direct MySQL INSERT executor (with transaction rollback)

## Data Flow

```
1. Import Schema
   SQL file / MySQL connect → Parser → SchemaModel

2. Analyze
   SchemaModel → RelationshipDetector → DependencyGraph → AnalysisReport

3. AI Understand
   ProjectMeta + SchemaModel → LLM → DomainMapping (user approves)

4. Configure
   VolumeConfig + Mode + Language → GenerationConfig

5. Plan
   SchemaModel + DomainMapping + Config → GenerationPlan (ordered steps)

6. Generate
   Plan → Orchestrator → Generators → InMemoryDataset / StreamToDB

7. Validate
   Dataset → Validator → ValidationResult

8. Export
   Dataset → ExportEngine → SQL | CSV | JSON | INSERT

9. Report
   Run metadata → ExecutionReport
```

## Internal Schema Model

```json
{
  "tables": [
    {
      "name": "users",
      "columns": [
        {
          "name": "id",
          "type": "INT",
          "nullable": false,
          "primaryKey": true,
          "autoIncrement": true
        },
        {
          "name": "email",
          "type": "VARCHAR(255)",
          "nullable": false,
          "unique": true
        }
      ],
      "foreignKeys": [],
      "indexes": []
    }
  ],
  "relationships": [
    {
      "type": "one_to_many",
      "from": { "table": "users", "column": "id" },
      "to": { "table": "orders", "column": "user_id" }
    }
  ],
  "dependencyOrder": ["roles", "users", "categories", "products", "orders"]
}
```

## Technology Stack

| Layer | Technology | Rationale |
|-------|------------|-----------|
| Frontend | Next.js 15, React, Tailwind CSS | SSR, i18n, modern UI |
| Backend | Python 3.12, FastAPI | AI ecosystem, SQL tooling |
| Schema Parsing | sqlglot | Robust SQL dialect parsing |
| MySQL | PyMySQL / mysql-connector-python | Connection + introspection |
| AI | OpenAI API (pluggable) | Domain inference and planning |
| Data Faking | Faker + custom generators | Realistic localized data |
| Task Progress | Server-Sent Events (SSE) | Real-time generation progress |
| Storage (MVP) | SQLite (app metadata) + in-memory runs | Simple, no extra infra |

## Security Considerations

- Credentials held in memory for session only (MVP)
- Parameterized queries for all INSERT operations
- File upload size limits and SQL sanitization
- No credential logging

## Deployment (Future)

- Docker Compose: `frontend` + `backend` + optional `mysql` for testing
- Environment variables: `OPENAI_API_KEY`, `DATABASE_URL`
