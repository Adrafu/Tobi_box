# Update (AP 3.8, 3.10, 3.11): Faktenlage vor dem Bau

Stand 07.12.2026 (Repo bei `ea90e72`). Reiner Faktencheck, kein Code geändert.
Zeilenangaben sind `Pfad:Zeile`. „Design“ ist `docs/designs/box-software.md`.

## 1. Was Stufe 3b geplant hat (Design, 05.11., nie gebaut)

Voraussetzung (Design:2791-2792): Abnahme 3a bestanden, Tobias hat ein
`minisign`-Schlüsselpaar auf dem Mac erzeugt. Tabelle „Von Tobias“:
Design:2984-2989. Reihenfolge: AP 3.8, 3.9, 3.10 parallel, dann 3.11
(Design:2991).

### AP 3.8 Update mit Rückfall und Signatur (Design:2993-3037)

Ergebnis: ein signiertes Paket lässt sich installieren, prüfen und zurückrollen;
Abhängigkeiten liegen **fertig gebaut im Paket**, auf dem Pi wird nichts gebaut
(Design:2995-2996, 2051-2056).

| Datei | Zweck | Design |
|---|---|---|
| `box/src/tobibox/update.py` (neu) | Bedingungen prüfen, Paket holen, Signatur mit `minisign` prüfen, nach `releases/<version>/` entpacken, Zustandsdateien sichern, `current` atomar umstellen, `update.json` (`testing`/`ok`/`failed`), Meldung an HA | :3001 |
| `box/src/tobibox/selftest.py` (änd.) | Prüfroutine fürs Update: Dienst, `HELLO`, Dateien, MPD, Testton; im Zustand `testing` kommt `READY=1` erst nach bestandenem Test | :3002 |
| `deploy/pi/guard.py` (neu) | Wächter, nur Standardbibliothek, liegt **außerhalb** der Version (SD-Image, nie per Update ersetzt); zählt Starts nur im Zustand `testing`; bei Zähler >= 3 Rückfall: Verweis zurück, Sicherung zurückspielen, `failed`; `--failed` für `OnFailure=` | :3003, 2083-2100 |
| `deploy/pi/tobiboxd.service.d/rollback.conf`, `tobiboxd-failed.service` (neu) | `ExecStartPre=` guard, `OnFailure=` | :3004-3005 |
| `deploy/pi/install.sh` (änd.) | installiert `guard.py` und Drop-in | :3006 |
| `deploy/build_release.sh` (neu) | Paket mit `manifest.json` und `pip install --target`, Python 3.11 | :3007 |
| `deploy/sign_release.sh` (neu) | ruft nur `minisign` auf; Schlüssel bleibt auf Tobias' Mac | :3008 |
| Tests `test_update.py`, `test_guard.py`, `test_release_pure_python.py` (neu) | Umschalten, ungültige Signatur, Startfehler, Zähler, Rückfall spielt Zustandsdateien zurück, nur reines Python | :3009-3011 |
| `docs/data-model.md` (änd.) | Schema `update.json` | :3012 |

Abnahme (Design:3014-3018): Tests grün, CI hat `minisign`; Importfehler wird nach
3 Starts zurückgerollt; Selbsttest nicht in 5 min bestanden = systemd beendet
den Dienst, Neustart zählt, Rückfall; ungültige Signatur wird abgelehnt.

Verhalten im Detail (Design:2045-2103):
- Auslöser HA-Knopf. Bedingungen: Box daheim, am Lader, spielt nicht, kein Sync.
- Paket `tobibox-<version>.tar.gz` plus `.minisig`, liegt auf dem NAS in
  `tobibox/releases/`; HA darf dort schreiben (Entscheidung D).
- **Kein venv**: Dienst startet mit `PYTHONPATH` auf den Abhängigkeiten im
  Paket (Design:2051-2054).
- Ablauf: Knopf, Bedingungen, laden, Signatur prüfen, entpacken, Zustandsdateien
  sichern, `testing` mit Zähler 0, `current` atomar umstellen, Neustart.
- Selbsttest: eingebaute Prüfroutine (kein pytest), Leser-Punkt in der
  Konfiguration auf Simulation stellbar.
