# SeedForge — Software Requirements Specification (SRS)

**Version:** 1.0 (MVP)  
**Date:** July 17, 2026  
**Status:** Draft  
**Product:** SeedForge — AI Database Seeding Agent

---

## 1. Introduction

### 1.1 Purpose

This document specifies the functional and non-functional requirements for **SeedForge**, an AI-powered agent that automates the creation of realistic, relationally consistent test and demo data for relational databases.

### 1.2 Scope

SeedForge enables developers and QA engineers to:

- Import a database schema (SQL file or live MySQL connection)
- Analyze tables, columns, keys, and relationships automatically
- Describe the project domain in natural language
- Configure data volume, language, and operating mode
- Generate coherent, realistic seed data that respects all constraints
- Validate output and export as SQL, CSV, JSON, or direct INSERT

**MVP scope:** MySQL only. PostgreSQL, Prisma, and additional DB engines are planned for V2.

### 1.3 Definitions

| Term | Definition |
|------|------------|
| Schema | Database structure: tables, columns, constraints, relationships |
| Seed Data | Synthetic rows inserted for development, demo, QA, or stress testing |
| Dependency Graph | Ordered list of tables based on foreign key dependencies |
| Operating Mode | Development, Demo, QA, or Stress execution profile |

### 1.4 References

- User Journey Document (internal)
- SeedForge Architecture Document (`docs/ARCHITECTURE.md`)

---

## 2. Overall Description

### 2.1 Product Perspective

SeedForge is a standalone web application consisting of:

- **Frontend:** Multi-step wizard UI (Arabic/English)
- **Backend API:** Schema parsing, AI orchestration, data generation, validation
- **AI Agent:** Schema understanding, entity inference, generation planning
- **Export Engine:** SQL, CSV, JSON output and direct MySQL insertion

### 2.2 User Classes

| User | Description |
|------|-------------|
| Developer | Seeds local/dev databases quickly |
| QA Engineer | Generates edge-case and boundary data in QA mode |
| DevOps | Runs stress tests with large batch volumes |
| Product/Demo | Creates polished demo datasets |

### 2.3 Operating Modes

| Mode | Purpose | Behavior |
|------|---------|----------|
| Development | Local dev setup | Balanced realistic data |
| Demo | Client/investor demos | Polished, coherent narratives |
| QA | Testing edge cases | Includes invalid/null/duplicate data |
| Stress | Performance testing | Batch processing, high volume |

### 2.4 Constraints

- MVP supports **MySQL 5.7+ / 8.x** only
- AI features require an external LLM API (OpenAI-compatible)
- Schema import limited to SQL DDL and live MySQL introspection in MVP

### 2.5 Assumptions

- User has legal access to the target database
- Schema uses standard relational patterns (PK, FK, UNIQUE, NOT NULL)
- Connection credentials are provided securely per session

---

## 3. User Journey (MVP)

```
Welcome → Create Project → Import Schema → Analyze → AI Understanding
    → Configure Volume → Review Plan → Generate → Validate → Export → Report
```

### Scenario 1: New Database Seeding (Primary MVP Flow)

1. User opens SeedForge and clicks **Start New Project**
2. User enters project name, description, and type
3. User imports schema via SQL upload or MySQL connection
4. System analyzes schema and displays summary (tables, columns, FKs)
5. AI infers domain entities and presents findings for approval
6. User sets record counts and language (Arabic / English / Mixed)
7. System displays ordered generation plan
8. User starts generation; progress is shown per table
9. System validates FK, UNIQUE, emails, dates, NULL rules
10. User exports (direct INSERT, SQL script, CSV, JSON)
11. Final report shows tables, rows, time, warnings, errors

### Scenario 2: Existing Project Gap Fill (Post-MVP / V1.1)

1. Connect to existing database
2. Analyze current row counts
3. Detect empty or under-populated tables
4. Propose complementary seed plan
5. Execute after user approval

### Scenario 3: Demo Mode

1. Select Demo mode
2. Configure volume and language
3. Generate narrative-coherent showcase data

### Scenario 4: Stress Test Mode

1. Select Stress mode
2. Specify large volumes (e.g., 1M users, 5M orders)
3. Batch generation with performance metrics

---

## 4. Functional Requirements

### FR-001 — Project Management

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-001.1 | Create a new project with name, description, and type | Must |
| FR-001.2 | Assign unique Project ID | Must |
| FR-001.3 | Persist project settings for session | Must |
| FR-001.4 | List and reopen saved projects | Should |

**Acceptance Criteria:**
- User can create project and receive Project ID
- Project metadata is retrievable after creation

---

