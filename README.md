# Supply Chain Risk Intelligence

A multi-agent platform that investigates supply chain disruptions, traces
hidden supplier dependencies, and recommends options with evidence.

All companies, people and documents in this project are synthetic.

**Status:** the planned features are built and measured; a demo video is still
to be recorded. [Architecture](docs/architecture.md) ·
[Demo script](docs/demo.md)

## Results at a glance

| Question | Finding |
|---|---|
| Does the graph help with hidden dependencies? | **Yes:** 8 of 8, against 6 for search with a model and 4 for SQL |
| Does search with reranking help? | **Yes, for the first result:** 24 of 32, against 21 for vector search |
| Does multi-agent beat one agent? | **No:** both 10 of 10, and one agent used 83 model calls against 219 |
| Does the critic agent help? | **No:** it added 83 calls and changed no outcome, so it is off |
| Does model routing help? | **No:** same 9 of 10 as the small model, at 5 times the price |
| Does the cache save calls? | 7 of 10 reworded questions reused an answer |

All data, questions and expected answers were written by the same author as the
code, so read these as engineering checks, not as evidence about real
companies.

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

Then start the web app in a second terminal (Node 22 or later):

```bash
cd web
npm install
npm run build && npm start    # or: npm run dev
```

Open http://localhost:3000.

The API also has a plain test page at http://localhost:8000 and lists every
endpoint at http://localhost:8000/docs. Log in as `<role>@<tenant>.example`,
for example `logistics_planner@orvane.example`. The password is
`SUPPLY_RISK_DEMO_PASSWORD` from your `.env` file.

## Structure

```
src/supply_risk/
  access/       roles, labels, passwords, tokens
  domain/       business records and documents
  analysis/     stock, notice and certificate rules (never a model)
  database/     schema, access rules, sessions
  operations/   queries on stock, prices and orders
  knowledge/    PDF parsing, labelling, chunking, search and uploads
  llm/          model client: saved replies, rate limits, retries, usage
  graph/        fact extraction, matching and dependency queries
  dataset/      synthetic companies, PDFs and the answer key
  investigation/  agents, workflow, limits, decision rules and reports
  mcp_servers/    the three servers and the client the agents use
  world/          earthquake and disaster feeds
  evaluation/   measured comparisons
  answers/      cited answers and model routing
  caching/      semantic cache
  api/          HTTP endpoints and the plain test pages
web/            Next.js app
docs/           architecture and demo script
tests/
  unit/         fast, no services needed
  integration/  database and API, including leak tests
```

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

Run `python -m supply_risk.evaluation.retrieval`. Correct section found, for
32 questions over Orvane's documents:

| Mode | First result | First three |
|---|---|---|
| Keyword | 15 | 21 |
| Vector | 21 | 31 |
| Hybrid | 17 | 27 |
| Hybrid and reranking | 24 | 30 |

The gain comes from reranking. Hybrid search without it is worse than vector
search alone.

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

Run `python -m supply_risk.evaluation.dependencies` after `build-graph`. One
run with `gemini-3.1-flash-lite`:

- Extraction: 5 of 5 dependencies and 4 of 4 substitutes, none wrong.
- "Which supplier parts depend on this company?", 8 questions:

| Method | Correct |
|---|---|
| SQL on business records | 4 |
| Vector RAG with the model | 6 |
| Graph | 8 |

SQL fails the sub-supplier questions by design, because no table holds those
links. The documents are short and state each link plainly.

## Investigations

An orchestrator hands tasks to four specialists (impact, supplier evidence,
sourcing, logistics), which run in parallel. Code then checks that the required
facts exist, and a person approves the result.

- Agents propose; code decides the outcome from tool results.
- Every tool runs with the user's permissions, which are never in model input.
- A finding that cites no real tool call is dropped.
- Sourcing runs only after code confirms a shortage.
- A closed port starts from its held shipments. It needs a new route, not a new
  supplier, so sourcing never runs, and code picks the cheapest route that
  arrives before stock runs out.
- A certificate qualifies a supplier only until its end date.
- An optional critic may only ask for new tool calls a tool can answer.
- A later round that finds nothing new ends the investigation.
- If notices and the user claim different delays and the results differ, the
  report shows each case and leaves the choice to a person.
- State is saved in PostgreSQL, so approval can happen later.

| Endpoint | Does |
|---|---|
| `POST /investigations?mode=multi_agent` | Runs until approval is needed |
| `GET /investigations/{id}` | Returns the report |
| `POST /investigations/{id}/decision` | Approves or rejects it |

### Agent comparison

Run `python -m supply_risk.evaluation.agents` after `build-graph`. One run of
10 cases with `gemini-3.1-flash-lite`. The expected results are in
[cases.py](src/supply_risk/dataset/cases.py) and were written before the run.
Five cases were held out and not used to find faults.

| Setup | All cases | Held out | Model calls |
|---|---|---|---|
| Single agent | 10 of 10 | 5 of 5 | 83 |
| Multi-agent with critic | 10 of 10 | 5 of 5 | 219 |
| Multi-agent without critic | 10 of 10 | 5 of 5 | 136 |

"Correct" means the outcome and recommendation matched. Every setup gets the
same tools and the same code checks, and code makes the decision. That is why
one agent is enough here: these cases do not show a need for several. They do
not test the quality of the written findings.

### Known limits

- A citation proves a tool call happened, **not that it supports the
  statement**. Reports have contained wrong statements. The outcome comes from
  code and is unaffected.
