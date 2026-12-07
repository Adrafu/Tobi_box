# Schneller Start S0: Review der Verträge (Goldfisch)

Stand 07.12. · Prüfer ohne Vorwissen · Gegenstand: Commit `eca5733` (Verträge, `fundstellen.md`, `docs/betrieb/schneller-start.md`, `box/tools/testkopie.py`) gegen `docs/designs/schneller-start.md` (Rev. 3.1) und `resolve.md` (R1 bis R6, P1 bis P45). Gelesen wurden die Diffs und die geänderten Stellen; `box/config/tobibox.toml*`, `*.pw` und `include/config.h` blieben ungelesen.

## Zählung

| Stufe | Anzahl |
|---|---|
| hoch | 1 (V-1) |
| mittel | 6 (V-2 bis V-7) |
| niedrig | 8 (V-8 bis V-15) |

Gesamteindruck: Die Tabelle aus Abschnitt 7 ist vollständig umgesetzt, die Verträge sagen fast überall dasselbe wie Design und resolve.md, die Änderungen sind additiv. Das Hauptproblem ist ein falsch getypter Feldname in `core-interface.md` (V-1). Danach folgen drei Stellen, an denen S1 raten müsste (V-2 bis V-4).

## Befunde

### V-1 · hoch · `Serie.kopie_art` ist ein einzelner Wert, gebraucht wird einer je Folge

- **Stelle:** `docs/protocol/core-interface.md`, 3.8 `Serie` (Zeile „(07.12., Schneller Start) `kopie_art: Literal["kapitel","abschnitte"] | None` (Standard `None`: Folge ohne Kopie)“) und Abschnitt 9, Punkt 12 („Gilt nur, wenn die Kopie spielt (`Serie.kopie_art` gesetzt)“).
- **Befund:** Eine `Serie` hat viele Folgen. Nur einige haben eine Kopie, und sie können verschiedene Arten haben. Der Typ ist trotzdem ein einzelner Wert („Folge ohne Kopie“ ist eine Aussage über eine Folge, nicht über die Serie). Die Nachbarfelder `start_s` und `kapitel_nr` sind richtig je Folge (`Mapping[str, …]`). Design 5.3 sagt „die Bibliothek merkt sich je Folge `kopie_art` und `start_s`“. `fundstellen.md` Zeile 77 plant `kopie_art: Mapping[str, str]`. Vertrag und Fundstellen widersprechen sich also.
- **Folge:** S1 baut entweder nach dem Vertrag und kann Folgen ohne Kopie in einer Serie mit Kopie-Folgen nicht unterscheiden, oder nach den Fundstellen und weicht vom Vertrag ab. Die Knöpfe (Abschnitt 6) hängen direkt daran.
- **Vorschlag:** `kopie_art: Mapping[str, Literal["kapitel","abschnitte"]]` (Name der Folge → Art; Folge ohne Eintrag: keine Kopie, Standard leer). In Punkt 12 „Serie.kopie_art hat einen Eintrag für die Folge“. Im Kopf der Änderung (ci Zeile 13) und in Design 7 („`kopie_art`, `start_s` je Folge“) angleichen.

### V-2 · mittel · `Ziel.lesezeichen_position_s`: „wirksame“ oder „gespeicherte“ Position, Standardwert

