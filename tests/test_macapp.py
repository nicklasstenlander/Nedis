"""Testar att Nedis.app byggs rätt och att gränssnittet kan avslutas."""

import json
import plistlib
import socket
import subprocess
import threading
import urllib.request

from nedis import macapp, webb


def test_skapa_app(tmp_path):
    app = macapp.skapa_app(tmp_path, python="/Users/test/Nedis/.venv/bin/python")
    assert app == tmp_path / "Nedis.app"
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    assert info["CFBundleExecutable"] == "Nedis"
    assert info["CFBundlePackageType"] == "APPL"
    assert info["LSUIElement"] is True
    skript = app / "Contents/MacOS/Nedis"
    assert skript.stat().st_mode & 0o111
    text = skript.read_text()
    assert "PYTHON=/Users/test/Nedis/.venv/bin/python" in text
    assert '-m nedis gui' in text
    subprocess.run(["sh", "-n", str(skript)], check=True)  # giltigt skalskript
    assert (app / "Contents/Resources/Nedis.icns").read_bytes()[:4] == b"icns"


def test_skapa_app_ersatter_gammal(tmp_path):
    macapp.skapa_app(tmp_path, python="/a/python")
    app = macapp.skapa_app(tmp_path, python="/b/python", port=9000)
    text = (app / "Contents/MacOS/Nedis").read_text()
    assert "/b/python" in text and "/a/python" not in text
    assert "--port 9000" in text


def _ledig_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_gui_kor_redan_och_avsluta():
    port = _ledig_port()
    assert not webb.kor_redan(port)
    t = threading.Thread(target=webb.starta, args=(port, False), daemon=True)
    t.start()
    for _ in range(50):
        if webb.kor_redan(port):
            break
        threading.Event().wait(0.1)
    assert webb.kor_redan(port)
    # en andra start ska bara märka att Nedis redan körs och återvända
    webb.starta(port, oppna=False)
    req = urllib.request.Request(f"http://127.0.0.1:{port}/avsluta", data=b"{}", method="POST")
    with urllib.request.urlopen(req, timeout=5) as svar:
        assert json.load(svar)["ok"]
    t.join(5)
    assert not t.is_alive()
    assert not webb.kor_redan(port)
