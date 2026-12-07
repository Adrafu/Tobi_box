# Schneller Start: Resolve der Goldfisch-Reviews (Rev. 1)

Stand 07.12. · Projektleitung · Grundlage: `review_goldfisch_box.md` (BX1 bis BX18), `review_goldfisch_ha.md` (HA1 bis HA15), `design_draft.md` Rev. 1.

## Entscheidungen von Tobias (07.12.)

| Nr. | Frage | Entscheidung |
|---|---|---|
| R1 | Löschgrenze 25 % beim Umstieg (BX6, HA5) | **Ein ersetztes Original zählt nicht** in die Löschgrenzen, wenn die Kopie vollständig auf der Box liegt |
| R2 | Q9 Knopf „zurück“ bei Abschnitten (BX16) | **Wie „vor“, mit Schutz:** Serie mit nur einer Folge oder Tobie auf genau eine Folge: Abschnitt von vorn, unter 3 s voriger Abschnitt, **außer** in den ersten 3 s nach einem automatischen Wechsel (dann dieser Abschnitt von vorn). Sonst: ganze Folge von vorn |
| R3 | Erstes Stück kürzer (HA10) | **Ja, etwa 2 min**, danach etwa 5 min |
| R4 | Eigener Kapitel-Weg (HA13) | **Gleich mitbauen** (Brief 5 und 9): bei echten Kapiteln springt „vor“ kapitelweise, auch ohne heutige Daten. Tests mit erzeugten Dateien mit Kapiteln |
| R5 | Schutzmodus der Terminal-App (F3) | bleibt an; die Integration prüft ffmpeg selbst (E7) |

## Entscheidungen der Projektleitung (PL)

