"""Ett minimalt gränssnitt i webbläsaren, bara på den egna datorn (127.0.0.1)."""

from __future__ import annotations

import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .nedladdning import NedladdningNekad, hamta_info, kontrollera, ladda_ned

SIDA = """<!DOCTYPE html>
<html lang="sv"><head><meta charset="utf-8"><title>Nedis</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
 body{font:16px/1.5 system-ui,sans-serif;max-width:640px;margin:48px auto;padding:0 20px;color:#1d1d1f}
 h1{font-size:28px;margin:0 0 4px} p.sub{color:#555;margin:0 0 24px}
 input[type=text]{width:100%;padding:10px;font-size:16px;border:1px solid #bbb;border-radius:8px;box-sizing:border-box}
 .rad{display:flex;gap:12px;align-items:center;margin:12px 0}
 button{padding:10px 18px;font-size:16px;border:0;border-radius:8px;background:#1d1d1f;color:#fff;cursor:pointer}
 button.sek{background:#e5e5ea;color:#1d1d1f} button:disabled{opacity:.5}
 #ut{margin-top:24px;padding:16px;border-radius:8px;background:#f5f5f7;white-space:pre-wrap;display:none}
 #ut.ok{background:#e8f6ec} #ut.nej{background:#fdecec}
</style></head><body>
<h1>Nedis</h1>
<p class="sub">Laddar bara ned eget material, Creative Commons och public domain.</p>
<input id="url" type="text" placeholder="Klistra in länken till videon">
<div class="rad"><label><input id="ljud" type="checkbox"> Bara ljud (mp3)</label></div>
<div class="rad"><input id="mapp" type="text" value="~/Downloads/Nedis" title="Målmapp"></div>
<div class="rad"><button class="sek" onclick="kor('kolla')">Kolla licens</button>
<button onclick="kor('hamta')">Ladda ned</button></div>
<div id="ut"></div>
<script>
async function kor(vad){
  const ut=document.getElementById('ut'); const kn=document.querySelectorAll('button');
  kn.forEach(b=>b.disabled=true); ut.style.display='block'; ut.className='';
  ut.textContent=vad==='hamta'?'Kontrollerar licens och laddar ned…':'Kontrollerar licens…';
  try{
    const r=await fetch('/'+vad,{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({url:document.getElementById('url').value,
        ljud:document.getElementById('ljud').checked, mapp:document.getElementById('mapp').value})});
    const d=await r.json(); ut.className=d.tillaten?'ok':'nej'; ut.textContent=d.text;
  }catch(e){ut.className='nej';ut.textContent='Något gick fel: '+e}
  kn.forEach(b=>b.disabled=false);
}
</script></body></html>"""


def _text(beslut, info, extra: list[str]) -> str:
    rader = [
        f"Titel: {info.get('title', '')}",
        f"Kanal: {info.get('uploader') or info.get('channel') or ''}",
        f"Licens: {beslut.namn}",
        *[f"• {v}" for v in beslut.villkor],
    ]
    return "\n".join(rader + ([""] + extra if extra else []))


class _Hanterare(BaseHTTPRequestHandler):
    def log_message(self, *a):  # håll terminalen ren
        pass

    def _svara(self, kod: int, kropp: bytes, typ: str) -> None:
        self.send_response(kod)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(kropp)))
        self.end_headers()
        self.wfile.write(kropp)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._svara(200, SIDA.encode(), "text/html; charset=utf-8")
        else:
            self._svara(404, b"", "text/plain")

    def do_POST(self):
        if self.path not in ("/kolla", "/hamta"):
            return self._svara(404, b"", "text/plain")
        langd = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(langd) or b"{}")
        url = (data.get("url") or "").strip()
        try:
            if not url.startswith(("http://", "https://")):
                raise ValueError("Ange en länk som börjar med http:// eller https://")
            if self.path == "/kolla":
                info = hamta_info(url)
                beslut = kontrollera(info)
                svar = {"tillaten": beslut.tillaten, "text": _text(beslut, info, [
                    "Tillåten att ladda ned." if beslut.tillaten else "Nekas: materialet är inte fritt."])}
            else:
                res = ladda_ned(url, Path(data.get("mapp") or "~/Downloads/Nedis"), bool(data.get("ljud")))
                extra = [f"Sparad: {f}" for f in res.filer]
                if res.licensfil:
                    extra.append(f"Licensuppgifter: {res.licensfil}")
                svar = {"tillaten": True, "text": _text(res.beslut, res.info, extra)}
        except NedladdningNekad as e:
            svar = {"tillaten": False, "text": _text(e.beslut, e.info, [
                "Nekas: materialet är inte eget, Creative Commons eller public domain. Inget laddades ned."])}
        except Exception as e:  # visa felet i gränssnittet i stället för att krascha
            svar = {"tillaten": False, "text": f"Fel: {e}"}
        self._svara(200, json.dumps(svar, ensure_ascii=False).encode(), "application/json; charset=utf-8")


def starta(port: int = 8765) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", port), _Hanterare)
    adress = f"http://127.0.0.1:{port}/"
    print(f"Nedis körs på {adress}  (avsluta med Ctrl+C)")
    webbrowser.open(adress)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
