# ROADMAP — Production Engineering & Future Evolution

This file outlines the development strategy after completing the foundational stage (`v1` in `ai-agent-lab`, built with a manual loop and `model_json_schema()`).

## Architectural Strategy
* **v1 (`ai-agent-lab`):** Reference "under-the-hood" learning project (`OpenAI` client + `psycopg` + `pg_trgm` + manual `while` loop + FastAPI). Kept simple, explicit, and transparent.
* **v2 (separate repository):** Migration to a framework (**PydanticAI**) — automatic schema generation from type hints and docstrings, built-in retries, dependency injection, `Structured Output`, and seamless model swapping.

---

## 1. Business Logic & Guardrails
* [ ] Inventory checks and database transactions in `create_order` (rollback if requested quantity exceeds available stock)
* [ ] Idempotency (prevent duplicate order charges on network retries/failures)
* [ ] Prompt injection protection (prevent hallucinated discounts and bypassing store rules)
* [ ] Human-in-the-loop (escalation flow to hand off complex or disputed conversations to a human agent)

## 2. Data Architecture & Search
* [ ] Caching for frequent queries (e.g., via Redis)
* [ ] Hybrid search: combining fuzzy text search (`pg_trgm` / `fuzzystrmatch`) with vector search (RAG) for semantic queries (*"something warm for running in the rain"*)
* [ ] Task queues and external service integrations (payments, shipping, Telegram bot)

## 3. Cost, Latency & Observability
* [ ] Model routing (send simple queries to a fast/cheap model, complex ones to a more capable model)
* [ ] Conversation history compression to prevent context window bloat
* [ ] Word-by-word response streaming
* [ ] Tracing / step-by-step agent logging and token usage tracking

## 4. Automated Testing (3 Layers)

### Layer 1: Unit Tests (`pytest`, no LLM)
* [ ] Pydantic schema validation tests (`SearchProductsInput`) for valid and malformed inputs
* [ ] Direct `search_products()` tests against a test database (`Nike`, typo `Nkie` via `pg_trgm`, non-existent SKU)
* [ ] Transaction tests (`create_order` never drives `stock` below zero)

### Layer 2: Integration Tests with Mocked LLM
* [ ] Replace LLM responses with predefined JSON (`tool_call`) to test the `run_agent` loop and FastAPI endpoints
* [ ] API error handling tests (`APIStatusError`) — ensure the server returns a graceful response instead of crashing
* [ ] *(In v2 with PydanticAI)* Use the built-in `TestModel`

### Layer 3: Evals (Testing Real LLM Behavior)
* [ ] Build a "golden" dataset of 20–50 test scenarios (direct queries, slang, typos, Cyrillic input, category filtering, adversarial/jailbreak attempts)
* [ ] **Deterministic Checks (Code-based):**
  * Was the right tool called with the expected arguments (e.g., `category="shoes"`)?
  * Does the response include the expected SKUs (`A-100`, `E-501`) and exclude irrelevant noise (`C-310`)?
  * Loop iteration limits and response latency bounds
* [ ] **LLM-as-a-Judge:** run responses through a separate evaluator model using a rubric (no hallucinated prices/discounts, politeness, accuracy)