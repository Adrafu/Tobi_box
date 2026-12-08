# Update der Box per HA-Knopf (AP 3.8 neu): Brief

Stand 08.12.2026. Grundlage: `fakten.md` (Faktenlage, Varianten A/B/C).
Entscheidungen von Tobias im Chat am 08.12.

## Problem

Heute wird eine Box per SSH aktualisiert (`git pull && sudo deploy/pi/install.sh`), Rückfall von Hand.
Der Plan aus Stufe 3b (signiertes Paket, `current`-Verweis, `guard.py`, Design 05.11.) passt nicht mehr
zum heutigen Aufbau (venv, `install.sh` mit vielen Systemteilen, Rechte, kein Zugang zu `releases/`)
und wäre viel Bau und Pflege. Der HA-Knopf `update` gibt heute nur die Ablehnung „Update kommt mit Stufe 3b.“

## Entscheidungen von Tobias (08.12.)

1. **Variante B:** Ein Knopf in HA löst auf der Box `git` und `install.sh` aus, mit Selbsttest und Rückfall.
   Das überstimmt bewusst die Ablehnung von „Update per `git pull`“ im Design (box-software.md, 05.11.):
   damals ohne Selbsttest und Rückfall, jetzt mit beidem.
2. **Nur ein markierter Stand:** Der Knopf holt nicht den Hauptzweig, sondern einen Stand, den Tobias
   bewusst mit einer Git-Marke freigibt.
3. **Automatischer Rückfall:** Besteht die Box den Selbsttest nach dem Update nicht, geht sie von selbst
   auf den letzten guten Stand zurück und meldet den Fehler in HA.
4. **Versionsnummer:** HA zeigt eine Versionsnummer `X.Y.Z`, die Tobias pflegt (nicht den Commit).
5. **Nur mit Internet:** Update holt Stand von GitHub und Pakete von PyPI; nur daheim. Kein Spiegel auf dem NAS.
6. **Selbsttest ohne Testton:** Dienst bereit, MPD antwortet (Ausgabe lässt sich öffnen), Leser meldet sich.
7. **HA bleibt getrennt:** Der Knopf aktualisiert nur die Box. HA wie bisher über das HA-Terminal von GitHub.
   Regel im Handbuch: erst die Boxen, dann HA.
8. **Vertrauen:** Schutz durch Tobias' GitHub-Konto (mit Zwei-Faktor-Anmeldung) reicht; keine Signatur der Marken.
9. **Obergrenze 15 Minuten** für das ganze Update bis zum bestandenen Selbsttest; danach Abbruch und Rückfall.

## Vorschlag der Projektleitung (zur Prüfung im Entwurf)

- Marke und Version in einem: Marken der Form `box-vX.Y.Z`. Der Knopf holt die höchste solche Marke;
  HA zeigt `X.Y.Z` an (Befehl `update` mit `daten.version` gibt es schon, `mqtt-v1.md`).
  `__version__` (heute fest `0.1.0`) kommt aus der Marke oder wird beim Setzen der Marke mitgezogen.
- `install.sh` läuft als eigene systemd-Einheit (nicht im Dienst `tobiboxd`), weil es den Dienst neu startet.
- „Letzter guter Stand“ = Commit der vorigen Marke, festgehalten auf der Box nach bestandenem Selbsttest.
- Rückfall braucht für `git checkout` kein Netz, für `pip` nur, wenn sich Abhängigkeiten geändert haben.

## Grenzen

- Nicht Teil: Firmware des ESP32, HA-Update, Box 2 (gibt es noch nicht).
- Bedingungen fürs Update bleiben wie gebaut (`idle.py`): daheim, am Lader, spielt nicht, kein Sync.

## Offene Punkte für den Entwurf

- Rechte: Der Dienst läuft als `tobibox` und darf per sudoers nur `poweroff`. Wie startet er die Update-Einheit?
- Was gilt als „bestanden“ genau, und wie meldet die Box `UpdateGestartet` / `SelbsttestErgebnis` (Typen gibt es schon)?
- Vertragsänderungen (`mqtt-v1.md`, `core-interface.md`, `data-model.md` für den Zustand des Updates): brauchen Tobias' Ja.
- Wie die Abnahme aussieht (absichtlich kaputte Marke, Netz weg mitten im Update, Strom weg).
