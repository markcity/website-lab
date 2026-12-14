# Assessment Engine
Multi-tenant lead generation platform. First template: Business Resilience Check (15 questions).

Status: design-only scaffold; no runnable app or deployment yet.

- ARCHITECTURE.md: workflows, API and security
- database/schema.sql: proposed MySQL 8 schema
- templates/business-resilience.v1.json: versioned assessment
- ROADMAP.md: implementation order
- AGENTS.md: development instructions

Proposed stack: vanilla JS, FastAPI, MySQL 8, SQLAlchemy/Alembic, Docker, transactional email provider (TBD). Public repository: never commit secrets or respondent data.
