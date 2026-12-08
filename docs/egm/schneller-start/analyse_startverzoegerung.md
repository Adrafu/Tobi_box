# Analyse S3-B4: Start kommt 4,6 s und 9,6 s zu spät

Stand 08.12. Nur Analyse, kein Code geändert. Quelle: Journal von Box 1 (Sync mit vielen neu getaggten Dateien, SD-Karte voll ausgelastet).

## Kurzfassung

- **Ursache (bestätigt im Code und im Test, am Pi noch nicht gemessen):** `app` führt alle Kernbefehle in **einer** Warteschlange nacheinander aus (`app.py:1459`). `ZeigerSpeichern` wird dabei abgewartet (`app.py:1117`, `await asyncio.to_thread(self.resume.speichern, ...)`). `Abspielen` steht laut Rang (Vertrag 6.4) dahinter. Der Schreibvorgang (`.tmp` schreiben, `fsync`, Hardlink `.bak`, `replace`, Verzeichnis-`fsync`, `store.py:95-125`) dauert bei ausgelasteter SD-Karte Sekunden: In einer Journal-Zeile fehlen 1,6 s, in der anderen 11 s zwischen Ende der Pause und `zeiger_gespeichert`. Der Thread läuft zwar neben der Schleife, aber der Ausführer wartet auf ihn.
- **Warum `fsync` so lange dauert (wahrscheinlich):** ext4 schreibt beim `fsync` das ganze Journal fest, und das hängt an den vielen schmutzigen Seiten des rsync. Das ist eine Vermutung, am Pi nicht gemessen.
- **`pausieren` 2,9 s nach `abgehoben` (wahrscheinlich):** Es stand in der Warteschlange hinter einem früheren langsamen Befehl (ein `ZeigerSpeichern` aus dem Schritt davor). Die 3 s `dauer_ms` des `pausieren` selbst liegen im Player (Sperre `_lock` oder MPD-Antwort), nicht in der Schlange. Das zweite Stück ist nicht belegt.
- **Empfehlung: Option B** (Zeiger-Schreiben in einen eigenen Schreib-Task, der Ausführer wartet nicht). Aufwand klein bis mittel (etwa 1 Tag mit Tests), Risiko niedrig bis mittel, Vertrag 6.4 braucht einen Satz Klarstellung (Tobias' Ja).
- **Reproduziert:** ja, in einem Unit-Test (Abschnitt 5): Mit 1 s Schlaf im Schreiben startet `Abspielen` nach 1,01 s statt sofort.

## 1. Wie laufen Kernbefehle?

- `verarbeite` (`app.py:556`) lässt den Kern laufen, sortiert die Befehle (Rang, `core.py:48-60`) und stellt sie mit `put_nowait` in `self.befehle` (`app.py:~624`). Eine Warteschlange, ein Ausführer.
- `_ausfuehrer` (`app.py:1459-1467`): `await self._fuehre_aus(b, mono)` je Befehl, streng nacheinander. Es gibt keine zweite Schlange.
- `Abspielen` wartet also auf jeden Befehl davor, vor allem auf `ZeigerSpeichern` (`app.py:1116-1117`). Zusätzlich wartet es nur dann auf Töne, wenn welche laufen (`app.py:1269-1278`); das ist hier nicht der Fall.
- Das Speichern läuft per `asyncio.to_thread`, also nicht auf der Schleife, aber **mit `await`**. `ResumeStore.speichern` ruft `schreibe_atomar` mit mehrfachem `fsync` (`store.py:95-125`). Der Standard-Executor ist ein `ThreadPoolExecutor` (`app.py:1809`), geteilt mit Bibliothek, Auswahl, `outbox`, `gehoert`.
- Andere Ein-/Ausgabe im Befehlsweg:
  - `Protokoll`: in `verarbeite` sofort, `logging` nach stdout (`eventlog.py:197`). Blockiert nur, wenn journald die Pipe nicht leert.
  - `outbox`: Schreiben im Thread (`outbox.py:109`).
  - `gehoert_puffer`: `fsync` nur bei `sync=True` (Herunterfahren, Dienstende), sonst Hintergrund-Task im Thread (`gehoert_puffer.py:150-180`).
  - `lauf.nachfuehren` (`app.py:1055`, `lauf.py:64`): `write_text` **auf der Schleife**, bei jedem Wechsel des Tobies, ohne `fsync`.
  - MPD-Client: asynchron unter `_lock` (`player.py:93`, Befehls-Timeout 5 s, `player.py:49`).

## 2. Warum `pausieren` erst 2,9 s nach `abgehoben`?

Der Kern gibt bei `abgehoben` `Pausieren` (Rang 3) vor `ZeigerSpeichern` (Rang 4) aus. `pausieren gesendet` wird erst in `_fuehre_aus` geschrieben (`app.py:1106-1109`). Die 2,9 s liegen also vor dem Ausführen und damit in der Schlange: Davor stand noch ein Befehl, der nicht fertig war. Wahrscheinlich war das ein `ZeigerSpeichern` des Schritts davor (`periodisch`, `figurwechsel`) in einem hängenden `fsync`. Das Journal zeigt diesen Befehl nicht, weil `zeiger_gespeichert` erst nach dem Schreiben geloggt wird (`store.py:402`).

Weitere Blocker auf der Ereignisschleife (nicht im Befehlsweg, aber sie verzögern `verarbeite` und alles andere):
- `ha.py:987` `auswahl.setze_abgelehnt` ruft `speichern()` (mit `fsync`) synchron auf der Schleife auf (die Annahme läuft dagegen im Thread, `ha.py:975`).
- `sync.py:1084` `sp.protokolliere_loeschen(...)` ist offenbar ein synchroner Aufruf mit `speichern()`.
- `lauf.schreibe` (siehe oben): `write_text` mit `O_TRUNC` kann bei vollem ext4-Journal ebenfalls hängen.
Ob eines davon am 08.12. beteiligt war, zeigt das Journal nicht. Um es zu klären, müsste man auf dem Pi Schleifenverzug messen (z. B. `loop.slow_callback_duration` / Debug-Modus).

Die 3 s `dauer_ms` des `pausieren` selbst: `player.pausieren` wartet unter `async with self._lock` (`player.py:244`), bis ein anderer Player-Aufruf fertig ist. Welcher, ist offen (z. B. Statusabfrage bei MPD-DB-Update).

## 3. Ist „erst Zeiger speichern, dann spielen“ vorgeschrieben?

- Vertrag `core-interface.md` 6.4: Rang `Pausieren` 3, `ZeigerSpeichern` 4, `Abspielen` 5; „`app.py` führt die Befehle genau in dieser Reihenfolge nacheinander aus“. Das ist die Ausführungsreihenfolge, keine Abhängigkeit.
- **Keine Datenabhängigkeit:** `Abspielen` liest nicht aus `resume.json`. Der Kern trägt den Zeiger in seinem Zustand (`session.py:465-486`, `_speichern` `session.py:~500`). `ResumeStore._zeiger` wird nur vom Speichern selbst gelesen (`store.py:388-400`).
- Zu erhalten sind: (a) die Hörstelle geht bei Stromausfall nicht verloren, (b) Schreibungen von `resume.json` bleiben in Reihenfolge (`zaehler`, `unveraendert`-Vergleich hängen am vorigen Stand).
- Beides geht auch, wenn das Spielen nicht auf das Speichern wartet, solange nur **ein** Schreiber die Schreibungen in Reihenfolge abarbeitet. Das Fenster für Verlust ist heute und danach gleich groß (der Befehl wird so oder so erst nach dem Abheben ausgelöst); es wird eher kleiner, weil das Schreiben sofort startet.
- Beim Dienstende/Herunterfahren muss der Schreiber **leer gelaufen sein**, bevor `poweroff` kommt (wie `gehoert_puffer.warte_gespeichert`, `gehoert_puffer.py:~185`; Fristen `GEHOERT_ENDE_WARTEN_S`, `THREAD_ENDE_WARTEN_S`, `app.py:102-107`).

## 4. Optionen

| | Was | Vorteil | Nachteil / Risiko | Vertrag |
|---|---|---|---|---|
| **A** | Rang tauschen: `Abspielen` vor `ZeigerSpeichern` | einfach, eine Zeile in `_RANG` | Behebt nur den Fall „Zeiger direkt vor Abspielen“; der Ausführer wartet danach trotzdem auf den Zeiger, der nächste Befehl verzögert sich weiter (z. B. nächstes `Pausieren`). Bricht viele Kerntests. | 6.4 ändern (Rang), alle Tests mit Rang-Annahme |
| **B (empfohlen)** | `ZeigerSpeichern` im Ausführer nur **einreihen** in einen eigenen Schreib-Task (eigene Queue, ein Schreiber, Reihenfolge fest); Ausführer macht sofort weiter. Dienstende wartet auf leere Queue (mit Frist). | Pause und Start nie mehr von der SD-Karte abhängig; Reihenfolge der Schreibungen bleibt; Rang bleibt | Neuer Task mit Lebenslauf (Start, Leeren beim Beenden); Fehlerbehandlung (heute: Ausnahme in `befehl_fehler`); Tests, die nach `join()` ein geschriebenes `resume.json` erwarten, müssen auf den Schreiber warten | 6.4: ein Satz, dass `ZeigerSpeichern` nur übergeben wird und der Schreiber die Reihenfolge hält. Rang bleibt |
| **C** | Wie B, plus Zusammenfassen je Zeigerschlüssel („neuester Stand gewinnt“) | weniger Schreibungen bei Stau (sinnvoll bei vielen `periodisch`) | Mehr Logik; `zaehler`/`benutzt_am` müssen stimmen; Verlust von Zwischenständen dokumentieren | wie B, plus Satz zum Zusammenfassen |
| D (zusätzlich) | `fsync`-Kosten senken: `.bak`-Hardlink und Verzeichnis-`fsync` nicht im selben Schritt, oder rsync drosseln / `vm.dirty_*` klein | lindert die Ursache | ändert die Haltbarkeitsregeln aus `data-model.md` 1.2 oder die Deploy-Konfiguration; nicht allein ausreichend | `data-model.md` 1.2 |

Für B zusätzlich sinnvoll: `lauf.schreibe` und `auswahl.setze_abgelehnt` / `protokolliere_loeschen` in den Thread legen (gleiche Art Fehler, kleine Änderungen).

**Tests, die das heutige Verhalten festnageln:**
- `box/tests/unit/test_core.py:77-84, 313` (Rang-Reihenfolge der Kernausgabe)
- `box/tests/cuj/test_cuj02_abheben.py:6` (`Pausieren` dann `ZeigerSpeichern`)
- `box/tests/unit/test_app_toene.py:295` (Töne rücken vor `Abspielen`, Rest bleibt in Reihenfolge)
- `box/tests/unit/test_store.py`, `test_store_powerloss.py` (Schreiben atomar, `.bak`)
- `box/tests/unit/test_app.py` (Marker, Beenden), `test_gehoert_app.py` (Vorbild für den Schreiber)
- Option B lässt die Kerntests unberührt. Neu nötig: Test „Abspielen läuft, obwohl das Speichern hängt“, Test „Reihenfolge der Schreibungen bleibt“, Test „Beenden leert den Schreiber“.

## 5. Reproduktion im Unit-Test

Ja, schnell. Nur als Temp-Datei gelaufen und wieder gelöscht, nicht im Repo; Kopie unter `/private/tmp/claude-502/-Users-sieber-Tobi-box/58fb9ebd-ebf7-4be6-9b38-64836560e2d0/scratchpad/test_tmp_s3b4.py`.
- Fixture `app` aus `test_app.py` verwenden, `app.player` durch einen Spion ersetzen (`pausieren` und `abspielen` notieren `time.monotonic()`).
- `app.resume.speichern` per `monkeypatch` durch eine Funktion mit `time.sleep(1.0)` ersetzen.
- `Pausieren("abgehoben")`, `ZeigerSpeichern(...)`, `Abspielen(...)` in `app.befehle` legen, `_ausfuehrer` als Task starten, `await app.befehle.join()`.
- Ergebnis: `pausieren` bei 0,00 s, `abspielen` bei 1,01 s. Nach einer Umsetzung von B muss `abspielen` bei etwa 0 s liegen. Für den Regressionstest also: `assert abspielen - t0 < 0.2`, und danach (nach Leeren des Schreibers) liegt der Zeiger auf der Platte.

Gelaufen: dieser eine Test grün (Beweis der Wartekette). Volle Suite nicht gelaufen (kein Code geändert).

## Offen / nächste Messung am Pi

- Bestätigen, dass `schreibe_atomar` unter Last Sekunden braucht: Zeitstempel vor und nach `schreibe_atomar` loggen (`dauer_ms`) oder `strace -T` auf `fsync` während eines Syncs.
- Schleifenverzug messen (siehe Abschnitt 2), um die Schleifen-Blocker zu bewerten.
