# Neo4j Memory MCP

This project implements the core method from the paper *Solving Context Window Overflow in AI Agents*: tools do not pass large graph results back into the model context directly. Instead, mirrored tools store results in runtime memory and return short memory paths. Later tools resolve those paths back to full values before execution.

It also follows the shape of the official `neo4j/mcp` server by exposing schema inspection plus Cypher execution tools, with read-only mode enabled by default.

## What is included

- A FastAPI application with REST endpoints for schema lookup, read queries, write queries, and memory retrieval.
- A FastMCP server mounted inside the FastAPI app at `/mcp-server/mcp/`.
- A disk-backed runtime memory store for oversized or always-persisted tool outputs.
- Mirrored Neo4j tools:
  - `get-schema`
  - `read-cypher`
  - `write-cypher` when `NEO4J_READ_ONLY=false`
  - `describe-memory`
  - `retrieve-final-answer-from-memory`
  - `slice-memory-list`

## Project layout

```text
src/neo4j_memory_mcp/
  api/app.py             FastAPI app and REST endpoints
  mcp_server/server.py   FastMCP tool definitions
  config.py              Environment-based settings
  memory.py              Pointer-based runtime memory store
  neo4j_service.py       Neo4j driver wrapper
  runtime.py             Shared application context
  main.py                Uvicorn entrypoint
```

## Configuration

Copy `.env.example` to `.env` and set:

```env
NEO4J_URI=bolt://localhost:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=password
NEO4J_DATABASE=neo4j
NEO4J_READ_ONLY=true
```

`NEO4J_MEMORY_ALWAYS_STORE=true` keeps the interaction aligned with the paper by returning pointers for tool outputs instead of raw payloads.

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Run

```bash
uvicorn neo4j_memory_mcp.api.app:app --host 0.0.0.0 --port 8000
```

Endpoints:

- REST API health: `GET /api/health`
- REST schema: `GET /api/schema`
- REST read query: `POST /api/query/read`
- REST memory fetch: `GET /api/memory/{memory_path}`
- MCP transport: `/mcp-server/mcp/`

## How the paper maps to this code

1. Input inspection: `MemoryStore.resolve_if_pointer()` detects whether a tool argument is a memory path and resolves it before the underlying function runs.
2. Original tool behavior: `Neo4jService` contains the plain schema and Cypher operations.
3. Post-processing and memory path return: `AppContext.mirrored_call()` stores results and returns pointer metadata instead of large raw payloads.
4. Final answer retrieval: `retrieve-final-answer-from-memory` and `GET /api/memory/{memory_path}` return the stored result when explicitly requested.

## Notes

- The read-only Cypher guard is intentionally conservative and blocks common write, admin, schema, APOC mutation, and `PROFILE` statements.
- `get-schema` uses `apoc.meta.schema()`, matching the official Neo4j MCP server prerequisite that APOC is installed.
- For very large list results, `slice-memory-list` lets the client pull back a window without re-running the query.
