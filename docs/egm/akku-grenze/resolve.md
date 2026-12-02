# Ladeschutz: Resolve (EGM Schritt 4)

Stand 02.12. · Grundlage: `review_goldfisch.md` (Befunde G1 bis G16) zum Entwurf `design_draft.md` Rev. 1. Der Goldfisch kannte die
Entscheidungen F1 bis F3 (Abschnitt 11 des Entwurfs) noch nicht.

## 1. Festlegungen der Projektleitung (Technik, ohne Rückfrage)

| Befund | Festlegung |
|---|---|
| G1 | Ladeschutz in **eigener Methode** von `Power` mit eigenem `try/except`, **nach** Lader, Akku, Warnung und Tiefstand. Ein Fehler dort bremst nie die bisherigen Meldungen. |
| G2 | Reines Modul `ladeschutz.py` (Soll auswerten, Datei lesen und schreiben); `app.py` erzeugt es und gibt es an `Power` und `ha`. Uhr und `zeit_ok` aus der vorhandenen `Zeitquelle`. Datei nur bei Änderung schreiben (`data-model.md` 1.6, 1.7). |
| G3 | Auslösebedingung von `boxen.geaendert` (`ha-websocket-v1.md`, `hub.py`) um eine Änderung des Solls erweitern. |
| G4 | Einführung: **zuerst Mosquitto-Recht** (Neustart des Add-ons nur nach Tobias' Ja), dann Box, dann Integration. Vertragsliste um beide ACL-Formen, die Beispieldatei und `docs/betrieb/mqtt-konten.md` ergänzen. |
| G5 | Eigenes Thema bleibt. **Name `tobibox/<box>/vorgaben`** statt `einstellungen` (keine Verwechslung mit den globalen Einstellungen). Vertragsliste um `mqtt-v1.md` 1, 2 (Themenbaum), 4.4 und 8 ergänzen. |
| G6 | **Keine Revision** im neuen Thema. Es ist retained, der Broker liefert immer die letzte Nachricht; die Box nimmt die letzte gültige. Ein Echo `soll`/`bis` im Status zeigt HA, was angekommen ist. |
| G7 | Bei Abweichung neu setzen mit **Rückzug** (10 s, 30 s, 2 min, dann alle 10 min), Protokoll **nur beim Wechsel** (gesetzt, gescheitert, wieder gut). |
| G8 | `aus_bis` nach Ablauf meldet die Box als `soll = an` mit `abgelaufen = true`. Ungültiges `bis` (fehlt, keine Zahl, mehr als 48 h in der Zukunft): Nachricht ungültig, alter Stand bleibt. Bei dauerhaft unsicherer Uhr bleibt der Schutz höchstens bis zum Ablauf aus, den HA schickt; ohne HA bis die Uhr sicher ist (bewusst, Reise). |
| G9 | Eigener Store der Integration (Muster `tobibox.favoriten`). Jede neue Wahl bricht den alten Zeitpunkt ab. Vertragsliste `ha-websocket-v1.md` vervollständigen (Übersicht, 2.3, 4.1, Fehlercodes, 14.1, `const.py`). Rechte: siehe Frage R2. |
| G10 | Hinweis „noch nicht übernommen“ vergleicht das Echo `(soll, bis)` im Status mit dem Soll in HA. Eigener Text für `ist = null` („Box meldet den Ladeschutz nicht“). |
| G13 | `ladeschutz` in `_STROM_SCHLUESSEL`; Antwortformat am Pi ist bestätigt (`set_battery_input_protect: done`, `battery_input_protect_enabled: true`); `SimStrom` und `tobibox sim power --ladeschutz` in LS1; `core-interface.md` 9 mitziehen. |
| G14 | Fehlercode `ladeschutz_nicht_gesetzt` **entfällt**; HA leitet die Abweichung aus dem Status ab. |
| G15 | Fälle ergänzen: Datei fehlt, kaputt oder zu neu (kaputte Datei nicht überschreiben, Vorgabe `an`), leere Nutzlast ändert nichts. |
| G16 | Abnahme des 24-h-Modus ohne Eingriff in `.storage`: eine von Hand veröffentlichte Nachricht mit `aus_bis = jetzt + 120 s` (nur nach Tobias' Ja) oder der Test am Mac. |

## 2. Fragen an Tobias

| Nr. | Befund | Frage | Antwort |
|---|---|---|---|
| R1 | Umfang | In zwei Stufen bauen? Stufe 1 nur die Box: Schutz immer an (Notbremse in `tobibox.toml`), Ist und Soll im Status. Stufe 2 HA: Thema, Knöpfe, Entität. | **Alles zusammen** (Tobias, 02.12.) |
| R2 | G9 | Rechte: bleibt F2 (alle, die bearbeiten dürfen, auch „dauerhaft aus“)? Oder „24 Stunden aus“ für alle, „dauerhaft aus“ nur Administratoren? | **Alle wie bisher (F2)**: alle mit Bearbeiten-Recht (`alltag`) dürfen alles (Tobias, 02.12.) |
| R3 | G11 | Anzeige: „am Strom“ statt „lädt“ **überall** (auch ohne Ladeschutz, „lädt“ stimmt schon heute bei vollem Akku nicht)? | **„lädt“ nur, solange der Akku wirklich Strom bekommt; „am Strom“, wenn er voll oder an der Ladegrenze ist.** Die Box leitet das aus dem Verlauf ab (Design 4.4), weil der PiSugar es nicht meldet |
| R4 | G12 | Schutzregel: Fällt der Akku **am Strom** unter 30 %, schaltet die Box den Ladeschutz aus und meldet es (der Akku soll am Strom nie leerlaufen, Warnung und Tiefstand greifen am Strom nicht). | **Ja, unter 30 % aus** und melden |

M2 (läuft der Pi am Strom, ohne den Akku zu leeren) ist ein **Tor vor dem Bau von LS1**: Der Mitschrieb an Box 1 muss das zeigen.

## 3. Runde 2: zweiter Goldfisch (`review_goldfisch_2.md`, H1 bis H9) zu Rev. 2

| Befund | Festlegung der Projektleitung |
|---|---|
| H1 | Bei aktiver Notregel behandeln Warnung und Tiefstand die Box wie ohne Strom; sie fährt geordnet herunter, statt leerzulaufen (Design 4.6). |
| H2 | Die Entität „Ladeschutz“ legt die **Integration per MQTT-Discovery** an (gleiche `identifiers`, gleiche Domäne `mqtt`, also dasselbe Gerät), Befehl über `tobibox/<box>/ui/ladeschutz`, Zustand aus `tobibox/<box>/vorgaben`, ohne `availability_topic`. Keine eigene Plattform (Design 5). |
| H3 | „lädt“ über Median-Vergleich mit Hysterese (+2 / 0 Punkte), Test „79/80/79/80 bleibt `false`“ (Design 4.5). |
| H4, H9 | Verlauf in `ladeschutz.py` aus den Messungen von `Power.pruefe` mit `monotonic`, Lücken erlaubt, Stromausfall unter 60 s verwirft nichts; Schnitt zwischen `Power`, `ladeschutz` und `ha` beschrieben (Design 4.1, 4.5). |
| H5 | Notregel endet bei 50 %, Abstecken oder Neustart; einmal je Andocken melden; bei Soll `aus` nur melden (Design 4.6). |
| H7 | Vertragsliste ergänzt (Design 8). |
| H8 | Erste 15 min am Strom `laedt = null`, Seite zeigt neutral „am Strom“; die Voll-Grenzen entfallen (Design 4.5, 6). |

| Nr. | Frage an Tobias | Antwort |
|---|---|---|
| R5 (H6) | Der HA-Sensor „Lader“ zeigt wegen seiner Geräteklasse „lädt“, sobald Strom anliegt. Geräteklasse auf „Stecker“ (`plug`, Anzeige „eingesteckt“) ändern und einen neuen Sensor „Lädt“ aus der Schätzung dazu? (Discovery der Box, `mqtt-v1.md` 6.2) | **So lassen** (Tobias, 02.12.): nur die Tobi-Box-Seite unterscheidet „lädt“ und „am Strom“; Discovery unverändert |

## 4. Messung an Box 1 (02.12.)

| Nr. | Frage an Tobias | Antwort |
|---|---|---|
| M2 | Mit Schutz fällt der Akku am Strom von 100 % auf etwa 80 % und hält dort mit schnellen, flachen Zyklen (der Pi zieht bei gesperrtem Laden aus dem Akku). Zählt das Tor M2 als bestanden? | **Ja, bestanden** (Tobias, 02.12.). Stufe S entfällt; M1 von unten und M3 wandern nach LS4 |

Festlegung der Projektleitung dazu: Schätzung „lädt“ an der Grenze nach Design 4.5 Rev. 2.2 (Schutz an und Median ≥ 77 % →
`false`, sonst Schwelle +3).

| Nr. | Frage | Antwort |
|---|---|---|
| R6 | Zur 77-%-Regel (Schutz an): auch eine Regel für den Akku ohne Schutz? | **Ja (Tobias, 02.12.):** Schutz aus und Median ≥ 97 % → `laedt = false` („am Strom“). Design 4.5, `mqtt-v1.md` 3.3 |
