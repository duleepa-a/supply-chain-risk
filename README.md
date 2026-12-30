# Supply Chain Risk Intelligence

A multi-agent platform that investigates supply chain disruptions, traces
hidden supplier dependencies, and recommends options with evidence.

All companies, people and documents in this project are synthetic.

**Status:** phase 2 of 7. Login, access rules, document upload, search with
citations and the audit log work. Search returns passages, not written
answers. The knowledge graph and the agents are not built yet.

## Quick start (Windows, Git Bash)

You need Python 3.12 or later and Docker.

```bash
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.lock
pip install --no-deps -e .

cp .env.example .env          # then replace every "change-me"
docker compose up -d --wait
build-data                    # deletes and rebuilds all data, uploads too
uvicorn --factory supply_risk.api.app:create_app
```

The first run downloads two small search models (about 150 MB) into
`.models/`.

Open http://localhost:8000 for the demo page, or
http://localhost:8000/docs for every endpoint. Log in as `<role>@<tenant>.example`,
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
  knowledge/    PDF parsing, labelling, chunking, search and uploads
  dataset/      synthetic companies, PDFs and the answer key
  evaluation/   measured comparisons
  api/          HTTP endpoints and the demo page
tests/
  unit/         fast, no services needed
  integration/  database and API, including leak tests
```

Added in later phases:

| Package | Responsibility | Phase |
|---|---|---|
| `llm/` | Model client and usage logging, then routing | 3, 6 |
| `graph/` | Relationship extraction and path queries | 3 |
| `investigation/` | Workflow, shared state, limits and agents | 4 |
| `mcp_servers/` | Operations, knowledge and world events | 5 |
| `caching/` | Semantic cache | 6 |

### Rules that keep it modular

- `access` and `domain` import nothing from the higher layers.
- `api` stays thin: routes call other packages and contain no SQL.
- Only `dataset` and `evaluation` know the expected answers. The rest of the
  app never imports them.
- Which role reads which label is defined once, in `access/policy.py`.
- Every user query runs inside `user_session`, so the database applies the
  access rules even if the code forgets to.

## How documents are protected

- The PDF's bold headings split it into sections, and each section gets a
  label. A chunk never crosses two sections.
- Fixed rules can only make a label stricter. If two restrictions clash, the
  chunk is hidden until reviewed.
- An upload without a label is visible only to the administrator, who
  releases it with `POST /documents/{id}/release`.
- Searches, views, uploads and releases are written to the audit log, which
  the application cannot change.

**Limits:** the rules recognise sensitive headings and amounts written with a
currency. A penalty percentage under an ordinary heading would keep the
label the uploader chose.

## Search comparison

Run `python -m supply_risk.evaluation.retrieval` after `build-data`. Correct
section found, for 14 questions over Orvane's documents:

| Mode | First result | First three |
|---|---|---|
| Keyword | 4 | 8 |
| Vector | 11 | 13 |
| Hybrid | 8 | 11 |
| Hybrid and reranking | 11 | 13 |

On this small set, hybrid search with reranking does **not** beat vector
search alone. Repeat the comparison with more documents and more questions
that use part numbers before keeping or removing the extra steps.

## Checks

```bash
ruff format . && ruff check .
mypy
pytest -m "not integration"   # no services needed
pytest                        # needs the database container
```

Tests use their own database, `supply_risk_test`, and never touch your
development data.