- Rückfall: `Type=notify`, `TimeoutStartSec=300`, `Restart=on-failure`,
  `RestartSec=3`, `StartLimitIntervalSec=120`, `StartLimitBurst=5`,
  `OnFailure=tobiboxd-failed.service` (Design:2093-2098).
- Manifest und `update.json`: `docs/data-model.md:946-1002`
  (Felder `schema_versionen`, `firmware_min`, `python`; `zaehler`,
  `sicherung`, `gemeldet`).
- Firmware des ESP32 ist nicht Teil des Pakets (Design:2101-2102).
- Risiken: Wächter-Fehler (Design:692), HA-Schreibzugriff auf `releases/`,
  Schutz nur durch die Signatur (Design:694).

### AP 3.10 CI-Erweiterung (Design:3039-3049)

`.github/workflows/ci.yml` ändern: im Job `box` `apt install minisign`, Schritt
mit `deploy/build_release.sh` und Test-Schlüsselpaar, Signatur prüfen.

### AP 3.11 Integration Stufe 3b (Design:3051-3066)

- `core.py`: Update-Ereignisse (gestartet, Selbsttest bestanden/durchgefallen);
  Leerlauf-Regel wartet während eines Updates.
- `app.py`: `update` und `selftest` verdrahten.
- `cli.py`: `tobibox status` zeigt den Update-Zustand.
- `box/tests/cuj/test_cuj10_update.py`: CUJ 10 (Design:841-850).

### Wo kommt das Paket her, wie stößt HA an

- Paketort: NAS `tobibox/releases/` (Design:2057; `docs/betrieb/tailscale-nas.md:77-78`:
  Tobias legt die Pakete selbst ab, die Box prüft jede Signatur).
- HA-Knopf: MQTT-Discovery-Button `update` (`mqtt-v1.md:945`), Befehl `update`
  mit `daten.version` (`mqtt-v1.md:507`), TTL 300 s (`mqtt-v1.md:520`),
  Tabelle der Knöpfe (`mqtt-v1.md:580`: neueste Version aus `releases/`).
- `UpdateStarten` heute: Ablehnung „Update kommt mit Stufe 3b.“
  (Design:594; `mqtt-v1.md:42, 422`; `core-interface.md:104`, B16).

## 2. Was es heute gibt

### Gebaut

| Stück | Fundstelle |
|---|---|
| Wege HA-Knopf bis Box: HA sendet `update` mit der neuesten Version aus `releases/` (Namensmuster `tobibox-X.Y.Z.tar.gz`) | `homeassistant/custom_components/tobibox/mqtt.py:42, 465-483`, `hub.py:546-550`, `const.py:181`, Dienst `update_anstossen` `services.py:156-162, 252` |
| Box nimmt den Befehl an, prüft Format `X.Y.Z` | `box/src/tobibox/ha.py:74, 1025-1050`, Knopf in der Discovery `ha.py:204` |
| `idle` prüft die Bedingungen (home, am Lader, spielt nicht, kein Sync, kein Update läuft) und gibt `UpdateStarten` weiter | `box/src/tobibox/idle.py:226-256, 556-563` |
| Leerlauf-Regel wartet während eines Updates (`update_laeuft`); Ereignisse `UpdateGestartet`, `SelbsttestErgebnis` sind definiert und werden von `idle` und `status` ausgewertet | `idle.py:127, 191, 539-542`, `events.py:536-541`, `status.py:116-119` |
| Status-JSON hat `update` (`zustand`/`version`/`grund`), Start mit `ok` und `__version__` | `status.py:43, 179`, `mqtt-v1.md:205` |
| Ablehnung durch die App | `box/src/tobibox/app.py:106, 1127-1135` |
| Dienst: `Type=notify`, `TimeoutStartSec=300`, `Restart=on-failure`, `StartLimitBurst=5`; `READY=1` ohne python-systemd | `deploy/pi/tobiboxd.service:15-16, 19, 30-32`, `box/src/tobibox/notify.py:14-33` |
| `minisign` wird von `install.sh` schon installiert (aber nichts benutzt es) | `deploy/pi/install.sh:89-90`, `docs/betrieb/pi-installation.md:41` |
| Heutiger Update-Weg: `git pull && sudo deploy/pi/install.sh` | `install.sh:~565` (Zusammenfassung), `docs/betrieb/pi-installation.md:208-218` |
| Versionsanzeige in HA: Sensor „Version“ und `sw_version` am Gerät, Sensor Firmware | `ha.py:145, 195`, `mqtt-v1.md:941` |
| HA-Seite der Oberfläche hat **keinen** Update-Knopf (nur der MQTT-Button und der Dienst); „später Update“ | `docs/designs/ha-oberflaeche.md:913` |