### FR-002 — Schema Import

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-002.1 | Upload SQL DDL file | Must |
| FR-002.2 | Connect via MySQL connection string | Must |
| FR-002.3 | Introspect schema directly from live database | Must |
| FR-002.4 | Validate file format and MySQL compatibility | Must |
| FR-002.5 | Confirm at least one table exists | Must |

**Acceptance Criteria:**
- Invalid SQL returns clear error message
- Successful import triggers analysis pipeline

---

### FR-003 — Schema Analysis

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-003.1 | Extract table names | Must |
| FR-003.2 | Extract column names and data types | Must |
| FR-003.3 | Detect Primary Keys | Must |
| FR-003.4 | Detect Foreign Keys | Must |
| FR-003.5 | Detect Unique constraints | Must |
| FR-003.6 | Detect Default values | Must |
| FR-003.7 | Detect Nullable columns | Must |
| FR-003.8 | Detect Auto Increment columns | Must |

**Acceptance Criteria:**
- Analysis report shows counts: tables, columns, FKs, errors

---

### FR-004 — Internal Schema Model

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-004.1 | Convert parsed schema to JSON internal model | Must |
| FR-004.2 | Model includes tables, columns, constraints | Must |
| FR-004.3 | Model includes relationships and dependencies | Must |

---

### FR-005 — Relationship Discovery

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-005.1 | Detect One-to-One relationships | Must |
| FR-005.2 | Detect One-to-Many relationships | Must |
| FR-005.3 | Detect Many-to-Many (junction tables) | Must |
| FR-005.4 | Detect Self-referencing relationships | Should |

---

### FR-006 — Dependency Ordering

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-006.1 | Build topological insert order from FK graph | Must |
| FR-006.2 | Detect circular dependencies and report | Must |
| FR-006.3 | Present ordered plan to user before generation | Must |

---

### FR-007 — Project Description Understanding (AI)

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-007.1 | Accept natural language project description | Must |
| FR-007.2 | Infer domain entities from description + schema | Must |
| FR-007.3 | Map inferred entities to detected tables | Must |
| FR-007.4 | Present findings for user approval | Must |

---

### FR-008 — Data Volume Configuration

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-008.1 | Allow per-entity record count input | Must |
| FR-008.2 | Provide Small / Medium / Large presets | Should |
| FR-008.3 | Auto-calculate related table volumes proportionally | Should |

---

### FR-009 — Data Generation

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-009.1 | Generate context-appropriate names | Must |
| FR-009.2 | Generate valid emails, phones, addresses | Must |
| FR-009.3 | Generate prices, dates, descriptions | Must |
| FR-009.4 | Generate image URLs where applicable | Should |
| FR-009.5 | Generate test passwords (hashed when required) | Should |

---

### FR-010 — Constraint Compliance

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-010.1 | Respect NOT NULL | Must |
| FR-010.2 | Respect UNIQUE | Must |
| FR-010.3 | Respect FOREIGN KEY | Must |
| FR-010.4 | Respect CHECK constraints | Should |
| FR-010.5 | Respect ENUM values | Must |
| FR-010.6 | Respect column length limits | Must |

---

### FR-011 — Relationship Integrity

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-011.1 | Every FK references an existing parent row | Must |
| FR-011.2 | No orphan records in dependent tables | Must |

---

### FR-012 — Realistic Scenarios

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-012.1 | Generate coherent user journeys (register → order → review) | Should |
| FR-012.2 | Data reflects project domain semantics | Must |

---

### FR-013 — Language Support

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-013.1 | Arabic content generation | Must |
| FR-013.2 | English content generation | Must |
| FR-013.3 | Mixed Arabic/English content | Should |

---

### FR-014 — Data Output

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-014.1 | Direct INSERT into MySQL | Must |
| FR-014.2 | Export SQL script | Must |
| FR-014.3 | Export CSV per table | Must |
| FR-014.4 | Export JSON | Should |

---

### FR-015 — Validation

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-015.1 | Validate all FK references | Must |
| FR-015.2 | Validate email format | Must |
| FR-015.3 | Detect duplicate UNIQUE violations | Must |
| FR-015.4 | Verify required fields populated | Must |
| FR-015.5 | Report validation issues to user | Must |

---

### FR-016 — Execution Report

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-016.1 | Report table count and total rows generated | Must |
| FR-016.2 | Report execution time | Must |
| FR-016.3 | Report warnings and errors | Must |
| FR-016.4 | Allow report download | Should |

---

### FR-017 — Operating Modes

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-017.1 | Development mode | Must |
| FR-017.2 | Demo mode | Should |
| FR-017.3 | QA mode | Should |
| FR-017.4 | Stress mode | Could (V1.1) |

---

