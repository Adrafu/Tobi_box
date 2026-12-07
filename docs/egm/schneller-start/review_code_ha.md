# Schneller Start S2 (HA): Code-Review ohne Vorwissen

Stand 07.12. · Prüfer: unabhängiger Agent · Gegenstand: die nicht committeten Änderungen unter `homeassistant/` (Dienst `boxkopie.py`, Plan `boxkopie_plan.py`, Anschluss in `auswahl.py`, `media.py`, `hub.py`, `mqtt.py`, `eingang.py`, `neu_einsortieren.py`, `cover.py`, `dateien.py`, `ffprobe.py`, `medieninfo.py`, `websocket_api.py`, Frontend `serie.js`, `technik.js`, `texte.js`, neue und geänderte Tests). Maßstab: `docs/designs/schneller-start.md` Rev. 3.1, `resolve.md` (R1 bis R7, P1 bis P54), `docs/data-model.md`, `mqtt-v1.md`, `ha-websocket-v1.md`, `fundstellen.md` Teil 2. `box/` wurde nicht angefasst.

**Gelaufen:** `cd homeassistant && .venv-test/bin/python -m pytest tests -q -n 4`: 2823 bestanden, 13 übersprungen, 1 rot (`test_ffprobe.py::test_tags_ogg_stehen_im_strom`, bekannt, Umgebung). Die Box-Kopie-Tests laufen mit echtem ffmpeg/ffprobe (Homebrew) und wurden nicht übersprungen. Die Frontend-Tests (`node --test tests/frontend/boxkopie.test.mjs`) laufen hier nur 1 von 8 (7 übersprungen, kein DOM): die Anzeige habe ich nur gelesen, nicht ausgeführt. Dazu habe ich den ffmpeg-Befehl aus `baue_ffmpeg_befehl` selbst gegen eine 700-s-Datei laufen lassen (Kodier- und Copy-Zweig) und die Stücke mit `ffprobe` gemessen.

## Zählung

| Stufe | Anzahl |
|---|---|
| hoch | 0 |
| mittel | 2 (CH-1, CH-2) |
| niedrig | 9 (CH-3 bis CH-11) |

Kein Fall, in dem der Dienst ein Original, einen fremden Ordner oder ein fremdes `.box/<folge>/` löschen oder überschreiben kann (siehe „Geprüft und richtig“). Die beiden mittleren Befunde kosten Funktion (Kopie fehlt oder wird immer wieder neu gebaut), keine Daten.

## Befunde

### CH-1 (mittel): Folgenname mit `@` macht die gültige Kopie zum „Rest“ und löscht sie bei jedem Bestandslauf

- **Stelle:** `homeassistant/custom_components/tobibox/boxkopie.py:453` (`raeume_serie_auf`), dazu `:391` und `:403` (Namensschema `<folge>@<kennung>`, `<folge>@alt<kennung>`).
- **Befund:** Aufräumen löscht jeden Eintrag unter `.box/`, in dessen Namen ein `@` steht (`if "@" in e.name or e.name not in folgen`). Das Schema für Zwischenordner (`dm` 5) hängt `@<kennung>` an den Folgennamen; der Folgenname selbst darf aber ein `@` enthalten (Dateinamen wie `Folge 3 @ Zoo.mp3` sind zulässig, `folge_gueltig` verbietet es nicht). Der Test `test_aufraeumen_loescht_waisen_und_zwischenordner_nicht_die_guten` kennt nur Namen ohne `@`.
- **Folge:** Für eine Folge `A@B.mp3` wird die fertige Kopie `.box/A@B.mp3/` bei jedem `_raeume_auf` (Start, Wiederholung nach 6 h, Fortsetzen) gelöscht. Der Store sagt weiter `fertig`, `kopien` führt die Folge, auf dem NAS fehlt `stuecke.json`. Beim nächsten `_pruefe_serie` fällt die Folge über `folge_weg(erzwingen)` aus `kopien`, wird neu gebaut (Minuten bis Stunden Rechenzeit auf dem NAS-Host), und beim nächsten Lauf löscht das Aufräumen sie wieder. Die Box fällt solange aufs Original zurück: der „Schnelle Start“ geht für diese Folge nie, und eine schon auf der Box liegende Kopie kann samt Löschart `r` (Original weg) in einen erneuten Original-Download laufen.
- **Vorschlag:** Nur Namen als Rest behandeln, die dem Schema genau folgen: Regex `@(alt)?[0-9a-f]{8}$` am Ende, und den Teil davor als Folgennamen prüfen (`name in folgen` darf die Kopie nicht schützen, wenn der Rest-Name gemeint ist, umgekehrt darf ein Name, der selbst in `folgen` steht, nie als Rest gelten). Test mit `A@B.mp3` und `A@B.mp3@12ab34cd`.