### Nicht vorhanden (geprüft)

- `box/src/tobibox/update.py`, `deploy/pi/guard.py`, `tobiboxd.service.d/`,
  `tobiboxd-failed.service`, `deploy/build_release.sh`, `deploy/sign_release.sh`,
  `test_update.py`, `test_guard.py`, `test_cuj10_update.py`: **keine**.
- Kein Prüfschlüssel, kein Schlüsselpaar, kein Paket in `releases/` bekannt.
- Niemand sendet `UpdateGestartet` oder `SelbsttestErgebnis` (nur Typen und
  Auswertung).
- `tobibox status` (`box/src/tobibox/cli.py`) nennt kein Update.
- `box/src/tobibox/__init__.py:3`: `__version__ = "0.1.0"`, nie hochgezählt. Die
  Version, die HA anzeigt, sagt also nichts über den Stand der Box.

### `selftest.py` ist etwas anderes als im Plan

`box/src/tobibox/selftest.py:1-9`: Prüfpunkte der **Status-Karte** (Leser,
Medien, Netz, Speicher; Tonfolge), CUJ 11. Es gibt keinen Update-Selbsttest
(Dienst läuft, `HELLO` mit `protokoll_version`/`firmware_min`, Dateien lesbar,
MPD, Testton). Der Plan „selftest.py (änd.)“ heißt: dort den Update-Teil
**ergänzen**, nicht ersetzen.

### CI

Die Workflows heißen `ci-box.yml`, `ci-firmware.yml`, `ci-homeassistant.yml`
(`.github/workflows/`); `ci.yml` aus AP 3.10 gibt es nicht. `ci-box.yml` hat
`paths`-Filter und installiert `mpd mosquitto ffmpeg rsync`, kein `minisign`.

## 3. Wo das Design nicht mehr zum Code passt

1. **venv statt Paket mit `PYTHONPATH`.** `install.sh:141-157` baut auf dem Pi
   ein venv unter `/opt/tobibox/venv` und holt die Abhängigkeiten per `pip`
   (`pyserial`, `python-mpd2`, `paho-mqtt`, `box/pyproject.toml:10-14`). Der
   Dienst startet aus diesem venv (`tobiboxd.service:29`). Das Paket
   `tobibox` liegt nicht in `app/`, sondern **im venv installiert**
   (`install.sh:154-155`, `--force-reinstall --no-deps`); `app/box` ist nur die
   Quelle. Das Design sagt „kein venv, `PYTHONPATH`, nichts per pip auf dem Pi“
   (Design:2051-2056). Folgen: `releases/<version>/` plus Verweis `current`
   passt nicht zum heutigen Aufbau; ein Paket müsste Code **und** Abhängigkeiten
   so bauen, dass `PYTHONPATH` reicht (die drei Pakete sind laut Design reines
   Python, ungeprüft). Und der Pi-Weg braucht heute Netz für pip
   (`pi-installation.md:208-218`).