- **Stelle:** `docs/designs/schneller-start.md`, Tabelle 7, Zeile `core-interface.md` („`Ziel.lesezeichen_position_s` (wirksame Position)“); `fundstellen.md` Zeilen 130 und 131 (Docstring „wirksame Position nach Rücksprung“, `pointer.ruecksprung(zg.position_s)`, Standard `0.0`); dagegen `core-interface.md` 3.8, 6.3, `data-model.md`, Design 5.6 und P36 („gespeicherte Position“, Standard `None`).
- **Befund:** Rev. 3.1 hat 5.6 auf P36 umgestellt, aber die Tabelle 7 nicht. Sie ist die Abnahmeliste für S0 und widerspricht dem Vertrag. In `fundstellen.md` stehen die Zeilen 130 und 131 noch im alten Sinn. Der „Nachtrag“ am Ende sagt P36 nur für die Position, nennt aber den Standardwert (`0.0` oder `None`) nicht. Der Vertrag `float | None` unterscheidet „nicht gesetzt“ von „0 s“, die Fundstellen nicht.
- **Folge:** Ein Bauer, der Tabelle 7 oder Zeile 131 liest, rechnet mit der Position nach Rücksprung. Das ist genau der Fehler, den P36 beseitigt (Rücksprung doppelt).
- **Vorschlag:** In Tabelle 7 „(gespeicherte Position, P36)“. In `fundstellen.md` Zeilen 130/131 korrigieren und den Standardwert `None` eintragen (oder im Vertrag auf `0.0` ändern, aber eines von beiden).

### V-3 · mittel · Rückweg und „welche Fassung gilt“ sind im Vertrag nicht tragfähig

- **Stelle:** `core-interface.md` 3.8 (`start_s`: „nur für Folgen aus Stücken“) gegen 6.3 Punkt 5 „Rückweg“ und `data-model.md` Abschnitt 3 („Rückweg, wenn die Box wieder das Original nimmt und `stuecke.json` lokal noch vorliegt: Position = `start_s[k]` + Position im Stück“); `fundstellen.md` B4.
- **Befund:** Beim Rückweg gilt gerade das Original. Dann gibt es nach dem Vertrag kein `Serie.start_s` für diese Folge, die Sitzung hat die Zahlen für die Rückrechnung nicht. Außerdem gibt es kein Merkmal, welche Fassung (Original oder Stücke) `Serie.tracks[folge]` gerade ist. Der Übertrag („Track 0, Position ab `start_s` von Stück 2“) darf nur bei Stücken laufen, sonst wird ein echter Zeiger im Original falsch umgerechnet. B4 nennt beides. Die Entscheidungen P35 bis P45 und der Nachtrag lösen es nicht. Der Vertrag sagt nur indirekt, dass die Fassung „Stücke“ gilt, wenn `kopie_art` einen Eintrag hat (und das ist wegen V-1 selbst unklar).
- **Folge:** S1 muss den Mechanismus erfinden. Fehler hier verschieben ein Lesezeichen um bis zu Stunden.
- **Vorschlag:** In 3.8 festlegen: `kopie_art[folge]` und `start_s[folge]` stehen **genau dann**, wenn die Fassung „Stücke“ gilt. Für den Rückweg ein zweites Feld, z. B. `kopie_start_s` (oder `start_s` auch bei Original-Fassung, mit `kopie_art` als Fassungs-Marke). Eine der Möglichkeiten wählen und in 6.3 Punkt 1 den Satz „nur wenn die Fassung Stücke gilt“ ergänzen.

### V-4 · mittel · Gültigkeitsregeln von `stuecke.json` stehen nur im Skript, nicht im Vertrag

