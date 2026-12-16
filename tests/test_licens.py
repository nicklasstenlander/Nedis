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
    assert b.tillaten and b.typ == "cc" and b.namn == namn


@pytest.mark.parametrize("text", [
    "http://creativecommons.org/licenses/publicdomain/",
    "https://creativecommons.org/publicdomain/zero/1.0/",
    "https://creativecommons.org/publicdomain/mark/1.0/",
    "Public Domain",
    "CC0",
])
def test_public_domain_tillats(text):
    b = bedom_licens(text)
    assert b.tillaten and b.typ == "public_domain"


@pytest.mark.parametrize("text", [None, "", "   ", "Standard YouTube License", "All rights reserved", "Copyright 2024"])
def test_ovrigt_nekas(text):
    assert not bedom_licens(text).tillaten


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
    assert b.tillaten and b.typ == "eget"


def test_nekad_video_laddas_aldrig_ned(monkeypatch, tmp_path):
    monkeypatch.setattr(nedladdning, "hamta_info", lambda url: {"title": "x", "license": "Standard YouTube License"})
    monkeypatch.setattr(nedladdning, "las_egna_kanaler", lambda: set())

    def forbjuden(*a, **k):
        raise AssertionError("yt-dlp fick inte anropas för nedladdning")

    monkeypatch.setattr(nedladdning.yt_dlp, "YoutubeDL", forbjuden)
    with pytest.raises(nedladdning.NedladdningNekad):
        nedladdning.ladda_ned("https://example.com/v", tmp_path)
