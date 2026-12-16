# Nedis

En enkel nedladdare för video och ljud som **inte är upphovsrättsskyddat**: ditt eget material, Creative Commons och public domain. Nedis kontrollerar licensen innan något laddas ned och vägrar annars.

Under huven används [yt-dlp](https://github.com/yt-dlp/yt-dlp), så det fungerar med YouTube, Vimeo, Internet Archive, Wikimedia Commons, PeerTube, SoundCloud med flera, så länge sidan anger en licens.

## Så avgör Nedis vad som är tillåtet

1. **Eget material**: kanalen finns i din lista över egna kanaler (se nedan). Då laddas videon ned oavsett licens.
2. **Creative Commons**: källan anger en CC-licens (BY, BY-SA, BY-NC, BY-ND och kombinationer). Villkoren visas, t.ex. att NC inte får användas kommersiellt.
3. **Public domain / CC0**: tillåts.
4. **Allt annat nekas**, även när ingen licens anges alls. Nedis litar bara på licensfältet i källans metadata, inte på vad som står i beskrivningstexten.

Bredvid varje nedladdad fil sparas en `.licens.txt` med titel, upphovsperson, källa och licens, så att du har det som behövs för att ange källan (krävs för alla CC-licenser).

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
nedis kolla https://www.youtube.com/watch?v=...     # visa bara licensen
nedis https://www.youtube.com/watch?v=...           # ladda ned video (mp4)
nedis https://www.youtube.com/watch?v=... --ljud    # bara ljud (mp3)
nedis https://... --mapp ~/Filmer                   # välj mapp (standard ~/Downloads/Nedis)
```

## Egna kanaler

Skapa filen `~/.config/nedis/egna_kanaler.txt` (eller peka ut en annan med miljövariabeln `NEDIS_EGNA`) med en kanal per rad:

```
# Mina kanaler
UCxxxxxxxxxxxxxxxxxxxxxx
@minkanal
https://www.youtube.com/@minandrakanal
```

`nedis egna` visar var filen ska ligga.

## Begränsningar i version 0.1

- En video i taget, spellistor stöds inte än.
- Licensen bedöms utifrån vad sajten själv anger. Den som laddade upp kan ha angett fel licens, så du ansvarar fortfarande för hur materialet används.
- YouTubes villkor tillåter i regel inte nedladdning utanför deras egna funktioner, även för CC-material. Kontrollera villkoren för den sajt du hämtar från.

## Tester

```bash
pip install -e ".[test]"
pytest
```