| Nr. | Befund | Entscheidung (PL) |
|---|---|---|
| P1 | BX5 MPD und Ordner mit `.` | Am Pi geprüft (07.12.): MPD liest Ordner mit `.` am Anfang ein (`lsinfo` zeigt `Schlummerbande/.mpdtest/test.mp3` mit Dauer). **`.box` bleibt** |
| P2 | BX1, HA5 Original bleibt liegen | Neue Löschart **„ersetztes Original“** im Plan der Box: erst, wenn die Kopie lokal vollständig ist und das Original nicht spielt (Vorschlag BX1); zählt nach R1 nicht in die Grenzen |
| P3 | BX2, BX10 Filter der Ziel-Phase, Reihenfolge | eine gemeinsame Hilfe für `baue_filter` und `_ziel_ablauf`; Reihenfolge der Filterzeilen und Vereinigung bei gleichem `ordner` ausgeschrieben; Test mit echtem rsync |
| P4 | BX3, BX14 Position im Ziel, Übertrag | `Ziel` bekommt `lesezeichen_position_s`; der Kern (Sitzung) rechnet um, nicht die Bibliothek; erst Rücksprung, dann Übertrag, dann Restregel; Grenze = `start_s` des nächsten Stücks; `zaehler` und Zeit bleiben; Randfälle wie BX14 als Tests |
| P5 | BX4 Platzplan | `Eintrag` kennt `kopien`; der Plan rechnet je Folge mit Kopie nur die Stücke, nie fremde Kopien |
| P6 | BX7 `weicht_ab`, Waisen auf der Box | „Folge hat Kopie lokal“ zählt als vorhanden; Löschart „Kopie ohne Eintrag in `kopien`“, nicht solange das Original fehlt |
| P7 | BX8, HA7 Vorrang und veraltete Kopie | Kopie gilt auf der Box nur, wenn die Folge in `kopien` steht **und** sie vollständig ist oder das Original lokal fehlt; HA prüft `quelle` in `medien/pruefen` und beim Start, nimmt eine veraltete Folge **zuerst** aus `kopien`, dann erst weg vom NAS |
| P8 | BX9 Wechsel während des Spielens | eine spielende Folge behält ihre Fassung bis zum nächsten `Abspielen` |
| P9 | BX11, HA6.3 Flut von Revisionen | HA bündelt Änderungen an `kopien`: höchstens eine Revision je 15 min aus diesem Grund; eine Folge, die ein Tobie gerade braucht, sofort |
| P10 | BX12 Zeitbudget | für eine neue Folge ein einziger rsync-Aufruf (`serie.json`, `stuecke.json`, erstes Stück); Messung über das Relais vor dem Bau (eine Datei, `--list-only`) |
| P11 | BX13, HA1 Lautheit und `rsgain` | Kopie erst bauen, wenn das Original ReplayGain-Tags hat (Zustand `wartet_auf_lautheit`, nach 24 h ohne); Tags in jedes Stück **ausdrücklich** setzen; bauen im HA-Temp, fertig auf das NAS verschieben |
| P12 | BX15 alte Boxen | HA meldet `kopien` und baut erst, wenn alle eingerichteten Boxen die Version melden, die es kann |
| P13 | BX17, HA8 ffmpeg | ein Kodierlauf mit `-f segment` direkt (keine Zwischendatei); `libmp3lame` mit `-reservoir 0`; kein Bild, keine Tags außer ReplayGain; Kanäle und Abtastrate des Originals (Mono 64 kbit/s); kein Xing-Vorlauf, der Lücken macht (prüfen); `start_s` und `dauer_s` nach dem Schnitt gemessen |
| P14 | HA2 Sperre | keine gemeinsame Sperre: Hörkopie und Box-Kopie dürfen zugleich laufen, je eine Datei, beide `nice 10` |
| P15 | HA3 Bewegen | eine Kopie wird **nie mitbewegt**: Löschen, Verschieben, Zusammenführen, Neu-Einsortieren löschen `.box/<folge>/` und den Store-Eintrag; danach neu bauen, wo nötig |
| P16 | HA4 Geister-Ordner | kein `parents=True`; letzter Schritt unter der Serien-Sperre; Aufräumen nur nach gelungener Freigabeprüfung |
| P17 | HA6, HA11 Auswahl und Verträge | `kopien` auch bei ganzen Serien; Prüfregel wie `folgen`; nur anhängen, wenn vorhanden; `_eintrag_ok` prüft; Tabelle 7 ergänzt (Fähigkeit `boxkopie`, `ws` 14.8, `dm` 1.6 und 10, Texte) |
| P18 | HA9 Grenzen | je Prozess eine Zeitgrenze, freier Platz vor dem Bau, NAS weg = pausieren, Plausibilität nach Bitrate, Wiederholung nach einigen Stunden, Befehl 45 erweitert |
| P19 | HA12, HA14, HA15, BX18 | Punkt-Ordner in `_index_neu` auslassen; Platte gilt, Store ist Zwischenspeicher („wiedergefunden“); andere Formate als bewusste Grenze; Rechte in die Abnahme; Größen korrigiert |

---

# Resolve der Goldfisch-Review zu Rev. 2

Stand 07.12. · Projektleitung · Grundlage: `review_goldfisch_rev2.md` (R2-1 bis R2-18), `design_draft.md` Rev. 2.

## Entscheidung von Tobias (07.12.)

| Nr. | Frage | Entscheidung |
|---|---|---|
| R6 | R2-3 Sperre „alle Boxen“ | Es gibt **nur eine Box**. Die Sperre gilt **je Box**: HA baut und meldet `kopien`, sobald mindestens eine Box `boxkopie` in `box_faehig` meldet. Ersetzt P12. Betriebsregel: Eine neue Box bekommt vor ihrer Einrichtung in HA die aktuelle Software |

## Entscheidungen der Projektleitung (PL)

