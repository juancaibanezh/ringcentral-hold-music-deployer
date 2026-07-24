from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ExtensionTarget:
    ringcentral_id: str
    number: str
    name: str
    extension_type: str


@dataclass(frozen=True)
class SiteTarget:
    id: int
    name: str
    audio_match_name: str
    aliases: tuple[str, ...]
    extensions: tuple[ExtensionTarget, ...]


@dataclass(frozen=True)
class AudioMatch:
    site: SiteTarget
    path: Path
    period: str
