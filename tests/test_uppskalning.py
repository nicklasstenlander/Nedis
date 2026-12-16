"""Testar flödet bild för bild med ett låtsasprogram i stället för Real-ESRGAN."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from nedis import uppskalning

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg saknas")

LATSAS = '''#!{python}
import subprocess, sys
from pathlib import Path
a = sys.argv[1:]
i, o, s = Path(a[a.index("-i") + 1]), Path(a[a.index("-o") + 1]), a[a.index("-s") + 1]
for f in sorted(i.glob("*.png")):
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-vf", f"scale=iw*{{s}}:ih*{{s}}", str(o / f.name)], check=True)
'''


@pytest.fixture
def latsas(tmp_path, monkeypatch):
    prog = tmp_path / "bin" / "realesrgan-ncnn-vulkan"
    prog.parent.mkdir()
    prog.write_text(LATSAS.format(python=sys.executable))
    prog.chmod(0o755)
    monkeypatch.setenv("NEDIS_REALESRGAN", str(prog))
    return prog


def _testvideo(fil: Path, ljud: bool = True) -> Path:
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=32x18:rate=5"]
    if ljud:
        cmd += ["-f", "lavfi", "-i", "sine=frequency=440"]
    cmd += ["-t", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(fil)]
    subprocess.run(cmd, check=True)
    return fil


def _storlek(fil: Path) -> str:
    return subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=width,height", "-of", "csv=p=0", str(fil)],
                          capture_output=True, text=True).stdout.strip()


@pytest.mark.parametrize("lage,skala,vantat", [("snabb", 2, "64,36"), ("kvalitet", 2, "64,36"),
                                               ("snabb", 4, "128,72")])
def test_uppskala(tmp_path, latsas, lage, skala, vantat):
    video = _testvideo(tmp_path / "film.mp4")
    ny = uppskalning.uppskala(video, skala, lage)
    assert ny.name == f"film (AI {skala}x).mp4"
    assert _storlek(ny) == vantat
    assert uppskalning.las_videoinfo(ny).har_ljud
    assert not list(tmp_path.glob("nedis-ai-*")), "tillfälliga bilder ska städas bort"


def test_utan_ljud(tmp_path, latsas):
    ny = uppskalning.uppskala(_testvideo(tmp_path / "tyst.mp4", ljud=False), 2)
    assert not uppskalning.las_videoinfo(ny).har_ljud


def test_saknat_program(tmp_path, monkeypatch):
    monkeypatch.setenv("NEDIS_REALESRGAN", str(tmp_path / "finns-inte"))
    with pytest.raises(uppskalning.UppskalningsFel, match="installera-ai"):
        uppskalning.uppskala(_testvideo(tmp_path / "film.mp4"), 2)


def test_fel_skala(tmp_path, latsas):
    with pytest.raises(uppskalning.UppskalningsFel):
        uppskalning.uppskala(_testvideo(tmp_path / "film.mp4"), 5)
