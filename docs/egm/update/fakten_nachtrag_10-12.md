# Update: Faktennachtrag 10.12. (ergänzt `fakten.md` vom 07.12.; der Brief vom 08.12. mit Variante B gilt)

Stand: 10.12.2026, Branch `claude/beautiful-sagan-mg11gf`, letzter Commit `e6fd222`.
Nur Fakten mit Fundstelle. Keine Vorschläge, keine Entwürfe.

Abkürzungen: **Design** = `docs/designs/box-software.md`, **Protokoll** = `docs/protocol/mqtt-v1.md`, **Core** = `docs/protocol/core-interface.md`, **Handbuch** = `docs/betrieb/handbuch.md`.

---

## 1. Wie wird heute auf der Box eingespielt?

### 1.1 Ablauf von `deploy/pi/install.sh`

- Aufruf: `sudo deploy/pi/install.sh [--ausgabe klinke|i2s] [--karte NAME] [--testmedien] [--schneller-start an|aus]` (install.sh:6, 44).
- Das Skript ist idempotent, darf nach jedem `git pull` erneut laufen und stellt keine Fragen. Eine vorhandene `tobibox.toml` wird nicht überschrieben (install.sh:18–19).
- Es läuft nur als root (install.sh:75). Es prüft Debian 12, armhf, Python 3.11 und das Repo (install.sh:76–87).
- Schritte, in dieser Reihenfolge (Nummerierung `x/13`, install.sh:76–554):
  1. Voraussetzungen prüfen (install.sh:76–87).
  2. Pakete `mpd alsa-utils python3-venv rsync minisign sudo` per apt nachinstallieren, nur wenn fehlend. Dafür braucht es Netz (install.sh:89–101, `apt-get update` in Zeile 97).
  3. Benutzer `tobibox` anlegen, falls nicht vorhanden (`adduser --system`, Shell `/usr/sbin/nologin`, install.sh:107–109). Gruppen `audio,dialout` (install.sh:111). Zustandsverzeichnis `/var/lib/tobibox` (install.sh:106, 114).
  4. Code kopieren und Python-Umgebung bauen (install.sh:141–157, siehe 1.2 und 1.3).
  5. ALSA-Karte und Tonausgang (install.sh:158–211).
  6. Konfiguration, sudoers und Starter `/usr/local/bin/tobibox` (install.sh:247–293).
  7. Leser-Regel für udev (install.sh:296–314).
  8. systemd-Units und Drop-ins (install.sh:319–328), `daemon-reload` und `enable` (install.sh:363–365).
  9. Weitere Schritte, u. a. mpd-Startzeit, Schreibpuffer, NetworkManager, PiSugar-Prüfung, Medien, Neustart von `tobiboxd` (install.sh:225–583; Neustart in Zeile 579).
- Die Abschluss-Zusammenfassung nennt `Aktualisieren: cd <Repo> && git pull && sudo deploy/pi/install.sh` (install.sh:593).
- Das Skript stoppt `tobiboxd` vor dem Kopieren nicht. Der Neustart kommt erst in install.sh:579.

### 1.2 Pfade und Rechte

| Pfad | Besitzer, Rechte | Fundstelle |
|---|---|---|
| `/opt/tobibox`, `/opt/tobibox/bin`, `/opt/tobibox/app` | root:root, 0755 | install.sh:112 |
| `/opt/tobibox/app/box` | Kopie des Repo-Ordners `box/`, per `rsync -a --delete` | install.sh:142–148 |
| `/opt/tobibox/venv` | nur angelegt, wenn fehlt (`python3 -m venv`) | install.sh:149–151 |
| `/opt/tobibox/config` | root:tobibox, 0750 | install.sh:113 |
| `/opt/tobibox/config/tobibox.toml` | nur aus `box/config/tobibox.pi.example.toml` kopiert, wenn sie fehlt | install.sh:247–252 |
| `/var/lib/tobibox` mit `medien/`, `.rsync-partial/` | tobibox:tobibox, 0755 | install.sh:114 |
| `/etc/sudoers.d/tobibox` | root, 0440; erlaubt `tobibox` nur `/usr/bin/systemctl poweroff` | install.sh:256–263 |
| `/usr/local/bin/tobibox` | Starter, bei jedem Lauf neu geschrieben | install.sh:275–293 |

