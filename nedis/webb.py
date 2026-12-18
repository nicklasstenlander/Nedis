"""Ett minimalt gränssnitt i webbläsaren, bara på den egna datorn (127.0.0.1)."""

from __future__ import annotations

import itertools
import json
import threading
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from . import uppskalning
from .nedladdning import ar_spellista, hamta_info, kontrollera, ladda_ned

STANDARDMAPP = "~/Downloads/Nedis"
VIDEOFILER = (".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi")

SIDA = """<!DOCTYPE html>
<html lang="sv"><head><meta charset="utf-8"><title>Nedis</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
 body{font:16px/1.5 system-ui,sans-serif;max-width:640px;margin:48px auto;padding:0 20px;color:#1d1d1f}
 h1{font-size:28px;margin:0 0 4px} h2{font-size:19px;margin:36px 0 4px} p.sub{color:#555;margin:0 0 24px}
 p.not{color:#555;font-size:14px;margin:4px 0}
 input[type=text]{width:100%;padding:10px;font-size:16px;border:1px solid #bbb;border-radius:8px;box-sizing:border-box}
 select{padding:8px;font-size:15px;border-radius:8px;border:1px solid #bbb;background:#fff}
 .rad{display:flex;gap:12px;align-items:center;margin:12px 0;flex-wrap:wrap}
 button{padding:10px 18px;font-size:16px;border:0;border-radius:8px;background:#1d1d1f;color:#fff;cursor:pointer}
 button.sek{background:#e5e5ea;color:#1d1d1f} button:disabled{opacity:.5}
 #ut{margin-top:24px;padding:16px;border-radius:8px;background:#f5f5f7;white-space:pre-wrap;display:none}
 #ut.ok{background:#e8f6ec} #ut.nej{background:#fdecec}
 #fil{display:block;width:100%;padding:28px 12px;border:2px dashed #bbb;border-radius:8px;text-align:center;
      color:#555;cursor:pointer;box-sizing:border-box} #fil.over{border-color:#1d1d1f;background:#f5f5f7}
 #installera{display:none}
 #avsluta{position:fixed;top:16px;right:16px;padding:6px 12px;font-size:14px}
</style></head><body>
<button id="avsluta" class="sek" onclick="avsluta()" title="Stäng av Nedis på datorn">Avsluta Nedis</button>
<h1>Nedis</h1>
<p class="sub">Ladda ned video, ljud eller hela spellistor. Licensen visas och sparas för varje video.</p>
<input id="url" type="text" placeholder="Klistra in länken till videon">
<div class="rad"><label><input id="ljud" type="checkbox"> Bara ljud (mp3)</label>
<label><input id="lista" type="checkbox"> Hela spellistan</label></div>
<div class="rad"><input id="mapp" type="text" value="~/Downloads/Nedis" title="Målmapp"></div>
<div class="rad"><label>AI-uppskalning
 <select id="skala"><option value="0">Av</option><option value="2">2x</option>
 <option value="3">3x</option><option value="4">4x</option></select></label>
 <label>Läge <select id="lage"><option value="snabb">Snabb</option>
 <option value="kvalitet">Kvalitet (långsam)</option></select></label></div>
<div class="rad"><button class="sek" onclick="kolla()">Visa info</button>
<button onclick="hamta()">Ladda ned</button></div>

<h2>Skala upp en video från datorn</h2>
<p class="not">Välj eller dra hit en videofil. Den skalas upp med AI enligt valen ovan (2x om AI är av)
 och sparas i målmappen. Det tar tid, ofta längre än videon är lång.</p>
<label id="fil">Välj videofil…<input id="filval" type="file" accept="video/*" hidden></label>
<div class="rad"><button id="uppknapp" onclick="ladda_upp()">Skala upp filen</button>
<button id="installera" class="sek" onclick="installera()">Installera AI-uppskalning (ca 50 MB)</button></div>
<p class="not" id="aistatus"></p>
<div id="ut"></div>
<script>
const $=id=>document.getElementById(id);
let valdFil=null;
function visa(text,klass){const ut=$('ut');ut.style.display='block';ut.className=klass||'';ut.textContent=text}
function las(b){document.querySelectorAll('button').forEach(k=>k.disabled=b)}
function val(){return {url:$('url').value,ljud:$('ljud').checked,lista:$('lista').checked,
  mapp:$('mapp').value,skala:+$('skala').value,lage:$('lage').value}}
async function folj(id){
  while(true){
    const d=await (await fetch('/status/'+id)).json();
    visa(d.text, d.klar?(d.ok?'ok':'nej'):'');
    if(d.klar){las(false);aikoll();return}
    await new Promise(r=>setTimeout(r,1000));
  }
}
async function starta(svar){
  try{const d=await (await svar).json();
    if(d.jobb){folj(d.jobb)}else{visa(d.text,d.ok?'ok':'nej');las(false)}}
  catch(e){visa('Något gick fel: '+e,'nej');las(false)}
}
function post(vag,data){return fetch(vag,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})}
function kolla(){las(true);visa('Hämtar info…');starta(post('/kolla',val()))}
function hamta(){las(true);visa('Laddar ned…');starta(post('/hamta',val()))}
function installera(){las(true);visa('Installerar…');starta(post('/installera-ai',{}))}
function ladda_upp(){
  if(!valdFil){visa('Välj en videofil först.','nej');return}
  const v=val(); las(true); visa('Laddar in '+valdFil.name+'…');
  starta(fetch('/uppskala',{method:'POST',body:valdFil,headers:{
    'X-Filnamn':encodeURIComponent(valdFil.name),'X-Skala':String(v.skala||2),
    'X-Lage':v.lage,'X-Mapp':encodeURIComponent(v.mapp)}}));
}
function valj(f){if(f){valdFil=f;$('fil').firstChild.textContent=f.name+' ('+(f.size/1e6).toFixed(1)+' MB)'}}
$('filval').onchange=e=>valj(e.target.files[0]);
const zon=$('fil');
zon.ondragover=e=>{e.preventDefault();zon.classList.add('over')};
zon.ondragleave=()=>zon.classList.remove('over');
zon.ondrop=e=>{e.preventDefault();zon.classList.remove('over');valj(e.dataTransfer.files[0])};
async function aikoll(){
  const d=await (await fetch('/ai-status')).json();
  $('installera').style.display=d.installerad?'none':'inline-block';
  $('aistatus').textContent=d.installerad?'':'AI-uppskalning behöver installeras en gång innan den kan användas.';
}
async function avsluta(){
  las(true);
  try{await post('/avsluta',{})}catch(e){}
  document.body.innerHTML='<h1>Nedis är avslutat</h1><p class="sub">Du kan stänga fliken. Starta Nedis igen från Program när du vill.</p>';
}
aikoll();
</script></body></html>"""


