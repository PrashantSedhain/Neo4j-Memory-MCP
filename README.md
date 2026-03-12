# Neo4j Memory MCP

This project implements the core method from the paper *Solving Context Window Overflow in AI Agents*: tools do not pass large graph results back into the model context directly. Instead, mirrored tools store results in runtime memory and return short memory paths. Later tools resolve those paths back to full values before execution.

It also follows the shape of the official `neo4j/mcp` server by exposing schema inspection plus Cypher execution tools, with read-only mode enabled by default.

## What is included

- A FastAPI application with REST endpoints for per-session Neo4j connection setup, schema lookup, read queries, write queries, and memory retrieval.
- A FastMCP server mounted inside the FastAPI app at `/mcp-server/mcp/`.
- A disk-backed runtime memory store for oversized or always-persisted tool outputs.
- Session-scoped runtime memory so pointers can only be resolved within the originating session.
- An in-memory session registry so each client session maintains its own Neo4j connection details.
- Mirrored Neo4j tools:
  - `configure-neo4j-session`
  - `get-neo4j-session-status`
  - `disconnect-neo4j-session`
  - `get-schema`
  - `read-cypher`
  - `write-cypher`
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
NEO4J_DEFAULT_DATABASE=neo4j
NEO4J_DEFAULT_READ_ONLY=true
NEO4J_FETCH_SIZE=1000
NEO4J_QUERY_TIMEOUT_SECONDS=30
```

The server no longer stores a single Neo4j connection in its environment. Clients provide connection details per session through REST or MCP and the server keeps them in memory for the life of that session.

`NEO4J_MEMORY_ALWAYS_STORE=true` keeps the interaction aligned with the paper by returning pointers for tool outputs instead of raw payloads.

The server issues an opaque session token when a client connects. For REST calls after that, send it in `X-Session-Token`.

## Startup guide

```bash
cd "/Users/mac1/Documents/Codex Projects/Neo4j-memory-mcp"

python3 -m venv .venv
source .venv/bin/activate
pip install -e .

cp .env.example .env
```

Edit `.env` if you want to override defaults for database name, read-only mode, fetch size, or query timeout:

```env
NEO4J_DEFAULT_DATABASE=neo4j
NEO4J_DEFAULT_READ_ONLY=true
NEO4J_FETCH_SIZE=1000
NEO4J_QUERY_TIMEOUT_SECONDS=30
```

Then start the server:

```bash
.venv/bin/uvicorn neo4j_memory_mcp.api.app:app --host 0.0.0.0 --port 8000
```

If you activate the virtual environment first, the equivalent command is:

```bash
source .venv/bin/activate
uvicorn neo4j_memory_mcp.api.app:app --host 0.0.0.0 --port 8000
```

You can also start it with the module entrypoint inside the virtual environment:

```bash
.venv/bin/python -m neo4j_memory_mcp.main
```

After startup, check:

- Health: `http://localhost:8000/api/health`
- Session connect: `POST http://localhost:8000/api/session/connect`
- Schema: `GET http://localhost:8000/api/schema`
- MCP transport: `http://localhost:8000/mcp-server/mcp/`

## Endpoints

Endpoints:

- REST API health: `GET /api/health`
- REST session connect: `POST /api/session/connect` returns `session_token`
- REST session status: `GET /api/session/status` with `X-Session-Token`
- REST session disconnect: `POST /api/session/disconnect` with `X-Session-Token`
- REST schema: `GET /api/schema` with `X-Session-Token`
- REST read query: `POST /api/query/read` with `X-Session-Token`
- REST write query: `POST /api/query/write` with `X-Session-Token`
- REST memory fetch: `GET /api/memory/{memory_path}` with `X-Session-Token`
- MCP transport: `/mcp-server/mcp/`

## How the paper maps to this code

1. Input inspection: `MemoryStore.resolve_if_pointer()` detects whether a tool argument is a memory path and resolves it before the underlying function runs, but only inside the current session namespace.
2. Original tool behavior: `Neo4jService` contains the plain schema and Cypher operations.
3. Session binding: `SessionManager` mints opaque session tokens and keeps Neo4j connection settings and drivers per token, without writing credentials to disk.
4. Post-processing and memory path return: `AppContext.mirrored_call()` stores results and returns pointer metadata instead of large raw payloads.
5. Final answer retrieval: `retrieve-final-answer-from-memory` and `GET /api/memory/{memory_path}` return the stored result when explicitly requested within the same session that created it.

## Notes

- The read-only Cypher guard is intentionally conservative and blocks common write, admin, schema, APOC mutation, and `PROFILE` statements.
- Neo4j passwords are only accepted during session configuration and are kept in process memory, not in the runtime memory store or API responses.
- Session tokens are server-generated rather than client-chosen, which avoids accidental collisions and makes token guessing materially harder.
- `get-schema` uses `apoc.meta.schema()`, matching the official Neo4j MCP server prerequisite that APOC is installed.
- For very large list results, `slice-memory-list` lets the client pull back a window without re-running the query.
- Memory is namespaced per session under the runtime-memory directory, so one session cannot resolve another session's pointers.
