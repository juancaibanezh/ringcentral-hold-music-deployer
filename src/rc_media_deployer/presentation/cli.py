from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from rc_media_deployer.application.services import deploy, export_sites_csv, validate
from rc_media_deployer.infrastructure.database import Database
from rc_media_deployer.infrastructure.ringcentral import RingCentralGateway
from rc_media_deployer.settings import Settings

app = typer.Typer(help="Deploy location-specific hold music to RingCentral.")
sites_app = typer.Typer(help="Manage saved sites and extensions.")
app.add_typer(sites_app, name="sites")
console = Console()


def context() -> tuple[Settings, Database]:
    settings = Settings()
    settings.ensure_workspace()
    database = Database(settings.database_path)
    database.create()
    return settings, database


def require_credentials(settings: Settings) -> None:
    missing = [
        name
        for name, value in (
            ("RC_CLIENT_ID", settings.rc_client_id),
            ("RC_CLIENT_SECRET", settings.rc_client_secret),
            ("RC_JWT_PRIMARY", settings.rc_jwt_primary),
        )
        if not value
    ]
    if missing:
        raise typer.BadParameter(f"Missing credentials in .env: {', '.join(missing)}")


@app.command("init")
def initialize() -> None:
    """Create the local workspace and SQLite registry."""
    settings, database = context()
    database.create()
    console.print(f"Workspace ready: [bold]{settings.rc_media_home.resolve()}[/bold]")
    console.print(f"Database: {settings.database_path.resolve()}")


@sites_app.command("list")
def list_sites() -> None:
    """List configured sites and extension counts."""
    _, database = context()
    table = Table("Site", "Audio match", "Extensions", "Aliases")
    for site in database.list_sites():
        table.add_row(
            site.name,
            site.audio_match_name,
            str(len(site.extensions)),
            ", ".join(site.aliases),
        )
    console.print(table)


@sites_app.command("add")
def add_site() -> None:
    """Discover RingCentral extensions and save a site configuration."""
    settings, database = context()
    require_credentials(settings)
    gateway = RingCentralGateway(settings)
    query = typer.prompt("Search RingCentral extensions by name or number")
    extensions = [
        extension
        for extension in gateway.list_extensions()
        if query.lower() in f"{extension.number} {extension.name}".lower()
    ]
    if not extensions:
        console.print("[yellow]No matching extensions found.[/yellow]")
        raise typer.Exit(code=1)

    for index, extension in enumerate(extensions, 1):
        console.print(
            f"{index}. {extension.number} | {extension.extension_type} | {extension.name}"
        )

    choices = typer.prompt("Select entries (comma separated, such as 1,2,4)")
    selected = []
    for raw in choices.split(","):
        try:
            index = int(raw.strip()) - 1
        except ValueError as exc:
            raise typer.BadParameter(f"Invalid selection: {raw}") from exc
        if index < 0 or index >= len(extensions):
            raise typer.BadParameter(f"Invalid selection: {raw}")
        selected.append(extensions[index])

    name = typer.prompt("Site name")
    audio_name = typer.prompt("Audio match name", default=name)
    alias_text = typer.prompt("Optional aliases (comma separated)", default="")
    aliases = [alias.strip() for alias in alias_text.split(",") if alias.strip()]
    database.add_site(name, audio_name, aliases, selected)
    console.print(f"[green]Saved {name} with {len(selected)} extensions.[/green]")


@sites_app.command("sync")
def sync_sites() -> None:
    """Check whether saved extension IDs still exist in RingCentral."""
    settings, database = context()
    require_credentials(settings)
    current = {
        extension.ringcentral_id: extension
        for extension in RingCentralGateway(settings).list_extensions()
    }
    missing = []
    for site in database.list_sites():
        for extension in site.extensions:
            if extension.ringcentral_id not in current:
                missing.append(f"{site.name}: {extension.number} {extension.name}")

    if missing:
        console.print("[yellow]Saved extensions no longer returned by RingCentral:[/yellow]")
        for item in missing:
            console.print(f"- {item}")
    else:
        console.print("[green]All saved extension IDs are present.[/green]")


@app.command("validate")
def validate_command() -> None:
    """Validate filenames and site matches without changing RingCentral."""
    settings, database = context()
    matches, errors = validate(settings, database)
    console.print(f"Matched sites: {len(matches)}")
    for match in matches:
        console.print(
            f"[green]READY[/green] {match.path.name} -> {match.site.name} "
            f"({len(match.site.extensions)} extensions)"
        )
    for error in errors:
        console.print(f"[red]{error}[/red]")


@app.command("deploy")
def deploy_command(
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview without changing RingCentral."),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip the confirmation prompt."),
) -> None:
    """Deploy all valid audio files in the upload folder."""
    settings, database = context()
    if dry_run:
        sites, extensions, errors = deploy(
            settings,
            database,
            RingCentralGateway(settings),
            dry_run=True,
        )
        console.print(f"Plan: {sites} sites, {extensions} extensions")
        for error in errors:
            console.print(f"[red]{error}[/red]")
        return

    require_credentials(settings)
    if not yes and not typer.confirm("Deploy all valid audio files now?"):
        raise typer.Abort()

    completed, failed, errors = deploy(
        settings,
        database,
        RingCentralGateway(settings),
    )
    console.print(f"Completed sites: {completed}; failed extensions: {failed}")
    for error in errors:
        console.print(f"[red]{error}[/red]")


@app.command("history")
def history() -> None:
    """Show recent deployment runs."""
    _, database = context()
    table = Table("ID", "Period", "Status", "Started", "Completed")
    for row in database.history():
        table.add_row(
            str(row.id),
            row.period,
            row.status,
            str(row.started_at),
            str(row.completed_at or ""),
        )
    console.print(table)


@app.command("export-sites")
def export_sites(path: Path = Path("sites.csv")) -> None:
    """Export the saved site registry to CSV."""
    _, database = context()
    export_sites_csv(path, database)
    console.print(f"Exported {path}")


if __name__ == "__main__":
    app()