### CH-2 (mittel): Copy-Zweig ohne Xing-Kopf: gemessene Dauer ist eine Schätzung, VBR-Originale fallen auf `unplausibel`

- **Stelle:** `boxkopie_plan.py:406` (`-segment_format_options write_xing=0`), `boxkopie.py:348-359` (Messen und `plausibel`), `boxkopie_plan.py:516-528`.
- **Befund:** Ohne Xing-Kopf schätzt `ffprobe` die Dauer eines Stücks aus Größe durch Bitrate. Beim Neu-Kodieren (CBR 128k, `-reservoir 0`) stimmt das (gemessen: 120,0065 s für ein 120-s-Stück). Im Copy-Zweig (`kbit: null`, Original höchstens 160 kbit/s) behalten die Stücke die Rahmen des Originals; ist das Original VBR/ABR, ist die Schätzung falsch. Meine Probe mit einer VBR-Datei (700 s, `-q:a 4`): die drei Stücke messen 107,6 + 298,6 + 278,7 = 684,9 s statt 700 s (Soll 120/300/280 s). Die Plausibilität verlangt höchstens 2 s Abweichung (`BOXKOPIE_SUMME_TOLERANZ_S`).
- **Folge:** (a) Typische VBR-Hörspiele mit Durchschnitt unter 160 kbit/s bekommen nie eine Kopie, Zustand `fehler`/`unplausibel`, Wiederholung alle 6 h mit voller Rechenzeit. (b) Wenn die Prüfung zufällig besteht, sind `dauer_s` und damit `start_s` je Stück falsch (bis mehrere Sekunden pro Stück); der Übertrag des Lesezeichens auf der Box (Abnahme 6, ±3 s) rechnet dann falsch. Dasselbe gilt für die Dauer des **Originals** (`probe.dauer_s`), wenn das Original VBR ohne Xing ist.
- **Vorschlag:** Dauer je Stück genau messen: `ffprobe -count_packets -show_entries stream=duration` bzw. Summe der Paketdauern, oder ein Dekodierlauf `ffmpeg -i stück -f null -` mit der Zeit aus stderr. Alternativ Dauer aus dem Plan (Schnittzeiten) nehmen und nur gegen die Messung prüfen. Mindestens ein Test mit VBR-Original im Copy-Zweig (der Test `test_copy_zweig_schneidet_nur_und_nie_hart` nimmt CBR 128k).

### CH-3 (niedrig): Befehl 45 mit `kopie = "box"` ist von der Seite aus nicht erreichbar

- **Stelle:** `frontend/seiten/technik.js:263-268` (`hoerkopienNeu`), `frontend/seiten/serie.js:360`; Backend `websocket_api.py:466-473`.
- **Befund:** Das Backend kennt die Eingabe, aber keine Stelle der Seite sendet `kopie: "box"`. Der Vertrag (`ha-websocket-v1.md`, Befehl 45) sagt, die Seite sende sie „nur, wenn `hello.faehigkeiten` `boxkopie` zusagt“; Design 8 sagt „kein eigener Knopf; neu erzeugen über Befehl 45“.
- **Folge:** Eine Box-Kopie im Zustand `fehler` oder `wartet_auf_lautheit` lässt sich nur durch den automatischen Versuch nach 6 h bzw. 20 min oder einen Neustart von HA anstoßen; „Hörkopien neu erzeugen“ in „Technik“ greift sie nicht.
- **Vorschlag:** Den bestehenden Knopf bei Fähigkeit `boxkopie` zusätzlich `kopie: "box"` aufrufen lassen (zweiter Aufruf, Summe der Zahlen anzeigen) oder die Lücke im Design festhalten.

### CH-4 (niedrig): Eine nicht lesbare Serie bricht den ganzen Bestandslauf ab

