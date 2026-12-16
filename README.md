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

Kräver Python 3.10+ och [ffmpeg](https://ffmpeg.org/) (för att slå ihop bild och ljud samt göra mp3).

```bash
# macOS
brew install python ffmpeg

git clone https://github.com/nicklasstenlander/Nedis.git
cd Nedis
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
```

## Använda

Enkelt gränssnitt i webbläsaren (körs bara på din egen dator):

```bash
nedis gui
```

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