- **Stelle:** `docs/data-model.md`, Abschnitt 5, Absatz „Die Box prüft beim Lesen …“ gegen `box/tools/testkopie.py`, `pruefe_stuecke`.
- **Befund:** Der Vertrag nennt: gültiges JSON, `v` = 1, bekannte `kopie_art`, `quelle` und `stuecke` „wie oben“, `datei` fortlaufend, `kapitel` nur bei `kapitel`. Das Skript prüft zusätzlich: `start_s` gleich der Summe der Dauern vor dem Stück (Toleranz 0,01 s), `dauer_s` und `bytes` größer 0, `kapitel` nicht fallend und ab 1, bei `kapitel` ein **String** als `titel`, `kbit` positiv oder `null`. Der Vertrag erlaubt `titel` `null` (Tabelle: „string oder `null`“), das Skript lehnt es bei `kapitel` ab. HA weiß nicht, was es schreiben soll, wenn ein Kapitel keinen Titel hat. Kein Dokument sagt, ob die Box `start_s` gegen die Summe prüft und mit welcher Toleranz.
- **Folge:** Box (S1), HA (S2) und Skript prüfen verschieden. Eine Box, die strenger prüft als HA schreibt, hält eine Kopie für ungültig und fällt unbemerkt aufs Original zurück. Genau das Verhalten, das S1/S2 unabhängig bauen sollen, ist dann nicht vorhersagbar.
- **Vorschlag:** Die Prüfliste ausdrücklich in `data-model.md` Abschnitt 5 aufschreiben (je Regel: Box prüft ja/nein; Toleranz für `start_s`; `titel` bei `kapitel` Pflicht-String, bei Kapitel ohne Titel „Kapitel N“ o. ä.; `kapitel` nicht fallend). Das Skript danach daran ausrichten.

### V-5 · mittel · `auswahl-je-box.md`: Platzrechnung „Größen aus `stuecke.json`“ erfunden und widersprüchlich

- **Stelle:** `docs/designs/auswahl-je-box.md`, Absatz „Box-Kopien im Plan (07.12., …)“: „`_schluessel_eintrag` rechnet je Folge mit Kopie nur die Stücke (`.box/<folge>/…` laut `stuecke.json` …); die Platzrechnung nimmt die Größen aus `stuecke.json` und, solange die Kopie nicht lokal ist, die `bytes` von HA nur als Schätzung.“
- **Befund:** Design 5.3 sagt nur „nur die Stücke“. `mqtt-v1.md` 3.9 sagt weiter: `bytes` ist eine Schätzung „nur zur Anzeige; die Box rechnet mit den echten Größen aus ihrem `--list-only`-Lauf“. Die Quellenliste des Plans (`--list-only`) enthält die Dateien unter `.box/<folge>/` mit Größen. Die `stuecke.json` auf dem NAS ist beim Planen noch nicht lokal. Die neue Fassung schreibt eine zweite, im Design nicht stehende Quelle der Größen (und einen Rückfall auf `bytes`) hinein.
- **Folge:** S1 kann den Plan nach Design (Größen aus der Quellenliste) oder nach diesem Absatz (Datei lesen) bauen. Beide geben bei halber Kopie verschiedene Summen.
- **Vorschlag:** Den Satz streichen oder ersetzen durch „Größen aus der Quellenliste des Laufs (`quelle.dateien`), wie für alle Dateien; nur Stücke, nie das Original“. `bytes` von HA bleibt reine Anzeige.

### V-6 · mittel · ws: Fähigkeit `boxkopie` und die Gründe in der Anzeige sind nicht vollständig festgelegt

- **Stelle:** `docs/protocol/ha-websocket-v1.md`, 14.1 (Zeile `boxkopie`), 14.2 (Folge-Objekt `boxkopie`), 14.7; gegen Design 4.4 (P44), 8, 9 (E7).
- **Befund:** (a) P44 (Design 4.4): Ohne `ffprobe` gibt es keine Fähigkeit `boxkopie`. Die Zeile in 14.1 nennt nur `ffmpeg` (`libmp3lame`, `silencedetect`, `segment`). (b) Design 9 und die Zeile in 14.1 sagen, bei fehlender Fähigkeit stehe der „Grund in der Anzeige“. Es gibt aber keinen Kanal dafür: Das Feld `boxkopie` im Folge-Objekt gibt es nur mit `zustand`; ohne Fähigkeit liefert HA das Feld nicht (oder doch?). (c) `grund` ist als freier String beschrieben. Bekannt sind aus dem Design `unplausibel`, `kein_speicher`, `zeitgrenze`, `ohne_lautheit`. Die Texte in `strings.json` und `texte.js` brauchen eine geschlossene Liste.
- **Folge:** S2 erfindet die Liste der Gründe und den Weg für „ffmpeg kann es nicht“. Das Frontend kann sie nicht unabhängig bauen.
- **Vorschlag:** In 14.1 `ffprobe` aufnehmen. In 14.2 die Gründe aufzählen (mindestens die vier genannten plus ein Wert für „ffmpeg kann es nicht“, falls das Feld dafür dienen soll), und festlegen, ob der Grund bei fehlender Fähigkeit in `hello` (z. B. als Feld) oder gar nicht angezeigt wird.