2. **Was `install.sh` sonst tut, ein Paket tut es nicht.** 13 Schritte
   (`install.sh:74-472`): Voraussetzungen, apt-Pakete, Benutzer und
   Verzeichnisse, noatime in `/etc/fstab`, Code und venv, ALSA und Ausgabe
   (`asound.conf` aus Vorlagen), `mpd.conf`, journald, Ton-Regler, `tobibox.toml`
   (nie überschrieben, `:243-250`), sudoers (`:253-262`), Starter
   `/usr/local/bin/tobibox` (`:~270-290`), udev-Regel für den Leser,
   systemd-Einheiten `tobiboxd`, `tobibox-fruehton`, `tobibox-audio`,
   mpd-Drop-in und eine aus der Debian-Einheit erzeugte `mpd.service` ohne
   `network.target` (`:315-354`), Startzeit-Abschaltungen und optional
   `config.txt` (`:357-418`), NetworkManager (`:419-448`), PiSugar-Prüfung,
   Dienste starten, MPD-Endungen prüfen (`:472-560`). Seit dem Design sind
   dazugekommen: Frühton, Audio-Init, Startzeit, I2S/Klinke, Endungsprüfung.
   Ein Paket, das nur Code und Abhängigkeiten austauscht, lässt all das auf dem
   alten Stand. Wer eine Änderung an `deploy/pi/` ausliefert, braucht trotzdem
   `install.sh` (und einen Neustart des Pi), also ist „Paket statt `install.sh`“
   nur für reine Code-Änderungen richtig. Das Design (Design:3003-3006) kennt
   nur `guard.py` und das Drop-in als Systemanteil.
3. **Rechte.** `/opt/tobibox` gehört root (`install.sh:111`), der Dienst läuft
   als `tobibox` (`tobiboxd.service:21`) und darf per sudoers nur
   `systemctl poweroff` (`install.sh:253-262`). `update.py` im Dienst kann also
   weder `releases/<version>/` anlegen noch den Verweis umstellen. Das Design
   regelt das nicht (hier fehlt ein privilegierter Helfer oder ein
   `ExecStartPre=+`-Schritt).
4. **Wie kommt das Paket auf die Box.** Das NAS hat für die Boxen nur das
   rsync-Modul `medien`, **nur lesend**, Pfad `…/tobibox/medien`
   (`deploy/nas/rsyncd.example.conf`, Modul `[medien]`; Design:2805, 2901).
   `releases/` liegt **neben** `medien/` und ist nicht im Modul. Das Design sagt
   „Box lädt Paket“ (Design:3001), nennt aber keinen Zugang. Es braucht ein
   zweites rsync-Modul (nur `releases/`, nur lesend) oder einen anderen Weg.
   HA schreibt `releases/` über die SMB-Freigabe (`rsyncd.example.conf`,
   Kommentar „HA schreibt über die SMB-Freigabe“).
5. **Zustandsdateien in der Rückfall-Sicherung.** Sicherung laut
   `data-model.md:985-1002` (Feld `sicherung`): `config.json`, `resume.json`,
   `unknown.json` samt `.bak`. Der Vertrag hat die neuen Dateien schon
   ausdrücklich ausgenommen: `gehoert.json` (`:201`, `:293`), `var/auswahl.json`
   (`:207`), `var/vorgaben.json` (`:209`, `:309`), `var/dauern.json` (`:210`),
   `var/teilfolgen.json`, `var/ziel.filter`, `var/auswahl.filter` (`:208, 211-212`),
   `lauf.json` hat keine Aussage (`:188` „nie“ im Sync). Das passt also, **mit
   einer Lücke bei der Rückwärtsverträglichkeit**, die kein Dokument prüft:
   - `config.json` zurückspielen: Die Box meldet danach eine ältere `revision`
     und `liste_id`. Was HA dann tut (neu ausrollen?), ist nicht beschrieben.
   - `gehoert.json` bleibt liegen. Eine ältere Box-Version ohne „Gehört“ würde
     die Datei ignorieren und die Sitzungen nie quittieren; das Design der
     Stufe B nimmt an, dass „Gehört“ nie zurückgeht.
   - `var/auswahl.json` mit `kopien` und `.box/`-Ordner im Medienordner: eine
     ältere Box ohne `boxkopie` holt Original und `.box` (`mqtt-v1.md:10`);
     das ist hingenommen, aber nie als Rückfall-Fall durchgespielt.
   Die Regel „Schemas möglichst abwärtskompatibel erweitern“ (AP 3.8, Design:3012)
   ist für alle neuen Dateien bisher nur durch „additiv, `schema_version`
   bleibt“ erfüllt.
