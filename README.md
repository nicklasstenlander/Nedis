# Nedis

En enkel nedladdare för video, ljud och hela spellistor, med [yt-dlp](https://github.com/yt-dlp/yt-dlp) under huven. Fungerar med YouTube, Vimeo, Internet Archive, Wikimedia Commons, SoundCloud med flera.

För varje video visar Nedis vilken licens källan anger och sparar den i en `.licens.txt` bredvid filen. Licensen är bara information och stoppar ingen nedladdning.

> **Ditt ansvar:** Du ansvarar själv för att du har rätt att ladda ned och använda materialet, och för att följa villkoren på sajten du hämtar från. YouTubes villkor tillåter till exempel i regel inte nedladdning utanför deras egna funktioner.

## Licensinformation

Nedis tolkar licensen i källans metadata och visar den som:

- **Eget material**: kanalen finns i din lista över egna kanaler (se nedan).
- **Creative Commons**: BY, BY-SA, BY-NC, BY-ND och kombinationer, med villkoren utskrivna (t.ex. att NC inte får användas kommersiellt).
- **Public domain / CC0**.
- **Ej fri licens / Ingen licens angiven**: räkna med att materialet är upphovsrättsskyddat.

`.licens.txt` innehåller titel, upphovsperson, källa och licens, vilket är det du behöver för att ange källan enligt CC-licenserna.

## Installera

Kräver Python 3.11+, [ffmpeg](https://ffmpeg.org/) (för att slå ihop bild och ljud samt göra mp3) och [Deno](https://deno.com/). YouTube kräver sedan november 2025 att yt-dlp kan köra JavaScript, och Deno är den motor yt-dlp rekommenderar. Utan den kan många YouTube-videor saknas eller misslyckas.

```bash
# macOS
brew install python ffmpeg deno

git clone https://github.com/nicklasstenlander/Nedis.git
cd Nedis
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
```

### Uppdatera

YouTube ändras ofta, så håll yt-dlp uppdaterad:

```bash
cd ~/Nedis && source .venv/bin/activate
git pull
pip install -U -e .
brew upgrade deno
```

## Använda

Enkelt gränssnitt i webbläsaren (körs bara på din egen dator):

```bash
nedis gui
```

### Nedis som app på Macen

Kör detta en gång i terminalen (med din Python-miljö aktiv):

```bash
nedis skapa-app
```

Då skapas **Nedis.app** i Program (eller `~/Applications` om Program inte går att skriva i). Sedan räcker det att dubbelklicka på Nedis, eller söka efter Nedis med Spotlight, så öppnas gränssnittet i webbläsaren. Du kan också dra appen till Dock.

- Nedis körs i bakgrunden utan ikon i Dock. Stäng av med knappen **Avsluta Nedis** uppe till höger i gränssnittet.
- Har du stängt fliken öppnar du appen igen, så kommer fönstret tillbaka.
- Appen använder Python-miljön du körde `nedis skapa-app` från. Flyttar eller gör du om miljön (t.ex. `.venv`) kör du `nedis skapa-app` igen.
- Om något går fel finns loggen i `~/Library/Logs/Nedis.log`.

Eller från terminalen:

```bash
nedis kolla https://www.youtube.com/watch?v=...          # visa titel och licens
nedis kolla --spellista https://www.youtube.com/playlist?list=...   # visa innehållet i en spellista
nedis https://www.youtube.com/watch?v=...                # ladda ned video (mp4)
nedis https://www.youtube.com/watch?v=... --ljud         # bara ljud (mp3)
nedis https://www.youtube.com/playlist?list=... --spellista   # hela spellistan
nedis https://... --mapp ~/Filmer                        # välj mapp (standard ~/Downloads/Nedis)
```

En spellista hamnar i en egen undermapp med spellistans namn, och filerna numreras i listans ordning. Om en video i listan inte går att hämta (privat, borttagen) hoppas den över och resten laddas ned.

Utan `--spellista` hämtas bara den enskilda videon, även om länken innehåller `list=`.

## AI-uppskalning

Nedis kan skala upp video med AI ([Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN)), både direkt efter en nedladdning och för videofiler du redan har på datorn. Allt körs lokalt. På en Mac med Apple Silicon används grafikkretsen.

Installera AI-delen en gång (hämtar ca 50 MB till `~/.local/share/nedis/realesrgan`), eller klicka på knappen i `nedis gui`:

```bash
nedis installera-ai
```

Sedan:

```bash
nedis uppskala ~/Filmer/semester.mp4               # 2x, sparas som "semester (AI 2x).mp4"
nedis uppskala film.mp4 --skala 4 --lage kvalitet  # 4x med den skarpare (långsammare) modellen
nedis https://... --ai 2                           # ladda ned och skala upp
```

I `nedis gui` väljer du AI-uppskalning (2x, 3x, 4x) och läge, och kan välja eller dra in en videofil från datorn under **Skala upp en video från datorn**. Filen kopieras till målmappen och den uppskalade versionen hamnar bredvid.

- **Snabb** (`realesr-animevideov3`): passar det mesta och går flera gånger fortare.
- **Kvalitet** (`realesrgan-x4plus`): skarpare på filmat material men mycket långsammare.

Räkna med att det tar tid, ofta längre än videon är lång, och att det tillfälligt behövs gott om diskutrymme för bilderna. Ljudet följer med oförändrat. AI:n hittar på detaljer som ser rimliga ut; den återskapar inte det som faktiskt fanns.

## Egna kanaler

Skapa filen `~/.config/nedis/egna_kanaler.txt` (eller peka ut en annan med miljövariabeln `NEDIS_EGNA`) med en kanal per rad:

```
# Mina kanaler
UCxxxxxxxxxxxxxxxxxxxxxx
@minkanal
https://www.youtube.com/@minandrakanal
```

`nedis egna` visar var filen ska ligga.

## Tester

```bash
pip install -e ".[test]"
pytest
```
