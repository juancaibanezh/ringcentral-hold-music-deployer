from pathlib import Path

from rc_media_deployer.domain.matching import match_audio_files, normalize_name
from rc_media_deployer.domain.models import SiteTarget


def test_normalize_name() -> None:
    assert normalize_name("A Pet's Choice & Care") == "a-pets-choice-and-care"


def test_exact_match() -> None:
    site = SiteTarget(1, "Smith Veterinary Hospital", "Smith Veterinary Hospital", (), ())
    matches, errors = match_audio_files(
        [Path("August-2026---Smith-Veterinary-Hospital.wav")], [site]
    )
    assert len(matches) == 1
    assert errors == []


def test_unmatched_is_blocked() -> None:
    site = SiteTarget(1, "Smith", "Smith", (), ())
    matches, errors = match_audio_files([Path("August-2026---Other.wav")], [site])
    assert matches == []
    assert errors == ["UNMATCHED: August-2026---Other.wav"]