6. **Schema-Versionen.** `config.json` und `resume.json` stehen auf
   `schema_version` 2 (`box/src/tobibox/store.py:13, 45`, `data-model.md` Beispiel
   Manifest). Die Manifest-Tabelle `schema_versionen` (`data-model.md:946-1002`)
   kennt nur `config`, `resume`, `unknown`, `serie`, `update`. Die neuen Dateien
   haben je eigene `schema_version` 1 (`gehoert.py:33`, `dauerspeicher.py:27`,
   `ladeschutz.py:70`, `auswahl.py:1022`), stehen nicht im Manifest. Die
   Konfiguration `tobibox.toml` hat **keine** Schemaversion; ihre Abschnitte sind
   optional (`tobibox.pi.example.toml`, z. B. `[netz]`, `[mqtt]`, `[sync]` nur als
   Kommentar) und `install.sh` überschreibt sie nie. Neue Pflichtschlüssel
   würden eine bestehende Box brechen; das Design kennt nur „zuerst alle Boxen
   aktualisieren, dann verteilt HA“ für die Zuordnungen (Design:3073,
   `mqtt-v1.md:124`), nicht für `tobibox.toml`.
7. **Neue Laufzeitorte seit dem Design**, die Update und Rückfall nicht anfassen
   dürfen: `$STATE/var/` (alle neuen Dateien), `$STATE/.rsync-partial`
   (`install.sh:112`), `medien/<serie>/.box/` (Box-Kopien), `/run/tobibox/`
   (RuntimeDirectory, Marke `fruehton`; `tobiboxd.service:24-26`),
   `/var/lib/mpd` (`install.sh:118-120`). Bei einem Austausch von `app/` per
   `rsync --delete` (`install.sh:145-150`) bleiben sie unberührt, weil `app/`
   ein eigener Unterordner ist; ein `current`-Verweis-Modell müsste das
   ausdrücklich so halten.
8. **Versionsform.** HA und Box verlangen `X.Y.Z` (`ha.py:74`, `mqtt.py:42`)
   und `__version__` ist fest `0.1.0` (`__init__.py:3`). Das Design nimmt
   Versionen wie `1.2.0` an (Beispiele `mqtt-v1.md:271, 279`). Es gibt keinen
   Ablauf, der die Version hochzählt.
9. **Der Dienst startet sich beim Update selbst neu.** `install.sh` startet
   `tobiboxd` neu (`:558`) und bei geänderter MPD-Konfiguration auch MPD
   (`:519-522`). Läuft das **aus** dem Dienst heraus, stirbt das Skript mit
   (sie ist im selben cgroup), außer es läuft als eigene systemd-Einheit.
10. **Die Namen der Vorlagen im Plan.** AP 3.10 nennt `ci.yml` (heute
    `ci-box.yml`); die Abnahme Stufe 3b nennt `test_replaygain_config.py`,
    das zu AP 3.9 gehört, der nie begonnen wurde (`docs/egm/schneller-start/abnahme_s3.md`,
    Befund S3-B1: kein `rsgain` auf dem NAS). Stufe 3b ist als Ganzes
    unabgeschlossen, nur AP 3.8, 3.10, 3.11 stehen hier zur Entscheidung.
11. **Plan-Entscheidung, die dagegen steht.** Design:2249-2253: „Update per
    `git pull`: **Abgelehnt von Tobias**: Kein Selbsttest, kein automatischer
    Rückfall.“ Dort ist es der Weg ohne Absicherung. Das kleine Update mit
    Selbsttest und Rückfall (Abschnitt 5) ist etwas anderes, aber es lässt
    „Paket in eigenem Verzeichnis, Verweis `current`“ (Design:2252-2253) fallen.

## 4. Offene Fragen, die nur Tobias beantworten kann

- **Frage an Tobias:** Zählt als Update weiter „Paket mit Signatur“ (Design,
  Entscheidung vom 05.11.) oder genügt „HA-Knopf löst `git pull` und
  `install.sh` auf der Box aus“? Das Design hat `git pull` als Weg **abgelehnt**
  (Design:2249-2253); das war vor Auswahl je Box, Ladeschutz usw. und vor der
  Erfahrung mit `install.sh`.