Der rsync-Aufruf schließt `tests/`, `var/`, `config/`, `medien-beispiel/`, `medien-sprache/`, `build/` und `__pycache__` aus (install.sh:142–147). Die lokale Konfiguration bleibt dadurch unberührt.

### 1.3 Python-Umgebung und Netz

- Das Paket wird aus dem kopierten Quellcode installiert: `pip install … "$OPT/app/box"` (install.sh:154). Danach ein zweiter Lauf mit `--force-reinstall --no-deps` (install.sh:155). Das baut und holt also auf dem Pi.
- Das Design verlangt etwas anderes: „Auf dem Pi wird nichts gebaut oder per pip geholt“ (Design, Abschnitt „Update“, Zeile 2076).
- Die Anleitung sagt: „Für den Download der Python-Pakete braucht es Netz.“ (docs/betrieb/pi-installation.md:216).
- Das Skript braucht ein **Git-Checkout** des Repos (`REPO` aus dem Skriptpfad, install.sh:24). Klonen: docs/betrieb/pi-installation.md:18–20. Einen Tarball-Weg gibt es auf dem Pi heute nicht.

### 1.4 systemd

- Units aus `deploy/pi/`: `tobiboxd.service`, `tobibox-fruehton.service`, `tobibox-audio.service` (install.sh:319–321).
- `tobiboxd.service` startet `/opt/tobibox/venv/bin/tobiboxd` als `User=tobibox` (deploy/pi/tobiboxd.service:21, 29). Der Kommentar nennt das Paket in der venv und „deshalb kein PYTHONPATH“ (tobiboxd.service:8).
- Restart-Regeln: `Restart=on-failure`, `RestartSec=3`, `TimeoutStartSec=300`, `TimeoutStopSec=45` (tobiboxd.service:30–37). `StartLimitIntervalSec=120`, `StartLimitBurst=5` (tobiboxd.service:15–16). `Type=notify` (tobiboxd.service:19).
- Es gibt **kein** Drop-in für `tobiboxd`, kein `ExecStartPre`, kein `OnFailure`, keinen `guard.py`. `deploy/pi/` enthält dafür keine Datei; `deploy/` enthält nur die Ordner `nas`, `pi`, `tailscale`.

### 1.5 Dokumentation

- docs/betrieb/pi-installation.md, Abschnitt „Aktualisieren“ (Zeilen 208–218): `cd ~/Tobi_box`, `git pull`, `sudo deploy/pi/install.sh` (Zeilen 210–214). „Das Skript kopiert den neuen Code und startet den Dienst neu.“ (Zeile 216).
- Handbuch, Abschnitt 6 (Zeilen 255–258): derselbe Befehl, nur wenn keine Sync-Phase und kein Hörspiel läuft.
- Handbuch, Abschnitt 7 „Update mit Signatur“: „Kommt mit AP 3.8, noch nicht gebaut.“ (Zeilen 263–266).

---

## 2. Was sagen Design und Verträge zum Update?

### 2.1 Festgelegt (Design)

