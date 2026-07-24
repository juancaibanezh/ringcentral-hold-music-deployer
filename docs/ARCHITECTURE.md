# Architecture

The repository is a modular monolith with four boundaries:

- **Domain**: matching and deployment state.
- **Application**: validation and deployment orchestration.
- **Infrastructure**: RingCentral HTTP API, SQLite repositories, filesystem archive.
- **Presentation**: Typer CLI.

SQLite is the local system of record for configured sites, exact extension IDs, aliases, deployments, and extension results. RingCentral credentials are deliberately excluded from the database.