| Nr. | Befund | Entscheidung (PL) |
|---|---|---|
| P20 | R2-1 ersetztes Original bleibt liegen | Die beiden neuen Löscharten gelten **je Folge**, nicht je Ordner. `fest`, `unloeschbar_ordner` und `_feste_ziel_ordner` schützen sie nicht. Es schützt nur der MPD-Pfadvergleich auf die Folge (spielt oder steht in der Warteschlange). Test: Tobie liegt, Kopie vollständig, Original wird gelöscht |
| P21 | R2-2 Voraussetzung fällt kurz weg | Die Voraussetzungen in 4.1 gelten **nur fürs Neu-Anlegen** (bauen, neu in `kopien`). Aus `kopien` fällt eine Folge nur aus fachlichem Grund: Original veraltet oder gelöscht, Kopie weg oder kaputt, Folge oder Serie abgewählt. „Kopie ohne Eintrag“ löscht die Box erst, wenn die Folge **24 h** nicht in `kopien` stand (Zeitpunkt in `var/`); sofort nur, wenn die Folge nicht mehr in der Auswahl steht. Risiko in 10 |
| P22 | R2-4, R2-5 Zeitbudget mit Lesezeichen | Für Folgen mit Kopie **kein Z0**. Höchstens **zwei** rsync-Aufrufe: Aufruf 1 holt `serie.json` und die `stuecke.json` aller Folgen der Serie in `kopien` (wenige KB); die Ziel-Phase rechnet das Start-Stück k; Aufruf 2 holt Stück k und k+1, Start, sobald k da ist. Folgen-Tobie ohne Lesezeichen (Folge bekannt): ein Aufruf wie in Rev. 2. Budget für beide Fälle in 5.5; F4 misst beide |
| P23 | R2-6 Soll-Liste und Reihenfolge | Die Bibliothek liest die Soll-Liste einer Kopie **immer aus `stuecke.json`** (Pfade `.box/<folge>/<datei>`). `var/teilfolgen.json` bleibt für Ordner-Folgen. „Datei da“ meldet die Ziel-Phase für ein Stück erst, wenn `stuecke.json` lokal gültig ist |
| P24 | R2-7, R2-16 Übertrag und Restregel | Der Übertrag ersetzt den Zeiger **im Zustand beim Laden der Folge**, vor `_lesezeichen` und `_rest_regel`; gespeichert wird wie heute. Beim `Ziel` rechnet nur die Ziel-Phase. `lesezeichen_position_s` ist die **wirksame** Position (nach Rücksprung), wie `lesezeichen_track`. Tests: Restregel mit übertragenem Zeiger (Rest 20 s und 200 s), Lesezeichen 1 s nach Stückgrenze |
| P25 | R2-8 Knopf „zurück“ | Neuer Zustand `abschnitt_auto` (gesetzt bei jedem automatischen Wechsel: `TrackWechsel`, `FolgeZuEnde` mit Teil, Warten am Ende S4, Lücke; gelöscht bei Vor, Zurück, Sprung, neuem `Abspielen`). Regel bei `kopie_art = abschnitte` und sichtbarem Abschnitt: Position **unter 3 s** und **nicht** `abschnitt_auto` → voriger Abschnitt; sonst derselbe von vorn. Maß ist die **Abspielposition**, nicht die Uhr. Tests für alle vier Wege und „zurück, zurück“ |
| P26 | R2-9 Kapitel-Zweig | `stuecke.json` bekommt `kapitel` (Nummer, nur bei `kopie_art = kapitel`). Ein erstes Kapitel über 3 min wird zusätzlich an der Pausen-Marke bei 2 min geschnitten (für die Knöpfe dasselbe Kapitel). Zusammenlegen: Kapitel unter 20 s geht ins folgende, das Stück trägt Titel und Nummer des ersten; das letzte Kapitel unter 20 s geht ins vorige. Abnahme 5 hört einen Kapitelschnitt mitten im Ton |
| P27 | R2-10 Nur-Schneiden-Zweig | Im Copy-Zweig **kein harter Schnitt**: Suchfenster ±300 s, sonst die Marke auslassen (längeres Stück). Risiko in 10. Abnahme 5 hört je einen Copy- und einen Neu-Kodier-Fall |
| P28 | R2-11 Löschgrenzen im Plan | Eigene Art `r` (ersetztes Original). Zwei Summen: `loesch_bytes` für den Platz (mit `r`), eine Summe ohne `r` für die 25-%-Grenze. `r` wird am Ende ausgeführt wie `a`, ohne Eintrag im 24-h-Protokoll. Die „20 % der Dateien“ gehören zum rsync-Trockenlauf; die neuen Arten löschen nicht über rsync |
| P29 | R2-12, R2-15 Rückfall im Hauptteil, Bündeln | Die Filterzeilen für `kopien` gelten nur für Folgen, deren `stuecke.json` in der Quellenliste des Laufs steht (`quelle.dateien`); sonst Original wie ohne `kopien`. Hinzufügen zu `kopien` darf gebündelt werden (P9), **Entfernen nie**: sofort veröffentlichen, `.box/<folge>/` erst einige Sekunden nach dem Veröffentlichen löschen |
| P30 | R2-13 Prüfungen | Abnahme ergänzt: `rsgain` ändert `.box` nicht; `ffprobe` aller Stücke zeigt die ReplayGain-Tags; Ordnername auf `.MP3` stört den QNAP-Index nicht. Echter rsync-Test der Filterreihenfolge als automatischer Test in S1. Eine alte Box gibt es nicht (R6), kein Abnahmepunkt |
| P31 | R2-14 Verträge | Tabelle 7 ergänzt: `dm` zu `var/teilfolgen.json` (nicht für Kopien) und `var/auswahl.json` (`kopien`), `mqtt` 3.3 Wert `boxkopie` in `box_faehig` (einziger Weg, keine Versionsprüfung), `gehoert.md` (`folge_dauer_s` und Track bei Stücken), Modulkopf `ha/hoerkopie.py`, `frontend/seiten/technik.js`. S0 ist erst fertig, wenn alle stehen |
| P32 | R2-17 Knöpfe beim Original | Satz in 6: Solange das Original spielt, gilt das Verhalten wie heute; die Abschnitte gelten ab dem nächsten `Abspielen` |
| P33 | R2-18 Kleinigkeiten | Kontingent `.box` 30 GB als Konstante; Papierkorb rechnet `.box` in `groesse_bytes` mit; Test, dass `.box` nie Cover-Pfad wird; 4.4 nennt, wie oft `medien/pruefen` läuft; zwischen zwei Prüfungen spielt die Box höchstens eine veraltete Kopie (hingenommen) |
| P34 | Teil 3 Baubarkeit | S0 enthält ein kleines Skript, das aus einer mp3 ein `.box/<folge>/` mit 3 Stücken baut (mit und ohne Kapitel), für die Tests von S1. Vor S3 ist der Bestandslauf mindestens für die Testfolgen gelaufen. Abnahme 9 folgt „Entfernen sofort, Löschen später“ |

