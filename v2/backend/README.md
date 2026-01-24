# Daily AI Scholar v2.0 - Backend

Knowledge Operating System Backend powered by FastAPI.

## Development

```bash
# Install dependencies
uv sync

# Run migrations
uv run alembic upgrade head

# Start development server
uv run uvicorn app.main:app --reload --port 8000

# Run tests
uv run pytest
```