- **Stelle:** `boxkopie.py:430-434` (`lese_befund` wirft `OSError`), `:780-782` (`bestandslauf` fängt es außerhalb der Schleife).
- **Befund:** `_pruefe_serie` wird in der Schleife über alle Serien aufgerufen; ein `OSError` (z. B. Serien-Ordner von außen gelöscht, Cache noch alt) beendet den ganzen Lauf, `_bestand_offen = True`, `bestand_gelaufen` bleibt `False`.
- **Folge:** Alle Serien nach der kaputten werden in diesem Lauf nicht geprüft; Auslöser 1 „gebraucht“ (`auswahl_geaendert`) bleibt bis zum nächsten vollständigen Lauf aus (`not self.bestand_gelaufen`). Heilt sich meist selbst (die Prüfung alle 10 min lädt den Cache neu und ruft `fortsetzen`), kostet aber bis zu 10 min Verzögerung der Kopie für ein gerade aufgelegtes Tobie.
- **Vorschlag:** `OSError` je Serie fangen, die Serie überspringen, `_bestand_offen` setzen, den Lauf fortsetzen.

### CH-5 (niedrig): Löschauftrag kann eine frisch abgelegte Kopie erwischen

- **Stelle:** `boxkopie.py:961-983` (`_lege_ab`, das `finally` mit `await …rmtree(arbeit)` läuft **nach** dem Verlassen der Serien-Sperre) und `:1096-1112` (`_loesche`).
- **Befund:** Nach `lege_ab` und vor `_merke_ergebnis` (`_arbeite`) ist der Store für die Folge noch leer (bei „Original veraltet“ hat `folge_weg` ihn gelöscht). Läuft genau in diesem Fenster (ein `await` auf den Executor) der alte Löschauftrag der Folge, sieht `_loesche` weder `fertig` im Store noch einen Grund zu warten und löscht `.box/<folge>/`, die neue Kopie.
- **Folge:** Selten (Fenster einige Millisekunden, Löschauftrag liegt 10 s nach PUBACK): Store sagt danach `fertig`, auf dem NAS fehlt die Kopie; `kopien` führt die Folge, die Box nimmt mangels `stuecke.json` das Original. Heilt erst beim nächsten Start (`_pruefe_serie`: `fertig` ohne Platte).
- **Vorschlag:** Das `rmtree` des Temp-Ordners vor das Verlassen der Sperre ziehen oder in `_loesche` zusätzlich prüfen, ob ein Auftrag für die Folge läuft (`in_schlange`) bzw. gerade abgelegt hat; oder `_merke_ergebnis` vor dem Freigeben der Sperre ausführen.

### CH-6 (niedrig): Stücke tragen den Tag `encoder=Lavf…`

- **Stelle:** `boxkopie_plan.py:372-411` (`baue_ffmpeg_befehl`).
- **Befund:** Das Design verlangt „keine Tags außer ReplayGain“ (4.2 Schritt 3, P13). Der echte Lauf liefert je Stück zusätzlich `encoder: Lavf63.1.102` (gemessen). `-map_metadata -1` unterdrückt nur die Quelltags.
- **Folge:** Kosmetisch und ein paar Bytes; verletzt den Wortlaut, ändert keinen Ablauf.
- **Vorschlag:** `-fflags +bitexact` (Format) bzw. `-flags:a +bitexact` ergänzen und im Test auf die Tag-Menge prüfen.

### CH-7 (niedrig): Technik-Seite lädt den Grund nur, wenn `hoerkopie` oder `boxkopie` zugesagt ist; `kein_segment` bei fehlendem ffmpeg

- **Stelle:** `frontend/seiten/technik.js:79` (`if (faehig('hoerkopie') || faehig('boxkopie')) this.ladeKopien()`), `boxkopie_plan.py:64-72` (`grund`).
- **Befund:** Fehlt ffmpeg ganz, fehlen beide Fähigkeiten, `hello` wird nicht gelesen, der Grund („Vorbereiten für die Boxen ist nicht möglich …“) erscheint nie. Außerdem liefert `grund` bei fehlendem ffmpeg und vorhandenem ffprobe `kein_segment`, die Seite sagt dann „ffmpeg kann nicht in Stücke teilen“ statt „ffmpeg fehlt“. Der Test „der Grund steht auch ohne die Fähigkeit da“ setzt `hoerkopie` voraus.
- **Folge:** Genau im Fall, den Design 9 (E7, P51) als Anzeigegrund beschreibt (kein ffmpeg), sieht der Administrator nichts.
- **Vorschlag:** `ladeKopien` auch ohne beide Fähigkeiten rufen (`hello` ist ohnehin geladen), Grund `kein_ffmpeg` ergänzen oder `kein_segment` im Text auf „ffmpeg fehlt oder kann nicht in Stücke teilen“ ändern (Vertrag 3.1 kennt die vier Werte, Änderung dort mitführen).