---

# Resolve der offenen Punkte aus S0 (Verträge)

Stand 07.12. · Projektleitung · Grundlage: Rückmeldung des Agents zu S0 und `fundstellen.md`. Alle Punkte liegen im Rahmen des angenommenen Designs (Präzisierungen), keine neue Entscheidung von Tobias nötig.

| Nr. | Punkt | Entscheidung (PL) |
|---|---|---|
| P35 | Spiegelmodus (keine gespeicherte Auswahl) | Im Spiegelmodus schließt der Filter `.box/` **ganz** aus; die Box holt und spielt nur Originale |
| P36 | Rücksprung und Übertrag (5.6, P24) | Der Übertrag rechnet den **gespeicherten** Zeiger (Position im Original, ohne Rücksprung) in (Stück k, Position in k) um, k = Stück, in dem die Position liegt. Der Rücksprung bleibt, wo er heute ist (`pointer._track_und_position`), wirkt einmal und **innerhalb des Stücks** (bei 0 begrenzt; Stücke beginnen an Pausen oder Kapiteln). Die Restregel misst wie heute vor dem Rücksprung (`test_session_restregel.py`). `lesezeichen_position_s` im `Ziel` ist damit die gespeicherte Position, die Ziel-Phase holt Stück k und k+1. Ersetzt in P24 „erst Rücksprung, dann Übertrag“ und „wirksame Position“ |
| P37 | Rückfall ohne Z0 (P22, P29) | Die Ziel-Phase erkennt den Rückfall nach Aufruf 1: Liegt danach `.box/<folge>/stuecke.json` für die Start-Folge nicht lokal vor, holt sie die Folge als Original wie heute (ein weiterer Aufruf, selten). Die Bedingung `quelle.dateien` (P29) gilt nur im Hauptteil, der die Quellenliste hat |
| P38 | Löscharten `r` und `k`, „vollständig“ | Eigene Einheiten je Folge neben den Ordner-Einheiten; `weicht_ab` zählt eine Folge mit vollständiger lokaler Kopie als vorhanden. „Vollständig“ prüft die Box mit der lokalen `stuecke.json` (klein, beim Scan gelesen) gegen die Größen der Stücke |
| P39 | Zeitpunkt „nicht in `kopien` seit“ | `stand.ohne_kopie_seit` in `var/auswahl.json` (keine neue Datei) |
| P40 | Minima aus S0 | Bestätigt: Befehl 45 mit optionaler Eingabe `kopie` (`hoer` Vorgabe, `box`), hinter der Fähigkeit `boxkopie`; `hello.grenzen.boxkopie_schlange` als `{dateien, bytes}` ohne Höchstwerte; `Serie.kapitel_nr`; `boxkopie.zustand` (`wartet`, `wartet_auf_lautheit`, `fertig`, `fehler`) mit `grund` `ohne_lautheit` |
| P41 | `box_faehig` | Die Box meldet `boxkopie` **immer** (unabhängig von „Gehört“); die Werte von „Gehört“ wie heute. Die Tests `test_gehoert_ha.py` werden in S1 angepasst |
| P42 | `auswahl_id` | Nur HA rechnet sie; die Box vergleicht den Wert, sie rechnet ihn nicht |
| P43 | Pfade und Zeilen im Design | `fundstellen.md` gilt für den Bau; die Pfadangaben `ha/…` im Design sind als `homeassistant/custom_components/tobibox/…` zu lesen |
| P44 | HA-Seite (S2) | „Entfernen sofort“ in `Auswahl._halten`/`_nachsenden`; „Anders einsortieren“ löscht die Kopie wie die übrigen Bewegungen (P15); Zurückholen aus dem Papierkorb: die Platte gilt (P19), HA liest `stuecke.json`, prüft `quelle` gegen das Original und legt den Store-Eintrag neu an („wiedergefunden“), bis dahin keine Änderung an `kopien`; „Original veraltet“ prüft `quelle` aus `stuecke.json` gegen `stat` des Originals (kein eigener Signatur-Speicher); ffprobe neben dem ffmpeg von HA suchen, sonst `shutil.which`, fehlt es: keine Fähigkeit `boxkopie` (E7); die Technik-Seite hört auf `serien_geaendert` |
| P45 | Testdaten der Box (S1) | Box-Tests nehmen `dauer_s` aus `stuecke.json` (`box/tools/testkopie.py --ohne-ffmpeg`); echte mp3 nur im rsync- und im Abnahme-Test |

