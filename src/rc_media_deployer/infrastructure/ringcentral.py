import mimetypes
import threading
import time
from pathlib import Path

import requests

from rc_media_deployer.domain.models import ExtensionTarget
from rc_media_deployer.settings import Settings

QueryParams = dict[str, str | int | list[str]]


class RingCentralGateway:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._lock = threading.Lock()
        self._tokens: dict[str, str | None] = {"PRIMARY": None, "FAILOVER": None}

    def _jwt(self, profile: str) -> str:
        value = (
            self.settings.rc_jwt_primary if profile == "PRIMARY" else self.settings.rc_jwt_failover
        )
        if not value:
            raise RuntimeError(f"JWT not configured for {profile}")
        return value

    def _token(self, profile: str) -> str:
        with self._lock:
            cached = self._tokens[profile]
            if cached:
                return cached
            response = requests.post(
                f"{self.settings.rc_server_url.rstrip('/')}/restapi/oauth/token",
                auth=(self.settings.rc_client_id, self.settings.rc_client_secret),
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                data={
                    "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                    "assertion": self._jwt(profile),
                },
                timeout=60,
            )
            response.raise_for_status()
            token = str(response.json()["access_token"])
            self._tokens[profile] = token
            return token

    def list_extensions(self) -> list[ExtensionTarget]:
        token = self._token("PRIMARY")
        url = f"{self.settings.rc_server_url.rstrip('/')}/restapi/v1.0/account/~/extension"
        params: QueryParams | None = {
            "perPage": 1000,
            "type": ["User", "Department"],
        }
        result: list[ExtensionTarget] = []

        while True:
            response = requests.get(
                url,
                headers={"Authorization": f"Bearer {token}"},
                params=params,
                timeout=60,
            )
            response.raise_for_status()
            payload = response.json()
            for row in payload.get("records", []):
                result.append(
                    ExtensionTarget(
                        ringcentral_id=str(row.get("id", "")),
                        number=str(row.get("extensionNumber", "")),
                        name=str(row.get("name", "")),
                        extension_type=str(row.get("type", "")),
                    )
                )
            next_page = payload.get("navigation", {}).get("nextPage", {}).get("uri")
            if not next_page:
                break
            url = str(next_page)
            params = None
        return result

    def upload(
        self,
        extension_id: str,
        audio: Path,
        max_attempts: int = 4,
    ) -> tuple[bool, int | None, int, str | None]:
        profiles = ["PRIMARY"] + (["FAILOVER"] if self.settings.rc_jwt_failover else [])
        last_error: str | None = None
        last_status: int | None = None

        for attempt in range(1, max_attempts + 1):
            profile = profiles[(attempt - 1) % len(profiles)]
            try:
                token = self._token(profile)
                content_type = mimetypes.guess_type(audio.name)[0] or "audio/wav"
                with audio.open("rb") as handle:
                    response = requests.post(
                        f"{self.settings.rc_server_url.rstrip('/')}"
                        f"/restapi/v1.0/account/~/extension/{extension_id}/greeting",
                        headers={"Authorization": f"Bearer {token}"},
                        params={"apply": "true"},
                        data={"type": "HoldMusic"},
                        files={"binary": (audio.name, handle, content_type)},
                        timeout=180,
                    )
                last_status = response.status_code
                if response.ok:
                    return True, response.status_code, attempt, None
                if response.status_code == 401:
                    with self._lock:
                        self._tokens[profile] = None
                elif response.status_code == 429:
                    time.sleep(int(response.headers.get("Retry-After", "60")))
                elif response.status_code >= 500:
                    time.sleep(min(2**attempt, 20))
                else:
                    return False, response.status_code, attempt, response.text[:500]
                last_error = response.text[:500]
            except requests.RequestException as exc:
                last_error = str(exc)
                time.sleep(min(2**attempt, 20))

        return False, last_status, max_attempts, last_error
