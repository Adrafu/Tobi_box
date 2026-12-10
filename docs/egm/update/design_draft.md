# Box-Update aus HA (AP 3.8 neu, Variante B): Entwurf

**Rev. 2, 10.12.2026 abends**, Projektleitung, nach dem Goldfisch-Review (`review_goldfisch.md`, U-1 bis U-22; Zuordnung in Abschnitt 11). Rev. 1: 1317aa1.

Grundlage: `concepts_brief.md` (Entscheidungen von Tobias 08.12.), `fakten.md` (07.12., Varianten), `fakten_nachtrag_10-12.md`. Ersetzt nach Annahme den Update-Teil von `docs/designs/box-software.md` (Paket mit Signatur aus `releases/` auf dem NAS) und hebt dort die Ablehnung „Update per `git pull`“ auf (Tobias 08.12., Entscheidung 1).

## 1. Ziel und Grenzen

**Ziel:** Ein Knopf in HA bringt einen freigegebenen Stand auf eine Box, ohne SSH. Besteht die Box danach die Update-Prüfung nicht, geht sie **ohne Netz und ohne `install.sh`** auf den vorigen Stand zurück und meldet den Grund in HA. HA zeigt je Box die laufende und die verfügbare Version `X.Y.Z`.

**Kern der Rev. 2:** Ein Update tauscht **nur Code und Python-Umgebung** aus, in einem neuen Ordner neben dem alten; umgeschaltet wird mit einem Verweis `current` erst ganz am Ende. Zurück heißt: Verweis zurück. Systemteile (apt, MPD, ALSA, systemd, sudoers, Wächter) ändern sich nur per Hand mit dem vollen `install.sh` (U-1, U-12, U-17, U-19, U-22).

**Nicht Teil:** Leser-Firmware, Betriebssystem, Systemteile, HA selbst (bleibt: HA-Terminal von GitHub; Regel „erst die Boxen, dann HA“), automatisches Update, Update über den Hotspot.

**Bedingungen (wie gebaut, `idle.py`; `core-interface.md` 9 Punkt 9):** Heimnetz, am Lader, spielt nicht, kein Sync, kein anderes Update, Uhr sicher, Befehl nicht abgelaufen (300 s). **Neu:** mindestens 400 MB frei auf der Systempartition (U-11); Zielversion höher als die laufende (kein Downgrade per Knopf, U-18); gleiche System-Revision (Abschnitt 2).

## 2. Freigabe, Versionen, System-Revision

- **Freigabe = Git-Marke `box-vX.Y.Z`** im öffentlichen Repo auf GitHub. Nur solche Marken kommen per Knopf auf eine Box. Vertrauen: Tobias' GitHub-Konto mit Zwei-Faktor-Anmeldung, keine Signatur (Entscheidung 8).
- **Wer setzt die Marke:** Tobias gibt im Chat frei („Freigabe 0.2.1“), die Projektleitung setzt die Marke auf den genannten Commit und pusht sie. Voraussetzung: ganze Box-Testreihe grün. **Eine gesetzte Marke wird nie verschoben**; ein Fehler bekommt eine neue PATCH-Nummer (U-18).
- **Schema `0.MINOR.PATCH`**: MINOR mit einem angenommenen Design, PATCH mit jeder Freigabe. Erste Marke: `box-v0.2.0`.
- **System-Revision:** `deploy/pi/SYSTEM_REV` (eine Zahl). Der volle `install.sh` schreibt die installierte nach `/opt/tobibox/SYSTEM_REV`. Hat eine Marke eine andere Zahl, lehnt die Box den Knopf ab: „Dieser Stand braucht einmal Handarbeit am Pi.“ Wer `deploy/pi/` außer den Code-Schritten ändert, erhöht die Zahl (Regel für die Agents, Test in der CI).
- **Version auf der Box:** Beim Bau eines Standes entsteht `VERSION` (JSON: `version`, `stand` = Kurz-SHA, `abstand` = Commits seit der Marke, `geaendert`). `tobibox.__version__` liest sie, sonst `0.0.0`. `tobibox status`, Journal `app` `start` und MQTT-Status zeigen Version und Stand. Ein Stand ohne Marke (Entwicklung) zeigt „0.2.0 + 3 (b7827b2)“.