---

# Resolve der Vertragsprüfung S0 (`review_vertraege_s0.md`)

Stand 07.12. · Projektleitung.

| Nr. | Befund | Entscheidung (PL) |
|---|---|---|
| P46 | V-1 `kopie_art` | Je Folge: `Serie.kopie_art: Mapping[str, Literal["kapitel","abschnitte"]]`; eine Folge ohne Eintrag spielt als Original (oder Ordner). Ebenso `start_s` und `kapitel_nr` je Folge |
| P47 | V-2 Position im Ziel | Überall „gespeicherte Position“ (P36), auch in Tabelle 7 des Designs und in `fundstellen.md`; Vorgabe `None` (kein Lesezeichen), nicht `0.0` |
| P48 | V-3 Rückweg | Welche Fassung gilt, sagt allein `kopie_art` (Folge darin = Stücke). Die Bibliothek liefert `start_s` für jede Folge mit lokaler `stuecke.json`, auch für eine Kopie ohne Eintrag (bleibt 24 h liegen, P21). Rückweg: Zeiger auf Stück k > 0 und Folge nicht in `kopie_art` → Position = `start_s[k]` + Position; ohne `start_s` → Folge von vorn |
| P49 | V-4 Gültigkeit `stuecke.json` | Die Regeln stehen im Vertrag (`dm` 5), das Skript folgt ihm: `titel` String oder `null` (auch bei `kapitel`); `kapitel` aufsteigend, Lücken erlaubt (Zusammenlegen); `start_s[0] = 0`, `start_s[i+1] = start_s[i] + dauer_s[i]` ± 0,5 s; `stuecke` nicht leer; Dateinamen dreistellig, ab 1000 vierstellig |
| P50 | V-5 Größen im Plan | Der Plan rechnet mit den Größen aus `--list-only` (Design, `mqtt`). `stuecke.json` dient nur der Prüfung „vollständig“ (P38). `auswahl-je-box.md` angleichen |
| P51 | V-6 Fähigkeit und Grund | `boxkopie` setzt ffmpeg mit `segment` und `silencedetect` **und** ffprobe voraus; ohne `libmp3lame` bleibt die Fähigkeit (nur schneiden). Grund in der Anzeige über `hello.grenzen.boxkopie_grund`: `null`, `kein_ffprobe`, `kein_segment`, `kein_silencedetect`, `nur_schneiden` |
| P52 | V-8 bis V-12, V-15 | Verweise, Beispiele, Stand korrigieren; die Betriebsdoku heißt `docs/betrieb/box-kopien.md` (kein Namensstreit mit dem Schalter `--schneller-start`); `Serie.dauern` einer Folge aus Stücken = `dauer_s` der Stücke |
| P53 | V-13 kleine Festlegungen | Bestätigt: `ohne_kopie_seit` nur mit gültiger Uhr (`zeit_ok`), `kopien: []` gleich fehlend, vierstellige Namen ab 1000 Stücken |
| P54 | V-14 | P36 ändert einen Satz des angenommenen Designs (Rücksprung); Tobias wird informiert |
| R7 | V-7 Commit-Adresse | **Tobias (07.12.): ab jetzt neutral.** Neue Commits mit der GitHub-noreply-Adresse; alte Commits bleiben unverändert (kein Umschreiben) |