def _info_text(info: dict) -> str:
    if ar_spellista(info):
        entries = [e for e in info.get("entries") or [] if e]
        rader = [f"Spellista: {info.get('title', '')} ({len(entries)} videor)"]
        rader += [f"{i:3d}. {e.get('title', '')}" for i, e in enumerate(entries, 1)]
        return "\n".join(rader)
    beslut = kontrollera(info)
    return "\n".join([
        f"Titel: {info.get('title', '')}",
        f"Kanal: {info.get('uploader') or info.get('channel') or ''}",
        f"Licens: {beslut.namn}",
        *[f"• {v}" for v in beslut.villkor],
    ])


class Jobb:
    """Ett långt arbete som körs i bakgrunden; sidan frågar efter status varje sekund."""

    _nummer = itertools.count(1)

    def __init__(self) -> None:
        self.id = str(next(self._nummer))
        self.klara: list[str] = []  # färdiga rader
        self.nu = ""  # aktuell förloppsrad
        self.klar = False
        self.ok = False

    def text(self) -> str:
        return "\n".join(self.klara + ([self.nu] if self.nu else []))

    def rad(self, s: str) -> None:
        self.nu = ""
        self.klara.append(s)

    def avsluta(self, ok: bool, rad: str | None = None) -> None:
        self.nu = ""
        if rad:
            self.klara.append(rad)
        self.ok, self.klar = ok, True


JOBB: dict[str, Jobb] = {}


def starta_jobb(arbete) -> Jobb:
    jobb = Jobb()
    JOBB[jobb.id] = jobb

    def kor():
        try:
            jobb.avsluta(*arbete(jobb))
        except Exception as e:  # visa felet i gränssnittet i stället för att krascha
            jobb.avsluta(False, f"Fel: {e}")

    threading.Thread(target=kor, daemon=True).start()
    return jobb


def _hamta(data: dict):
    url = (data.get("url") or "").strip()
    if not url.startswith(("http://", "https://")):
        raise ValueError("Ange en länk som börjar med http:// eller https://")
    skala = int(data.get("skala") or 0)
    ljud = bool(data.get("ljud"))
    if skala and ljud:
        raise ValueError("AI-uppskalning fungerar bara på video. Avmarkera Bara ljud eller stäng av AI.")
    if skala and not uppskalning.hitta_realesrgan():
        raise ValueError("AI-uppskalning är inte installerad. Klicka på Installera AI-uppskalning först.")

    def arbete(jobb: Jobb):
        def logg(s):
            jobb.nu = s
        res = ladda_ned(url, Path(data.get("mapp") or STANDARDMAPP), ljud,
                        bool(data.get("lista")), logg=logg)
        if res.ar_spellista:
            jobb.rad(f"Spellista: {res.titel}")
        for f in res.filer:
            jobb.rad(f"Sparad: {f.sokvag.name}  [{f.licens.namn}]")
        if res.misslyckade:
            jobb.rad(f"{res.misslyckade} video(r) kunde inte laddas ned.")
        if skala:
            for f in res.filer:
                ny = uppskalning.uppskala(f.sokvag, skala, data.get("lage") or "snabb", logg=logg)
                jobb.rad(f"Uppskalad: {ny.name}")
        if res.filer:
            jobb.rad(f"Mapp: {res.filer[0].sokvag.parent}")
        return bool(res.filer), None if res.filer else "Inget laddades ned."

    return arbete