- **Frage an Tobias:** Wie viel Vertrauen ist nötig? Beim Paket schützt nur die
  Signatur (Schlüssel nur auf dem Mac) vor einem manipulierten HA/NAS (Design:694).
  Beim Git-Weg gilt, was auf dem Zweig im öffentlichen GitHub-Repo steht:
  Schutz = GitHub-Konto von Tobias, nicht der MQTT-Zugang. Ist das genug?
  (Ein Befehl `update` über MQTT würde damit als root ein Skript ausführen, das
  aus GitHub kommt.)
- **Frage an Tobias:** Soll der Update-Weg offline (ohne Netz auf der Box)
  funktionieren? Paket vom NAS: ja (Tailscale zum NAS), aber nur mit zweitem
  rsync-Modul. Git: braucht Internet auf der Box (GitHub und PyPI/pip).
- **Frage an Tobias:** Sind HA-Updates (`homeassistant/`) und Box-Updates
  weiter getrennt (HA per Terminal von GitHub, Box per Knopf)? Die Reihenfolge
  „erst Box, dann HA“ (`pi-installation.md:218`, `box-kopien.md`) müsste dann
  im Knopf oder im Handbuch stehen.
- **Frage an Tobias:** Wie oft aktualisierst du die Boxen? Wenn „ein paar Mal
  im Monat, am Schreibtisch, mit SSH“, ist ein Knopf Komfort, kein Muss. Wenn
  Box 2 bei jemand anderem steht oder du nicht ans Terminal willst, wiegt er
  schwer.
- **Frage an Tobias:** Wie fest ist das Ziel „Rückfall auch wenn die neue
  Version nicht startet“? Heute: `git pull` + `install.sh` am Tisch, bei einem
  Fehler `git checkout` des alten Stands und erneut `install.sh`. Reicht das als
  Rückfall, oder soll die Box es allein schaffen, auch ohne Netz?
- **Frage an Tobias:** Wo liegt der Prüfschlüssel (falls Paket)? Im SD-Image
  gibt es keines mehr (Design:3003: „kommt mit dem SD-Image“); heute wird die SD
  per `install.sh` bespielt. Wer schreibt den Schlüssel auf die Box?
- **Frage an Tobias:** Bleibt `box/src/tobibox/__init__.py` mit der Version
  `0.1.0`? Für beide Varianten braucht die Box eine ablesbare Versionsnummer
  (Paket: `X.Y.Z`; Git: kurzer Commit-Hash). Welche soll HA anzeigen?
- **Frage an Tobias:** Dauert `install.sh` auf dem Pi 3A+ mit pip so lange,
  dass die Box beim Update nicht spielen darf? Bisher nicht gemessen
  (Ausgabe des Skripts nennt keine Zeit). Wie viele Minuten Stille sind in
  Ordnung (Update läuft nur am Lader und ohne Hörspiel)?
- **Frage an Tobias:** Reicht dir der Selbsttest „Dienst bereit, MPD antwortet,
  Leser meldet `HELLO`, Testton“ aus dem Design (Design:2077-2081)?
  Oder noch etwas, was dir in den letzten Wochen wehgetan hat (Töne,
  Bibliothek lesbar, Sync-Konto vorhanden)?

## 5. Empfehlung (nicht entschieden)

Frage: Lohnt AP 3.8 in der geplanten Form noch, oder reicht
„HA-Knopf löst `git pull` + `install.sh` mit Selbsttest und Git-Rückfall aus“?

### Variante A: AP 3.8 wie geplant (Paket, minisign, `current`, `guard.py`)

Vorteile:
- Rückfall ohne Netz (alte Version liegt fertig daneben).
- Echter Schutz vor manipuliertem HA/NAS: nur signierte Pakete laufen
  (Design:694).
- Das Prüfen der Bedingungen, der Zustandsautomat und die Ereignisse sind in
  `idle`/`status`/`ha` schon halb gebaut (Abschnitt 2).
- Keine pip-Abhängigkeit von PyPI und GitHub zur Update-Zeit.

