"""Kommandoradsgränssnitt: `nedis <url>`, `nedis kolla <url>`, `nedis uppskala <fil>`, `nedis gui`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from yt_dlp.utils import DownloadError

from .eget import standard_sokvag
from .nedladdning import ar_spellista, hamta_info, kontrollera, ladda_ned
from . import uppskalning
from .uppskalning import MODELLER, SKALOR, UppskalningsFel


def _skriv(s: str) -> None:
    print(f"\r\033[K{s}", end="", flush=True)


def _ai_argument(parser, flagga: str, hjalp: str, standard=None) -> None:
    parser.add_argument(flagga, type=int, choices=SKALOR, default=standard, metavar="SKALA", help=hjalp)
    parser.add_argument("--lage", choices=list(MODELLER), default="snabb",
                        help="snabb (standard) eller kvalitet (skarpare, mycket långsammare)")


def _licensrad(beslut) -> str:
    rad = f"Licens: {beslut.namn}"
    if beslut.ratt_text and beslut.ratt_text != beslut.namn:
        rad += f"  (källan anger: {beslut.ratt_text})"
    return rad


def _visa_info(info: dict) -> None:
    if ar_spellista(info):
        entries = [e for e in info.get("entries") or [] if e]
        print(f"Spellista: {info.get('title', '')}  ({len(entries)} videor)")
        for i, e in enumerate(entries, 1):
            print(f"  {i:3d}. {e.get('title', '')}")
        return
    beslut = kontrollera(info)
    print(f"Titel:  {info.get('title', '')}")
    print(f"Kanal:  {info.get('uploader') or info.get('channel') or ''}")
    print(_licensrad(beslut))
    for v in beslut.villkor:
        print(f"  - {v}")


def main(argv: list[str] | None = None) -> int:
    try:
        return _main(argv)
    except (DownloadError, ValueError, UppskalningsFel) as e:
        print(f"Fel: {e}", file=sys.stderr)
        return 1


def _main(argv: list[str] | None) -> int:
    p = argparse.ArgumentParser(
        prog="nedis",
        description="Laddar ned video, ljud och hela spellistor. Visar och sparar licensen för varje video.",
    )
    sub = p.add_subparsers(dest="kommando")

    ned = sub.add_parser("hamta", help="ladda ned")
    ned.add_argument("url")
    ned.add_argument("-l", "--ljud", action="store_true", help="bara ljud (mp3)")
    ned.add_argument("-s", "--spellista", action="store_true",
                     help="ladda ned hela spellistan (även om länken pekar på en video i listan)")
    ned.add_argument("-m", "--mapp", default="~/Downloads/Nedis", help="målmapp (standard ~/Downloads/Nedis)")
    _ai_argument(ned, "--ai", "skala upp videon med AI efter nedladdningen (2, 3 eller 4 gånger)")

    upp = sub.add_parser("uppskala", help="skala upp en videofil på datorn med AI")
    upp.add_argument("fil")
    _ai_argument(upp, "--skala", "hur många gånger större (standard 2)", standard=2)
    upp.add_argument("-o", "--ut", help="ny fil (standard: samma namn med \"(AI 2x)\" i mappen)")

    sub.add_parser("installera-ai", help="hämta Real-ESRGAN som behövs för AI-uppskalning (ca 50 MB)")

    kolla = sub.add_parser("kolla", help="visa info och licens utan att ladda ned")
    kolla.add_argument("url")
    kolla.add_argument("-s", "--spellista", action="store_true", help="visa innehållet i spellistan")

    gui = sub.add_parser("gui", help="starta det enkla gränssnittet i webbläsaren")
    gui.add_argument("--port", type=int, default=8765)

    sub.add_parser("egna", help="visa var listan över egna kanaler ligger")

    app = sub.add_parser("skapa-app", help="skapa Nedis.app för Mac, så att du kan starta gränssnittet utan terminalen")
    app.add_argument("--mapp", help="var appen hamnar (standard /Applications, annars ~/Applications)")

    args_in = list(sys.argv[1:] if argv is None else argv)
    # `nedis <url>` utan kommando betyder hamta
    if args_in and args_in[0].startswith(("http://", "https://")):
        args_in.insert(0, "hamta")
    args = p.parse_args(args_in)

    if args.kommando == "kolla":
        _visa_info(hamta_info(args.url, args.spellista))
        return 0

    if args.kommando == "hamta":
        if args.ai and args.ljud:
            raise ValueError("AI-uppskalning går bara att använda på video, inte med --ljud.")
        if args.ai and not uppskalning.hitta_realesrgan():
            raise UppskalningsFel("Real-ESRGAN är inte installerat. Kör `nedis installera-ai` först.")
        res = ladda_ned(args.url, Path(args.mapp), args.ljud, args.spellista, logg=_skriv)
        print()
        if args.ai:
            for f in res.filer:
                print(f"Skalar upp {f.sokvag.name}")
                ny = uppskalning.uppskala(f.sokvag, args.ai, args.lage, logg=_skriv)
                print()
                print(f"Uppskalad: {ny}")
        if res.ar_spellista:
            print(f"Spellista: {res.titel}")
        for f in res.filer:
            print(f"Sparad: {f.sokvag}  [{f.licens.namn}]")
        if res.misslyckade:
            print(f"{res.misslyckade} video(r) kunde inte laddas ned (t.ex. privata eller borttagna).")
        if not res.filer:
            print("Inget laddades ned.")
            return 1
        return 0

    if args.kommando == "uppskala":
        ny = uppskalning.uppskala(Path(args.fil), args.skala, args.lage,
                                  Path(args.ut).expanduser() if args.ut else None, logg=_skriv)
        print()
        print(f"Sparad: {ny}")
        return 0

    if args.kommando == "installera-ai":
        finns = uppskalning.hitta_realesrgan()
        if finns:
            print(f"Real-ESRGAN finns redan: {finns}")
            return 0
        uppskalning.installera()
        return 0

    if args.kommando == "skapa-app":
        from .macapp import skapa_app
        if sys.platform != "darwin":
            print("Obs: Nedis.app fungerar bara på macOS.", file=sys.stderr)
        app = skapa_app(Path(args.mapp) if args.mapp else None)
        print(f"Skapade {app}")
        print("Dubbelklicka på Nedis i Program (eller sök efter Nedis med Spotlight) för att starta.")
        print("Kör `nedis skapa-app` igen om du flyttar eller gör om Python-miljön.")
        return 0

    if args.kommando == "gui":
        from .webb import starta
        starta(args.port)
        return 0

    if args.kommando == "egna":
        print(f"Lista över egna kanaler: {standard_sokvag()}")
        print("En kanal per rad: kanal-id (UC…), @handtag eller kanal-URL.")
        return 0

    p.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