def _ledigt_namn(sokvag: Path) -> Path:
    if not sokvag.exists():
        return sokvag
    for i in itertools.count(2):
        kandidat = sokvag.with_name(f"{sokvag.stem} ({i}){sokvag.suffix}")
        if not kandidat.exists():
            return kandidat


class _Hanterare(BaseHTTPRequestHandler):
    def log_message(self, *a):  # håll terminalen ren
        pass

    def _svara(self, kod: int, kropp: bytes, typ: str) -> None:
        self.send_response(kod)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(kropp)))
        self.end_headers()
        self.wfile.write(kropp)

    def _json(self, data: dict) -> None:
        self._svara(200, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def _jobb(self, jobb: Jobb) -> None:
        self._json({"jobb": jobb.id})

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._svara(200, SIDA.encode(), "text/html; charset=utf-8")
        elif self.path == "/ping":
            self._json({"nedis": True})
        elif self.path == "/ai-status":
            self._json({"installerad": uppskalning.hitta_realesrgan() is not None})
        elif self.path.startswith("/status/") and self.path[8:] in JOBB:
            j = JOBB[self.path[8:]]
            self._json({"text": j.text(), "klar": j.klar, "ok": j.ok})
        else:
            self._svara(404, b"", "text/plain")

    def do_POST(self):
        if self.path == "/avsluta":
            self._json({"ok": True})
            # shutdown() väntar på serve_forever, så det måste ske i en annan tråd
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if self.path not in ("/kolla", "/hamta", "/uppskala", "/installera-ai"):
            return self._svara(404, b"", "text/plain")
        try:
            if self.path == "/uppskala":
                return self._jobb(self._ta_emot_fil())
            langd = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(langd) or b"{}")
            if self.path == "/kolla":
                url = (data.get("url") or "").strip()
                if not url.startswith(("http://", "https://")):
                    raise ValueError("Ange en länk som börjar med http:// eller https://")
                return self._json({"ok": True, "text": _info_text(hamta_info(url, bool(data.get("lista"))))})
            if self.path == "/installera-ai":
                def installera(jobb: Jobb):
                    uppskalning.installera(logg=jobb.rad)
                    return True, "Klart. Nu kan du använda AI-uppskalning."
                return self._jobb(starta_jobb(installera))
            return self._jobb(starta_jobb(_hamta(data)))
        except Exception as e:
            self._json({"ok": False, "text": f"Fel: {e}"})

    def _ta_emot_fil(self) -> Jobb:
        """Tar emot en uppladdad video, sparar den i målmappen och startar uppskalningen."""
        namn = Path(unquote(self.headers.get("X-Filnamn", "video.mp4"))).name or "video.mp4"
        skala = int(self.headers.get("X-Skala", 2))
        lage = self.headers.get("X-Lage", "snabb")
        mapp = Path(unquote(self.headers.get("X-Mapp", STANDARDMAPP)) or STANDARDMAPP).expanduser()
        langd = int(self.headers.get("Content-Length", 0))
        if Path(namn).suffix.lower() not in VIDEOFILER:
            # läs ändå bort kroppen så att anslutningen inte hänger
            self.rfile.read(langd)
            raise ValueError(f"Välj en videofil ({', '.join(VIDEOFILER)}).")
        if not uppskalning.hitta_realesrgan():
            self.rfile.read(langd)
            raise ValueError("AI-uppskalning är inte installerad. Klicka på Installera AI-uppskalning först.")
        mapp.mkdir(parents=True, exist_ok=True)
        kopia = _ledigt_namn(mapp / namn)
        kvar = langd
        with open(kopia, "wb") as ut:
            while kvar > 0:
                bit = self.rfile.read(min(kvar, 1 << 20))
                if not bit:
                    break
                ut.write(bit)
                kvar -= len(bit)
        if kvar:
            kopia.unlink(missing_ok=True)
            raise ValueError("Uppladdningen avbröts.")

        def arbete(jobb: Jobb):
            jobb.rad(f"Inläst: {kopia.name} ({langd / 1e6:.1f} MB)")

            def logg(s):
                jobb.nu = s
            ny = uppskalning.uppskala(kopia, skala, lage, malfil=_ledigt_namn(uppskalning.malfil_for(kopia, skala)),
                                      logg=logg)
            return True, f"Uppskalad: {ny.name}\nMapp: {ny.parent}"

        return starta_jobb(arbete)


def kor_redan(port: int) -> bool:
    """Sant om Nedis redan är igång på porten (t.ex. om appen öppnas en gång till)."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/ping", timeout=2) as svar:
            return json.load(svar).get("nedis") is True
    except Exception:
        return False


def starta(port: int = 8765, oppna: bool = True) -> None:
    adress = f"http://127.0.0.1:{port}/"
    if kor_redan(port):
        print(f"Nedis körs redan på {adress}")
        if oppna:
            webbrowser.open(adress)
        return
    server = ThreadingHTTPServer(("127.0.0.1", port), _Hanterare)
    print(f"Nedis körs på {adress}  (avsluta med Ctrl+C eller knappen Avsluta Nedis)", flush=True)
    if oppna:
        webbrowser.open(adress)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
