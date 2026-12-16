"""Kommandoradsgränssnitt: `nedis <url>`, `nedis kolla <url>`, `nedis gui`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from yt_dlp.utils import DownloadError

from .eget import standard_sokvag
from .nedladdning import NedladdningNekad, hamta_info, kontrollera, ladda_ned


def _skriv_beslut(beslut, info) -> None:
    print(f"Titel:  {info.get('title', '')}")
    print(f"Kanal:  {info.get('uploader') or info.get('channel') or ''}")
    print(f"Licens: {beslut.namn}" + (f"  (källan anger: {beslut.ratt_text})" if beslut.ratt_text else ""))
    for v in beslut.villkor:
        print(f"  - {v}")


def main(argv: list[str] | None = None) -> int:
    try:
        return _main(argv)
    except (DownloadError, ValueError) as e:
        print(f"Fel: {e}", file=sys.stderr)
        return 1


def _main(argv: list[str] | None) -> int:
    p = argparse.ArgumentParser(
        prog="nedis",
        description="Laddar ned video eller ljud, men bara om det är eget, Creative Commons eller public domain.",
    )
    sub = p.add_subparsers(dest="kommando")

    ned = sub.add_parser("hamta", help="kontrollera licensen och ladda ned")
    ned.add_argument("url")
    ned.add_argument("-l", "--ljud", action="store_true", help="bara ljud (mp3)")
    ned.add_argument("-m", "--mapp", default="~/Downloads/Nedis", help="målmapp (standard ~/Downloads/Nedis)")

    kolla = sub.add_parser("kolla", help="visa bara licensen, ladda inte ned")
    kolla.add_argument("url")

    gui = sub.add_parser("gui", help="starta det enkla gränssnittet i webbläsaren")
    gui.add_argument("--port", type=int, default=8765)

    sub.add_parser("egna", help="visa var listan över egna kanaler ligger")

    args_in = list(sys.argv[1:] if argv is None else argv)
    # `nedis <url>` utan kommando betyder hamta
    if args_in and args_in[0].startswith(("http://", "https://")):
        args_in.insert(0, "hamta")
    args = p.parse_args(args_in)

    if args.kommando == "kolla":
        info = hamta_info(args.url)
        beslut = kontrollera(info)
        _skriv_beslut(beslut, info)
        print("\nTillåten att ladda ned." if beslut.tillaten else "\nNekas: materialet är inte fritt.")
        return 0 if beslut.tillaten else 2

    if args.kommando == "hamta":
        try:
            res = ladda_ned(args.url, Path(args.mapp), args.ljud, logg=lambda s: print(s, end="\r", flush=True))
        except NedladdningNekad as e:
            _skriv_beslut(e.beslut, e.info)
            print("\nNekas: materialet är inte eget, Creative Commons eller public domain. Inget laddades ned.")
            return 2
        print()
        _skriv_beslut(res.beslut, res.info)
        for f in res.filer:
            print(f"Sparad: {f}")
        if res.licensfil:
            print(f"Licensuppgifter: {res.licensfil}")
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
