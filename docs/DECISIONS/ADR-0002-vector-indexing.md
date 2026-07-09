# ADR-0002: One Qdrant collection with named vectors

## Status

Accepted

## Decision

Use one `video_nodes` collection with payload filtering by `video_id` and `node_type`, and named vectors for text dense/sparse, image-text, visual, and dedupe representations.

## Consequences

Vector dimensions are discovered by the model registry at startup. Qdrant data is rebuildable from Postgres and object storage.
