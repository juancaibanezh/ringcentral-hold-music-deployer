from rc_media_deployer.application.services import _period_folder


def test_period_folder_from_named_month() -> None:
    assert _period_folder("August-2026") == "2026-08"


def test_period_folder_from_numeric_period() -> None:
    assert _period_folder("2026-08") == "2026-08"
