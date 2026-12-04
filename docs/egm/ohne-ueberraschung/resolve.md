# Ohne Überraschung: Resolve

Stand 04.12. · Projektleitung · Grundlage: `design_draft.md` Rev. 1, `review_goldfisch_box.md` (OB1 bis OB16), `review_goldfisch_ha.md` (OH1 bis OH15).

## 1. Entscheidungen von Tobias (04.12.)

- **Ü4 Ring im Stillsein** (OB4): „Da will ich blau pulsierend“, solange der Tobie still liegt: bis er zugeordnet ist (Grund `ohne_zuordnung`) bzw. bis
  sein Hörspiel da ist (Grund `fehlt`). Neuer Ring-Zustand, getrennt vom Kometen `laedt` (der heißt: es wird gerade geholt).
- **Ü5 Gesperrter Tonie** (OB13, OH8): eigene Ansage „Diesen Tobie kann ich nicht lesen.“, dann still, keine Meldung an HA.
- **Ü6 Selbststart unter „leiser“** (OB6): ja, mit der leisen Lautstärke. Nie unter „stumm“, nie im Lernmodus, nie nach Neustart oder Start durch Strom.

## 2. Festlegungen der Projektleitung (PL, 04.12.)

| Befund | Entscheidung |
|---|---|
| OB1 Reste des Rückfalls (stumm, Lernmodus, Herunterfahren, Neustart) | Eine Regel: Jedes Ende des Wartens ohne Spielen endet im Stillsein (`fehlt`) mit gemerktem Ziel. Neustart und Start durch Strom mit fehlendem Ziel: Stillsein ohne Ton. `_ziel_still_vorbereiten` und der Fehlerton-Zweig in `_auflegen` entfallen |
| OB2, OH9 Bibliothek oder Konfiguration noch nicht da | P5 gilt für Konfiguration **und** Bibliothek, aber nur, wenn eine Entscheidung davon abhängt: Ohne Konfiguration wird nichts gemeldet und nichts angesagt (sonst falsches „unbekannt“). Mit Konfiguration und ohne Zuordnung: Ansage und Meldung sofort. Mit Zuordnung und ohne Bibliothek: warten auf `BibliothekGeladen`. Feld `wartet_daten`; Sicherheitsnetz 15 s nach dem Auflegen: entscheiden mit dem, was da ist (ohne Bibliothek: Ziel fehlt → Warten). Leere Serie ohne `soll`: wie heute Fehlerton `serie_leer` |
| OB3 Neuer Modus | Kein neuer Modus. `modus` bleibt `pausiert` (unter „stumm“ `gehalten`), dazu Felder `still_grund` (`ohne_zuordnung` \| `gesperrt` \| `fehlt` \| `None`) und `still_ziel` |
| OB4 Ring | Ü4: neuer Ring-Zustand `still`, blau pulsierend, gedämpft (in „leiser“ und Gute Nacht wie `laedt` gedämpft). Vorrang wie `laedt`; `ZustandMelden` bekommt `still: bool`. Gilt auch im Leerlauf mit liegendem Tobie. Magenta beim Auflegen eines Tobies ohne Zuordnung bleibt (1 s, vor dem Pulsieren) |
| OB5 Frist und Endlos-Warten | Frist 2 Minuten nur für K3, Beginn, sobald die Art zu „nur Lesezeichen fehlt“ wechselt. Sicherheitsnetz wie S4: 10 min ohne neue Datei des Ziels → Stillsein. Ton `fehlt` nur einmal je Auflegen (`still_angesagt`); spätere Wechsel ins Stillsein still. Beim Wechsel Stillsein → Warten sofort prüfen, ob das Ziel schon spielbar ist |
| OB6 Selbststart | Ü6. Dazu PL: Er gilt nur, wenn auch der Hauptknopf jetzt spielen dürfte (Gute Nacht, Lernmodus, Konflikte im Kern sperren). Die Zeilen W1 „`pausiert`: still tauschen“ und K9 gelten für echtes `pausiert`, nicht für das Stillsein (ausdrücklich im Design) |
| OB7 Fehlende Zeilen | Alle zehn Punkte als Zeilen in 5.2 (Rev. 2). `KonfigGeladen` ohne Änderung: nichts. Zuordnung im Warten entfernt: Stillsein `ohne_zuordnung` **mit** Meldung. Lernmodus: im Stillsein nichts, Hauptknopf ignoriert; Ende des Lernwartens wie Auflegen. Vor/Zurück im Stillsein: nichts. Gleicher Tobie mit neuer Vorgangs-ID: keine zweite Ansage, keine zweite Meldung. `ZielHolen` wirkt nur für `still_ziel`. `BibliothekGeladen` mit „Serie jetzt da, nur Lesezeichen fehlt“: wie Auflegen (K3) |
| OB8, OH15 „stumm“ | Unter „stumm“ `gehalten` mit `still_grund` und `still_ziel`, Ton `hinweis`, Ring wie heute unter „stumm“. `StummEndet`: Stillsein bzw. `pausiert` mit Ziel, wenn es inzwischen da ist |
| OB9 Felder | Eintritt ins Stillsein löscht `ziel`, `serie_id`, `datei`, Index, Track, Position (wie `_warten_beginnen`). Test: kein `ZeigerSpeichern` für den vorigen Tobie |
| OB10, OH6, OH11 Verträge unvollständig | Rev. 2 ersetzt Abschnitt 7 durch eine Tabelle „Vertrag, Stelle, Änderung, additiv ja/nein“ aus beiden Reviews; Betriebsdoku, README, Werkzeuge, Beispiel-Medien als eigene Zeile (Haiku, Doku-Abgleich). Ü1 bis Ü6 und P-Festlegungen kommen in `docs/plan/` |
| OB11 Tests | Tabelle Zeile → Test; Invariantentest (Stillsein ⇒ keine Zeigerfelder, nie Fehlerton aus Auflegen oder Warten-Ende); Abbildung nach außen; `app`-Test mit echter Vermittlung; Suchtest, dass `ueberraschung` nur noch an den P7-Stellen vorkommt |
| OB12 Namen | Gründe `ohne_zuordnung`, `gesperrt`, `fehlt`; der Hilfsname `_still` (Antwortfrist) wird umbenannt |
| OB13 Ereignis „Entsperrt“ | Zeile gestrichen; Entsperren kommt als Abheben und Auflegen |
| OB14 | Abheben im Stillsein → `pausiert` (wie heute). Folgen-Tobie ohne weiteren Track: Zeile beim Ende des Wartens |
| OB15 Stillsein ohne Aussicht | Die Box protokolliert den Grund (`nicht_in_auswahl` usw.). HA sieht es über die Statuszeile (OH7). Leerlauf: Stillsein zählt wie `pausiert`; „startet von selbst“ gilt nur, solange die Box an ist (in 4 festhalten) |
| OB16 Hauptknopf | Feld `still_ton_zuletzt`, die erste Ansage zählt mit. Im Stillsein `fehlt` stellt der Hauptknopf zusätzlich die Anfrage neu (`SyncBedarf("ziel_fehlt", ziel)`); die Sperre je Ziel in `idle` bremst |
| OH1 Falsche Oberfläche | 6.3 neu für die echte Seite (`tobibox-app.js`, `texte.js`, `seiten/*`). Die zwei „neuen Texte“ entfallen; die vorhandenen Texte in `texte.js` stimmen nach dem Umbau. `tobibox-panel.js`: Ein Agent prüft, ob sie noch geladen wird; wenn nicht, wird sie samt ihren Tests entfernt (eigener Commit). `fakten.md` 5.1 berichtigt |
| OH2 Reihenfolge | Pflicht: erst alle Boxen im Einsatz auf dem neuen Stand (Ü-1), dann HA (Ü-2). Box 2 ist noch nicht im Einsatz; sie bekommt den neuen Stand vor ihrem ersten Einsatz. Gelöscht wird die Überraschungs-Serie (Ü3) von Tobias gleich nach dem Einspielen von HA, ein Zeitpunkt |
| OH3 Leere Auswahl | Keine Vertragsänderung. HA zeigt bei leerer Rechnung „Keine Einträge in der Auswahl“ statt des alten Stands; die Box behält ihren Stand. Selten (keine Tobies, keine Häkchen) |
| OH4 `typ` | `typ` bleibt Pflichtfeld in `serie.json`, HA schreibt `normal`. HA und Box lesen `ueberraschung` wie `normal` (P7). `serie/create` und `serie_anlegen` nehmen `typ` weiter an, nur `normal` gültig (nicht additiv vermeiden); die `typ`-Ausnahmen in `auswahl.py` entfallen |
| OH5 Zuordnungen auf die Überraschung | Ü3 als Checkliste in 6.4: vorher in HA prüfen, ob Tobies auf die Serie zeigen; wenn ja, Tobias ordnet sie neu zu; dann Papierkorb |
| OH7 Statuszeile in HA | Additiv: neues optionales Statusfeld `still` (`ohne_zuordnung` \| `gesperrt` \| `fehlt`). Sätze: „{Box}: Ein Tobie liegt auf, die Box kennt ihn noch nicht.“, „{Box}: Ein Tobie liegt auf, den die Box nicht lesen kann.“, „{Box}: „{Serie}“ ist noch nicht auf der Box.“ Ohne Serie nie „pausiert bei „““ |
| OH10 `kein_platz` | `immer_passt_nicht` entfällt; `kein_platz` nur noch aus der Platzrechnung |
| OH12 „Gehört“ | Alte Sitzungen der Überraschung bleiben; nach Ü3 erscheinen sie wie bei jeder gelöschten Serie |
| OH13 Ansage `fehlt` | Text bleibt. Der Grund steht in HA (OH7) |
| OH14 Vormerkung „nächster neuer Tobie“ | Bleibt: erst die Ansage, dann (durch die Zuordnung) das Hörspiel. Selten (nur mit Vormerkung); kein Eingriff |

