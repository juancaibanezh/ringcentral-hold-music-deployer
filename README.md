# RingCentral Hold Music Deployer

A production-oriented Python CLI for safely deploying location-specific hold music to RingCentral users and call queues.

The tool replaces hard-coded customer lists with a reusable SQLite registry. Each customer configures sites and exact RingCentral extension IDs once, then reuses that configuration every month.

## Why it exists

Multi-location RingCentral accounts can require the same location-specific audio to be uploaded across many users and departments. Manual deployment is repetitive and error-prone. This project provides exact file matching, persistent site configuration, controlled parallel uploads, retry handling, audit history, and safe monthly archiving.

## Monthly workflow

1. Place audio in `workspace/to-be-uploaded/`.
2. Name each file `Month-Year---Site-Name.wav`.
3. Run `rc-hold-music validate`.
4. Preview with `rc-hold-music deploy --dry-run`.
5. Run `rc-hold-music deploy`.
6. Fully successful audio moves to `workspace/success/YYYY-MM/`.
7. Partial failures remain in the upload folder for investigation.

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
cp .env.example .env
rc-hold-music init
```

Add RingCentral credentials to `.env`:

```env
RC_SERVER_URL=https://platform.ringcentral.com
RC_CLIENT_ID=
RC_CLIENT_SECRET=
RC_JWT_PRIMARY=
RC_JWT_FAILOVER=
RC_MEDIA_HOME=./workspace
MAX_WORKERS=5
SITE_COOLDOWN_SECONDS=10
```

Credentials are read from environment variables and are never stored in SQLite.

## Configure sites once

```bash
rc-hold-music sites add
```

The command searches the RingCentral account, displays matching users and departments, and saves the exact selected extension IDs.

```bash
rc-hold-music sites list
rc-hold-music sites sync
rc-hold-music export-sites
```

## Validate and deploy

```bash
rc-hold-music validate
rc-hold-music deploy --dry-run
rc-hold-music deploy
rc-hold-music history
```

The legacy `rc-media` command is also provided as an alias.

## Safety guarantees

- Exact normalized site-name matches or explicit aliases only.
- No fuzzy matching and no silent guessing.
- Ambiguous files are blocked.
- A file moves to `success/YYYY-MM/` only when every configured extension succeeds.
- Failed or incomplete sites remain in `to-be-uploaded/`.
- RingCentral credentials are excluded from SQLite and Git.
- Every extension result is recorded in the local database.

## Development

```bash
ruff format --check .
ruff check .
mypy src
pytest
```

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [SQLite registry ADR](docs/adr/0001-use-sqlite-site-registry.md)
- [Exact matching ADR](docs/adr/0002-exact-matching-only.md)
- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)

## License

MIT
