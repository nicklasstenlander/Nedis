"""Hämtar metadata och laddar ned med yt-dlp. Licensen visas och sparas som information."""

from __future__ import annotations

from dataclasses import dataclass, field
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


@dataclass
class Fil:
    sokvag: Path
    info: dict
    licens: Licensbeslut
    licensfil: Path | None


@dataclass
class Resultat:
    titel: str
    ar_spellista: bool
    filer: list[Fil] = field(default_factory=list)
    misslyckade: int = 0


def ar_spellista(info: dict) -> bool:
    return info.get("_type") in ("playlist", "multi_video")


def _grund_alternativ(mapp: Path, endast_ljud: bool, spellista: bool,
                      logg: Callable[[str], None] | None) -> dict:
    if spellista:
        mall = "%(playlist_title|Spellista)s/%(playlist_index|0)03d - %(title)s [%(id)s].%(ext)s"
    else:
        mall = "%(title)s [%(id)s].%(ext)s"
    alt: dict = {
        "noplaylist": not spellista,
        "outtmpl": str(mapp / mall),
        "quiet": True,
        "no_warnings": True,
        "logger": _TystLogg(),
        "ignoreerrors": spellista,  # en trasig video ska inte stoppa hela spellistan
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
            info = d.get("info_dict") or {}
            nr = info.get("playlist_index")
            antal = info.get("n_entries") or info.get("playlist_count")
            prefix = f"[{nr}/{antal}] " if nr and antal else ""
            if d.get("status") == "downloading":
                logg(f"{prefix}Laddar ned {info.get('title', '')}… {d.get('_percent_str', '').strip()}")
            elif d.get("status") == "finished":
                logg(f"{prefix}Klar, efterbearbetar…")
        alt["progress_hooks"] = [hook]
    return alt


def kontrollera(info: dict, egna: set[str] | None = None) -> Licensbeslut:
    """Tolkar licensen för en video. Bara information, stoppar ingenting."""
    if egna is None:
        egna = las_egna_kanaler()
    if ar_eget(info, egna):
        return Licensbeslut(True, "eget", "Eget material", info.get("license") or "",
                            ["Kanalen finns i din lista över egna kanaler."])
    return bedom_licens(info.get("license"))


def hamta_info(url: str, spellista: bool = False) -> dict:
    """Hämtar metadata. För spellistor hämtas bara listan, inte varje video."""
    alt = {"quiet": True, "no_warnings": True, "noplaylist": not spellista,
           "logger": _TystLogg()}
    if spellista:
        alt["extract_flat"] = "in_playlist"
    with yt_dlp.YoutubeDL(alt) as ydl:
        return ydl.extract_info(url, download=False)


def skriv_licensfil(info: dict, beslut: Licensbeslut, malfil: Path) -> Path:
    """Sparar en textfil bredvid nedladdningen med källa och licens."""
    rader = [
        f"Titel: {info.get('title', '')}",
        f"Upphovsperson/kanal: {info.get('uploader') or info.get('channel') or ''}",
        f"Källa: {info.get('webpage_url') or info.get('original_url') or ''}",
        f"Licens: {beslut.namn}",
        f"Licenstext enligt källan: {beslut.ratt_text}",
    ]
    if beslut.villkor:
        rader += ["", "Att tänka på:", *[f"- {v}" for v in beslut.villkor]]
    licensfil = malfil.with_name(malfil.stem + ".licens.txt")
    licensfil.write_text("\n".join(rader) + "\n", encoding="utf-8")
    return licensfil


def _videor(info: dict):
    """Går igenom alla videor i ett resultat, även nästlade spellistor."""
    if ar_spellista(info):
        for e in info.get("entries") or []:
            if e:
                yield from _videor(e)
    else:
        yield info


def ladda_ned(
    url: str,
    mapp: Path,
    endast_ljud: bool = False,
    spellista: bool = False,
    logg: Callable[[str], None] | None = None,
) -> Resultat:
    """Laddar ned en video, eller hela spellistan om spellista=True."""
    mapp = Path(mapp).expanduser()
    mapp.mkdir(parents=True, exist_ok=True)

    with yt_dlp.YoutubeDL(_grund_alternativ(mapp, endast_ljud, spellista, logg)) as ydl:
        info = ydl.extract_info(url, download=True)

    if info is None:
        raise ValueError("Kunde inte hämta något från länken.")

    egna = las_egna_kanaler()
    res = Resultat(info.get("title", ""), ar_spellista(info))
    if res.ar_spellista:
        res.misslyckade = sum(1 for e in info.get("entries") or [] if not e)
    for video in _videor(info):
        beslut = kontrollera(video, egna)
        for d in video.get("requested_downloads") or []:
            if d.get("filepath"):
                sokvag = Path(d["filepath"])
                res.filer.append(Fil(sokvag, video, beslut, skriv_licensfil(video, beslut, sokvag)))
    return res
