"""Eget material: kanaler som användaren själv äger och har listat.

Listan ligger i en textfil, en kanal per rad. Raden kan vara ett kanal-id
(UC...), ett handtag (@namn) eller en kanal-URL. Rader som börjar med # ignoreras.
Standardsökväg: ~/.config/nedis/egna_kanaler.txt (kan ändras med NEDIS_EGNA).
"""

from __future__ import annotations

import os
from pathlib import Path


def standard_sokvag() -> Path:
    if os.environ.get("NEDIS_EGNA"):
        return Path(os.environ["NEDIS_EGNA"]).expanduser()
    bas = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(bas) / "nedis" / "egna_kanaler.txt"


def _normalisera(varde: str) -> str:
    v = varde.strip().lower().rstrip("/")
    for prefix in ("https://", "http://", "www.", "m."):
        if v.startswith(prefix):
            v = v[len(prefix):]
    for prefix in ("youtube.com/channel/", "youtube.com/"):
        if v.startswith(prefix):
            v = v[len(prefix):]
    return v


def las_egna_kanaler(sokvag: Path | None = None) -> set[str]:
    sokvag = sokvag or standard_sokvag()
    if not sokvag.exists():
        return set()
    rader = sokvag.read_text(encoding="utf-8").splitlines()
    return {_normalisera(r) for r in rader if r.strip() and not r.strip().startswith("#")}


def ar_eget(info: dict, egna: set[str]) -> bool:
    """Sant om videons kanal finns i användarens lista över egna kanaler."""
    if not egna:
        return False
    kandidater = [
        info.get("channel_id"),
        info.get("uploader_id"),
        info.get("channel_url"),
        info.get("uploader_url"),
    ]
    return any(k and _normalisera(str(k)) in egna for k in kandidater)
