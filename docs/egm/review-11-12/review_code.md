# Code-Review der Commits vom 11.12.

Geprüft: B-217 (`ec9033e`, `a7a2caa`), B-067 (`2478226`, `ad7d274`), Frontend-Paket (`52e1994`, `b91135b`), Pakete 2 und 3 (`665b246`, `69b1ffe`, `ae7e629`, `cd7831a`). Nur gelesen, kein Code geändert, Tests nicht neu ausgeführt.

## Aussage zu B-217 (Update morgen)

**Bedenkenlos fürs Update morgen, mit einer Einschränkung bei der Auswertung.** Der Code kann den Start nicht blockieren: `_rtc_pruefen` läuft nur im Messdurchgang von `power` (eigene Aufgabe `_strom_lauf`), jede Anfrage an `pisugar-server` hat 3 s Frist je Schritt (`PISUGAR_FRIST_S`), ein fehlender Server (Verbindung abgelehnt) gibt sofort `PiSugarFehler`, jeder Fehler wird zur WARNING `rtc stellen_fehler`, und es gibt genau einen Versuch je Start. Eine falsche Uhrzeit in die RTC schreibt er nach dem Lesen des Codes nicht: Geschrieben wird nur, wenn `Zeitquelle.quelle == "ntp"` und `vertrauenswuerdig` gilt (NTP-Marke von `timesyncd`), also nie vor NTP. Der einzige Weg zu einem falschen Ergebnis (R11-1) führt zu „stimmt“ statt zum Schreiben, also zum Auslassen, nicht zu Schaden. **Einschränkung:** Beim Neustart des Dienstes durch das Update (NTP läuft schon) kann `power rtc stimmt` im Journal stehen, obwohl die RTC abweicht. Wer B-217 am Pi bestätigen will, vergleicht `echo "get rtc_time" | nc -q 1 127.0.0.1 8423` mit `date -u` oder wartet auf einen kalten Start. Notbremse: `[strom] rtc_stellen = false` in der echten `tobibox.toml` der Box.

## Zusammenfassung

B-217 ist robust gebaut (ein Versuch, Fehler nur Warnung, Sim und Mac nie), hat aber eine Wechselwirkung mit `Power.start`: Dort setzt `rtc_rtc2pi` die Systemuhr aus der RTC, danach vergleicht die neue Prüfung die RTC mit genau dieser Uhr. Der Wächter für `online` (B-067) ist im Kern richtig (gespeicherte Nachrichten zählen nicht, nur der Wechsel wird geloggt); er nutzt aber die Wanduhr von HA, ein Uhrensprung kann Boxen kurz auf offline setzen. Das Frontend-Paket und die Test-Hilfen haben nur kleine Befunde. Es gibt keinen hohen Befund. Gesamt: 0 hoch, 2 mittel, 6 niedrig.

## Befunde

### R11-1 (mittel): B-217 vergleicht die RTC mit einer Systemuhr, die `start()` gerade aus dieser RTC gesetzt hat

