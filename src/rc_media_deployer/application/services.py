import csv
import re
import shutil
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from rc_media_deployer.domain.matching import match_audio_files
from rc_media_deployer.domain.models import AudioMatch
from rc_media_deployer.infrastructure.database import Database
from rc_media_deployer.infrastructure.ringcentral import RingCentralGateway
from rc_media_deployer.settings import Settings


def validate(settings: Settings, db: Database) -> tuple[list[AudioMatch], list[str]]:
    paths = sorted(path for path in settings.inbox.iterdir() if path.is_file())
    return match_audio_files(paths, db.list_sites())


def _period_folder(period: str) -> str:
    numeric = re.search(r"(20\d{2})[-_ ]?(0?[1-9]|1[0-2])", period)
    if numeric:
        return f"{numeric.group(1)}-{int(numeric.group(2)):02d}"

    months = {
        month.lower(): index
        for index, month in enumerate(
            (
                "January",
                "February",
                "March",
                "April",
                "May",
                "June",
                "July",
                "August",
                "September",
                "October",
                "November",
                "December",
            ),
            1,
        )
    }
    for name, number in months.items():
        if name in period.lower():
            year = re.search(r"20\d{2}", period)
            return f"{year.group(0) if year else 'unknown'}-{number:02d}"
    return period.replace(" ", "-")


def deploy(
    settings: Settings,
    db: Database,
    gateway: RingCentralGateway,
    *,
    dry_run: bool = False,
) -> tuple[int, int, list[str]]:
    matches, errors = validate(settings, db)
    if dry_run:
        return len(matches), sum(len(match.site.extensions) for match in matches), errors

    completed_sites = 0
    failed_extensions = 0
    for match in matches:
        deployment_id = db.begin_deployment(match.period)
        site_ok = bool(match.site.extensions)

        with ThreadPoolExecutor(max_workers=settings.max_workers) as pool:
            futures = {
                pool.submit(gateway.upload, extension.ringcentral_id, match.path): extension
                for extension in match.site.extensions
            }
            for future in as_completed(futures):
                extension = futures[future]
                try:
                    ok, http_status, attempts, error = future.result()
                except Exception as exc:  # defensive boundary around worker failures
                    ok, http_status, attempts, error = False, None, 0, str(exc)

                db.add_result(
                    deployment_id=deployment_id,
                    site_id=match.site.id,
                    extension_id=extension.ringcentral_id,
                    audio_name=match.path.name,
                    status="SUCCESS" if ok else "FAILED",
                    http_status=http_status,
                    attempts=attempts,
                    error=error,
                )
                if not ok:
                    site_ok = False
                    failed_extensions += 1

        db.finish_deployment(deployment_id, "SUCCESS" if site_ok else "PARTIAL_FAILURE")
        if site_ok:
            destination = settings.success / _period_folder(match.period)
            destination.mkdir(parents=True, exist_ok=True)
            shutil.move(str(match.path), destination / match.path.name)
            completed_sites += 1

    return completed_sites, failed_extensions, errors


def export_sites_csv(path: Path, db: Database) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "site",
                "audio_match_name",
                "aliases",
                "extension_number",
                "extension_name",
                "extension_type",
                "ringcentral_id",
            ]
        )
        for site in db.list_sites():
            for extension in site.extensions:
                writer.writerow(
                    [
                        site.name,
                        site.audio_match_name,
                        "|".join(site.aliases),
                        extension.number,
                        extension.name,
                        extension.extension_type,
                        extension.ringcentral_id,
                    ]
                )
