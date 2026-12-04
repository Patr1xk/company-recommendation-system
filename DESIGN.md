# Design

## Architecture

```text
Producer -> RabbitMQ -> Consumer -> PostgreSQL + pgvector
                                           ^
Browser demo -> FastAPI recommendation API -+
```

The consumer subscribes to the durable `company-events` queue with no extra
arguments. Prefetch is one; messages are processed sequentially using one reused
database connection and one transaction per message. The API opens a connection
per request. Connection URLs are configurable in `config.py`.

The optional frontend is plain HTML/CSS/JavaScript served by FastAPI at `/`.
It calls the existing API, displays cards and loading/error/empty states, and lets
a recommended company become the next source. No frontend build or extra server
is needed. Database text is rendered with `textContent`.

## Data handling

- **Validation:** Pydantic checks event structure. Registration numbers are trimmed
  and uppercased. Upserts require a data object; descriptive fields may be null.
- **Timestamps:** explicit offsets are preserved. Missing timezones are assumed to
  be UTC+08:00 for this Malaysian feed. Missing/invalid timestamps are rejected.
- **Duplicates:** `processed_messages` records AMQP IDs supplied by the producer,
  which hashes each exact feed line. The ID and company/rejection write share a
  transaction. Duplicates skip processing; acknowledgement happens after commit.
- **Ordering:** only a newer source timestamp updates an existing row. Older or
  equal events are handled without overwriting it; equal-time conflicts keep the
  first accepted state.
- **Rejected events:** original bytes and errors are stored in `rejected_messages`
  before acknowledgement. Database/processing failures attempt to requeue and
  stop the consumer; automatic database recovery is not implemented.
- **Struck off:** preserve company details and embeddings, updating status and
  timestamp. Unknown companies get a minimal record. An ordinary upsert does not
  imply reinstatement because the feed defines no reactivation rule.

## Embeddings and recommendations

`BAAI/bge-small-en-v1.5` was chosen from the assessment's suggestions. It runs on
CPU through sentence-transformers, is loaded once, and produces 384-dimensional
vectors of `natureOfBusiness`. No paid API is used. Output normalization is
explicit; the current model also includes a normalization layer.

Exact cosine search runs inside PostgreSQL using pgvector's `<=>` operator.
Results sort by distance, then registration number to break ties. Similarity is
`1 - distance`. No approximate index is needed for this initial 2,000-company dataset.

| Source information | Recommendation behavior |
| --- | --- |
| Has embedding | Active candidates with embeddings, ranked by cosine distance |
| No embedding, has industry | Active same-industry candidates, ignoring case/spaces, ordered by registration |
| Neither | Empty list with an insufficient-information reason |

The source itself is excluded. Results include registration, name, industry, state,
status, method, and similarity. Industry fallback has `similarity: null`; it is
not a vector score. The limit defaults to five and accepts 1-20. Unknown companies
return 404; invalid parameters return 422. Database outages currently return a
server error without a custom outage response.

**Status assumption:** struck-off means inactive for lead generation, so these
companies remain stored but are excluded as candidates. A struck-off source can
still request active recommendations. This trades off the brief's broad visibility
expectation and should be confirmed with the portal team.

## Verification

**11 tests passed:** five validation tests, four API/database tests, and two
consumer/database tests covering duplicate delivery and stale updates. Consumer
tests mock RabbitMQ and inference and roll back temporary writes. They do not
simulate real broker redelivery or a crash between durable commit and ack.

Manual ingestion checks found 2,000 companies: 1,992 active and eight struck-off.
All eight retained names and embeddings. An embedding coverage check found 1,961
vectors and 39 missing vectors. Counts alone do not prove every latest field was
applied. The demo's HTTP response and JavaScript syntax were checked, and the
candidate confirmed it works in the browser; no automated browser tests exist.

## Limitations

- Companies without embeddings cannot appear in vector results. Sources with no
  embedding or industry receive no recommendations.
- Incomplete upserts can replace existing fields with null. Older details cannot
  fill a newer struck-off placeholder.
- Embeddings are recomputed for repeated descriptions and stale events.
- Automatic database recovery and rejected-event replay are not implemented.
- Malay text quality and conflicting industry labels need further evaluation.
- More failure-case tests, monitoring, and persistent storage are future work.

## Handling 10x volume

Measure ingestion throughput, backlog age, model memory, query latency, and relevance
at approximately 20,000 companies first. Cache repeated descriptions, reuse unchanged
vectors, and batch inference. Move blocking work off the event loop; add bounded
workers with separate connections while preserving deduplication and ordering guards.

Measure exact search before evaluating an HNSW cosine index and its recall tradeoff.
Add API connection pooling, retry/backoff, and metrics for queue age, rejections,
missing embeddings, inference time, and endpoint errors/latency. Track model versions
and backfill consistently when changing models.

## AI disclosure

ChatGPT/Codex for explanations, code and test examples, code review,
documentation, and implementation of the demo frontend. I reviewed the resulting
code and tested the solution.
