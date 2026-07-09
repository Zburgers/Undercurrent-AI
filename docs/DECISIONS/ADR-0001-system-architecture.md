# ADR-0001: Canonical storage and service boundaries

## Status

Accepted

## Decision

Use Postgres as the system of record, Qdrant as a derived retrieval index, Redis/FastStream as event transport, and MinIO as binary object storage. The API owns canonical reads/writes while workers execute idempotent pipeline steps.

## Consequences

Every worker stage must verify and update relational job-step state. Duplicate events cannot create duplicate outputs or advance an already complete stage.