---

# Resolve des Code-Reviews HA (`review_code_ha.md`)

Stand 07.12. · Projektleitung. CH-1 bis CH-11 behoben. Zwei Folgepunkte:

| Nr. | Punkt | Entscheidung (PL) |
|---|---|---|
| P55 | Copy-Zweig und VBR (CH-2) | Nur schneiden (Copy) gilt **nur für CBR-Originale**: höchstens 160 kbit/s **und** die dekodierte Dauer weicht höchstens 1 % von der ffprobe-Schätzung ab (oder ein `Info`-Kopf zeigt CBR). Ein VBR-Original wird immer neu kodiert (128 kbit/s CBR), auch bei niedriger Bitrate. Ohne `libmp3lame` bekommt ein VBR-Original keine Kopie (`grund` `vbr_ohne_lame`). So kennt auch MPD auf der Box die Dauer und springt genau. Kein Xing-Kopf (HA8.3, 13 ms Verlust je Grenze gemessen) |
| P56 | `grund`-Werte | Die bekannten Werte (`ohne_lautheit`, `name_zu_lang`, `original_aendert_sich`, `vbr_ohne_lame`, übrige aus dem Bau) stehen als Liste in `ha-websocket-v1.md` 14.2; das Feld bleibt eine freie Zeichenkette (Seite zeigt Unbekanntes allgemein) |
| P57 | S3-B1 Lautheit (Tobias, 07.12., „Sofort“) | Es gibt keinen `rsgain`-Lauf auf dem NAS (Plan 7.2 = AP 3.9 in Stufe 3b, nie gebaut); kein Original trägt Tags. Ändert P11: HA baut **sofort**, auch ohne Tags. Trägt das Original Tags, kommen sie wie bisher in jedes Stück. HA legt `wartet_auf_lautheit` nicht mehr an, Wert und `grund` `ohne_lautheit` bleiben im Vertrag für alte Einträge; vorhandene Einträge baut der nächste Bestandslauf. Kopie ohne Tags ist so laut wie ihr Original ohne Tags (`replaygain_missing_preamp` −6 dB). Taggt `rsgain` später, ändert sich `quelle` und die Kopie wird einmal neu gebaut (4.4) |
