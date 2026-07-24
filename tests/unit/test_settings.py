from pathlib import Path

from rc_media_deployer.settings import Settings


def test_workspace_paths_are_derived_from_home(tmp_path: Path) -> None:
    settings = Settings(rc_media_home=tmp_path)
    assert settings.inbox == tmp_path / "to-be-uploaded"
    assert settings.success == tmp_path / "success"
    assert settings.database_path == tmp_path / "data" / "rc-media.sqlite3"
