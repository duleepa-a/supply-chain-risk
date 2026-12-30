# Supply Chain Risk Intelligence

A multi-agent platform that investigates supply chain disruptions, traces
hidden supplier dependencies, and recommends options with evidence.

All companies, people and documents in this project are synthetic.

**Status:** phase 1 of 7. The data, database access rules and login work.
Search, the knowledge graph and the agents are not built yet.

## Quick start (Windows, Git Bash)

You need Python 3.12 or later and Docker.

```bash
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.lock
pip install --no-deps -e .

cp .env.example .env          # then replace every "change-me"
docker compose up -d --wait
build-data                    # deletes and rebuilds all project data
uvicorn --factory supply_risk.api.app:create_app
```

Open http://localhost:8000/docs and log in as `<role>@<tenant>.example`,
for example `logistics_planner@orvane.example`. The password is
`SUPPLY_RISK_DEMO_PASSWORD` from your `.env` file.

## Structure

```
src/supply_risk/
  access/       roles, labels, passwords, tokens
  domain/       business records and documents
  analysis/     stock calculations (plain code, never a model)
  database/     schema, access rules, sessions
  operations/   queries on stock, prices and orders
  dataset/      synthetic companies, PDFs and the answer key
  api/          HTTP endpoints
tests/
  unit/         fast, no services needed
  integration/  database and API, including leak tests
```

Added in later phases:

| Package | Responsibility | Phase |
|---|---|---|
| `knowledge/` | Parsing, labelling, search and citations | 2 |
| `llm/` | Model client and usage logging, then routing | 3, 6 |
| `graph/` | Relationship extraction and path queries | 3 |
| `investigation/` | Workflow, shared state, limits and agents | 4 |
| `mcp_servers/` | Operations, knowledge and world events | 5 |
| `caching/` | Semantic cache | 6 |

### Rules that keep it modular

- `access` and `domain` import nothing from the higher layers.
- `api` stays thin: routes call other packages and contain no SQL.
- Only `dataset` knows the answer key. The rest of the app never imports it.
- Which role reads which label is defined once, in `access/policy.py`.
- Every user query runs inside `user_session`, so the database applies the
  access rules even if the code forgets to.

## Checks

```bash
ruff format . && ruff check .
mypy
pytest -m "not integration"   # no services needed
pytest                        # needs the database container
```

Tests use their own database, `supply_risk_test`, and never touch your
development data.