### V-7 · mittel · Öffentliches Repo: Tailnet-Hostname in den Commit-Metadaten

- **Stelle:** `git show eca5733`, Zeile „Author“; betrifft alle 232 Commits dieses Autors (nicht neu mit `eca5733`).
- **Befund:** Die Autor-E-Mail enthält einen Rechnernamen und den Tailnet-Namen (`….ts.net`). Die Regel in `CLAUDE.md` verbietet Hostnamen im öffentlichen Repo. Im Inhalt des Commits (Dateien) habe ich nichts gefunden: keine Namen der Kinder oder der Partnerin, keine Passwörter, WLAN-Namen, IP-Adressen, Adressen oder URLs. Der Diff enthält nur `tailscale-nas.md` als Dateiverweis.
- **Folge:** Der Name ist über die Commit-Liste jedes Klons lesbar. Er ist ein Hinweis auf das Netz der Familie.
- **Vorschlag:** `git config user.email` künftig auf eine neutrale Adresse (z. B. die `noreply`-Adresse von GitHub) setzen. Für die Altlast entscheidet Tobias, ob ein Umschreiben der Historie den Aufwand wert ist; es ändert alle Commit-IDs, die in `CLAUDE.md` und den Dokumenten stehen.

### V-8 · niedrig · Falscher Abschnittsverweis in der Betriebsanleitung

- **Stelle:** `docs/betrieb/schneller-start.md`, Abschnitt 4, erster Satz („rsync-Dienst des NAS (`tailscale-nas.md`, Abschnitt 3)“).
- **Befund:** In `tailscale-nas.md` ist Abschnitt 3 „QNAP: Tailscale-App und myQNAPcloud“, der rsync-Server ist Abschnitt 4.
- **Vorschlag:** „Abschnitt 4“.

### V-9 · niedrig · Namenskollision „Schneller Start“

- **Stelle:** `docs/betrieb/pi-installation.md` (neuer Absatz „Reihenfolge (Schneller Start, 07.12.)“) und Dateiname `docs/betrieb/schneller-start.md`.
- **Befund:** Dieselbe Datei beschreibt weiter den Schalter `--schneller-start an|aus` (Startzeit, `auto_initramfs=0`) mit dem Verweis „siehe ‚Startzeit‘“. Zwei verschiedene Dinge heißen „Schneller Start“. Ein Leser, der „Schneller Start“ sucht, findet beides.
- **Vorschlag:** Den Absatz in `pi-installation.md` und den Titel der neuen Anleitung klarer benennen („Schneller Start langer Hörspiele“ / „Box-Kopien“).

### V-10 · niedrig · `mqtt-v1.md`: veraltete Stellen nach P41 und ein missverständlicher Satz

- **Stelle:** `docs/protocol/mqtt-v1.md` Zeile 280 (Beispiel `"box_faehig": ["gehoert"]`); Tabellenzeile `box_faehig` („Fehlt bei einer Box ohne Stufe B“); Kopf der Änderung („deshalb sendet HA `kopien` erst, wenn mindestens eine Box `boxkopie` meldet“).
- **Befund:** Nach P41 meldet die Box `boxkopie` immer, das Beispiel zeigt es nicht. „Fehlt bei einer Box ohne Stufe B“ stimmt für Boxen mit S1 nicht mehr (nur für ältere). Der Satz „sendet `kopien` erst, wenn …“ lässt sich als Dauerbedingung lesen. P21 sagt: Die Voraussetzungen gelten nur fürs Neu-Anlegen, nie fürs Entfernen aus `kopien`. Der Absatz zu `bytes` und `kopien` im selben Dokument stellt das richtig; der Kopf nicht.
- **Vorschlag:** Beispiel auf `["gehoert","boxkopie"]`; „Fehlt bei einer Box ohne diese Software“; im Kopf „baut Kopien und nimmt Folgen **neu** in `kopien` auf, erst wenn …“.