- **Grundsatz:** „Updates sind geprüft: nur manuell aus HA, nur daheim am Lader, Paket signiert, mit Selbsttest. Schlägt er fehl, läuft beim nächsten Start wieder die alte Version.“ (Design, Zeilen 221–224).
- **Auslöser:** HA-Knopf (Design, Zeile 2070).
- **Bedingungen:** Netz-Klasse `home`, am Lader (Strom am Eingang aus jeder Quelle), spielt nicht, kein Sync (Design, Zeile 2071). Die Bedingungen im Code: Abschnitt 5.1.
- **Paket:** Tarball `tobibox-<version>.tar.gz` mit Code, fertig gebauten Abhängigkeiten (`pip install --target`) und `manifest.json`, dazu eine Signatur (Design, Zeilen 2072–2081). Das Paket liegt in `tobibox/releases/` auf dem NAS (Design, Zeilen 2079–2081).
- **Manifest-Felder:** `schema_version`, `version`, `protokoll_version`, `schema_versionen`, `firmware_min`, `python`, `erstellt_am` (Design, Zeile 2082).
- **Signatur:** `minisign`. Der Signierschlüssel liegt nur auf dem Mac des Betreibers. Der Prüfschlüssel liegt auf der Box (mit dem SD-Image). Ohne gültige Signatur bricht die Box ab und meldet das an HA (Design, Zeilen 2085–2092).
- **Ablauf:** HA-Knopf, Bedingungen prüfen, Paket holen, Signatur prüfen, nach `releases/<version>/` entpacken, Zustandsdateien sichern, Zustand `testing` und Zähler 0, Verweis `current` atomar umstellen, neu starten. Der Zustand steht in `update.json` im Zustandsverzeichnis (Design, Zeilen 2093–2098).
- **Selbsttest:** eingebaute Prüfroutine, kein pytest auf der Box. Prüft: Dienst läuft, Leser meldet `HELLO` mit passender Protokoll-Version, Zustandsdateien lesbar, MPD antwortet, Testton spielt. Ohne Leser steht „Leser“ auf Simulation. Dann Zustand `ok` (Design, Zeilen 2099–2103).
- **Rückfall:** Wächter `/opt/tobibox/bin/guard.py` (Quelle `deploy/pi/guard.py`), mit dem SD-Image installiert, nie per Update ersetzt, nur Standardbibliothek, läuft als `ExecStartPre=` (Design, Zeilen 2104–2111). Zählt Starts nur im Zustand `testing`. Bei Zähler ≥ 3: Verweis zurück, Zustandsdateien zurückspielen, `failed` setzen, Grund an HA (Design, Zeilen 2104–2114).
- **Selbsttest-Frist:** 5 min über `Type=notify` und `TimeoutStartSec=300` (Design, Zeilen 2115–2117).
- **Werte in `tobiboxd.service`:** `Restart=on-failure`, `RestartSec=3`, `StartLimitIntervalSec=120`, `StartLimitBurst=5`, `OnFailure=tobiboxd-failed.service` (Design, Zeilen 2118–2123).
- **Firmware** des ESP32 ist nicht Teil des Pakets; das Paket nennt nur die Mindestversion (Design, Zeilen 2124–2125).
- **Schema-Regel:** Beim Rückfall werden die gesicherten Zustandsdateien zurückgespielt. Schema-Änderungen sollen abwärtskompatibel sein (Design, Zeilen 1689–1692).
- **Während eines Updates:** Die Box schaltet nicht ab (Design, Zeilen 1680–1683). LED: nur Ring (zwei Pulse), kein Sync, kein Ton (Design, Zeile 1129).
- **Umsetzungsplan AP 3.8** (Sonnet), Dateien: `box/src/tobibox/update.py` (neu), `box/src/tobibox/selftest.py` (Änderung), `deploy/pi/guard.py`, `deploy/pi/tobiboxd.service.d/rollback.conf`, `deploy/pi/tobiboxd-failed.service`, `deploy/pi/install.sh` (Änderung), `deploy/build_release.sh`, `deploy/sign_release.sh`, Tests `test_update.py`, `test_guard.py`, `test_release_pure_python.py`, `docs/data-model.md` (Design, Zeilen 3016–3033).
- **Abnahme AP 3.8:** Tests grün; neue Version mit Importfehler nach 3 Starts zurückgerollt; Selbsttest nicht in 5 min → Rückfall; ungültige Signatur abgelehnt (Design, Zeilen 3036–3044).
- **Plan:** PSP 9.4.3 „Box-Update als Paket mit Selbsttest und Rückfall, nur manuell aus HA am Lader“ (docs/plan/stueckliste-und-psp.md:688). Tabellenzeile „Update (3.8)“: „Nur manuell aus HA, nur zu Hause am Lader. Paket in `releases/<version>/`, Symlink `current`, Selbsttest, Wächter. Betriebssystem nur per neuem SD-Image“ (docs/plan/stueckliste-und-psp.md:727).
- **Abgelehnt:** „Update per `git pull`“: „Kein Selbsttest, kein automatischer Rückfall.“ (Design, Zeilen 2272–2275).
- **Risiken im Design:**
  - Entscheidung D: HA hat vollen Schreibzugriff auf `releases/`; die Signatur soll verhindern, dass manipuliertes HA oder NAS Code auf die Boxen bringt (Design, Zeilen 329–333; Risiko-Tabelle, Zeile 703).
  - „Fehler im Wächter-Skript guard.py“ → „Rückfall greift nicht“ (Design, Risiko-Tabelle, Zeile 701).
  - „Tailscale noch nicht eingerichtet“ → „Kein Sync, kein Update, keine Fernwartung“ (Design, Zeile 687).

### 2.2 Verträge (Protokoll und Core)