### CH-8 (niedrig): Aufräumen der Waisen hängt an der Fähigkeit und an einer Box

- **Stelle:** `boxkopie.py:746-751` (`bestandslauf` kehrt bei `not darf_neu_anlegen` sofort zurück), `:852` (`_raeume_auf` nur im Lauf).
- **Befund:** Waisen und `@`-Reste räumt nur der Bestandslauf auf. Ohne ffmpeg-Fähigkeit oder ohne Box mit `boxkopie` läuft er nie. Der Vertrag (`dm` 5a) sagt „`bereinige` (Start) räumt Waisen auf der Platte“.
- **Folge:** Nach einem Neustart zwischen `folge_weg` und `_loesche` (die Aufträge liegen nur im Arbeitsspeicher) bleibt `.box/<folge>/` liegen, solange keine Box meldet; die Box ignoriert den Ordner, es kostet nur Platz auf dem NAS. Rückfall bei der Voraussetzung gilt hier nicht (kein Neu-Anlegen).
- **Vorschlag:** `_raeume_auf` unabhängig von `darf_neu_anlegen` beim Start nach gelungener Prüfung aufrufen (es löscht nur).

### CH-9 (niedrig): `Anders einsortieren` ändert das Verhalten auch ohne Box-Kopien

- **Stelle:** `neu_einsortieren.py:428` (`hub.auswahl.sicher_entfernt(sid, n)`).
- **Befund:** Der Aufruf ist neu und gilt unabhängig von Fähigkeit und Box. Er folgt Design 4.3 der Auswahl („Löschen durch HA selbst: sofort“) und scheint richtig, ist aber keine Folge aus S2 und ändert das Verhalten „exakt wie vorher“ für Installationen ohne Box-Kopie.
- **Folge:** Keine Fehlfunktion erkennbar; nur der Hinweis, dass der Diff eine Verhaltensänderung außerhalb des Auftrags enthält.
- **Vorschlag:** Bewusst lassen und im Commit nennen, oder getrennt committen.

### CH-10 (niedrig): Lange Folgennamen und Dauerschleife bei laufend geänderten Originalen

- **Stelle:** `boxkopie.py:391`, `:403` und `:991-993`.
- **Befund:** (a) `<folge>@alt<8 Hex>` braucht 12 Zeichen mehr als der Folgenname; ein Name über etwa 243 Bytes (Grenze `name_max_bytes` 255) läuft in `ENAMETOOLONG`, die Folge bleibt dauerhaft auf `fehler/kodieren_fehlgeschlagen`. (b) Ändert sich ein Original während des Baus immer wieder (Upload, Tagging), reiht `_merke_ergebnis` bei `VERALTET` sofort neu ein: unbegrenzte Wiederholung der vollen Rechenzeit.
- **Folge:** (a) selten, eine Folge ohne Kopie; (b) belastet das NAS, solange die Datei sich ändert.
- **Vorschlag:** (a) kürzeres Suffix oder Namen kürzen; (b) nach drei `VERALTET` in Folge mit Zeitabstand (z. B. 10 min) oder als `fehler` mit Grund ablegen.

### CH-11 (niedrig): `ladeKopien` verwirft gleichzeitige Ereignisse

- **Stelle:** `frontend/seiten/technik.js:136-165`.
- **Befund:** Läuft eine Abfrage, kehren weitere `serien_geaendert`-Ereignisse sofort zurück (`_kopienLaeuft`). Ändert sich die Schlange kurz nach dem Start der laufenden Abfrage, zeigt die Seite den alten Zähler, bis das nächste Ereignis kommt.
- **Folge:** Ein veralteter Zähler „N Dateien warten“ nach der letzten fertigen Kopie, bis die Seite neu betreten wird.
- **Vorschlag:** Ein Merker „noch einmal nachladen“, der nach dem Lauf eine zweite Abfrage auslöst.

## Geprüft und richtig

