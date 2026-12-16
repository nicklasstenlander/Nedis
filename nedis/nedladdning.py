"""Hämtar metadata, kontrollerar licensen och laddar ned med yt-dlp."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import yt_dlp

from .eget import ar_eget, las_egna_kanaler
from .licens import Licensbeslut, bedom_licens


class _TystLogg:
    """yt-dlp skriver annars ut fel själv; vi visar dem en gång i stället."""

    def debug(self, msg):
        pass

    def warning(self, msg):
        pass

    def error(self, msg):
        pass


class NedladdningNekad(Exception):
    def __init__(self, beslut: Licensbeslut, info: dict):
        self.beslut = beslut
        self.info = info
        super().__init__(beslut.namn)


@dataclass
class Resultat:
    beslut: Licensbeslut
    info: dict
    filer: list[Path]
    licensfil: Path | None


def _grund_alternativ(mapp: Path, endast_ljud: bool, logg: Callable[[str], None] | None) -> dict:
    alt: dict = {
        "noplaylist": True,  # en video i taget; spellistor stöds inte än
        "outtmpl": str(mapp / "%(title)s [%(id)s].%(ext)s"),
        "quiet": True,
        "no_warnings": True,
        "logger": _TystLogg(),
    }
    if endast_ljud:
        alt["format"] = "bestaudio/best"
        alt["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "0",
        }]
    else:
        alt["format"] = "bv*+ba/b"
        alt["merge_output_format"] = "mp4"
    if logg:
        def hook(d):
            if d.get("status") == "downloading":
                logg(f"Laddar ned… {d.get('_percent_str', '').strip()}")
            elif d.get("status") == "finished":
                logg("Nedladdning klar, efterbearbetar…")
        alt["progress_hooks"] = [hook]
    return alt


def kontrollera(info: dict, egna: set[str] | None = None) -> Licensbeslut:
    """Bedömer en videos metadata. Egen kanal går före licenskontrollen."""
    if egna is None:
        egna = las_egna_kanaler()
    if ar_eget(info, egna):
        return Licensbeslut(True, "eget", "Eget material", info.get("license") or "",
                            ["Kanalen finns i din lista över egna kanaler."])
    return bedom_licens(info.get("license"))


def hamta_info(url: str) -> dict:
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "noplaylist": True,
                          "logger": _TystLogg()}) as ydl:
        info = ydl.extract_info(url, download=False)
    if info.get("_type") == "playlist":
        raise ValueError("Spellistor stöds inte än. Ange länken till en enskild video.")
    return info


def skriv_licensfil(info: dict, beslut: Licensbeslut, malfil: Path) -> Path:
    """Sparar en textfil bredvid nedladdningen med det som behövs för attribuering."""
    rader = [
        f"Titel: {info.get('title', '')}",
        f"Upphovsperson/kanal: {info.get('uploader') or info.get('channel') or ''}",
        f"Källa: {info.get('webpage_url') or info.get('original_url') or ''}",
        f"Licens: {beslut.namn}",
        f"Licenstext enligt källan: {beslut.ratt_text}",
        "",
        "Villkor:",
        *[f"- {v}" for v in beslut.villkor],
    ]
    licensfil = malfil.with_name(malfil.stem + ".licens.txt")
    licensfil.write_text("\n".join(rader) + "\n", encoding="utf-8")
    return licensfil


def ladda_ned(
    url: str,
    mapp: Path,
    endast_ljud: bool = False,
    logg: Callable[[str], None] | None = None,
) -> Resultat:
    """Kontrollerar licensen och laddar bara ned om den är fri eller materialet är eget."""
    mapp = Path(mapp).expanduser()
    mapp.mkdir(parents=True, exist_ok=True)

    info = hamta_info(url)
    beslut = kontrollera(info)
    if not beslut.tillaten:
        raise NedladdningNekad(beslut, info)

    with yt_dlp.YoutubeDL(_grund_alternativ(mapp, endast_ljud, logg)) as ydl:
        info = ydl.process_ie_result(info, download=True)

    filer = [Path(d["filepath"]) for d in info.get("requested_downloads", []) if d.get("filepath")]
    licensfil = skriv_licensfil(info, beslut, filer[0]) if filer else None
    return Resultat(beslut, info, filer, licensfil)
