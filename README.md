# Sample Items API (`sw-factory-sample-app-items-py`)

A tiny in-memory FastAPI service and pure-Python service module (`items/service.py`) designed as a Python target repository for the [Software Factory ADK + Antigravity workshop](https://github.com/geshan/software-factory-agy-adk). No external database is required.

## Prerequisites

- [`uv`](https://docs.astral.sh/uv/) (with Python `>=3.11`)

## Setup

```bash
uv sync
```

## Run the API Server

Start the FastAPI server with `uvicorn` (port `8080` avoids colliding with `adk web` on port `8000`):

```bash
uv run uvicorn items.main:app --reload --port 8080
```

In Google Cloud Shell, use **Web Preview -> Change port -> 8080** to view the app or interactive docs.

- Health check: `http://localhost:8080/health`
- Interactive Swagger UI: `http://localhost:8080/docs`

## Try the Endpoints

The app starts pre-loaded with 5 sample items (IDs `1` through `5`, covering `todo`, `in_progress`, and `done`), so `GET /items` returns data immediately.

```bash
# 1. Health check
curl http://localhost:8080/health

# 2. List all items (or filter by status: todo, in_progress, done)
curl http://localhost:8080/items
curl "http://localhost:8080/items?status=todo"

# 3. Create an item
curl -X POST http://localhost:8080/items \
  -H "Content-Type: application/json" \
  -d '{"title": "Write demo tests", "description": "Cover edge cases", "status": "todo"}'

# 4. Update an item
curl -X PATCH http://localhost:8080/items/1 \
  -H "Content-Type: application/json" \
  -d '{"status": "in_progress"}'

# 5. Delete an item
curl -i -X DELETE http://localhost:8080/items/1
```

### Delete Item Endpoint

`DELETE /items/{item_id}` removes an existing item by its integer `item_id` (also documented in Swagger UI at `/docs`):

- `204 No Content`: Item deleted successfully (empty response body).
- `404 Not Found`: No item exists with the given `item_id` (returns `{"detail": "Item <item_id> not found"}`).
- `422 Unprocessable Content`: `item_id` is not a valid integer.

## Run Tests

```bash
uv run pytest -v
```
