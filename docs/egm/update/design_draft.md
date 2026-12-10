# Box-Update aus HA (AP 3.8 neu, Variante B): Entwurf

Rev. 1, 10.12.2026, Projektleitung. Grundlage: `concepts_brief.md` (Entscheidungen von Tobias 08.12.), `fakten.md` (07.12., Varianten), `fakten_nachtrag_10-12.md`. Ersetzt nach Annahme den Update-Teil von `docs/designs/box-software.md` (Grundsatz, Ablauf „Paket, Signatur, `releases/`, `current`, `guard.py`“, AP 3.8) und hebt dort die Ablehnung „Update per `git pull`“ auf (Tobias 08.12., Entscheidung 1).

## 1. Ziel und Grenzen

**Ziel:** Ein Knopf in HA bringt einen freigegebenen Stand auf eine Box, ohne SSH. Besteht die Box danach den Selbsttest nicht in 15 min, geht sie von selbst auf den letzten guten Stand zurück und meldet den Grund in HA. HA zeigt je Box die laufende Version `X.Y.Z` und die verfügbare.

**Nicht Teil:** Leser-Firmware, Betriebssystem, HA selbst (bleibt: HA-Terminal von GitHub; Regel „erst die Boxen, dann HA“, Entscheidung 7), automatisches Update, Update über den Hotspot.

**Bedingungen (wie gebaut, `idle.py`, `core-interface.md` 9 Punkt 9):** Heimnetz, am Lader, spielt nicht, kein Sync, kein anderes Update, Uhr sicher, Befehl nicht abgelaufen (300 s).

## 2. Freigabe und Versionen

- **Freigabe = Git-Marke `box-vX.Y.Z`** im öffentlichen Repo auf GitHub (Entscheidung 2 und 4). Nur solche Marken kommen per Knopf auf eine Box; der Hauptzweig nie. Vertrauen: Tobias' GitHub-Konto mit Zwei-Faktor-Anmeldung, keine Signatur (Entscheidung 8).
- **Wer setzt die Marke:** Tobias gibt im Chat frei („Freigabe 0.2.0“); die Projektleitung setzt die Marke auf den genannten Commit und pusht sie. Vorher: ganze Box-Testreihe grün, Abnahme des Inhalts erledigt.
- **Versionsschema:** `0.MINOR.PATCH`. MINOR steigt mit einem angenommenen Design, PATCH mit jeder weiteren Freigabe. Erste Marke: `box-v0.2.0` (Stand mit Update).
- **Version auf der Box:** `install.sh` schreibt `/opt/tobibox/app/VERSION` (JSON: `version` aus der nächsten Marke `box-v*` laut `git describe`, `stand` = Kurz-SHA, `abstand` = Commits seit der Marke, `geaendert` = lokale Änderungen ja/nein). `tobibox.__version__` liest diese Datei, sonst `0.0.0`. `tobibox status`, Journal `app` `start` und der MQTT-Status zeigen Version und Stand.
- **Ein Stand ohne Marke** (Entwicklung, `git pull` von Hand) meldet die Version der letzten Marke und `abstand` > 0; HA zeigt dann „0.2.0 + 3 (b7827b2)“.

## 3. Woher HA weiß, was verfügbar ist

HA fragt die Marken `box-v*` über die öffentliche GitHub-Schnittstelle ab (ohne Anmeldung; beim Start, alle 6 h und beim Öffnen der Seite Technik, höchstens alle 5 min), nimmt die höchste `X.Y.Z` und vergleicht mit der Version jeder Box. Der Knopf `update` (gibt es, `mqtt-v1.md` 9) sendet `cmd` `update` mit `daten.version` = diese Version. Fällt GitHub aus, zeigt HA „verfügbar: unbekannt“ und der Knopf ist gesperrt.

Alternative (verworfen): Die Box fragt `git ls-remote`. Dann sieht HA nichts, solange die Box aus ist oder unterwegs.

## 4. Ablauf auf der Box