- Datei: `box/src/tobibox/power.py:431-432` (`start()`: `uhr_aus_rtc_setzen`) und `:480-490` (`_rtc_pruefen`); Quelle der NTP-Bewertung: `box/src/tobibox/net.py:195-200` (`TimedatectlNtp`, Marke `/run/systemd/timesync/synchronized`) und `:247-250` (`Zeitquelle.ntp`, bleibt einmal gesetzt).
- Was falsch ist: `Power.start` stellt bei plausibler RTC immer die Systemuhr aus der RTC (`rtc_rtc2pi`), auch wenn NTP schon synchron war. Die NTP-Marke bleibt bis zum Neustart des Rechners bestehen und `Zeitquelle._ntp_ok` ist danach ständig wahr. `_rtc_pruefen` hält die Systemzeit deshalb für „NTP-sicher“, vergleicht aber mit einer Uhr, die eben aus der RTC kam. Abweichung dann ungefähr 0, also „stimmt“, und `_rtc_offen` ist für diesen Start verbraucht.
- Fall: Das Box-Update startet `tobiboxd` auf einem laufenden Pi neu (NTP seit Stunden synchron, RTC 40 s vorgegangen, aber plausibel). `start()` liest die RTC, `rtc2pi` setzt die Systemuhr auf die 40 s falsche Zeit, `Netz.pruefe` (Aufgabe vor `_strom_lauf`, `app.py:1883` und `:1887`) meldet über die Marke sofort `ntp`; der nächste Durchgang von `power` (2 s Takt) vergleicht RTC und Systemuhr, findet 0 s, loggt `power rtc stimmt` und prüft nie wieder. `timesyncd` holt die Uhr zwar kurz danach zurück, aber dann ist der einzige Versuch vorbei. Beim kalten Start tritt es nicht auf (Dienst startet vor dem Netz, `ntp` kommt erst nach dem NTP-Schritt).
- Nebenwirkung, schon vorher da: `rtc2pi` setzt auf einem Pi mit gültiger NTP-Zeit die Systemuhr kurz auf eine womöglich um Minuten bis Monate falsche RTC (plausibel heißt nur ab 2026-01-01). Das trifft laufende Dienste (Zertifikatsprüfung, Zeitstempel).
- Test: Kein Test deckt das ab. `mk()` in `box/tests/unit/test_rtc_stellen.py` friert die Wanduhr auf `JETZT` ein und der Test-Treiber hat kein `uhr_aus_rtc_setzen`, die Kopplung „`rtc2pi` verändert die Uhr, mit der verglichen wird“ kommt nirgends vor.
- Vorschlag: In `start()` `rtc2pi` überspringen, wenn die NTP-Marke schon besteht (`self.zeit.quelle == "ntp"` reicht dort noch nicht, besser die Marke direkt prüfen oder den Aufruf in `Zeitquelle` kapseln). Alternativ in `_rtc_pruefen` erst vergleichen, wenn `start()` kein `rtc2pi` ausgeführt hat oder mindestens 60 s seitdem vergangen sind. Einen Test mit gekoppelter Uhr ergänzen (Attrappe, in der `rtc_rtc2pi` die Wanduhr auf die RTC setzt).
- **Stand:** behoben in 18c9676. `Power.start` setzt die Systemuhr nicht mehr aus der RTC, wenn die NTP-Marke von `timesyncd` schon besteht (Dienst-Neustart); die Prüfung vergleicht dann die RTC mit der echten NTP-Uhr. Beim kalten Start bleibt `rtc2pi` wie bisher. Test mit gekoppelter Uhr in `test_rtc_stellen.py`.

### R11-2 (mittel): B-067 nimmt für die Frist die Wanduhr von HA, nicht die monotone Uhr

- Datei: `homeassistant/custom_components/tobibox/mqtt.py` (`_uhr()`, `_waechter`, `_lebenszeichen`, `_on_online`), geändert in `ad7d274`.
- Was falsch ist: Der erste Stand (`2478226`) nahm `time.monotonic()`; `ad7d274` wechselt zu `jetzt().timestamp()`, nur damit Tests die Zeit einfrieren können. Im Docstring steht das Risiko selbst: Ein Sprung der Uhr nach vorn über 660 s setzt gesunde Boxen auf offline. Auf einem HA-Host (VM, Pi, nach Ruhezustand, nach NTP-Schritt beim Start) kommt das vor.
- Fall: HA läuft ohne RTC-Pufferung auf einem System, dessen Uhr beim Start um mehrere Minuten springt, oder die VM wird pausiert und fortgesetzt. Alle Boxen mit `online True` bekommen im nächsten 30-s-Lauf `online False`, `offline_wegen_stille` und je eine Technik-Zeile „offline“ in „Gehört“; erst der nächste `status` (bis 300 s) holt sie zurück und schreibt „online“. Das verfälscht die Technik-Zeitleiste und lässt die Boxen in der Oberfläche kurz ausfallen.
- Vorschlag: Monotone Uhr zurück (`time.monotonic`) und in den Tests `time.monotonic` mit `unittest.mock.patch` setzen, oder `_uhr` im Test patchen (`monkeypatch.setattr(mqtt, "_uhr", ...)`), wie es der Docstring schon andeutet. Sonst mindestens Sprünge nach vorn größer als 660 s erkennen (zwei Uhren vergleichen) und dann nichts tun.
- **Stand:** behoben in @@SHA2@@. `_uhr()` ist wieder `time.monotonic()` (Tests setzen sie mit `monkeypatch`); Test für den Sprung der Wanduhr.