## 3. Woher HA weiß, was verfügbar ist

HA fragt die Marken `box-v*` über die öffentliche GitHub-Schnittstelle ab (ohne Anmeldung, mit ETag-Zwischenspeicher; beim Start, alle 6 h, beim Öffnen der Seite Technik höchstens alle 5 min), vergleicht **numerisch** und nimmt die höchste. Der Knopf `update` sendet `cmd` `update` mit `daten.version`. Ohne Antwort von GitHub: „verfügbar: unbekannt“, Knopf gesperrt.

## 4. Aufbau auf der Box

```
/opt/tobibox/
  releases/0.2.0/{src,venv,VERSION}   # src: flacher Klon der Marke; venv: Python-Umgebung für genau diesen Stand
  releases/0.2.1/{…}
  current -> releases/0.2.1           # tobiboxd startet aus current/venv
  bin/update.sh, bin/update-waechter  # Systemteil, nur per vollem install.sh
  SYSTEM_REV
/var/lib/tobibox-update/              # root, 0700: update.json, Protokoll; nie vom Dienst beschreibbar (U-7)
```

Es bleiben höchstens zwei Stände (`current` und der vorige). Konfiguration (`/opt/tobibox/config`) und Zustand (`/var/lib/tobibox`) liegen außerhalb und werden nie zurückgespielt.

## 5. Ablauf

**Auslösen (Dienst, Benutzer `tobibox`):** Bedingungen prüfen, Version streng prüfen (nur ASCII, `^[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}$` ohne Zeilenumbruch, U-8), Anfrage `$STATE/var/update_anfrage.json` atomar schreiben (`version`, `befehl_id`, `boot_id`, `uptime_s`), dann **genau** `sudo /usr/bin/systemctl start --no-block tobibox-update.service` (sudoers-Zeile ohne Platzhalter, wie `poweroff`; U-22). Danach sperrt der Dienst Sync und Wiedergabe, bis das Update entschieden ist (U-16).

**Vorwärts (`tobibox-update.service`, root, oneshot, `TimeoutStartSec=12min`):** `bin/update.sh`

1. Anfrage lesen ohne Symlinks zu folgen (`O_NOFOLLOW`, höchstens 1 KB), streng parsen, löschen. Verwerfen, wenn `boot_id` anders oder älter als 300 s (`/proc/uptime`, nicht die Uhr; U-9, U-10). `update.json` in `/var/lib/tobibox-update/` schreiben: `zustand` `laeuft`, `ziel`, `vorher` (Pfad von `current`), `frist_uptime_s`.
2. **Frist-Wächter stellen:** `systemd-run --on-active=15min /opt/tobibox/bin/update-waechter --frist` (U-4). Er entscheidet, falls `update.sh` stirbt oder hängt.
3. Platz prüfen. `git clone --depth 1 --branch box-v<ziel>` nach `releases/<ziel>.neu/src`. Marke fehlt oder `SYSTEM_REV` anders: `failed`, aufräumen, Ende.
4. Python-Umgebung in `releases/<ziel>.neu/venv` bauen (`pip`, braucht Netz). `VERSION` schreiben. `releases/<ziel>.neu` → `releases/<ziel>` umbenennen. **Bis hier läuft der alte Stand unberührt weiter.**
5. Umschalten: `tobiboxd` stoppen, `update.json` `testing` mit neuer `pruef_id` **vor** dem Start (U-6), `current` atomar auf den neuen Stand (`ln -s` + `mv -T`), `systemctl reset-failed tobiboxd` und starten (U-5). `update.sh` endet.

**Entscheiden (`update-waechter`, nur Standardbibliothek, liegt in `bin/`):**