**Rechte:** Der Dienst `tobiboxd` (Benutzer `tobibox`) darf nicht root werden (heute nur `systemctl poweroff`). Er schreibt nur eine **Anfrage**; ein eigener root-Weg führt aus:

1. `tobiboxd` prüft die Bedingungen (wie heute) und die Form der Version (`^\d+\.\d+\.\d+$`), schreibt `$STATE/var/update_anfrage.json` (`{"version": "0.2.1", "befehl_id": …, "zeit": …}`) atomar und meldet `update` `zustand` `laeuft`.
2. `tobibox-update.path` (systemd, root) sieht die Datei und startet `tobibox-update.service` (oneshot, root, eigene Einheit, also nicht im cgroup von `tobiboxd`; stirbt nicht, wenn `install.sh` den Dienst neu startet). `TimeoutStartSec=15min` (Entscheidung 9).
3. `tobibox-update.service` ruft `/opt/tobibox/bin/update.sh` auf. Das Skript liegt **außerhalb** des Code-Ordners (von `install.sh` kopiert; ein laufendes Update tauscht es nicht unter sich aus). Schritte:
   1. Anfrage lesen und löschen, Version prüfen, `update.json` schreiben: `zustand` `laeuft`, `ziel`, `vorher` (Version und Commit des laufenden Stands = letzter guter Stand).
   2. Quelle ist ein eigener Klon **`/opt/tobibox/src`** (root, nur `box/` und `deploy/` per Sparse-Checkout). `git fetch --tags origin`, Marke `box-v<ziel>` muss existieren, `git checkout --detach box-v<ziel>`.
   3. `deploy/pi/install.sh` aus diesem Klon. Es installiert, schreibt `VERSION`, startet `tobiboxd` neu. Endet es mit Fehler: Rückfall (Schritt 5).
   4. `update.json` `zustand` `testing`. `tobiboxd` startet und macht im Zustand `testing` den Selbsttest (Abschnitt 5); das Ergebnis schreibt er nach `$STATE/var/selbsttest.json`. `update.sh` wartet darauf bis zur Frist (15 min ab Schritt 1 insgesamt).
   5. **Bestanden:** `update.json` `ok`, `vorher` wird der neue Stand. **Nicht bestanden, Frist um, `install.sh` fehlgeschlagen oder `git` fehlgeschlagen:** `git checkout --detach <vorher.commit>`, `install.sh` erneut, `update.json` `failed` mit Grund; nach dem Neustart meldet `tobiboxd` `fehler` `baustein="update"`, `code="rueckfall"` an HA (gibt es, `mqtt-v1.md`).
4. **Strom weg oder Neustart mitten im Update:** `tobibox-update-pruefen.service` (oneshot, root, vor `tobiboxd`) sieht `update.json` mit `laeuft` oder `testing` und ohne laufendes `update.sh`: Bei `laeuft` sofort Rückfall wie 3.5. Bei `testing` gilt der Selbsttest des nächsten Starts; ein zweiter Neustart in `testing` führt zum Rückfall.
5. **Netz weg mitten im Update:** `git fetch` scheitert vor jeder Änderung: `failed`, nichts geändert. Scheitert `pip` in `install.sh` mitten drin, ist die venv möglicherweise halb: Rückfall versucht `install.sh` mit dem alten Stand; braucht das Netz und fehlt es, bleibt `update.json` `failed` mit Grund „Rückfall braucht Netz“ und `tobibox-update-pruefen` versucht beim nächsten Start erneut. **Offen für den Review:** reicht das, oder soll `install.sh` die venv vorher kopieren (`venv.alt`) und beim Rückfall zurückschieben (ohne Netz)?

Während des Updates: kein Ton, LED-Ring wie im Design (zwei Pulse), Box schaltet nicht ab (Leerlauf, Akku-Tiefstand bleibt Vorrang), Tobies werden angenommen, aber nicht gespielt („die Box ist gleich wieder da“: Ton `hinweis`).

## 5. Selbsttest (Entscheidung 6, ohne Testton)

