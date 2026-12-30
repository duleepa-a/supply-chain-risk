# Supply Chain Risk Intelligence

A multi-agent platform that investigates supply chain disruptions, traces
hidden supplier dependencies, and recommends options with evidence.

All companies, people and documents in this project are synthetic.

**Status:** phase 3 of 7. Access rules, search, uploads, the audit log and
the knowledge graph work. Search returns passages and the graph returns
dependency paths, not written answers. The agents are not built yet.

## Quick start (Windows, Git Bash)

You need Python 3.12 or later and Docker.

```bash
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.lock
pip install --no-deps -e .

cp .env.example .env          # then replace every "change-me"
docker compose up -d --wait   # PostgreSQL and Neo4j
build-data                    # deletes and rebuilds all data, uploads too
build-graph                   # needs a Gemini key; run after build-data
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
  llm/          model client: saved replies, rate limits, retries, usage
  graph/        fact extraction, matching and dependency queries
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
| `llm/` routing | Choosing a small or large model per task | 6 |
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

## Knowledge graph

Business records give the links a database already has. Sub-suppliers and
approved substitutes come only from documents.

- A fact is kept only if its quote is in the document and the part exists.
- Each link takes the label of the passage that proves it.
- Unreviewed uploads are not sent to the model and add nothing.
- Names that differ only in legal suffixes are merged. Similar names are only
  flagged.
- Neo4j Community has no access control of its own, so every query adds the
  tenant and label check, and callers cannot send their own queries.

`GET /graph/impact?company=Eastcliff Substrates` shows what depends on a
company, with the sentence behind each hidden link.

### Gemini free tier

Replies are saved in `.llm_cache/`, so repeat runs use no quota. Google may
use and review free-tier content: **send synthetic data only.**

### Graph comparison

Run `python -m supply_risk.evaluation.dependencies` after `build-graph`.
First run, with `gemini-3.1-flash-lite`:

- Extraction: 3 of 3 dependencies and 2 of 2 substitutes, none wrong.
- "Which supplier parts depend on this company?", 4 questions:

| Method | Correct |
|---|---|
| SQL on business records | 2 |
| Vector RAG with the model | 3 |
| Graph | 4 |

This is a smoke test, not evidence: one run, 12 short documents and 4
questions written by the same author as the data. SQL fails the sub-supplier
questions by design, because no table holds those links.

## Checks

```bash
ruff format . && ruff check .
mypy
pytest -m "not integration"   # no services needed
pytest                        # needs both database containers
```

Tests use their own database, `supply_risk_test`, and never touch your
development data.
