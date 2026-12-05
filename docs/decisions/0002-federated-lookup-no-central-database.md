# 0002: Look up records at the source; keep no national database

**Status:** accepted

## Context

The proposal states that EMS-Link does not replace electronic health records or create a national database.

## Decision

Records are fetched from each participating provider at the moment of need, with a deadline. Only emergency fields are kept, as a snapshot attached to the case, for the handover and review. Raw records are never stored.

## Consequences

- If a provider is down, EMS-Link says so clearly instead of showing cached data as current.
- Each case holds a minimal snapshot, which supports audit and post-event review.
- A real deployment needs a retention period for these snapshots, agreed with the providers.
