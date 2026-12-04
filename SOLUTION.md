# Running the Solution

Company recommendations using RabbitMQ, PostgreSQL/pgvector, a CPU embedding
model, and FastAPI. Includes a simple browser demo.

## Setup

Requirements: Docker running, uv, and just with Bash available. uv manages Python
3.14 and dependencies. Run commands from the repository root.

The app defaults to database port **5433**. Before starting Docker, set
`POSTGRES_PORT=5433` in your terminal (`$env:POSTGRES_PORT="5433"` in PowerShell,
or `export POSTGRES_PORT=5433` in Bash).

```text
just setup
just up
just db-init
just publish
uv run python -m consumer.consume
```

The first consumer run downloads the model. It runs on CPU; no GPU or paid API is
needed. When RabbitMQ Ready and Unacked reach zero, ingestion is complete. The
consumer keeps listening; Ctrl+C stops it.

Docker runs the database and broker. The consumer and API run locally.

## Open the demo

In another terminal, run:

```text
uv run uvicorn api.main:app --reload
```

- Demo: http://127.0.0.1:8000/
- API docs: http://127.0.0.1:8000/docs
- RabbitMQ dashboard: http://localhost:15672 ? login `guest` / `guest`.

Enter a registration number and choose 1?20 results. Click **Find similar** on a
card to explore that company. No separate frontend setup is needed.

Try `SYN-001777` for embedding matches, `SYN-001869` for industry fallback,
`SYN-000048` for insufficient information, or `SYN-999999` for not found.

Example API request:

```text
GET /companies/SYN-001777/similar?limit=5
```

Results include company details, status, method, and similarity. Only active
candidates are recommended. Industry matches have a null similarity score.
Unknown companies return 404; invalid limits return 422.

## Configuration

`config.py` reads these optional environment variables:

| Variable | Default |
| --- | --- |
| `DATABASE_URL` | `postgresql://postgres:postgres@127.0.0.1:5433/companies` |
| `RABBITMQ_URL` | `amqp://guest:guest@localhost:5672/` |

Keep application URLs consistent with Docker's exposed ports. Restart processes
after changes. `.env` files are not loaded automatically.

## Tests

After ingesting the feed, run:

```text
uv run python -m pytest tests -q
```

Last verified result: **11 passed**. API tests read the seeded database; consumer
tests use fake messages and roll back test writes. Uvicorn is not required.
Consumer test imports load the model. Validation-only tests do not need Docker:

```text
uv run python -m pytest tests/test_validation.py -q
```

## Stop or replay

Use Ctrl+C to stop Python processes and `docker compose stop` to stop containers.
Publishing again is safe: processed message IDs are skipped, including rejected
ones. Policy changes therefore need deliberate reprocessing.

`just down` deletes the containers and data. To rebuild from scratch, stop the
consumer, run `just down`, then repeat setup from `just up`. The supplied Compose
file has no explicit persistent named volumes.

See [DESIGN.md](DESIGN.md) for decisions and limitations. 