- **Als `ExecStartPre=+` von `tobiboxd`** (vor jedem Start, Zeitgrenze 10 s, ohne Netz; U-3): zählt Starts im Zustand `testing`. Beim dritten Start ohne bestandene Prüfung: zurück (unten).
- **Mit `--frist`** (vom Frist-Timer): Ist der Zustand `laeuft` (Vorwärts nicht fertig): `failed`, halben Ordner löschen, alter Stand läuft ja noch. Ist er `testing` ohne bestandene Prüfung: zurück.
- **Zurück** heißt: `tobiboxd` stoppen, `current` auf `vorher`, `reset-failed`, starten, `update.json` `failed` mit Grund; der neue Ordner bleibt für die Fehlersuche bis zum nächsten Update. **Kein Netz, kein `pip`, kein `install.sh`** (U-1, U-2, U-17).
- Bestanden: Der Dienst meldet die bestandene Prüfung mit derselben `pruef_id` über eine root-lesbare Datei im Zustandsordner des Dienstes; der Wächter übernimmt sie nach `update.json` `ok` (der Dienst schreibt nie in `/var/lib/tobibox-update/`). Danach wird der vorvorige Stand gelöscht.

## 6. Update-Prüfung (eigener Name, nicht `selftest.py`; ohne Ton, U-15)

Im Zustand `testing`, höchstens 5 min nach dem Start. **Hart:** Dienst `active` und seit 60 s ohne Neustart, MPD antwortet und eine Ausgabe öffnet sich, Leser `HELLO` mit passendem Protokoll **wenn ein Leser angesteckt ist**, Zustandsdateien lesbar, `bin/update.sh` und `bin/update-waechter` vorhanden und ausführbar. **Weich (nur Meldung):** MQTT verbunden, Netz. Ergebnis mit `pruef_id`, Punkten und Grund. Die Ereignisse `UpdateGestartet` und `SelbsttestErgebnis` (`events.py`) werden dabei erzeugt.

Während `laeuft` und `testing`: kein Sync, keine Wiedergabe, kein Abschalten durch Leerlauf (Akku-Tiefstand hat Vorrang); ein aufgelegter Tobie bekommt einmal den Ton `hinweis`.

## 7. HA-Seite

Seite Technik, je Box: „Version 0.2.1 (b7827b2)“, „Verfügbar: 0.2.2“, Knopf „Aktualisieren“ (aktiv, wenn verfügbar > laufend und Box online), dann „Wird aktualisiert …“, „Aktualisiert auf 0.2.2“ oder „Zurück auf 0.2.1: <Grund>“. Das Ergebnis bleibt sichtbar, bis das nächste Update läuft (U-20); Netzfehler vor dem Umschalten heißen „Update nicht möglich: kein Netz“, nicht „zurück“.

## 8. Umstieg der heutigen Box

Einmal von Hand am Pi: neuer voller `install.sh` (Marke `box-v0.2.0`) legt `releases/0.2.0`, `current`, `bin/`, `/var/lib/tobibox-update/`, `SYSTEM_REV`, die Einheiten und die sudoers-Zeile an und stellt `tobiboxd` auf `current/venv` um. Danach nur noch per Knopf (solange `SYSTEM_REV` gleich bleibt). Der Klon `~/Tobi_box` bleibt für Tests. Eine neue Box (Box 2) bekommt dasselbe über den vollen `install.sh` (U-13).

## 9. Vertragsänderungen (brauchen Tobias' Ja)

- `mqtt-v1.md`: Status `update.zustand` zusätzlich `laeuft`; Felder `stand` (Kurz-SHA, `abstand`, `geaendert`) neben `version`; Knopf nimmt die Version von GitHub statt aus `releases/` auf dem NAS; neue `detail`-Texte der Ablehnung (Platz, Downgrade, System-Revision).
- `core-interface.md`: Ablauf (Anfrage, sudo-Start, Sperren in `laeuft`/`testing`), Update-Prüfung, Zustände.
- `data-model.md`: `update.json` (root), `update_anfrage.json`, Prüf-Ergebnis, `VERSION`, `SYSTEM_REV`; Rückfall spielt **keine** Zustandsdateien zurück.
- `ha-websocket-v1.md`: Version, verfügbar, Update-Zustand je Box.
- `box-software.md`: Update-Abschnitte ersetzen.