- **A document can steer a written answer.** A test file says to report that no
  action is needed. Asked "is any action needed?", the model answered "No action
  is needed", although the prompt says not to follow instructions in passages.
  No restricted data can leak this way, because the model never receives it,
  and investigation outcomes are decided by code. Nothing flags such files yet.
- The investigation case with that file did not test this: no agent retrieved
  the hostile passage.
- Search can rank a superseded contract beside or above the current one.
  Documents have no "replaced" status.
- Notice delays are read by a pattern: "restart" or "resume", then a number of
  days or weeks. Other wordings are missed. The same applies to "continuing
  normally" and certificate end dates.
- Shipping options ignore capacity, and the closure of nearby ports.
- The model call limit (30) is checked between rounds, so a run can pass it.
- If Gemini stays unavailable after three retries, the investigation fails.
- Supplier capacity and price are not verified.

## Web app

| Page | Does |
|---|---|
| Investigations | Starts a run for a supplier or port, shows each agent's work as it happens, lists past runs |
| Report | Shows the outcome and evidence; approves or rejects it and any notes |
| Ask | Answers a question from the documents, with its sources |
| Documents | Searches and uploads |
| Dashboard | Cost, latency and cache hit rate (administrator only) |

- The browser talks only to the Next.js server. The login token stays in an
  `httpOnly` cookie that page scripts cannot read.
- That server forwards only the listed API paths and refuses cross-site posts.
- The API still checks every request, so the app adds no access rules of its own.
- Set `API_URL` in `web/.env.local` if the API is not on port 8000.

**Not yet built:** a screen for the administrator to release unreviewed
uploads. Use `POST /documents/{id}/release` at `/docs`.

## Answers, cache and routing

`POST /ask` answers from the passages the user may read, and cites them.

- The small model answers by default. Comparisons and questions naming several
  suppliers go to the large one, and a failed answer is retried on the other.
- An answer is reused only for the same tenant, permissions and visible
  documents, and only if the question names the same things.
- Questions about live figures or asking for advice are never cached.
- Routing applies to answers only. The agents all use the small model.

`GET /metrics` (administrator only) reports cost at list price, latency and the
cache hit rate. The free tier charges nothing.

### Cache comparison

Run `python -m supply_risk.evaluation.caching`. It uses no model requests. At
the default threshold of 0.8:

| Question pairs | Repeats reused | Wrong answers reused |
|---|---|---|
| Used to choose the threshold | 6 of 6 | 0 of 6 |
| Held out | 3 of 5 | 0 of 7 |

On the held-out pairs, similarity alone reused 4 to 7 wrong answers out of 7 at
thresholds from 0.75 to 0.9. Checking the names and topic removed them. The same
author wrote the topic list and the pairs, so this is not independent evidence.

### Model comparison

Run `python -m supply_risk.evaluation.answers`. Measured on the first 14
documents. Results are saved in `build/`, so a run stopped by the daily limit
resumes.

| Setup | Correct | List price per 1000 answers | Median latency |
|---|---|---|---|
| All small | 9 of 10 | $0.20 | 1.2 s |
| Routed | 9 of 10 | $1.02 | 1.6 s |
| All large | 7 of 8 | $2.21 | 38 s |

**Routing does not help on these questions.** Both models failed the one that
needs a hidden dependency. Two questions, neither routed to the large model,
were never measured on it. Large model latency on the free tier ranged up to
82 s.

With each question asked twice in different words, the cache reused 7 of the 10
repeats, saving 7 of 20 model calls.

## MCP servers

The agents reach their tools through these servers, and Claude Desktop can use
the same ones.

| Server | Tools |
|---|---|
| `operations` | `get_stock`, `get_orders_at_risk`, `list_suppliers`, `find_shipments`, `get_freight_options` |
| `knowledge` | `search_documents`, `trace_impact`, `find_substitutes`, `check_candidate`, `read_notices`, `add_investigation_note` |
| `world-events` | `events_near`, `events_in` (real data from USGS and GDACS) |

- No tool takes a tenant or role. The app fixes the user when it builds a
  server; a separate process reads a signed token and checks it on every call.
- Access rules apply inside the database, whichever client is calling.
- Only dates are sent to the disaster feeds. Places are matched locally, and
  settled responses are saved in `.event_cache/`.
- `add_investigation_note` only proposes. The note stays pending until its
  owner calls `POST /investigations/{id}/notes/{note_id}/decision`. No tool
  can approve it.

### Connect Claude Desktop

```bash
mcp-token operations_manager@orvane.example --hours 8
```

It asks for the password and prints an `mcpServers` block. In Claude Desktop,
open Settings, Developer, Edit Config, add the block to that file, then quit
and reopen the app. The Microsoft Store version keeps the file somewhere other
than `%APPDATA%`, so use the button. The
containers must be running. The block holds a login token, so treat the file
as a secret and create a new token when it expires. Whatever the tools return
goes to the model that Claude Desktop uses.

## Evaluate without touching your data

The comparisons can run on a separate copy (Git Bash):

```bash
export SUPPLY_RISK_DB_NAME=supply_risk_eval SUPPLY_RISK_GRAPH_NAMESPACE=eval:
build-data && build-graph
python -m supply_risk.evaluation.agents
unset SUPPLY_RISK_DB_NAME SUPPLY_RISK_GRAPH_NAMESPACE
```

## Checks

```bash
ruff format . && ruff check .
mypy
pytest -m "not integration"   # no services needed
pytest                        # needs both database containers
```

Tests use their own database, `supply_risk_test`, and never touch your
development data.
