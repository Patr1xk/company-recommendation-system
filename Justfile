set shell := ["bash", "-euo", "pipefail", "-c"]

default: setup

# Install the producer's dependencies.
setup:
    uv sync --locked

# Start Postgres (with pgvector) and RabbitMQ, and wait until both are healthy.
up:
    docker compose up -d --wait

# Enable pgvector and create the application's tables. Safe to rerun.
db-init:
    docker compose exec -T postgres psql -U postgres -d companies -v ON_ERROR_STOP=1 --single-transaction < db/schema.sql

# Stop everything and delete the volumes.
down:
    docker compose down -v

# Replay the registry feed onto the company-events queue.
publish:
    uv run python -m producer.publish
