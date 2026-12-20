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

## 🔜 Next Stage: FastAPI + Async
- [ ] Switch the LLM client to async (`AsyncOpenAI`)
- [ ] Migrate PostgreSQL queries to async `psycopg` (`psycopg.AsyncConnection`)
- [ ] Convert tool functions and `run_agent` to `async`/`await`
- [ ] Create `main.py` with a FastAPI app and a `POST /chat` endpoint
- [ ] Define Pydantic request/response schemas (`ChatRequest`, `ChatResponse`) with Structured Output (reply text + matched products + called tools)
- [ ] Test endpoints via Swagger UI (`/docs`)

---

## 🧩 Business Logic & New Tools
- [ ] Add category filtering (`category`) and verify how well the LLM populates it
- [ ] Add a `create_order` / reservation tool (with stock checks and decrements inside a transaction)
- [ ] Add conversation memory (message history keyed by `session_id`)
- [ ] *(Optional)* Enable `fuzzystrmatch` + `levenshtein` for sharper SQL-level separation of short typos (`Nkie` vs `New Balance`)

---

## 🐳 Infrastructure & Polish
- [ ] Write a `Dockerfile` for the FastAPI service
- [ ] Combine PostgreSQL and FastAPI into a single `docker-compose.yml`
- [ ] Verify clean startup from scratch with a single command (`docker compose up -d`)
- [ ] Update `README.md` (stack, architecture, example queries)
- [ ] Move from manually defined JSON schemas (`tools = [...]`) to auto-generation: at minimum via `SearchProductsInput.model_json_schema()`, ideally migrating the agent to **PydanticAI** (type hints + docstrings as a single source of truth with automatic argument validation) — *end of v1*

## v2: Migration to PydanticAI or a Similar Framework (New Repository)