## 3. Runde 2: Befunde zu Rev. 2 (`review_goldfisch_rev2.md`, R2-1 bis R2-16)

Festlegungen der Projektleitung (PL, 04.12.). R2-7 hat Tobias entschieden (Ü7, Abschnitt 4).

| Befund | Entscheidung |
|---|---|
| R2-1 Selbststart nur in zwei Zeilen geprüft | Neues Feld `kein_selbststart` (gesetzt bei Dienst-Neustart und Start durch Strom, gelöscht bei Abheben und beim Auflegen eines anderen Tobies). Hilfsfunktion `selbststart_erlaubt(z)` = nicht „stumm“, nicht Lernmodus, nicht `kein_selbststart`. Sie steht vor **jedem** Übergang, der ohne Tastendruck spielt oder ins Warten führt (Zuordnung kommt, Zuordnung zeigt anders, Ziel-Phase startet, Ziel spielbar, Serie jetzt da). Fällt sie: Ziel spielbar → `pausiert` mit Ziel (unter „stumm“ `gehalten`), der nächste Hauptknopf spielt; sonst bleibt das Stillsein, Ring pulsiert weiter. Ü1 gilt darum „außer nach Neustart oder Start durch Strom“ (Ü6 ist enger und geht vor). Hauptknopf unter „stumm“: `SyncBedarf` ohne Ziel (E8) |
| R2-2 `wartet_daten` verbraucht den Neustart-Schutz (blockierend) | Beim Auflegen wird **zuerst** entschieden, ob der Tobie vom Neustart oder vom Start durch Strom ist (`neustart_uid`, `_start_entscheiden`, Prüfung wie heute, solange der Modus noch `leer` ist). Das Ergebnis steht danach in `kein_selbststart`; erst dann wartet die Sitzung auf Daten. Das Warten auf die Strom-Messung (HW8) bleibt davor. Test: Dienst-Neustart mit liegendem Tobie, Konfiguration 10 s später, Zuordnung und Hörspiel da → spielt nicht |
| R2-3 Warten am Anfang und am Ende | Zwei Tabellen: „Warten am Anfang“ (neu) und „Warten am Ende (S4)“ (unverändert nach W1). Ein Tobie im Warten am Ende hat schon gehört; er kommt **nie** ins Stillsein und behält seinen Zeiger |
| R2-4 K3-Frist, Netz, Antwortfrist | Felder `medien_art` (`serie_fehlt` \| `folge_fehlt` \| `nur_lesezeichen`) und `k3_seit`. Die Frist beginnt, sobald die Art `nur_lesezeichen` ist: beim Auflegen oder beim Wechsel durch `BibliothekGeladen`; weitere `ZielHolen(laeuft)` setzen sie nicht neu. Netz: 10 min ohne Fortschritt, Bezug `max(Zeit von laeuft, letzte Datei)`. Antwortfrist ohne `laeuft`: bei `nur_lesezeichen` wie heute die nächste vorhandene Folge; sonst Stillsein `fehlt`. Folgen-Tobie ohne weiteren Track: Frist oder `ende` → Stillsein `fehlt` |
| R2-5 Konfiguration zuerst | `KonfigGeladen` in `wartet_daten` entscheidet sofort, wenn die Zuordnung fehlt oder eine Aktion ist; nur „Zuordnung da, Bibliothek fehlt“ wartet weiter. 15 s ohne Konfiguration: weiter still warten, nur Protokoll `wartet_daten abgelaufen` (kein falsches „unbekannt“). 15 s ohne Bibliothek: Ziel gilt als fehlend → Warten |
| R2-6 Ring-Vorrang | `still` steht hinter dem Zweig „stumm“ und vor der Pause: über Pause, unter Lernmodus, `laedt` und „stumm“. Unter „stumm“ kein Pulsieren. Test mit Leerlauf und liegendem Tobie |
| R2-7 Gute Nacht im Kern nicht sichtbar | Ü7 (Tobias): Gute Nacht gilt wie „leiser“. P8 lautet nur noch: Selbststart nicht unter „stumm“, nicht im Lernmodus, nicht nach Neustart oder Start durch Strom. Keine Vertragsänderung |
| R2-8 Ton `fehlt` einmal, Ton `holen` beim Start | „wie Auflegen“ in den Stillsein-Zeilen löscht `still_angesagt` **nicht**, solange derselbe Tobie liegt; nur Abheben und ein anderer Tobie löschen es. Ein Warten, das aus dem Stillsein kam (`still_ziel` gesetzt), spielt beim Start Ton `holen`; beim Eintritt in dieses Warten kein Ton (nur Komet) |
| R2-9 Vorrang der Zeilen | Vorrangregel: „derselbe Tobie, neue Vorgangs-ID“ und „anderer Tobie“ vor allen übrigen Auflege-Zeilen. Die Neustart-Zeile wird eine Bedingung (`kein_selbststart`), keine eigene Zeile. Bei derselben Kennung wird `figur.vorgang` übernommen. Ausgangszustände einheitlich `leer`, `pausiert`, `beendet`, `gehalten` |
| R2-10 Lernwarten | Zeile „ohne Zuordnung“ gilt „nicht im Lernwarten“. Das Ende des Lernwartens bekommt eine eigene Zeile (Tobie schon gemeldet: Ton `unbekannt`, Stillsein `ohne_zuordnung`, keine zweite Meldung) |
| R2-11 Fehlende Zeilen | Je eine Zeile: Abheben in `wartet_daten` (Feld löschen, wie heute `leer`/`pausiert`); `StummBeginnt` im Stillsein (→ `gehalten`, Felder bleiben); `ZielHolen(ende)` für `still_ziel` (`holen` löschen, sonst nichts); Ende von „stumm“ oder Lernmodus im Stillsein (Ziel spielbar → `pausiert` mit Ziel, kein Selbststart). Neustart und Start durch Strom mit fehlendem Ziel: Stillsein `fehlt` ohne Ton, **mit** `SyncBedarf("ziel_fehlt", ziel)`; das Hörspiel wird geholt, gespielt wird erst auf Tastendruck |
| R2-12 Streichliste | `_ziel_still_vorbereiten` bleibt, gekürzt um den Überraschungs-Zweig. Der Satz zu „`pausiert`: still tauschen“ und K9 entfällt (die Zeile entfällt ganz) |
| R2-13 Ziel im Status | `ZustandMelden` bekommt `still_serie` und `still_folge` (aus `still_ziel`). Status an HA: Objekt `still: {grund, serie_id, folge}`. HA sucht den Namen in der eigenen Bibliothek |
| R2-14 Antwortfelder | Feld `ueberraschung` entfällt in den Antworten von `serien/list`, `serie/delete`, `folge/delete` (nicht additiv); `serie/auf_boxen` ohne `ueberraschung_immer`. Fundstellen `ha-websocket-v1.md:527, 694-697, 1898` |
| R2-15 Rest OH3, OH4 | Text „Keine Einträge in der Auswahl“ in die Tabelle 6.3. `typ` bleibt in den Antworten; `online.js:51` (`=== 'normal'`) bleibt richtig. Ü-2 prüft `eingang.py:1115`, `neu_einsortieren.py:360`, `online.py:1037, 1738, 1787, 2239`, `media.py:1603`: Prüfungen auf `normal` lesen `ueberraschung` wie `normal` (P7). Die P7-Stellen stehen als Liste in Abschnitt 7; der Suchtest nutzt sie |
| R2-16 `docs/plan/` | Eingetragen mit Rev. 3 (vor der Freigabe der Verträge) |