### V-11 · niedrig · `fundstellen.md`: ältere Einträge widersprechen den Verträgen

- **Stelle:** `docs/egm/schneller-start/fundstellen.md`, Zeile 77 (`kapitel: Mapping[…]`; im Vertrag und in P40 heißt es `kapitel_nr`), Zeile 3 (Stand „Rev. 3“, „P1 bis P34“), Zeilen 130/131 (siehe V-2), B4.
- **Befund:** Der „Nachtrag“ am Ende sagt, er gehe den früheren Einträgen vor. Er berichtigt aber nicht alle (Name `kapitel_nr`, Standard von `lesezeichen_position_s`, V-1). Ein Bauer, der die Tabelle zeilenweise abarbeitet, trifft die alte Fassung zuerst.
- **Vorschlag:** Die betroffenen Zeilen direkt ändern (Nachtrag nur für das, was nicht in eine Zeile passt).

### V-12 · niedrig · Versionsstand und kleine Unstimmigkeiten im Design

- **Stelle:** Design Kopf (Zeile „Rev. 3 · 07.12.“), Verträge („Rev. 3“ als Grundlage), Design 4.4 (Tabelle „nach einigen Sekunden“ gegen Text „10 s nach dem Veröffentlichen“).
- **Befund:** Das Design ist jetzt Rev. 3.1; die Verträge zitieren Rev. 3 und tragen doch Inhalte aus 3.1 (P35 bis P45). Die Tabelle 7 wurde bei der Umstellung auf 3.1 nicht mitgeführt (V-2).
- **Vorschlag:** In den Verträgen „Rev. 3.1“ nennen; in der Tabelle von 4.4 „10 s“ statt „einigen Sekunden“.

### V-13 · niedrig · Kleine Festlegungen ohne Quelle in Design oder resolve.md

- **Stelle:** `data-model.md` 1.6, `stand.ohne_kopie_seit`: Schlüsselform `"<ordner>/<folge>"`, „geführt nur bei `zeit_ok`“, „fehlt das Feld, beginnt die Frist neu“, ISO-Zeit UTC. P39 legt nur den Ort fest. Weiter: `mqtt-v1.md` 3.9 und `data-model.md` zu `kopien: []` (leere Liste gültig oder nicht? `fundstellen.md` lässt es offen). `stuecke[].datei`: „drei Stellen, ab 1000 Stücken vier“ lässt offen, ob dann alle Stücke vierstellig heißen (sonst sortiert `1000.mp3` vor `999.mp3`).
- **Befund:** Die Vorschläge sind vernünftig. Sie sind aber Festlegungen der Vertragsschreiber, nicht der Projektleitung. Besonders „nur bei `zeit_ok`“ ist ein Verhalten (ohne vertrauenswürdige Uhr wird die 24-Stunden-Frist nie gestartet).
- **Vorschlag:** In `resolve.md` als P46 festhalten (oder streichen); `kopien: []` ausdrücklich regeln; Namen bei mehr als 999 Stücken ausdrücklich: alle vierstellig.

### V-14 · niedrig · P36 ändert einen von Tobias angenommenen Satz