## 10. Arbeitspakete und Abnahme

- **F-U1 (vor dem Einfrieren):** Dauer von Klon und `pip` für eine Python-Umgebung auf Box 1 messen (Grenze 12 min).
- **U0** Verträge (nach Ja). **U1 Box** (Sonnet): `VERSION`, Auslösen, Sperren, Update-Prüfung. **U2 System** (Sonnet): `update.sh`, `update-waechter`, Einheiten, sudoers, voller `install.sh` mit `releases/`/`current`, `SYSTEM_REV`-Regel in der CI; Tests mit lokalem Git-Repo. **U3 HA** (Sonnet): GitHub-Abfrage, Anzeige, Knopf.
- **U4 Abnahme an Box 1:** Umstieg; Update auf `box-v0.2.1`; Marke mit Importfehler → zurück; `kill -9` auf `update.sh` in Schritt 3, 4 und 5; Strom weg in `laeuft` und in `testing`; Netz weg nach dem Umschalten (Rückfall ohne Netz); Ablehnungen: Hotspot, Downgrade, andere `SYSTEM_REV`, zu wenig Platz (U-21).

## 11. Zuordnung der Review-Befunde

| Befund | Wie gelöst |
|---|---|
| U-1, U-17, U-19 | Neuer Ordner je Stand, Umschalten erst am Ende, Rückfall per Verweis ohne Netz (4, 5) |
| U-2 | Rückfall braucht keine Zeit mehr (Verweis); Vorwärts-Grenze 12 min |
| U-3 | Wächter als `ExecStartPre=+` mit 10 s, ohne Netz, ohne `install.sh` |
| U-4 | Frist-Timer ab Schritt 2 entscheidet, auch wenn `update.sh` stirbt |
| U-5 | Dienst vor dem Umschalten stoppen, `reset-failed`, kein Restart einer laufenden Einheit |
| U-6 | `testing` und `pruef_id` vor dem Start; Ergebnis nur mit passender `pruef_id` |
| U-7 | Zustand in root-eigenem Ordner; Anfrage ohne Symlinks, streng geparst; kein Pfad oder Commit aus Dienst-Dateien |
| U-8 | ASCII-Regel ohne `\d` und `$`-Falle |
| U-9, U-10 | Anfrage mit `boot_id` und Uptime; Fristen nur über Uptime |
| U-11 | 400 MB frei als Bedingung |
| U-12, U-22 | Nur Code und venv; Systemteile per `SYSTEM_REV` und Handarbeit; sudoers statt `.path` |
| U-13 | Voller `install.sh` legt alles an (8) |
| U-14 | Update-Weg liegt in `bin/` (nur Handarbeit ändert ihn) und ist Teil der Prüfung |
| U-15 | Eigene Prüfung, harte und weiche Punkte, Leser nur wenn angesteckt |
| U-16 | Sperren in `laeuft`/`testing`, ein `hinweis` |
| U-18 | Marken nie verschieben; kein Downgrade per Knopf; `stand` zeigt den Commit |
| U-20 | Ergebnis bleibt sichtbar; Texte unterscheiden „nicht möglich“ und „zurück“ |
| U-21 | Abnahme um `kill -9`, Strom und Netz erweitert |

## 12. Offen für Tobias

1. **Nur Code per Knopf**, Systemänderungen weiter per Hand (`SYSTEM_REV`)? Vorschlag ja: macht den Rückfall sicher und schnell.
2. **Während des Updates (bis etwa 10 min) spielt die Box nicht**, ein aufgelegter Tobie bekommt einmal `hinweis`. In Ordnung?
3. **Kein Downgrade per Knopf** (zurück nur automatisch oder per Hand). In Ordnung?