### R11-3 (niedrig): B-217 erlaubt genau einen Versuch, auch bei kurzer Störung

- Datei: `box/src/tobibox/power.py:482` (`self._rtc_offen = False` vor dem Lesen).
- Fall: Direkt nach dem Neustart von `pisugar-server` (Update, Paketlauf) ist die erste Anfrage nicht erreichbar oder läuft in die 3-s-Frist; die WARNING steht im Journal, die RTC bleibt bis zum nächsten Dienststart falsch. Die HW5-Einstellungen derselben Klasse wiederholen dagegen bis 10-mal (`EINSTELLUNG_VERSUCHE_MAX`). Die Doku sagt „höchstens einmal je Start“, der Fall ist also bewusst, aber das Verhalten bei einem Lesefehler passt nicht zum Zweck („Fehler nur WARNING“).
- Vorschlag: `_rtc_offen` erst nach einem erfolgreichen Lesen (stimmt oder gestellt) schließen; bei `PiSugarFehler` wenige Wiederholungen (zum Beispiel 3 im Messtakt), danach aufgeben.
- **Stand:** behoben in 18c9676. Bei Lesefehler bleibt die Prüfung offen und wiederholt im nächsten Messdurchgang, höchstens 3-mal (`RTC_LESE_VERSUCHE_MAX`); nach einem Lesen bleibt es bei einem Versuch. Stellfehler werden nicht wiederholt (I2C-Fehler sind dauerhaft).

### R11-4 (niedrig): Antwortformat von `rtc_pi2rtc` ist nicht am Pi bestätigt

- Datei: `box/src/tobibox/power.py:245-250`, Test `box/tests/unit/test_rtc_stellen.py` (`test_pisugar_treiber_schickt_rtc_pi2rtc`), Doku `docs/betrieb/pisugar-wecker.md` Abschnitt 2 (Tabelle: nur `rtc_rtc2pi` und „Systemzeit in die RTC schreiben“, keine Antwort angegeben).
- Was falsch ist: Erwartet wird `rtc_pi2rtc: done`. Die Attrappe im Test erfindet dieses Format nach dem Muster von `set_..._: done`. Antwortet der Server anders, ist die RTC womöglich gestellt, aber die Box loggt `WARNING stellen_fehler` mit der irreführenden Meldung „unerwartete Antwort auf 'get rtc_pi2rtc'“ (Text kommt aus `parse_antwort`, das „get“ davor schreibt).
- Vorschlag: Am Pi einmal `echo "rtc_pi2rtc" | nc -q 1 127.0.0.1 8423` ausführen und die Antwort in die Doku und den Test übernehmen. Nach dem Stellen die RTC gegenlesen und nur dann „gestellt“ loggen, wenn die Abweichung unter 5 s liegt; das macht den Befund unabhängig vom Antworttext.
- **Stand:** bleibt, kein Code nötig: am Pi am 11.12. von Hand bestätigt, die Antwort lautet genau `rtc_pi2rtc: done`; in `docs/betrieb/pisugar-wecker.md` vermerkt (18c9676). Das Gegenlesen nach dem Stellen bleibt weg (Antwort ist bestätigt).

### R11-5 (niedrig): B-217 hält den Messdurchgang bei hängendem Server bis zu 18 s auf