- **Stelle:** `resolve.md` P36 („Ersetzt in P24 ‚erst Rücksprung, dann Übertrag‘ und ‚wirksame Position‘“), `core-interface.md` 6.3 („ersetzt ‚erst Rücksprung, dann Übertrag‘“).
- **Befund:** P24 stand im von Tobias angenommenen Design (Rev. 3). Der Kopf von Rev. 3.1 nennt P36 „keine neue Entscheidung von Tobias“. Fachlich ist P36 gut begründet (sonst wirkt der Rücksprung doppelt, fundstellen B2). Es ist aber eine Verhaltensänderung für den Zeigerübertrag.
- **Vorschlag:** Nur Hinweis: Tobias bei der nächsten Gelegenheit kurz informieren, dass P36 den Satz aus P24 ersetzt.

### V-15 · niedrig · `Serie.dauern` bei Stücken nicht festgelegt

- **Stelle:** `core-interface.md` 3.8 (Absatz zu Folgen aus Stücken); `data-model.md` 5; Design P45.
- **Befund:** Die Dauern der Stücke stehen in `stuecke.json`. Ob `Serie.dauern[folge]` daraus gefüllt wird (statt aus `audiodauer`/MPD) und was die Restregel nimmt, steht nicht im Vertrag. P45 sagt es nur für die Tests. Das Design 5.6 Punkt 2 benutzt die Dauer des Stücks für die Restregel.
- **Vorschlag:** In 3.8 einen Satz: `dauern[folge]` ist bei Stücken die `dauer_s` aus `stuecke.json`.

## Prüfpunkt 1: Vollständigkeit der Tabelle in Abschnitt 7

Jede Zeile steht in den Verträgen (nur `technik.js` fehlt bewusst, S2):

| Zeile aus Abschnitt 7 | Fundort | Stand |
|---|---|---|
| `data-model.md`: 5 (`.box`, `stuecke.json` mit `kapitel`, Folge aus Stücken), 5a (`boxkopie`, `uebertrage_folge`, `loesche_folge`, `bereinige`), Papierkorb-Größe, 3 `resume.json`, 1.6 und 10, 11, `teilfolgen.json`, `auswahl.json` (`kopien`, Zeitpunkt) | `data-model.md` (Änderungskopf, 1.6-Tabelle, 1.6 `auswahl.json`, Abschnitt 3, 5, 5a, 9, 10, 11, Festlegung 33) | vorhanden |
| `mqtt-v1.md`: 3.9 (`kopien`, `bytes`, `auswahl_id`, Bündeln), 3.3 (`folge.track`, `box_faehig`) | `mqtt-v1.md` Kopf, 3.3, 3.9, Abschnitt 5 Spiegelmodus | vorhanden |
| `core-interface.md`: 3.8 `Serie`/`Ziel`, 6.3 Übertrag, Fassung bleibt, 9 Punkt 12 Knöpfe, `abschnitt_auto` | `core-interface.md` Kopf, 3.8, 6.3, 9 | vorhanden (V-1, V-3) |
| `ha-websocket-v1.md`: 14.1/3.1, 14.2/14.7, 14.8, Befehl 45, `hello.grenzen` | `ha-websocket-v1.md` | vorhanden (V-6) |
| `box-software.md`: F6, D6, Verweis | vorhanden | |
| `spielen-waehrend-sync.md`: 5.2/5.3 | vorhanden | |
| `auswahl-je-box.md`: Filter, Plan, Löscharten `r` und `k`, zwei Summen, R1, `weicht_ab` | vorhanden | (V-5) |
| `gehoert.md`: `folge_dauer_s`, Track | vorhanden (auch 3.3 `box_faehig`) | |
| `hoerkopie.py` Modulkopf | vorhanden | |
| `technik.js` | **bewusst S2** | |
| `docs/betrieb/`: Einspielreihenfolge, Betriebsregel neue Box, Rechte `.box` | `schneller-start.md`, `pi-installation.md` | vorhanden (V-8, V-9) |

## Prüfpunkte 2 und 3: Treue und innere Stimmigkeit

Vorrang später gegen früher (P36 vor P24, R6 vor P12, P37 vor P22/P29, P21, P28, P38 bis P45) ist in den Verträgen richtig angewendet. Additivität:

- **Box alt, HA neu:** HA sendet `kopien` erst, wenn eine Box `boxkopie` meldet. Eine alte Box ignoriert `kopien` (der Parser `_parse_eintrag` liest nur bekannte Schlüssel). Sie würde `.box/` mitholen. Das wird als Betriebsregel behandelt (Betriebsanleitung 3, Risiken in 10).
- **Box neu, HA alt:** keine `kopien`, kein `.box/` (und im Spiegelmodus schließt der Filter `.box/` aus, P35). `box_faehig` mit unbekanntem Wert wird von der HA-Integration ignoriert (`mqtt.py` prüft nur `"gehoert" in faehig`).
- **`schema_version`, `v`** bleiben. Neue Felder sind optional und werden nur geschrieben, wenn sie einen Wert haben.

Gleiche Feldnamen in allen Verträgen: `kopien`, `stuecke.json`, `kopie_art`, `start_s`, `kapitel`, `kapitel_nr`, `boxkopie` (drei verschiedene Orte, richtig unterschieden: Store, `box_faehig`, Fähigkeit), `boxkopie_schlange`, `ohne_kopie_seit`, `abschnitt_auto`, `lesezeichen_position_s`. Keine abweichenden Namen außer dem in V-11 (`kapitel` gegen `kapitel_nr` in den Fundstellen).

## Prüfpunkt 4: Baubarkeit und Stichprobe `Pfad:Zeile`

S1 und S2 können nach den Verträgen unabhängig bauen, mit den Lücken V-1, V-3, V-4 (S1/S2 gemeinsam) und V-5, V-6 (je eine Seite). Das Skript `box/tools/testkopie.py` und sein Test laufen (`test_testkopie.py`: 5 Tests grün); `--ohne-ffmpeg` deckt die Tests von S1 ab. Es erzeugt keinen Fall „Kapitel mit weiter geteilten Stücken“ (gleiche Nummer mehrfach), den Vertrag und ci als Test nennen.

Stichprobe, 25 Angaben aus `fundstellen.md` gegen den Code (Stand heute; die Datei nennt `8c85437`):

| Angabe | Ergebnis |
|---|---|
| `auswahl.py:616` `baue_filter` | stimmt |
| `auswahl.py:404` `_schluessel_eintrag` | stimmt |
| `auswahl.py:111` `Eintrag` | stimmt |
| `auswahl.py:365` `Plan` | stimmt |
| `auswahl.py:668` `weicht_ab` | stimmt |
| `sync.py:984` `_schreibe_filter`/`baue_filter(...)` | stimmt |
| `sync.py:1258` `_schreibe_ziel_filter` | stimmt |
| `sync.py:1263` `_ziel_ablauf` | stimmt |
| `sync.py:1624-1627` Spiegelmodus `--exclude` | stimmt |
| `library.py:333` `<folge>/<n>` | stimmt |
| `library.py:93` `_UNSICHTBAR` | stimmt |
| `session.py:371`, `:416` Zeiger aus Zustand | stimmt |
| `audiodauer.py:28` `dauer_s` | stimmt |
| `tests/fixtures/audio.py:19` `schreibe_wav` | stimmt |
| `ha.py:610` `box_faehig` | stimmt |
| `hoerkopie.py:89` `ffmpeg_programm`, `:219` `_kind_grenzen`, `:580` `_einreihen`, `:719` WEG-Zweig | stimmt |
| `ffprobe.py:71`, `:203` | stimmt |
| `hub.py:252`, `:201`, `:298`, `:344`, `:701`, `:1167`, `:77` | stimmt |
| `const.py:200` `FAEHIGKEITEN`, `:321` `HOERKOPIE_*` | stimmt |
| `eingang.py:1329`, `:572`, `:638` | stimmt |
| `media.py:633`, `:859` | stimmt |
| `auswahl.py` (HA) `:845`, `:776-779` | stimmt |
| `mqtt.py:253` `_on_status` | stimmt |
| `tests/conftest.py:319`, `:365` | stimmt |