### FR-018 — QA Test Data (QA Mode)

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-018.1 | Inject NULL values where allowed | Should |
| FR-018.2 | Inject duplicate values for UNIQUE testing | Should |
| FR-018.3 | Inject long strings, invalid emails/dates | Should |

---

### FR-019 — Regeneration

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-019.1 | Clear previously generated data (with confirmation) | Should |
| FR-019.2 | Re-run generation with same or new settings | Must |

---

### FR-020 — Settings Persistence

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-020.1 | Save language, volume, mode, last schema | Must |

---

## 5. AI Requirements

| ID | Requirement | Description |
|----|-------------|-------------|
| AI-001 | Schema Analysis | Infer relationships and semantics without manual mapping |
| AI-002 | Domain Understanding | Classify project type (CRM, Hospital, E-Commerce, etc.) |
| AI-003 | Generation Planning | Produce ordered step-by-step seed plan |
| AI-004 | Dependency Resolution | Auto-create parent entities before dependents |
| AI-005 | Problem Detection | Flag missing FK, circular refs, missing PK, invalid types |
| AI-006 | Improvement Suggestions | Recommend indexes, flag orphan tables |

---

## 6. Non-Functional Requirements

### NFR-001 — Performance

- Schema analysis of ≤50 tables completes within 30 seconds
- Stress mode supports batch inserts (configurable batch size)

### NFR-002 — Security

- Database credentials never logged or persisted in plain text
- Connection strings encrypted at rest (when persisted)
- SQL injection prevention on all dynamic queries

### NFR-003 — Usability

- Wizard UI supports Arabic (RTL) and English
- Progress feedback during generation
- Clear error messages with remediation hints

### NFR-004 — Reliability

- Generation failures roll back partial inserts (when using direct INSERT)
- Idempotent re-export of same generation run

### NFR-005 — Scalability

- Modular generator per column type
- Pluggable LLM provider

---

## 7. MVP vs V2 Roadmap

### MVP (V1.0)

- [x] MySQL schema import (SQL file + connection)
- [x] Full schema analysis and dependency graph
- [x] AI domain inference and generation plan
- [x] Realistic data generation with constraint compliance
- [x] Arabic / English / Mixed language
- [x] Export: SQL, CSV, direct INSERT
- [x] Validation and final report
- [x] Development mode

### V1.1

- Demo and QA modes
- Existing database gap analysis
- JSON export
- Project persistence across sessions

### V2

- PostgreSQL, SQL Server, Oracle, SQLite
- Prisma, Entity Framework, OpenAPI/Swagger import
- UI-aware data generation (React/Flutter project analysis)
- Full user journey scenarios
- Million-row stress testing

---

## 8. System Interfaces

### 8.1 External APIs

| Interface | Purpose |
|-----------|---------|
| OpenAI-compatible LLM API | Schema understanding, planning, semantic data |
| MySQL Server | Schema introspection and data insertion |

### 8.2 Internal API Endpoints (Summary)

| Method | Endpoint | Purpose |
|--------|----------|---------|
| POST | `/api/projects` | Create project |
| POST | `/api/projects/{id}/schema/upload` | Upload SQL |
| POST | `/api/projects/{id}/schema/connect` | MySQL connection |
| POST | `/api/projects/{id}/schema/analyze` | Run analysis |
| POST | `/api/projects/{id}/ai/understand` | AI domain inference |
| POST | `/api/projects/{id}/plan` | Build generation plan |
| POST | `/api/projects/{id}/generate` | Start generation |
| GET | `/api/projects/{id}/generate/status` | Poll progress |
| POST | `/api/projects/{id}/validate` | Run validation |
| POST | `/api/projects/{id}/export` | Export output |
| GET | `/api/projects/{id}/report` | Final report |

---

## 9. Data Model (Core Entities)

```
Project
  ├── id, name, description, type, mode, language
  ├── schema: SchemaModel
  ├── config: VolumeConfig
  ├── plan: GenerationPlan
  └── runs: GenerationRun[]

SchemaModel
  ├── tables: Table[]
  ├── relationships: Relationship[]
  └── dependencyOrder: string[]

GenerationRun
  ├── id, status, startedAt, completedAt
  ├── progress: TableProgress[]
  ├── validation: ValidationResult
  └── report: ExecutionReport
```

---

## 10. Acceptance Criteria (MVP Release)

The MVP is considered complete when:

1. A user can seed a 14-table e-commerce MySQL schema end-to-end via the wizard
2. All FK and UNIQUE constraints pass validation
3. Generated data reflects the project description (e-commerce entities)
4. Export produces valid SQL and CSV files
5. Final report accurately reflects row counts and execution time
6. Arabic and English content generation both work

---

*Document maintained by the SeedForge team.*
