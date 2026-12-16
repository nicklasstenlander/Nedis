from pathlib import Path

import pytest

from nedis import nedladdning
from nedis.eget import ar_eget, las_egna_kanaler
from nedis.licens import bedom_licens


@pytest.mark.parametrize("text,namn", [
    ("Creative Commons Attribution license (reuse allowed)", "CC BY"),  # YouTube
    ("by-sa", "CC BY-SA"),  # Vimeo
    ("by-nc", "CC BY-NC"),
    ("by-nc-nd", "CC BY-NC-ND"),
    ("https://creativecommons.org/licenses/by-nc-sa/4.0/", "CC BY-NC-SA"),  # Internet Archive m.fl.
    ("Creative Commons Attribution-NonCommercial-NoDerivatives 4.0", "CC BY-NC-ND"),
    ("CC BY 4.0", "CC BY"),
])
def test_cc_tillats(text, namn):
    b = bedom_licens(text)
    assert b.fri and b.typ == "cc" and b.namn == namn


@pytest.mark.parametrize("text", [
    "http://creativecommons.org/licenses/publicdomain/",
    "https://creativecommons.org/publicdomain/zero/1.0/",
    "https://creativecommons.org/publicdomain/mark/1.0/",
    "Public Domain",
    "CC0",
])
def test_public_domain_tillats(text):
    b = bedom_licens(text)
    assert b.fri and b.typ == "public_domain"


@pytest.mark.parametrize("text", [None, "", "   ", "Standard YouTube License", "All rights reserved", "Copyright 2024"])
def test_ovrigt_nekas(text):
    assert not bedom_licens(text).fri


def test_nc_ger_villkor():
    b = bedom_licens("by-nc-nd")
    assert any("kommersiellt" in v for v in b.villkor)
    assert any("bearbetas" in v for v in b.villkor)


def test_egna_kanaler(tmp_path: Path):
    fil = tmp_path / "egna.txt"
    fil.write_text("# mina\nUCabc123\nhttps://www.youtube.com/@MinKanal\n", encoding="utf-8")
    egna = las_egna_kanaler(fil)
    assert ar_eget({"channel_id": "UCabc123"}, egna)
    assert ar_eget({"uploader_id": "@minkanal"}, egna)
    assert not ar_eget({"channel_id": "UCannan"}, egna)
    assert not ar_eget({"channel_id": "UCabc123"}, set())


def test_eget_gar_fore_licens():
    b = nedladdning.kontrollera({"channel_id": "UCabc123", "license": None}, {"ucabc123"})
    assert b.fri and b.typ == "eget"


def test_ej_fri_licens_stoppar_inte_nedladdning(monkeypatch, tmp_path):
    """Licensen är bara information: även ej fri video laddas ned, och licensfil skrivs."""
    fil = tmp_path / "Video [abc].mp4"

    class FalskYDL:
        def __init__(self, alt):
            self.alt = alt

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def extract_info(self, url, download):
            assert download
            fil.write_bytes(b"x")
            return {"title": "Video", "license": "Standard YouTube License",
                    "requested_downloads": [{"filepath": str(fil)}]}

    monkeypatch.setattr(nedladdning.yt_dlp, "YoutubeDL", FalskYDL)
    monkeypatch.setattr(nedladdning, "las_egna_kanaler", lambda: set())
    res = nedladdning.ladda_ned("https://example.com/v", tmp_path)
    assert len(res.filer) == 1 and not res.filer[0].licens.fri
    assert "Standard YouTube License" in res.filer[0].licensfil.read_text(encoding="utf-8")


def test_spellista_laddar_alla_och_raknar_misslyckade(monkeypatch, tmp_path):
    sett = {}

    class FalskYDL:
        def __init__(self, alt):
            sett.update(alt)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def extract_info(self, url, download):
            poster = []
            for i in (1, 2):
                f = tmp_path / f"{i:03d}.mp4"
                f.write_bytes(b"x")
                poster.append({"title": f"V{i}", "license": "by-sa",
                               "requested_downloads": [{"filepath": str(f)}]})
            return {"_type": "playlist", "title": "Min lista", "entries": [poster[0], None, poster[1]]}

    monkeypatch.setattr(nedladdning.yt_dlp, "YoutubeDL", FalskYDL)
    monkeypatch.setattr(nedladdning, "las_egna_kanaler", lambda: set())
    res = nedladdning.ladda_ned("https://example.com/lista", tmp_path, spellista=True)
    assert sett["noplaylist"] is False and sett["ignoreerrors"] is True
    assert "playlist_title" in sett["outtmpl"]
    assert res.ar_spellista and len(res.filer) == 2 and res.misslyckade == 1
    assert all(f.licens.namn == "CC BY-SA" for f in res.filer)


def test_enskild_video_som_standard(monkeypatch, tmp_path):
    sett = {}

    class FalskYDL:
        def __init__(self, alt):
            sett.update(alt)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def extract_info(self, url, download):
            return {"title": "V", "requested_downloads": []}

    monkeypatch.setattr(nedladdning.yt_dlp, "YoutubeDL", FalskYDL)
    monkeypatch.setattr(nedladdning, "las_egna_kanaler", lambda: set())
    nedladdning.ladda_ned("https://example.com/v", tmp_path)
    assert sett["noplaylist"] is True