- **HA → Box:** Befehl `update` über `tobibox/<box>/cmd`, Ablaufzeit 300 s, Daten `{"version": "<MAJOR.MINOR.PATCH>"}` (Protokoll:113, 519–522, 535).
- **Box → HA, Status:** Feld `update` = `{"zustand": "ok"|"testing"|"failed", "version": <string>, "grund": <Text oder null>}` (Protokoll:212; Beispiel Zeile 294).
- **Fehlercode Rückfall:** `baustein="update"`, `code="rueckfall"` (Protokoll:339).
- **Ablehnung:** `befehl_abgelehnt` mit `befehl` = `update`, Gründe `bedingung` oder `zeit_unsicher`, optional `detail` (Protokoll:340). Beispiele für `detail`: Protokoll:437.
- **HA-Knopf:** `button` `update`, `command_topic` `tobibox/<box>/ui/update`, `payload_press` `PRESS` (Protokoll:595, 960).
- **Ereignisse im Core:** `HaUpdateAnstossen(befehl_id, version, gueltig_bis)` (Core:266), `UpdateStarten(befehl_id, version)` (Core:411), `UpdateGestartet(version)` (Core:303), `SelbsttestErgebnis(bestanden, grund)` (Core:304). Prozesse `update` und `selftest` (Core:1754, 1857).
- **Bedingungen im Core:** Kern im Zustand `idle`. Netz-Klasse `home`, Lader an, Sitzung nicht `spielt`, kein Sync und kein Update aktiv (Core:1292).
- **Ablaufzeit:** abgelaufener Befehl wird ignoriert (Core:1290).
- **Uhr:** ist die Uhr unsicher, wird das Update mit `grund="zeit_unsicher"` abgelehnt (Core:1291; Protokoll:1145–1146).

### 2.3 Heutige Ablehnung

- Text: **„Update kommt mit Stufe 3b.“** (`UPDATE_NOCH_NICHT_TEXT`, `box/src/tobibox/app.py:129`).
- Bei `UpdateStarten` sendet der Code `befehl_abgelehnt` mit `grund="bedingung"` und diesem `detail` und protokolliert `update nicht_eingerichtet` (`app.py:1281–1289`).
- Davor prüft `idle` die Bedingungen (`box/src/tobibox/idle.py:578–592`). Erst wenn sie erfüllt sind, kommt `UpdateStarten` bei der App an. Das Design nennt dieselbe Ablehnung (Design, Zeile 603; Core, Zeile 110).

### 2.4 Festgelegt, aber nicht gebaut

- `UpdateGestartet` und `SelbsttestErgebnis` sind als Klassen definiert (`box/src/tobibox/events.py:548, 553`). **Im Code wird keine davon erzeugt**: Die Suche nach `UpdateGestartet(` und `SelbsttestErgebnis(` in `box/src` findet nur die Klassendefinitionen. Die Zustandsführung in `status.py:117–120` kann deshalb nicht laufen.
- Fehlende Dateien aus dem AP-3.8-Plan: `box/src/tobibox/update.py`, `deploy/pi/guard.py`, `rollback.conf`, `tobiboxd-failed.service`, `deploy/build_release.sh`, `deploy/sign_release.sh`, `box/tests/unit/test_update.py`, `test_guard.py`, `test_release_pure_python.py` (geprüft über Dateisuche).
- `box/src/tobibox/selftest.py` prüft heute nur die Punkte Leser, Medien, Netz, Speicher (`selftest.py:25` `PUNKTE`). Der Update-Selbsttest (Dienst, `HELLO`, MPD, Testton) fehlt.
- Handbuch, Abschnitt 7: „noch nicht gebaut“ (Zeilen 263–266).
- `update.json` ist nur in der Dateiliste des Handbuchs genannt (Handbuch:19). Im Code gibt es dafür kein Schema; `docs/data-model.md` enthält keinen Treffer für `update.json`.

### 2.5 Offene Punkte aus den Dokumenten

- Ort von `releases/<version>/` auf der Box: nicht festgelegt. Der Dienst-Benutzer `tobibox` darf `/opt/tobibox` nicht beschreiben (install.sh:112).
- Holen des Pakets: Design sagt „lädt Paket“ (Design, Zeile 2093). Die Box holt heute nur Medien (Abschnitt 5.7).
- Prüfung von `schema_version`, `firmware_min` und `protokoll_version` aus dem Manifest: vorgesehen (Design, Zeile 2082), im Code nicht vorhanden.

