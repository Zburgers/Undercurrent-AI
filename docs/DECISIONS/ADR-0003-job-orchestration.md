# ADR-0003: Database-backed idempotent worker orchestration

## Status

Accepted

## Decision

FastStream events trigger workers but do not represent job truth. Each stage checks its database state before work, persists a terminal state, and safely ignores duplicate delivery.

## Consequences

Individual non-core failures can yield `partial_ready` rather than losing transcript, comments, or visual results that did succeed.