Alle 25 stimmen. Kleine Abweichung: Design 4.4 nennt für `_index_neu` `eingang.py:638-657`; die Funktion beginnt bei 640 (der Aufruf steht bei 638). Unerheblich.

## Prüfpunkt 5: Öffentliches Repo

Im Inhalt des Commits keine echten Namen, Passwörter, WLAN-Namen, IP-Adressen oder Hostnamen. Die Betriebsanleitung sagt ausdrücklich „Adresse und Konto … nie ins Repo schreiben“. Beispielnamen von Serien und Folgen im Skript und in den Verträgen (`Madagascar.MP3`, `lange-serie`) sind Platzhalter. Einzige Auffälligkeit: der Tailnet-Hostname in den Commit-Metadaten (V-7).

## Geprüft und richtig

- Alle Zeilen der Tabelle in Abschnitt 7 stehen, außer `technik.js` (bewusst S2).
- `kopien` (Prüfregel, Teilmenge bei Folgen-Ziel, nur anhängen wenn vorhanden), `bytes` (Stücke plus 4096 je Stück plus `stuecke.json`) und `auswahl_id` (`kopien` nur mit, nur HA rechnet, P42) sind in `mqtt-v1.md`, `data-model.md` und Design gleich.
- Filterreihenfolge (`- Original`, `+ .box/`, `+ .box/<folge>/***`, `- .box/***`, dann Includes), Bedingung `quelle.dateien` im Hauptteil, Rückfall nach Aufruf 1 in der Ziel-Phase (P37), Spiegelmodus ohne `.box/` (P35) stehen übereinstimmend in `auswahl-je-box.md`, `spielen-waehrend-sync.md`, `data-model.md`, `mqtt-v1.md`.
- Löscharten `r` und `k`: je Folge, Schutz nur durch MPD-Pfadvergleich, zwei Summen, kein 24-h-Protokoll für `r`, 20 % gehören zu rsync, 24 h bei `k` (P20, P21, P28, R1).
- Übertrag nach P36: im Zustand beim Laden, gespeicherter Zeiger, Rücksprung bleibt einmal im Stück, Restregel vor dem Rücksprung, Tests (`core-interface.md` 6.3, `data-model.md` Abschnitt 3, Design 5.6).
- Knöpfe nach R2, P25, P26, P32 (Abschnitte, Kapitel, `abschnitt_auto`, Original spielt: wie heute) in `core-interface.md`, `box-software.md`, Design 6.
- `box_faehig` `boxkopie`: einziger Weg, keine Versionsprüfung, Sperre je Box (R6), Box meldet es immer (P41); Unterschied zur ws-Fähigkeit `boxkopie` ist ausdrücklich erklärt.
- Befehl 45 mit `kopie` (`hoer`/`box`), `boxkopie_schlange` als `{dateien, bytes}`, `boxkopie.zustand` mit `wartet`, `wartet_auf_lautheit`, `fertig`, `fehler` (P40).
- Entfernen sofort, Löschen 10 s nach dem Veröffentlichen, nie gebündelt, nie mitbewegt (P15, P29) in `mqtt-v1.md`, `data-model.md`, `ha-websocket-v1.md`.
- Papierkorb-Größe mit `.box`, Restore stellt den Store nicht her, „wiedergefunden“ (P19, P44).
- Betriebsanleitung: Reihenfolge Box vor HA, Betriebsregel neue Box, Rechte, Kontingent 30 GB, Verweise auf Abnahme 2 und 10 stimmen.
- `testkopie.py`: schreibt nur unter `<ziel>/.box/` (und mit `--erzeuge-quelle` den angegebenen Pfad), `stuecke.json` als letzte Datei, Umbenennen von `@testkopie`; Tests grün.