---

## 3. Wie zeigt sich die Version heute?

### 3.1 Im Code

- `box/src/tobibox/__init__.py:3`: `__version__ = "0.1.0"`, fest im Quelltext.
- `box/pyproject.toml:7`: `version = "0.1.0"`, fest.
- Git-Tags: keine (`git tag` ist leer).
- Eine `manifest.json` gibt es in `box/` nicht. Die Protokoll-Doku nennt als Quelle der Version aber „`manifest.json`“ (Protokoll:204).
- `tobibox --version` gibt `tobibox 0.1.0` aus (`box/src/tobibox/cli.py:485`).

### 3.2 `tobibox status`

- `box/src/tobibox/cli.py:198`: im Status-JSON `"versionen": {"tobibox": __version__, "protokoll": max(PROTO_UNTERSTUETZT), "python": …}`.
- `box/src/tobibox/cli.py:275`: Textzeile `Versionen: tobibox {tobibox}, Leser-Protokoll {protokoll}, Python {python}`.
- Top-Level im Status-JSON (`box/src/tobibox/status.py:171–173`): `version` (`__version__`), `firmware` (`hallo.fw`), `protokoll`.
- Startwert des Update-Felds: `{"zustand": "ok", "version": __version__, "grund": None}` (`status.py:43`).
- `PROTO_UNTERSTUETZT = frozenset({1})` (`box/src/tobibox/protocol.py:14`).

### 3.3 Journal

- Beim Start schreibt `box/src/tobibox/app.py:1670`: `eventlog.logge("app", "INFO", "start", "ok", daten={"version": __version__})`.
- Das Ereignisprotokoll schreibt JSON-Zeilen nach stdout, journald übernimmt sie (Design, Zeile 2129–2131).
- Abruf: `journalctl -u tobiboxd` (Handbuch, Zeile 21).

### 3.4 MQTT und Home Assistant

- Status-Felder: `version`, `firmware`, `protokoll`, `update` (Protokoll:204–206, 212). Das Beispiel nennt `"firmware": "1.0.0"` (Protokoll:287).
- Discovery: Das Gerät bekommt `sw_version` (Protokoll:931). Code: `box/src/tobibox/ha.py:145`, Version aus `ha.py:654`.
- Diagnose-Sensor `version` mit `{{ value_json.version }}` (Protokoll:956; Code `box/src/tobibox/ha.py:195`).
- Eine Entität für `firmware` gibt es in der Discovery-Tabelle nicht (Treffer für `firmware` in Protokoll: nur Zeilen 205 und 287).
- Der Zustand `update` wird im Status geführt. Eine Sensor-Entität dafür gibt es in der Tabelle nicht (Protokoll:950–960 nennt nur `version`). Der Knopf `update` ist vorhanden (Protokoll:960).
- HA-Integration: Die Version aus `homeassistant/custom_components/tobibox/manifest.json:23` (`"version": "0.1.0"`) geht an den Hub (`homeassistant/custom_components/tobibox/__init__.py:66`) und wird in der Seite ausgegeben (`hub.py:1197`, `"version": self.version`).

---

## 4. Wie kommen HA-Änderungen ins echte HA? Firmware?

### 4.1 HA-Integration

- Regel: Einspielen über das HA-Terminal direkt von GitHub, nicht per Upload vom Mac (`CLAUDE.md`, Abschnitt „Aktueller Stand“, Eintrag Online-Suche).
- Handbuch, Abschnitt 3 (Zeilen 93–110):
  - Vorher `which rsync curl tar` im HA-Terminal prüfen. Fehlt `rsync`, gilt die Rückfall-Variante mit `cp` (Zeilen 97, 107).
  - Befehl (Zeile 102): Commit-SHA, Tarball von `codeload.github.com/<konto>/<repo>/tar.gz/<sha>`, Entpacken nach `/tmp/tbdeploy`, Prüfen auf `manifest.json`, Sicherung als `.tgz` nach `/config/tobibox_sicherung/`, dann `rsync -rc --inplace --delete` nach `/config/custom_components/tobibox`.
  - Neustart von HA erst nach Ja (Zeilen 95, 142).
- `docs/betrieb/box-kopien.md:14`: „Dann Home Assistant einspielen (direkt von GitHub über das HA-Terminal, wie bisher).“
- Reihenfolge: erst die Box, dann HA (docs/betrieb/pi-installation.md:218; Handbuch:274–275).