**Datenverlust auf dem NAS**
- Gelöscht wird an drei Stellen: `loesche_kopie` (nur wenn `pfad.parent.name == ".box"`), `raeume_serie_auf` (nur Einträge **in** `.box/`, Symlinks werden per `unlink` entfernt, nie verfolgt), `loesche_box_ordner` (nur `serie_pfad/.box`). `dateien.loesche_baum` folgt keinem Symlink. HA löscht an keiner Stelle ein Original; der Pfad für `_loesche` ist `medien/<ordner>/.box/<folge>`, der Ordner stammt aus der Serie des Aufrufs, die Folge aus `serie.folgen` (nie `.` oder `..`).
- `lege_ab`: kein `parents=True`; Serien-Ordner und Original werden unter der Serien-Sperre geprüft (Größe und `mtime_ns` gegen `quelle`); Stücke gehen nach `<folge>@<kennung>`, `stuecke.json` ist die letzte Datei, dann Umbenennen; eine vorhandene Kopie wird erst zur Seite gelegt, nach Erfolg gelöscht; bei Fehler räumt der `except BaseException` den Zwischenordner (`test_lege_ab_raeumt_bei_fehlerhaftem_stueck`). Fremde `.box/<anderefolge>/` bleiben unberührt, die Kennung ist zufällig und die Sperre je Serie verhindert Gleichzeitigkeit.
- `_raeume_auf` läuft nur nach gelungener Prüfung (`geprueft_am`) und unter der Serien-Sperre (ein `@`-Ordner im Entstehen wird nie gelöscht); das Temp-Verzeichnis wird nur geleert, wenn kein Bau läuft.
- Bewegen: Löschen, Verschieben, Zusammenführen, „Anders einsortieren“ nehmen die Folge **zuerst** aus dem Store (damit aus `kopien`) und löschen erst nach PUBACK + 10 s (`nach_puback`, `_pruefe_loeschungen`, `_loesche`); `uebertrage_folge` nimmt `boxkopie` nicht mit (P15). Eine zwischenzeitlich neu fertige Kopie (`fertig` im Store) bleibt beim Löschen stehen. Serie in den Papierkorb: `.box/` wandert mit; `papierkorb_anlegen` rechnet es mit (nur `typ == "serie"`); Wiederherstellen stößt „wiedergefunden“ an, ohne Änderung an `kopien`.
- Zusammenführen: `serie_box_entfernen` räumt `.box` der Quelle unter der Sperre vor dem Papierkorb; das ist vom Vertrag (`dm` 5a) so gedeckt, auch wenn P29 (10 s) dort nicht gilt.

**Verträge**
- `kopien`: nur angehängt, wenn es Folgen gibt; bei Folgen-Ziel Teilmenge von `folgen` (`_eintrag_ok` prüft); bei ganzen Serien nur `n in sd.folgen` und `folge_gueltig`. `auswahl_id` rechnet `kopien` nur mit, wenn vorhanden (Test mit altem Hash). `bytes` = Stücke + 4096 je Stück + ein Block für `stuecke.json`.
- Bündeln: nur Hinzufügen (`kopien_buendeln`: gebraucht sofort, Bestand höchstens alle 900 s, neue Serie sofort, ohne `aufnehmen` nichts Neues, Bestehendes bleibt); Entfernen wirkt in derselben Rechnung. Gehaltene alte Einträge behalten nur noch gültige Kopien.
- Voraussetzungen (ffmpeg und mindestens eine Box mit `boxkopie`, `boxen_mit`) nur in `darf_neu_anlegen`: Bau, Bestandslauf, Auslöser 1, 2 und `anstossen`, Aufnehmen im Bündeln. Nie fürs Entfernen. Je Box (R6), keine Versionsprüfung.
- `stuecke.json` nach `dm` 5/P49: `v`, `kopie_art`, `quelle` mit `dauer_s`, `kbit`, nicht leere `stuecke`, Namen dreistellig/ab 1000 vierstellig, `start_s` fortlaufend ±0,5, `titel` String oder `null`, `kapitel` aufsteigend nur bei `kapitel`. Die Box-Prüfung aus `box/tools/testkopie.py` wird im Test gegengeprüft.
- Fähigkeit `boxkopie` nur bei ffprobe + `segment` + `silencedetect`; `nur_schneiden` behält sie. `hello.grenzen.boxkopie_grund` immer, `boxkopie_schlange` nur mit Fähigkeit (`{dateien, bytes}`). Befehl 45: Eingabe `kopie`, Recht admin, ohne Fähigkeit `eingereiht: 0`. Ausgabefeld `boxkopie` im Folge-Objekt ohne Fähigkeit (Vertrag 14.2).
- Wartet auf Lautheit: erste `zeit` bleibt bei gleicher `quelle` erhalten (sonst käme die 24-h-Grenze nie), Wiederholung nach 20 min, nach 24 h ohne Tags; Tags nur, wenn das Original sie trägt.