Nachteile:
- Viel neu: `update.py`, `guard.py`, Drop-in, Failed-Einheit, Bau- und
  Signierskript, drei Testdateien, CI-Schritt, Schlüsselpflege (Abschnitt 1).
- Das Modell passt nicht zu heute: venv statt `PYTHONPATH` (3.1), kein
  Zugang der Box zu `releases/` (3.4), fehlende Rechte (3.3), Systemanteile
  von `install.sh` bleiben außen vor (3.2).
- Für jede Änderung an `deploy/pi/` bleibt `install.sh` nötig; der Aufwand
  der Paketpflege kommt obendrauf.
- Jede Zustandsdatei-Änderung seit 05.11. ist ein neuer Rückfall-Fall, den
  man durchspielen müsste (3.5).
- Tobias muss Schlüsselpaar, Prüfschlüssel auf die SD, Paketbau und Ablegen
  in `releases/` pflegen; bei einem Mann und zwei Boxen ist das Betriebslast.

### Variante B: HA-Knopf löst `git pull` + `install.sh` aus, mit Selbsttest und Git-Rückfall

Vorteile:
- Passt zum erprobten Weg (`pi-installation.md:208-218`); `install.sh` ist
  idempotent und deckt **alle** Systemteile ab (3.2).
- Deutlich weniger neu: ein Hilfsskript (Aufruf als root über sudoers oder
  eigene Einheit), ein Selbsttest nach dem Neustart, eine Notiz des letzten
  guten Commits, ein Rückfall-Skript. Kein Bau- und Signierweg, keine
  Paketpflege.
- Versionsanzeige per Commit ist ehrlicher als `0.1.0`.
- Reine Box-Arbeit, HA bleibt unberührt (außer der Anzeige).

Nachteile:
- Rückfall und Update brauchen Netz (GitHub, PyPI). Fällt das Netz **mitten in
  `pip`** aus, ist die venv halb gebaut und der Rückfall braucht wieder Netz:
  genau der Fall, den der Wächter lösen soll (Abschnitt 4, Frage zum Rückfall ohne Netz).
  Gegenmittel (zweites venv, pip-Zwischenspeicher, Rad-Dateien) ist Mehrarbeit.
- Das Vertrauen sitzt beim GitHub-Konto und bei MQTT (Befehl von HA führt
  root-Skript aus); ohne Signatur (Frage in Abschnitt 4).
- Widerspricht der Entscheidung vom 05.11. (Design:2249-2253), muss also von
  Tobias bewusst überstimmt und im Design nachgezogen werden.
- `install.sh` startet `tobiboxd`/MPD neu und läuft mit apt; es muss aus dem
  Dienst herausgelöst werden (eigene transiente Einheit), sonst bricht es sich
  selbst ab (3.9).
- Ein wirklich „nicht startender“ Stand braucht trotzdem einen Wächter außerhalb
  des Dienstes (kleines Skript plus `OnFailure=`); das Teilstück `guard.py` ist
  also nicht ganz eingespart.
- Das Repo trägt Dokus, HA-Code und Firmware; `git pull` holt alles, die Box
  braucht nur `box/` und `deploy/pi/`.

### Variante C (nur zur Vollständigkeit): nichts bauen

`git pull` + `install.sh` am Pi wie bisher, Rückfall von Hand
(`git checkout <alter Stand>` + `install.sh`). Der HA-Knopf bleibt mit seiner
ehrlichen Ablehnung „Update kommt mit Stufe 3b.“ (`app.py:106`), aber der Text
müsste auf „Update bitte am Pi“ geändert werden, weil Stufe 3b nie kommt. Das
ist kein Code-Aufwand außer dem Text und den Vertragsstellen
(`mqtt-v1.md:42, 422`, `core-interface.md:104`).

Kurz: Variante A ist die sichere, aber schwere Lösung mit dem alten Modell;
Variante B bringt den Knopf mit deutlich weniger Arbeit, tauscht aber Netz-
abhängigkeit und Signaturschutz ein; Variante C spart alles, solange zwei Boxen
bei Tobias zu Hause stehen. Entscheidung bei Tobias (Fragen oben).
