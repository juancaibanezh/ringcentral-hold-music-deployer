# ADR 0001: Use SQLite for local configuration

## Status
Accepted

## Decision
Store sites, aliases, exact RingCentral extension IDs, and deployment history in SQLite.

## Consequences
The tool remains portable and requires no server. Credentials must remain outside SQLite.