### 4.2 Leser-Firmware (ESP32-S3)

- Quelle: `firmware/tobibox-reader/` (`src/`, `include/`, `test/`, `platformio.ini`, `README.md`).
- Version: Standard `FW_VERSION "1.0.0"` in `firmware/tobibox-reader/src/main.cpp:10–11`, `hello.fw = FW_VERSION` (`main.cpp:71`). Der Build-Hash kommt aus `platformio.ini:19–25`. Ein Build-Flag `FW_VERSION` setzt `platformio.ini` nicht.
- Die Firmware meldet `HELLO proto=1 fw=… build=… pn5180=…` (`firmware/tobibox-reader/src/protocol.cpp:40`).
- Flashen: `pio run -e esp32s3 -t upload` am Mac über USB (`firmware/tobibox-reader/README.md:49–58`).
- Das Binary enthält das Passwort (`README.md:44`). Laut Design-Risikotabelle wird das Firmware-Binary nicht veröffentlicht (Zeile „Firmware-Datei veröffentlicht“ in der Tabelle, Design).
- Firmware-Updates sind nicht Teil des Pakets (Design, Zeile 2124).
- Die Box meldet `firmware` im Status (`status.py:172`; Protokoll:205). HA zeigt es nicht als Entität (Abschnitt 3.4).
- Einen Weg, die Firmware per Box oder HA zu aktualisieren, gibt es im Repo nicht.

---

## 5. Randbedingungen

### 5.1 Strom, Akku, PiSugar, „am Lader“

- Update-Bedingung „am Lader“: `z.am_lader is not True` → „Die Box hängt nicht am Lader.“ (`box/src/tobibox/idle.py:260–272`).
- „Am Lader“ heißt Strom am Eingang aus jeder Quelle, bei Widerspruch gilt der Leser (Design, Zeile 644; CUJ 10, Zeilen 853–854; Core, Zeile 293).
- „Unbekannt“ zählt wie „nicht am Lader“ (Core, Zeilen 1348–1349).
- Akku-Tiefstand (nicht am Lader) fährt die Box immer herunter, auch während eines Updates (`idle.py:42`; Core:1327).
- Die Update-Bedingung prüft den Akkustand selbst nicht (`idle.py:260–272`).
- `pisugar-server` wird nicht installiert, nur geprüft (install.sh:22; docs/betrieb/pi-installation.md:12–13).
- Ladeschutz: PiSugar hält den Akku bei etwa 80 % (`CLAUDE.md`, Abschnitt „Aktueller Stand“, Eintrag Ladeschutz).

### 5.2 Ruhezeit, Leise-Zeiten, Gute Nacht

- Update wird vor „stumm“ und vor dem Ende von „Gute Nacht“ umgeschaltet (Design, Zeilen 1680–1681).
- Der Ton `lader` entfällt in „leiser“ und „stumm“ sowie während eines Updates (Core:1362; `idle.py:22–24`).
- Uhr unsicher: Update abgelehnt, `grund="zeit_unsicher"` (Core:1291; Protokoll:1145–1146).

### 5.3 Leerlauf und Ausschalten

- Leerlauf-Abschaltung nach 10 min ohne Strom (Design, Zeile 1644).
- Die Abschaltung wartet, solange Sync, Update oder Lernmodus läuft (`idle.py:37–39`; Design, Zeile 1644).
- HA-Befehle (Sync, Update) setzen den Zähler nicht zurück (`idle.py:35`).
- Hauptknopf lang und `AkkuTiefstand` fahren trotz Update herunter (`idle.py:42`).
- Ablehnungen werden als `ZielHolen(ende, grund)` an die Sitzung gegeben (Core:465).

### 5.4 Netzklassen

- `NetzKlasse`: `home`, `hotspot`, `offline` (`box/src/tobibox/events.py:511–512`).
- Update nur bei `home` (`idle.py:262–263`; Core:1292).
- Hotspot: keine Datenbegrenzung, nur die Akku-Regel (Design, Zeilen 327–328). Hotspot-Netz nur mit Lader (Core:1348–1349).

### 5.5 Freier Platz

