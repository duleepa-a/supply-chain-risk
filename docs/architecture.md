# Architecture

## Components

```mermaid
flowchart TB
    browser[Browser] --> web[Next.js server<br>session cookie, allow list]
    web --> api[FastAPI]
    desktop[Claude Desktop] --> mcp
    api --> agents[LangGraph workflow]
    api --> ask[Answers: cache and router]
    agents --> mcp[MCP servers<br>operations, knowledge, world events]
    mcp --> pg[(PostgreSQL and pgvector<br>row-level security)]
    mcp --> neo[(Neo4j<br>dependency graph)]
    mcp --> feeds[USGS and GDACS]
    ask --> pg
    agents --> llm[Model client<br>limits, replay, usage]
    ask --> llm
    llm --> gemini[Gemini]
```

## An investigation

```mermaid
flowchart TB
    start([Supplier or port disrupted]) --> plan[Orchestrator<br>chooses tasks]
    plan --> impact[Impact]
    plan --> evidence[Supplier evidence]
    plan --> sourcing[Sourcing<br>only when code sees a shortage]
    plan --> logistics[Logistics<br>shipments and routes]
    impact --> review
    evidence --> review
    sourcing --> review
    logistics --> review
    review[Code checks, then critic] -->|something missing| plan
    review -->|complete or no progress| report[Code decides the outcome]
    report --> person([A person approves or rejects])
```

## Who decides what

| Decision | Made by |
|---|---|
| Which tasks and tools to use | Model |
| What a document states about a sub-supplier | Model, kept only if the quote is in the document |
| What a user may read | Database and graph queries |
| Stock, shortage, usable replacement, cheapest route | Code |
| Whether to act | A person |
