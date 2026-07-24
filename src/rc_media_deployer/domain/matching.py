import re
from pathlib import Path

from rc_media_deployer.domain.models import AudioMatch, SiteTarget

SUPPORTED_EXTENSIONS = {".wav", ".mp3", ".m4a"}


def normalize_name(value: str) -> str:
    value = value.lower().replace("&", "and").replace("'", "")
    value = re.sub(r"[()]", " ", value)
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", value)).strip("-")


def parse_audio(path: Path) -> tuple[str, str] | None:
    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        return None
    parts = path.stem.split("---", 1)
    if len(parts) != 2 or not all(parts):
        return None
    return parts[0], normalize_name(parts[1])


def match_audio_files(
    paths: list[Path], sites: list[SiteTarget]
) -> tuple[list[AudioMatch], list[str]]:
    matches: list[AudioMatch] = []
    errors: list[str] = []
    used_sites: set[int] = set()
    for path in paths:
        parsed = parse_audio(path)
        if parsed is None:
            errors.append(f"INVALID_FILENAME: {path.name}")
            continue
        period, slug = parsed
        candidates = [
            site
            for site in sites
            if slug
            in {normalize_name(site.audio_match_name), *(normalize_name(a) for a in site.aliases)}
        ]
        if len(candidates) != 1:
            label = "UNMATCHED" if not candidates else "AMBIGUOUS"
            errors.append(f"{label}: {path.name}")
            continue
        site = candidates[0]
        if site.id in used_sites:
            errors.append(f"DUPLICATE_SITE_AUDIO: {path.name}")
            continue
        used_sites.add(site.id)
        matches.append(AudioMatch(site=site, path=path, period=period))
    return matches, errors
