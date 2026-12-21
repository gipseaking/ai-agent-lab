# AI Agent Lab API

> **Build. Break. Understand.**

An asynchronous AI store assistant powered by **FastAPI**, **Gemini API**, and **PostgreSQL**, fully containerized with **Docker Compose**.

The agent supports multi-turn conversations scoped by `session_id`, queries product inventory from PostgreSQL, and handles customer order requests through a clean REST API.

## Tech Stack

- **Backend:** Python 3.12, FastAPI, Uvicorn, Pydantic
- **AI Agent:** Gemini API (async execution)
- **Database:** PostgreSQL 16 (Alpine) with `pg_trgm` extension, `psycopg`
- **Infrastructure:** Docker, Docker Compose

## Project Structure

```text
.
├── agent_gemini.py      # Async AI agent logic and session management
├── init_db.py           # Database schema initialization and seed data
├── main.py              # FastAPI app and HTTP endpoints
├── requirements.txt     # Python dependencies
├── Dockerfile           # Container image definition for the API service
├── docker-compose.yml   # Multi-container orchestration (API + PostgreSQL)
├── .dockerignore        # Files excluded from the Docker build context
├── .env.example         # Environment variables template (optional)
└── README.md
```

## Prerequisites

- [Docker](https://www.docker.com/) & Docker Compose installed
- A valid Gemini API key

## Quick Start

### 1. Configure Environment Variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key_here
POSTGRES_USER=agent
POSTGRES_PASSWORD=agent_password
POSTGRES_DB=store_db
DATABASE_URL=postgresql://agent:agent_password@localhost:5432/store_db
```

> **Note:** Inside the Docker Compose network, `DATABASE_URL` is automatically overridden to use the `db` service host instead of `localhost`.

### 2. Build and Start the Containers

```bash
docker compose up --build -d
```

Check container status and logs:

```bash
docker compose ps
docker compose logs -f api
```

### 3. Initialize the Database

Run the initialization script inside the running API container (one-time setup):

```bash
docker compose exec api python init_db.py
```

This creates the `products` table, enables the `pg_trgm` extension, and seeds the sample catalog.

## API Usage

Once running, interactive Swagger documentation is available at:
- **Swagger UI:** `http://localhost:8000/docs`

### Health Check

```bash
curl http://localhost:8000/health
```

Response:
```json
{
  "status": "ok"
}
```

### Chat Endpoint (`POST /chat`)

Send a message with a unique `session_id` to maintain conversation context across requests.

**Request 1:**
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "What Nike hoodies do you have?",
    "session_id": "session-1"
  }'
```

**Request 2 (follow-up in the same session):**
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Reserve 2 of them for Roma",
    "session_id": "session-1"
  }'
```

## Stopping the Services

```bash
docker compose down
```

To also remove the persisted PostgreSQL volume (`pg_data`):

```bash
docker compose down -v
```