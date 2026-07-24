# ADR 0002: Require exact or approved-alias audio matching

## Status
Accepted

## Decision
Normalize punctuation and casing, but never use fuzzy matching for automatic deployment.

## Consequences
Some files require manual alias configuration, but the system avoids deploying customer audio to the wrong location.