- `SPEICHER_MIN_FREI_MB = 500` (`box/src/tobibox/selftest.py:24`); Prüfpunkt „Speicher“ in `selftest.py:64–69`.
- Messung über `statvfs`: `selftest.py:94` (`freier_platz_mb`), `box/src/tobibox/ha.py:407–418` (`freier_speicher_mb`).
- Die Update-Bedingungen (`idle.py:260–272`) prüfen keinen freien Platz. Das Design nennt dazu nichts (Design, Abschnitt „Update“, Zeilen 2068–2125).

### 5.6 Tailscale

- Design-Risiko: „Tailscale noch nicht eingerichtet → Kein Sync, kein Update, keine Fernwartung“ (Design, Zeile 687).
- Anleitung NAS-Seite: `docs/betrieb/tailscale-nas.md` (Rsync-Server, Freigaben).
- `deploy/pi/install.sh` enthält keinen Tailscale-Schritt (Suche ohne Treffer).

### 5.7 Sync-Quelle und NAS-Modul `releases/`

- Die Box holt nur Medien: `…/tobibox/medien/` (docs/betrieb/tailscale-nas.md:58). Das Modul `medien` ist nur lesend (`deploy/nas/rsyncd.example.conf`, Modul `medien`, Zeilen 24–34).
- `deploy/nas/rsyncd.example.conf:36–45`: ein Modul `[releases]` mit `read only = yes`, Pfad `…/tobibox/releases`, Konten je Box, Zugriff nur aus dem Tailscale-Bereich. Die Beispiel-Datei enthält das Modul also schon.
- In `box/src/` kommt das Wort `releases` nicht vor (Suche: 0 Treffer). Der Code der Box liest `releases/` nicht.
- HA-Seite ist vorhanden: `homeassistant/custom_components/tobibox/mqtt.py:42` (Muster `tobibox-X.Y.Z.tar.gz`), `mqtt.py:462–483` (`neueste_version()` liest `releases`; `sende_update()` sendet `update` mit TTL 300 s, `const.py:181`).
- Pakete legt der Betreiber ab; HA darf auf `releases/` schreiben (`docs/betrieb/tailscale-nas.md:77–78`; Design, Zeilen 269, 329–333).

### 5.8 Rechte und Benutzer

- Dienst-Benutzer `tobibox`, Shell `/usr/sbin/nologin` (install.sh:108).
- Gruppen `audio`, `dialout` (install.sh:111).
- `/opt/tobibox`, `/opt/tobibox/app`, `/opt/tobibox/bin`: root:root 0755 (install.sh:112). `tobibox` kann dort nicht schreiben.
- sudo: nur `/usr/bin/systemctl poweroff` (install.sh:256–263).
- Zustand in `/var/lib/tobibox`, Besitzer tobibox (install.sh:114). Die Zustandsdatei `update.json` ist laut Design dort vorgesehen (Design, Zeilen 2093–2098).
- `guard.py` soll nach `/opt/tobibox/bin` und nie per Update ersetzt werden (Design, Zeilen 2104–2111, 3026–3027). Die Installation solcher Dateien in `/opt` braucht root (install.sh).

### 5.9 Weitere Punkte aus dem Code

- Update wird nicht angenommen während Lernmodus, Sync oder Hörspiel (`idle.py:266–268`; Core:1292, 1301).
- Befehlsablaufzeit 300 s (`homeassistant/custom_components/tobibox/const.py:181`).
- Ungültige Version (kein `X.Y.Z`): sofortige Ablehnung mit `detail` „Die Version im Update-Befehl ist ungültig.“ (`ha.py:1064–1069`).
- Box-Tests für das Update: keine (siehe 2.4).

---

## 6. Ist-Zustand in einem Satz

- Der Update-Pfad endet heute mit der Ablehnung „Update kommt mit Stufe 3b.“ (`app.py:129, 1281–1289`).
- Vorhanden: HA-Knopf und Versionsauswahl aus `releases/` (`mqtt.py:462–483`), Protokollfelder (Protokoll:212, 339–340), Ereignisklassen (`events.py:380, 548, 553, 817`), Zustandsfeld (`status.py:43, 117–120`), Bedingungen (`idle.py:260–272, 578–592`).
- Nicht vorhanden: Paketformat, Signaturprüfung, Entpacken, Umschalten von `current`, Selbsttest, Wächter, `update.json` im Code, Tests.
- `minisign` steht in der apt-Liste (`install.sh:90`). Ein Prüfschlüssel wird nicht installiert (keine Zeile dazu in `install.sh`).