Im Zustand `testing` nach dem Start, höchstens 5 min: Dienst meldet `READY=1`, MPD antwortet und eine Ausgabe lässt sich öffnen, Leser meldet `HELLO` mit passender Protokollversion (ohne Leser: Simulation gilt als bestanden, mit Hinweis), Zustandsdateien lesbar, MQTT verbunden. Ergebnis in `selbsttest.json` (`bestanden`, `punkte`, `grund`). Die Ereignisse `UpdateGestartet` und `SelbsttestErgebnis` (`events.py`, gibt es) werden dabei erzeugt.

## 6. HA-Seite

Seite Technik, je Box: „Version 0.2.1 (b7827b2)“, „Verfügbar: 0.2.2“, Knopf „Aktualisieren“ (aktiv, wenn verfügbar > laufend und Box online; die Box prüft die Bedingungen und lehnt sonst mit Grund ab, der wie heute angezeigt wird), danach „Wird aktualisiert …“, „Aktualisiert auf 0.2.2“ oder „Zurück auf 0.2.1: <Grund>“. Kein Vormerken (der Befehl läuft nach 300 s ab).

## 7. Umstieg der heutigen Box

Einmal von Hand am Pi (letzte SSH-Runde): neuer `install.sh` legt `/opt/tobibox/src` an (Klon von GitHub, Marke `box-v0.2.0`), installiert `update.sh`, die Einheiten und `VERSION`. Danach nur noch per Knopf. Der Klon `~/Tobi_box` im Home-Ordner bleibt für Tests.

## 8. Vertragsänderungen (brauchen Tobias' Ja)

- `mqtt-v1.md`: Status `update.zustand` zusätzlich `laeuft`; neues Feld `stand` (Kurz-SHA, `abstand`, `geaendert`) neben `version`; der Knopf nimmt die Version von GitHub statt aus `releases/` (Zeile 595).
- `core-interface.md`: Ablauf Update (Anfrage-Datei statt Prozess im Dienst), Selbsttest-Punkte, Zustände.
- `data-model.md`: `update.json`, `update_anfrage.json`, `selbsttest.json`, `VERSION`; Rückfall spielt **keine** Zustandsdateien zurück (anders als im alten Design: `config.json` zurück würde HA verwirren; alle Zustandsdateien sind additiv, `schema_version` bleibt).
- `ha-websocket-v1.md`: Version, verfügbar, Update-Zustand je Box für die Seite Technik.
- `box-software.md`: Update-Abschnitte ersetzen.

## 9. Arbeitspakete

- **U0** Verträge (nach Ja).
- **U1 Box** (Sonnet): `VERSION` in `install.sh`, `__version__`, Status/Journal; Anfrage statt Ablehnung; Selbsttest im Zustand `testing`; Tests.
- **U2 Box-System** (Sonnet): `update.sh`, `tobibox-update.path/.service`, `tobibox-update-pruefen.service`, Sparse-Klon in `install.sh`; Tests mit einem lokalen Git-Repo und Stand-ins für `install.sh`.
- **U3 HA** (Sonnet): GitHub-Abfrage, Anzeige, Knopf.
- **U4 Abnahme an Box 1:** Umstieg (7); Update auf `box-v0.2.1`; absichtlich kaputte Marke (Importfehler) → Rückfall; Netz weg vor `git fetch`; Strom weg in `testing`; Ablehnung über den Hotspot.

## 10. Offene Punkte für den Review

1. venv-Sicherung für Rückfall ohne Netz (4.5).
2. Sparse-Checkout und `install.sh`: braucht `install.sh` Dateien außerhalb `box/` und `deploy/`?
3. Dauer von `install.sh` auf dem Pi 3A+ (nicht gemessen); reicht 15 min mit Rückfall?
4. Darf ein Update laufen, während HA eine Box-Kopie baut oder die Box Kopien holt (Sync ist Bedingung, Bau nicht)?
5. GitHub-Abfrage aus HA: Grenzen ohne Anmeldung (60 Anfragen je Stunde und IP) reichen?