- Datei: `box/src/tobibox/power.py:448-449` (`pruefe`: `_rtc_pruefen` vor der Messung von Lader und Akku).
- Fall: `pisugar-server` nimmt die Verbindung an und antwortet nicht. Je Anfrage gelten drei Fristen zu 3 s (Verbinden, Schreiben, Lesen), `rtc()` also bis 9 s, danach `rtc_aus_uhr_setzen` bis 9 s. In dieser Zeit wird weder Akku noch Lader gemessen (Tiefstand-Abschaltung, Ladeschutz). Es geschieht einmal je Start und nur bei hängendem Server, in dem Fall würde die Messung gleich danach ohnehin hängen. Kein Start-Blocker.
- Vorschlag: `_rtc_pruefen` nach der Messung im Durchgang aufrufen (wie `_ladeschutz_pruefen`, „zuletzt, mit eigenem try/except“) oder als eigene Aufgabe.
- **Stand:** behoben in 18c9676. `_rtc_pruefen` läuft jetzt am Ende des Durchgangs, nach Messung, Warnung, Tiefstand und Ladeschutz; ein hängender Server hält Akku und Lader nicht mehr auf.

### R11-6 (niedrig): B-067 trägt die Technik-Zeile „offline“ mit der Zeit der Entdeckung ein

- Datei: `homeassistant/custom_components/tobibox/mqtt.py` (`_setze_online`, `_waechter`).
- Fall: Die Box fällt um 10:00 aus ohne Last Will. Der Wächter setzt um 10:11 bis 10:11:30 `offline`, die Zeile „offline“ trägt diese Zeit, nicht die Zeit der letzten Nachricht (`zuletzt_gehoert`). Die Zeitleiste „Gehört“ zeigt den Ausfall bis zu 11,5 Minuten zu spät. Dazu schreibt `_on_verbindung(False)` keine Zeile (bewusst, `online None`), ein Ausfall während des Brokerabrisses fehlt daher ganz.
- Vorschlag: Für die Wächter-Zeile `int(z.zuletzt_gehoert)` als Zeitstempel übergeben (`technik.online(..., zeit_s)`), sonst im Kommentar festhalten, dass sie die Entdeckung meldet.
- **Stand:** behoben in @@SHA2@@, ohne Vertragsänderung: Zeit der Zeile = Wanduhr jetzt minus die monoton gemessene Stille (`_setze_online(..., zeit_s)`), also die Zeit der letzten Nachricht. Der Ausfall während eines Brokerabrisses bleibt ohne Zeile (bewusst).

### R11-7 (niedrig): `pfadZuHash` kodiert die Teile nicht wieder und trennt nicht eindeutig

**Behoben in 2b2a2b7** (nur schlichte Kennungen `[\w.-]`, sonst `null`; Tests für `%20`, `%23`, `%2F`, `%3F`).

- Datei: `homeassistant/custom_components/tobibox/frontend/tobibox-app.js` (`pfadZuHash`, `_leseHash`), Test `homeassistant/tests/frontend/app.test.mjs` (`'/tobibox/serie/a%20b'` ergibt `'#serie-a b'`).
- Was falsch ist: Die Teile werden mit `decodeURIComponent` entschlüsselt und mit `-` verbunden, ohne wieder zu kodieren. Ein Segment mit `#`, `?` oder einem schon vorhandenen `-` führt zu einer mehrdeutigen oder kaputten Adresse in `history.replaceState`. Ein Leerzeichen steht im Test unkodiert im Hash.
- Fall: `/tobibox/serie/a%23b` wird `#serie-a#b`; `parseRoute` bekommt `serie-a#b`. Die echten Kennungen sind 12 Zeichen `[0-9a-f]`, im Alltag tritt es nicht auf. Es ist also nur Härtung.
- Vorschlag: `encodeURIComponent` auf jeden Teil, oder nur `[A-Za-z0-9_-]` zulassen und sonst `null`; Test für `%23` und `%2F` ergänzen.

### R11-8 (niedrig): Einheiten der Folgengröße uneinheitlich

**Behoben in 2b2a2b7** (Frontend rechnet mit 1 048 576 Byte je MB wie `bibliothek.py` und die Anzeige beim Hochladen, `upload.js` `MIB`; Folgengröße und Box-Kopie in `serie.js`).

