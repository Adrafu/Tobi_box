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
