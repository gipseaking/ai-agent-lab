# TODO — `ai-agent-lab`

## ✅ Done (Basic CLI Prototype)
- [x] ~~Set up PostgreSQL in Docker (Colima + `docker compose`)~~
- [x] ~~Configure database connection in IDE (VS Code / PostgreSQL extension)~~
- [x] ~~Enable the `pg_trgm` extension for fuzzy product search~~
- [x] ~~Switch `search_products` from `similarity`/`%%` to `word_similarity`/`<%%` with a local `word_similarity_threshold = 0.2`~~
- [x] ~~Define Pydantic tool schemas (`SearchProductsInput`) and handle Pydantic objects properly in the tool handler~~
- [x] ~~Switch the model to `gemini-3.5-flash-lite` (OpenAI-compatible API)~~
- [x] ~~Add error handling (`try/except openai.APIStatusError`) with full API response body logging~~
- [x] ~~Verify agent behavior on exact queries (`Nike`), typos (`najk`), Cyrillic (`найк`), and LLM-side noise filtering (`New Balance 574`)~~

---

## ✅ FastAPI + Async
- [x] ~~Switch the LLM client to async (`AsyncOpenAI`)~~
- [x] ~~Migrate PostgreSQL queries to async `psycopg` (`psycopg.AsyncConnection`)~~
- [x] ~~Convert tool functions and `run_agent` to `async`/`await`~~
- [x] ~~Create `main.py` with a FastAPI app and a `POST /chat` endpoint~~
- [x] ~~Define Pydantic request/response schemas (`ChatRequest`, `ChatResponse`) with Structured Output (reply text + matched products + called tools)~~
- [x] ~~Test endpoints via Swagger UI (`/docs`)~~
- [x] ~~Extract database/SQL logic into a separate `crm_client.py` (`CRMClient`) to simulate an external CRM API client (no raw SQL in `main.py` or `agent_gemini.py`)~~

---

## 🧩 Business Logic & New Tools
- [x] ~~Add category filtering (`category`) and verify how well the LLM populates it~~
- [x] ~~Add a `create_order` / reservation tool (with stock checks and decrements inside a transaction)~~
- [x] ~~Add conversation memory (message history keyed by `session_id`)~~

---

## 🐳 Infrastructure & Polish
- [x] ~~Write a `Dockerfile` for the FastAPI service~~
- [x] ~~Combine PostgreSQL and FastAPI into a single `docker-compose.yml`~~
- [x] ~~Read `DATABASE_URL` dynamically from environment variables in `init_db.py`~~
- [x] ~~Verify clean startup from scratch with a single command (`docker compose up -d`)~~
- [x] ~~Update `README.md` (stack, architecture, example queries)~~
- [x] ~~Move from manually defined JSON schemas (`tools = [...]`) to auto-generation via `model_json_schema()` and `inspect.getdoc()`~~

---

## 🚀 v2: Migration to PydanticAI or a Similar Framework (New Repository)
- [ ] Migrate the agent to **PydanticAI** (type hints + docstrings as a single source of truth with automatic argument validation)
- [ ] Extract CRM into a standalone microservice (FastAPI + Docker Compose) and switch `CRMClient` from direct SQL to `httpx.AsyncClient`
- [ ] Persist conversation history (`sessions` and `messages` tables) in PostgreSQL instead of in-memory `SESSIONS`
- [ ] Enable `fuzzystrmatch` + `levenshtein` for sharper SQL-level separation of short typos (`Nkie` vs `New Balance`)