- Datei: `homeassistant/custom_components/tobibox/frontend/seiten/serie.js` (`folgenMetaTeile`: `b / 1e6`, Dezimal-MB) gegen `homeassistant/custom_components/tobibox/bibliothek.py:398` (`groesse_mb` mit `1024 * 1024`).
- Fall: Dieselbe Folge mit 48 210 433 Byte zeigt in der Serienseite „48 MB“, im Bibliotheksexport 46,0. Wo `groesse_mb` angezeigt wird, steht dort derselbe Dateiumfang mit anderer Zahl.
- Vorschlag: Eine Einheit festlegen (Dezimal-MB wie die Anzeige freier Speicher auf der Box-Karte), im Code kommentieren.

## Kleinigkeiten (kurz)

- `deploy/pi/install.sh:244-250`: Die Tests (`box/tests/deploy/test_install_i2s.py`) führen den Ausschnitt ohne `set -euo pipefail` aus, das Skript hat es (`:26`). Mit `pipefail` bricht `sed ... | grep -v ... >"$NEU"` bei leerer `config.txt` ab, weil `grep -v` ohne Ausgabe mit 1 endet. Auf Pi OS ist die Datei nie leer, nur der Vollständigkeit wegen (`|| true` an `grep -v`).
- `box/tests/deploy/test_install_i2s.py`: Der Ausschnitt legt mit `mktemp` eine Datei an und löscht sie nicht (`rm -f "$NEU"` liegt hinter dem herausgeschnittenen Teil). Pro Lauf bleibt eine Datei in `/tmp`.
- `box/tools/test_helfer.sh` (`stuecke_zaehlen`): `-ipath "*MUSTER*"` prüft den ganzen Pfad inklusive `$TOBIBOX_MEDIEN`; Muster wie `medien` oder `tobibox` zählen alles. Das war vorher schon so; neu ist nur, dass es auch Folgennamen trifft (gewollt). Test: `test_muster_trifft_serienordner` hängt zufällig nicht am pytest-Tempverzeichnis, ein Benutzername mit „alpha“ würde ihn brechen.
- `box/tests/unit/test_app_ziel.py` (`test_wechsel_a_b_a_waehrend_des_abbruchs_startet_wieder_a`): fester `asyncio.sleep(0.4)`; auf langsamer CI eine mögliche Flatterquelle. Der Test schreibt den bekannten Fehler B-083 nicht fest, er prüft nur das gewünschte Endergebnis; das ist richtig.
- `homeassistant/tests/conftest.py` (`_hat_libvorbis`): startet beim Import `ffmpeg -encoders` (bis 20 s Frist); harmlos, aber bei jedem Sammeln.
- `box/tests/unit/test_rtc_stellen.py` (`test_sim_treiber_wird_nie_gestellt`): prüft `p._rtc_offen is True`, also ein Innenleben; die Behauptung im Kommentar („nichts passiert“) wäre mit einem gezählten Treiber ohne `rtc_aus_uhr_setzen` bewiesen.

## Geprüft ohne Befund

- `syncText` (B-066): passt zum Vertrag `mqtt-v1.md` 3.3 (`prozent` nur bei `laeuft`, ganze Zahl 0 bis 100, sonst „Sync läuft“); Randfälle (`null`, 101, fehlend) sind getestet.
- B-079 Menü „Online suchen“: gleiche Bedingung `darfSuchen` wie im Menü der Serie; der Test prüft Administrator und Nutzer.
- B-067: gespeicherte (retained) `status`, `event` und `unknown` zählen nicht als Lebenszeichen, ein erneutes `online` nach Verbindungsabriss beginnt die Frist neu; nach `offline` vom Broker oder der Box belebt ein `status` nicht (richtig, sonst würde ein spätes `status` nach dem Last Will die Box wieder auf online setzen). 660 s passen zu `STATUS_ALLE_S = 300` in `box/src/tobibox/ha.py:60`.
- B-217: Konfiguration (`rtc_stellen`, Typprüfung, Sim und Mac aus), Grenze 5 s mit Test knapp darüber, Zeitzone (absolute `timestamp()`), unbrauchbare RTC (`None` oder vor 2026) wird gestellt.
