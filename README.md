# SeedForge

**AI Database Seeding Agent** — Generate realistic, relationally consistent test data for your databases in minutes.

> مرحبًا بك في SeedForge — وكيل ذكي لتوليد بيانات واقعية لقاعدة بياناتك باستخدام الذكاء الاصطناعي.

## What is SeedForge?

SeedForge automates database seeding by:

1. **Importing** your MySQL schema (SQL file or live connection)
2. **Analyzing** tables, columns, keys, and relationships
3. **Understanding** your project domain via AI
4. **Planning** the correct insert order (respecting foreign keys)
5. **Generating** realistic, interconnected data
6. **Validating** constraint compliance
7. **Exporting** as SQL, CSV, JSON, or direct INSERT

## Quick Start

### Prerequisites

- Python 3.12+
- Node.js 20+
- MySQL 5.7+ or 8.x (for target database)
- OpenAI API key (for AI features)

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
cp .env.example .env          # Set OPENAI_API_KEY
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000)

## Project Structure

```
AI-database/
├── docs/
│   ├── SRS.md              # Software Requirements Specification
│   └── ARCHITECTURE.md     # Technical architecture
├── backend/
│   └── app/
│       ├── api/            # REST endpoints
│       ├── models/         # Pydantic domain models
│       ├── schema/         # SQL parsing & analysis
│       ├── ai/             # LLM agent orchestration
│       ├── generation/     # Data generators
│       ├── validation/     # Constraint validation
│       └── export/         # SQL, CSV, JSON export
└── frontend/
    └── src/
        ├── app/            # Next.js routes (dashboard, workspace, login, wizard)
        └── components/     # Shared UI components
```

## User Journey

```
Dashboard → Create or select project → Database Workspace
  → Visual Designer / SQL Editor → Review AI findings → Save schema version
  → Configure Data → Review Plan → Generate → Validate → Export → Report
```

## MVP Features

- Project-scoped Database Workspace with an overview, visual schema editor, SQL editor, AI analysis, and schema history
- MySQL and PostgreSQL DDL parsing and validation in the workspace; SQL is parsed, never executed there
- Explicit schema-version saves and draft-only version restore / AI proposal review
- MySQL schema import (SQL upload + connection) for the existing data-generation workflow
- Automatic FK dependency ordering
- AI-powered domain inference
- Arabic / English / Mixed data generation
- Constraint-aware generation (PK, FK, UNIQUE, NOT NULL, ENUM)
- Export: SQL script, CSV, direct INSERT
- Validation report

Project and schema data, including schema-version history, currently use the in-memory project store. They survive a browser refresh while the backend process remains running, but are lost when that process restarts.
The current schema model does not represent composite foreign keys, unique constraints, or indexes; SQL containing those constraints is rejected rather than silently flattened.

## Documentation

- [Software Requirements Specification](docs/SRS.md)
- [Technical Architecture](docs/ARCHITECTURE.md)

## License

MIT
