import json
from dataclasses import asdict
from typing import Iterable

import requests

from .db import Note


def upload_webdav(
    url: str,
    username: str,
    password: str,
    remote_file: str,
    notes: Iterable[Note],
) -> None:
    base = url.rstrip("/")
    remote = remote_file.strip("/")
    target = f"{base}/{remote}"
    payload = {"notes": [asdict(n) for n in notes]}
    response = requests.put(
        target,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        auth=(username, password),
        headers={"Content-Type": "application/json"},
        timeout=15,
    )
    response.raise_for_status()


def check_update(version_url: str, current_version: str) -> str:
    try:
        response = requests.get(version_url, timeout=8)
        response.raise_for_status()
        remote_version = response.text.strip()
        if remote_version and remote_version != current_version:
            return remote_version
    except Exception:
        return ""
    return ""
