"""AI-uppskalning av video med Real-ESRGAN (realesrgan-ncnn-vulkan).

Flödet: ffmpeg delar upp videon i bilder, Real-ESRGAN skalar upp varje bild,
och ffmpeg sätter ihop bilderna till en ny video med originalljudet.
Allt körs lokalt. På en Mac med Apple Silicon används grafikkretsen (Metal).

Real-ESRGAN letas upp i den här ordningen:
1. miljövariabeln NEDIS_REALESRGAN (sökväg till programfilen)
2. `realesrgan-ncnn-vulkan` i PATH
3. ~/.local/share/nedis/realesrgan/ (dit `nedis installera-ai` lägger det)
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import stat
import subprocess
import tempfile
import threading
import time
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

PROGRAM = "realesrgan-ncnn-vulkan"
VERSION = "v0.2.5.0"
_ZIPNAMN = {
    "Darwin": "realesrgan-ncnn-vulkan-20220424-macos.zip",
    "Linux": "realesrgan-ncnn-vulkan-20220424-ubuntu.zip",
    "Windows": "realesrgan-ncnn-vulkan-20220424-windows.zip",
}

# Två lägen: "snabb" passar det mesta och går flera gånger fortare,
# "kvalitet" ger skarpare resultat på filmat material men är mycket långsammare.
MODELLER = {
    "snabb": "realesr-animevideov3",
    "kvalitet": "realesrgan-x4plus",
}
SKALOR = (2, 3, 4)


class UppskalningsFel(RuntimeError):
    pass


def installationsmapp() -> Path:
    bas = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    return Path(bas) / "nedis" / "realesrgan"


def hitta_realesrgan() -> Path | None:
    if os.environ.get("NEDIS_REALESRGAN"):
        p = Path(os.environ["NEDIS_REALESRGAN"]).expanduser()
        return p if p.exists() else None
    i_path = shutil.which(PROGRAM)
    if i_path:
        return Path(i_path)
    namn = PROGRAM + (".exe" if platform.system() == "Windows" else "")
    for p in installationsmapp().rglob(namn):
        return p
    return None


def installera(logg: Callable[[str], None] = print) -> Path:
    """Hämtar Real-ESRGAN (ca 50 MB) från projektets GitHub-sida."""
    zipnamn = _ZIPNAMN.get(platform.system())
    if not zipnamn:
        raise UppskalningsFel(f"Ingen färdig Real-ESRGAN för {platform.system()}.")
    url = f"https://github.com/xinntao/Real-ESRGAN/releases/download/{VERSION}/{zipnamn}"
    mal = installationsmapp()
    mal.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        zipfil = Path(tmp) / zipnamn
        logg(f"Hämtar {url} …")
        urllib.request.urlretrieve(url, zipfil)
        with zipfile.ZipFile(zipfil) as z:
            z.extractall(mal)
    program = hitta_realesrgan_i(mal)
    if not program:
        raise UppskalningsFel("Hittade inte programmet i det nedladdade paketet.")
    program.chmod(program.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    if platform.system() == "Darwin":
        # Ta bort karantänflaggan så att macOS inte blockerar programmet.
        subprocess.run(["xattr", "-dr", "com.apple.quarantine", str(mal)],
                       capture_output=True, check=False)
    logg(f"Real-ESRGAN installerat i {mal}")
    return program


def hitta_realesrgan_i(mapp: Path) -> Path | None:
    for p in mapp.rglob(PROGRAM + "*"):
        if p.is_file() and p.suffix in ("", ".exe"):
            return p
    return None


def _kontrollera_ffmpeg() -> None:
    for prog in ("ffmpeg", "ffprobe"):
        if not shutil.which(prog):
            raise UppskalningsFel(f"{prog} saknas. Installera med: brew install ffmpeg")


@dataclass
class Videoinfo:
    bredd: int
    hojd: int
    bildfrekvens: str  # t.ex. "30000/1001", ges direkt till ffmpeg
    antal_bilder: int | None
    har_ljud: bool


def las_videoinfo(fil: Path) -> Videoinfo:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(fil)],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        raise UppskalningsFel(f"Kunde inte läsa videon: {r.stderr.strip() or fil}")
    data = json.loads(r.stdout or "{}")
    strommar = data.get("streams") or []
    video = next((s for s in strommar if s.get("codec_type") == "video"), None)
    if not video:
        raise UppskalningsFel("Filen innehåller ingen video.")
    frekvens = video.get("avg_frame_rate") or video.get("r_frame_rate") or "30"
    if frekvens in ("0/0", "0"):
        frekvens = video.get("r_frame_rate") or "30"
    antal = video.get("nb_frames")
    if not antal:
        try:
            tal, _, namn = frekvens.partition("/")
            fps = float(tal) / float(namn or 1)
            antal = round(float(data.get("format", {}).get("duration", 0)) * fps)
        except (ValueError, ZeroDivisionError):
            antal = None
    return Videoinfo(
        bredd=int(video.get("width") or 0),
        hojd=int(video.get("height") or 0),
        bildfrekvens=frekvens,
        antal_bilder=int(antal) if antal else None,
        har_ljud=any(s.get("codec_type") == "audio" for s in strommar),
    )


def malfil_for(fil: Path, skala: int) -> Path:
    return fil.with_name(f"{fil.stem} (AI {skala}x).mp4")


def _kor(cmd: list[str], vad: str) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        slut = "\n".join((r.stderr or r.stdout or "").strip().splitlines()[-5:])
        raise UppskalningsFel(f"{vad} misslyckades:\n{slut}")


def uppskala(
    fil: Path,
    skala: int = 2,
    lage: str = "snabb",
    malfil: Path | None = None,
    logg: Callable[[str], None] | None = None,
) -> Path:
    """Skalar upp en videofil och returnerar sökvägen till den nya filen."""
    fil = Path(fil).expanduser()
    if not fil.exists():
        raise UppskalningsFel(f"Filen finns inte: {fil}")
    if skala not in SKALOR:
        raise UppskalningsFel(f"Skalan måste vara {', '.join(map(str, SKALOR))}.")
    if lage not in MODELLER:
        raise UppskalningsFel(f"Läget måste vara {' eller '.join(MODELLER)}.")
    _kontrollera_ffmpeg()
    program = hitta_realesrgan()
    if not program:
        raise UppskalningsFel(
            "Real-ESRGAN är inte installerat. Kör `nedis installera-ai` en gång först."
        )
    logg = logg or (lambda s: None)
    info = las_videoinfo(fil)
    malfil = Path(malfil) if malfil else malfil_for(fil, skala)

    modell = MODELLER[lage]
    # Kvalitetsmodellen finns bara i 4x; vi skalar ned till vald storlek efteråt.
    ai_skala = 4 if lage == "kvalitet" else skala

    with tempfile.TemporaryDirectory(prefix="nedis-ai-", dir=malfil.parent) as tmp:
        in_mapp = Path(tmp) / "in"
        ut_mapp = Path(tmp) / "ut"
        in_mapp.mkdir()
        ut_mapp.mkdir()

        logg("Delar upp videon i bilder…")
        _kor(["ffmpeg", "-v", "error", "-i", str(fil), "-map", "0:v:0",
              "-fps_mode", "passthrough", str(in_mapp / "%08d.png")], "Uppdelningen")
        totalt = len(list(in_mapp.glob("*.png")))
        if totalt == 0:
            raise UppskalningsFel("Inga bilder kunde läsas ur videon.")

        logg(f"AI-uppskalning av {totalt} bilder ({info.bredd}x{info.hojd} → "
             f"{info.bredd * skala}x{info.hojd * skala})…")
        start = time.monotonic()
        proc = subprocess.Popen(
            [str(program), "-i", str(in_mapp), "-o", str(ut_mapp), "-n", modell,
             "-s", str(ai_skala), "-f", "png", "-m", str(program.parent / "models")],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        utdata: list[str] = []
        lasare = threading.Thread(target=lambda: utdata.extend(proc.stdout), daemon=True)
        lasare.start()
        while proc.poll() is None:
            time.sleep(1)
            klara = len(list(ut_mapp.glob("*.png")))
            if klara:
                kvar = (time.monotonic() - start) / klara * (totalt - klara)
                logg(f"AI-uppskalning: {klara}/{totalt} bilder "
                     f"({100 * klara // totalt} %, ca {_tid(kvar)} kvar)")
        lasare.join(timeout=5)
        if proc.returncode != 0 or len(list(ut_mapp.glob("*.png"))) < totalt:
            slut = "\n".join("".join(utdata).strip().splitlines()[-5:])
            raise UppskalningsFel(f"Real-ESRGAN misslyckades:\n{slut}")

        logg("Sätter ihop den nya videon…")
        cmd = ["ffmpeg", "-v", "error", "-y", "-framerate", info.bildfrekvens,
               "-i", str(ut_mapp / "%08d.png"), "-i", str(fil),
               "-map", "0:v:0", "-map", "1:a?"]
        if ai_skala != skala:
            cmd += ["-vf", f"scale={info.bredd * skala}:{info.hojd * skala}:flags=lanczos"]
        cmd += ["-c:v", "libx264", "-crf", "17", "-preset", "slow", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "-shortest",
                str(malfil)]
        _kor(cmd, "Ihopsättningen")

    logg(f"Klar på {_tid(time.monotonic() - start)}.")
    return malfil


def _tid(sekunder: float) -> str:
    s = int(sekunder)
    if s < 60:
        return f"{s} s"
    if s < 3600:
        return f"{s // 60} min"
    return f"{s // 3600} h {s % 3600 // 60} min"
