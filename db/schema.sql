-- PostgreSQL stores both ordinary company fields and their embedding vectors.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS companies (
    registration_number TEXT PRIMARY KEY,
    company_name TEXT,
    nature_of_business TEXT,
    state TEXT,
    industry TEXT,
    status TEXT NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'struck_off')),
    -- The source's timestamp, used to prevent stale updates overwriting new ones.
    source_updated_at TIMESTAMPTZ,
    -- The time our service stored this row, separate from the source timestamp.
    stored_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    -- 384 matches the README's suggested BAAI/bge-small-en-v1.5 model.
    -- Nullable so a company can exist even without an embeddable description.
    embedding VECTOR(384),
    CHECK (length(trim(registration_number)) > 0)
);

-- Insert this ID in the same transaction as the company write or rejection.
-- A primary key prevents the same AMQP message_id being processed twice.
CREATE TABLE IF NOT EXISTS processed_messages (
    message_id TEXT PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- BYTEA preserves the original bytes, even when the body isn't valid JSON/UTF-8.
CREATE TABLE IF NOT EXISTS rejected_messages (
    message_id TEXT PRIMARY KEY REFERENCES processed_messages(message_id),
    raw_body BYTEA NOT NULL,
    reason TEXT NOT NULL,
    rejected_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Start with exact vector search for this small dataset. No approximate index
-- is required; index selection and scaling can be discussed in DESIGN.md.