**ffmpeg** (Befehl selbst ausgeführt)
- Kodier-Zweig: `-map 0:a:0 -vn -map_metadata -1`, `libmp3lame -b:a 128k -reservoir 0`, `-f segment`, `-segment_times`, 2 Kanäle/44100 Hz bleiben, beide ReplayGain-Tags in **jedem** Stück, Zeitgrenzen der Stücke stimmen (120,0065 / 300,016 / 280,007 s), `write_xing=0`, kein Fehler. Mono: 64 kbit/s. Copy-Zweig (`-c:a copy`) läuft ohne Fehler und trägt die Tags.
- Copy-Zweig ohne harten Schnitt: Fenster ±300 s, sonst Marke auslassen (`finde_schnitt(copy=True)`, `teile_bereich`), Tests dafür. Kapitel: Zusammenlegen unter 20 s, letztes Kapitel ins vorige, Nummer und Titel des ersten, erstes Kapitel über 3 min an der Marke bei 2 min, über 10 min Pausenschnitte, `silencedetect` nur wenn nötig (`braucht_pausen`); Kapitelschnitt ohne Pause ist ein Schnitt mitten im Ton wie im Design.
- Prozess: Liste ohne Shell, `-protocol_whitelist file`, `nice` und `RLIMIT_AS` im Kind, `start_new_session` und `killpg` bei Zeitgrenze und Abbruch, je Prozess eigene Zeitgrenze (Faktor mal Dauer, mindestens 1800 s). Alle Dateizugriffe, `ffprobe`, ffmpeg und Löschen laufen im Executor; der Test `test_box_kopie_ohne_dateizugriffe_in_der_loop` überwacht das.

**Verhalten ohne Fähigkeit oder ohne Box**
- Kein Bau, kein Auslöser, `kopien_von` leer, `_buendeln` kehrt ohne Kopien sofort zurück, `folge_weg` und `serie_weg` tun ohne Store-Eintrag nichts (bis auf einen leeren Executor-Lauf in `serie_box_entfernen`), `auswahl_id` und Nachricht bleiben gleich (Test). Zusätzlich neu, aber harmlos: `hello.grenzen.boxkopie_grund` (additiv), vier Selbstprüfungs-Aufrufe von ffmpeg beim Start, `_index_neu` und `cover._erste_datei` lassen Punkt-Namen aus. Ausnahme siehe CH-9.

**Frontend**
- Zeile je Zustand mit den Texten aus Design 8; Fehler nur bei `ctx.admin`; ohne Fähigkeit oder ohne Feld keine Zeile; alle Gründe, die das Backend liefert, haben einen Text; Zähler ohne Höchstwerte; Nachladen auf `serien_geaendert` mit Ein-Abfrage-Sperre. Die Daten selbst (auch `grund` bei `fehler`) gehen an alle Benutzer wie bei der Hörkopie; das ist vom Vertrag gedeckt, die Zurückhaltung liegt bei der Seite.

**Tests**
- Python: echte mp3 und echtes ffmpeg für Bau, Kapitel, Copy, Lautheit, Zeitgrenze (hängender Kodierlauf), Kontingent, NAS weg, wiedergefunden, veraltet, Löschen mit Frist, Verschieben, Zusammenführen, Papierkorb, Befehl 45, Selbstprüfung, Status der Box; für Auswahl die Bündelung, sofortiges Entfernen, Voraussetzung fällt weg, Löschen erst nach bestätigter Auswahl und Rückfall nach 600 s. Das sind keine Attrappen. Lücken: Folgenname mit `@` (CH-1), VBR-Original im Copy-Zweig (CH-2), Ausfall von `os.rename` zwischen Zur-Seite-Legen und Umbenennen in `lege_ab`, das Fenster aus CH-5.
