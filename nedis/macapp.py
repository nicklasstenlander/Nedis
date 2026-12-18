"""Skapar Nedis.app för macOS: en app att dubbelklicka på som startar `nedis gui`.

Appen är ett vanligt programpaket (.app) vars program är ett litet skalskript.
Skriptet startar gränssnittet med samma Python som appen skapades med, så att
yt-dlp och allt annat i den miljön (t.ex. ~/Nedis/.venv) följer med. Servern
körs i bakgrunden, syns inte i Dock och stängs med knappen "Avsluta Nedis".
"""

from __future__ import annotations

import os
import plistlib
import shlex
import shutil
import sys
from importlib import resources
from pathlib import Path

from . import __version__ as VERSION

APPNAMN = "Nedis.app"
LOGGFIL = "~/Library/Logs/Nedis.log"

STARTSKRIPT = """#!/bin/sh
# Skapat av `nedis skapa-app`. Startar Nedis gränssnitt i webbläsaren.
# Program som startas från Finder får inte terminalens PATH, så lägg till
# Homebrew (där ffmpeg brukar ligga).
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
PYTHON={python}
LOGG="$HOME/Library/Logs/Nedis.log"
mkdir -p "$HOME/Library/Logs"
if [ ! -x "$PYTHON" ]; then
  /usr/bin/osascript -e 'display alert "Nedis hittar inte Python" message "Python-miljön som appen skapades med finns inte längre:\\n'"$PYTHON"'\\n\\nKör `nedis skapa-app` igen i terminalen." as critical'
  exit 1
fi
# Servern körs vidare i bakgrunden när appen själv avslutas. Då kan appen
# öppnas igen och visa fönstret på nytt (macOS startar inte en app som redan kör).
# Om Nedis redan körs öppnar `nedis gui` bara webbläsaren och avslutas direkt.
nohup "$PYTHON" -m nedis gui {port} >>"$LOGG" 2>&1 &
pid=$!
sleep 3
if ! kill -0 $pid 2>/dev/null; then
  wait $pid
  if [ $? -ne 0 ]; then
    /usr/bin/osascript -e 'display alert "Nedis kunde inte starta" message "Se loggen i ~/Library/Logs/Nedis.log" as critical'
    exit 1
  fi
fi
exit 0
"""


def standardmapp() -> Path:
    """/Applications om den går att skriva i, annars ~/Applications."""
    program = Path("/Applications")
    if program.is_dir() and os.access(program, os.W_OK):
        return program
    return Path.home() / "Applications"


def info_plist() -> dict:
    return {
        "CFBundleName": "Nedis",
        "CFBundleDisplayName": "Nedis",
        "CFBundleIdentifier": "se.nedis.app",
        "CFBundleVersion": VERSION,
        "CFBundleShortVersionString": VERSION,
        "CFBundlePackageType": "APPL",
        "CFBundleExecutable": "Nedis",
        "CFBundleIconFile": "Nedis",
        "CFBundleInfoDictionaryVersion": "6.0",
        "LSMinimumSystemVersion": "11.0",
        "LSUIElement": True,  # ingen ikon i Dock, gränssnittet är webbläsarfönstret
        "NSHighResolutionCapable": True,
    }


def skapa_app(mapp: Path | None = None, python: str | None = None, port: int | None = None) -> Path:
    """Bygger Nedis.app i `mapp` (ersätter en äldre version) och returnerar sökvägen."""
    mapp = Path(mapp).expanduser() if mapp else standardmapp()
    python = python or sys.executable
    app = mapp / APPNAMN
    if app.exists():
        shutil.rmtree(app)
    innehall = app / "Contents"
    (innehall / "MacOS").mkdir(parents=True)
    (innehall / "Resources").mkdir()

    with open(innehall / "Info.plist", "wb") as f:
        plistlib.dump(info_plist(), f)
    (innehall / "PkgInfo").write_text("APPL????")

    skript = innehall / "MacOS" / "Nedis"
    skript.write_text(STARTSKRIPT.format(python=shlex.quote(python),
                                         port=f"--port {int(port)}" if port else ""))
    skript.chmod(0o755)

    ikon = resources.files("nedis").joinpath("resurser/Nedis.icns")
    (innehall / "Resources" / "Nedis.icns").write_bytes(ikon.read_bytes())

    # Be Finder läsa in den nya ikonen direkt (bara på Mac, ofarligt om det misslyckas).
    if sys.platform == "darwin":
        os.utime(app)
    return app
