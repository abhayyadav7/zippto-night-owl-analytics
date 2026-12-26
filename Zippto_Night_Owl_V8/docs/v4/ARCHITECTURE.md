# Zippto V4 architecture

```mermaid
flowchart TD
  A[Browser · Streamlit session] --> B[app.py · approvals and scope]
  B --> C[ZIP reader and cached CSV conversion]
  C --> D[Raw Parquet and documentation]
  D --> E[Validation and approved cleaning]
  E --> F[Clean Parquet · scope · audit]
  F --> G[DuckDB SELECT and SQL review]
  G --> H[Versioned approved metric registry]
  F --> I[Operations · statistics · ML]
  I --> J[Decision models and evidence]
  H --> K[Executive snapshots and report]
  J --> K
  H --> L[Reviewed local knowledge index]
  L --> M[Optional Gemini or Ollama]
  M --> B
  H --> N[Manual private JSON handoff]
  N --> O[FastAPI · bearer protected]
  B --> P[In-memory SQLite events]
```

## Boundaries and state

Each WebSocket session owns its results, SQLite events, recipe, feature choices, simulations, models and approvals. Ingestion caches are keyed by input content and shared by Streamlit for up to 15 minutes. Uploaded ZIP bytes stay in the uploader. Parquet and document text are in memory. Identical CSV members can be reused when a ZIP changes. Changing the archive digest resets analysis. The original ZIP and exported recipe are the recovery inputs. Review a replay before replacing approved data. Reprocessing renews the analytic tables and invalidates downstream approvals. Session state is not a persistent multi-user database.

The API is intentionally decoupled. It reads one operator-installed snapshot. The dashboard has no write access to the API through HTTP. Re-export after changes. SQL executes in a fresh in-memory DuckDB instance with an external-access restriction, locked configuration, SELECT statement checks, a row cap and interrupt timer. This is an application guard, not process-level resource isolation. Never place shared private data or untrusted model artifacts on a public deployment.

## Project tree and change inventory

```text
app.py                       updated Streamlit coordinator, SQL and report review
api.py                       new optional versioned FastAPI service
src/
  core.py                    updated ingestion, timestamp, cleaning and SQL checks
  engine.py                  new metrics, guards, simulations, optimization
  analysis.py                updated planning model, statistical and forecast helpers
  workspace.py               updated V3 views, events and gate integration
  enterprise.py              new registry, reporting adapters, diagnostics and views
  studio.py                  new supervised learning and forecasting workflows
  agents.py                  new routing, retrieval and provider adapters
  report.py                  updated PDF rendering
tests/
  test_core.py               retained V2 regression tests
  test_analysis.py           retained modeling and chart tests
  test_pages.py              expanded app walk-through and report review
  test_v4.py                 new contract, solver, retrieval, ML and API tests
.streamlit/config.toml        retained dashboard settings
.github/workflows/ci.yml      new CI, Docker and dependency checks
Dockerfile, docker-compose.yml, .dockerignore
requirements.txt, models.txt, requirements-api.txt, requirements-advanced.txt
Setup.bat, Start.bat, Check-System.bat, Test.bat, .env.example, .gitignore
README.md, CHANGELOG.md, DEPLOYMENT.md, ARCHITECTURE.md
DATA_DICTIONARY.md, METRIC_DEFINITIONS.md, TEST_REPORT.md
```