## 4. Entscheidung von Tobias zu Runde 2 (04.12.)

- **Ü7 Selbststart unter Gute Nacht** (R2-7): „Ja, wie bei „leiser““. Kommt das Hörspiel, während Gute Nacht läuft, startet es leise von selbst
  (wie heute der Hauptknopf unter Gute Nacht).

## 5. Ü-0 Verträge (04.12., PL)

Freigabe Tobias 04.12. („Ja, freigeben“). Sieben Agents (Sonnet: `core-interface.md`, Designs W1 und Box-Software; Haiku: `data-model.md` mit
`reader-v1.md`, `mqtt-v1.md`, `ha-websocket-v1.md`, Designs Auswahl und HA-Oberfläche, Fundstellen-Liste `fundstellen.md`). Offene Punkte der Agents
von der PL entschieden: Verbot „Überraschung als Ziel“ fällt überall; `serie/create` mit `typ` ungleich `normal` → `invalid_format`; Prüfpunkt
`medien` nur „lesbar“; Ablehnung im Lernwarten meldet neu (Vertrag), Frist-Ende nicht; Zeilen des Designs in anderen Dokumenten mit Präfix „OÜ-“;
Warten nach der Restregel hat die Art `nur_lesezeichen` (Frist gilt); Playlist fehlt (Stufe C) wie fehlende Serie; `still`-Sätze ersetzen in HA den
Satz zur Wiedergabe; alte Überraschungs-Serie bis Ü3 wie jede Serie (Häkchen erlaubt, Zusammenführen möglich). Prüfung durch einen frischen Agent:
`review_vertraege_ue0.md` (0 blockierend, 4 wichtig, 9 klein), alle eingearbeitet; Regel 25 im Datenmodell nur für die fehlende Folge bestätigt.
Design dadurch Rev. 3.1 (Klarstellungen, kein neues Verhalten).
