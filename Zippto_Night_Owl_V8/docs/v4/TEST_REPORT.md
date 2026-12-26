# V4 verification

## Automated checks

On Linux with Python 3.12.14, the final local run of `python -m pytest -q` passed 40 tests in 44.24 seconds. There were two deprecation warnings, one in the Pandas/NumPy timedelta path and one in the Starlette test client. Python compilation, pip check and Docker Compose configuration validation passed.

- Core fixtures cover archive parsing, traversal rejection, query restrictions, time conversion, launch and night boundaries, test rows, duplicates, refunds, delivered validation, fixed costs, idle store-nights and zero-order assignments.
- The geographic net GMV test sums precomputed signed order values. It does not validate an unavailable business formula.
- Model and analytical tests cover chronological leakage checks, weekly forecasts, seasonal convergence, grouped time splits, anomaly thresholds, experiment statistics, deterministic simulations, feasible and infeasible planning scenarios, and all ten chart configurations.
- A Streamlit AppTest walks the workspace selector, uploads a synthetic ZIP, maps and approves cleaning, executes SQL, publishes a KPI, verifies registry lineage, approves synthetic cost and assignment inputs and checks all five download controls after review. It does not exhaust every widget or inspect every rendered file.
- FastAPI TestClient checks health, token enforcement, missing snapshot handling, six snapshot reads, payload rejection, scenario computation and PDF generation. The retrieval test covers lexical search and role routing.
- A separate synthetic 300,000-row ZIP completed CSV conversion, cleaning, validation and DuckDB count. This narrow fixture is not a free-tier load or concurrency benchmark.
- Local Chromium checks of the dashboard after a synthetic upload reported no Streamlit exceptions and no horizontal page overflow at 1366 and 390 pixels. Other pages were not individually tested at both widths.

## Scope and remaining checks

No original dataset, questions.md or cost sheet was supplied. The original 12 answers, methodology, margins, rates and causal interpretations are not certified. Confirm the actual definitions, cost coverage, refund signs, timestamp sources, customer identifiers and assignment window before submission. Final conclusions remain with the analyst.

Live Gemini and Ollama, embedding weights and FAISS, XGBoost, LightGBM and SHAP were not exercised. Windows scripts, remote CI, advisory scan, hosted deployment, public links, external penetration testing and concurrent tenant isolation were not verified. The core has session storage and on-demand alerts. The API consumes an explicit snapshot. No scheduler, durable project database, automated release, live data ingestion or hiring submission runs. The supplied Docker configuration is for local operation. Review secrets, resource controls, data rights and dependencies before public use.

The OpenAPI schema check found nine paths. Every operation except health declared bearer security. The first synthetic SARIMA smoke test failed to converge. Scaling on each training window and a fallback optimizer resolved the fixture. The final test covers this example. Convergence remains data dependent.

The Docker builder could access the base image but could not reach PyPI from its build network. The local build succeeded with a Linux wheel directory downloaded on the host. Earlier attempts exposed virtual filesystem disk pressure and restrictive source permissions. The final Dockerfile installs the app with explicit non-root ownership and consolidates build steps.

The rebuilt core image ran as UID 10001 with networking disabled. Streamlit health returned ok. An in-container AppTest opened Executive Dashboard, reported no exceptions and enumerated 40 workspaces. The optional API and advanced images were not built.
