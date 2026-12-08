# Analyse: Abschalten dauert lange (Box 1, 07.12. abends)

Stand: nur Code gelesen, noch kein Journal. Das Journal des Starts danach kommt morgen.
Die Einheit heißt wirklich `tobiboxd` (`deploy/pi/tobiboxd.service`), das Paket `tobibox`. Auf dem Pi läuft Python 3.11
(`deploy/pi/install.sh` prüft das; auf dem Mac liegt 3.9, dort ist das Verhalten von `asyncio.run` anders).

## 1. Der Weg bis zum Ausschalten

1. Hauptknopf lang. Spielt gerade etwas, blendet `idle` 2 s aus (`idle.py:353`, `AUSSCHALT_AUSBLENDEN_S`, `idle.py:105`). Sonst geht es sofort
   in `modus="herunterfahren"` (`idle.py:465`, `idle.py:209`).
2. `core.py:232` und `core.py:243` machen daraus den Befehl `Herunterfahren`. `app.py:1100` bis `app.py:1110` führt ihn aus:
   `lauf.loesche`, dann `_warte_ton_ende` (höchstens 5 s, `app.py:105`, `app.py:1139`; nur wenn ein Ton läuft), dann `power.fuehre_aus`.
3. `power.py:642` und `power.py:218`: `sudo -n /usr/bin/systemctl poweroff` (`box/config/tobibox.pi.example.toml:42`), Frist `ABSCHALT_FRIST_S = 60`
   (`power.py:41`). Normal kommt der Befehl sofort zurück, weil systemctl nur den Auftrag einstellt.
4. systemd beendet jetzt alle Dienste. `tobiboxd` bekommt SIGTERM. rsync liegt im selben cgroup (`KillMode` ist nicht gesetzt, also
   `control-group`) und bekommt SIGTERM von systemd gleichzeitig.
5. `app.laufe` (`app.py:1678`) wacht auf und ruft `beende()` (`app.py:1644`), dann `_raeume_auf()` (`app.py:1590`).
6. Danach das Ende des Prozesses: `asyncio.run` (`app.py:1738`) räumt auf. Unter Python 3.11 wartet `asyncio.run` über
   `shutdown_default_executor()` **ohne Zeitgrenze** auf jeden noch laufenden `asyncio.to_thread`-Thread (die Grenze von 300 s gibt es erst ab 3.12).
7. Danach stoppt systemd `mpd`, das Dateisystem wird ausgehängt, `pisugar-poweroff` schaltet 3 s nach dem Herunterfahren den 5-V-Ausgang ab
   (`docs/egm/ein-aus/research.md:13`, 3 s Countdown bis 100 Versuche, vom Autor nicht am Gerät geprüft).

## 2. Systemd-Einheit

`deploy/pi/tobiboxd.service:33`: kein `TimeoutStopSec`, es gilt die Vorgabe **90 s** (bewusste Entscheidung B14). Kein `KillMode`, kein `ExecStop`,
kein `ExecStopPost` (der Docstring von `beende`, `app.py:1647`, nennt ihn trotzdem; er existiert nicht). `After=mpd.service tobibox-audio.service`: beim
Herunterfahren stoppt `tobiboxd` also **vor** MPD. Kein Bezug zu Netz oder NetworkManager (Absicht, `tobiboxd.service:5`). `NetworkManager-wait-online`
ist abgeschaltet (`install.sh:358`), spielt beim Herunterfahren ohnehin keine Rolle. `tailscaled` kommt im Repo nicht vor; ob er auf dem Pi läuft
und selbst lange stoppt, zeigt nur das Journal. Journald schreibt höchstens alle 30 s auf die SD (`journald-tobibox.conf`, `SyncIntervalSec=30s`):
**die letzten Sekunden vor dem Ausgehen fehlen im Journal wahrscheinlich.**

## 3. Wo es lang dauern kann (Worst Case je Stelle)

Zeitgrenzen im Dienst (alle `_warte`, `ENDE_WARTEN_S = 5`, `app.py:92`, `app.py:1599`):

| Stelle | Pfad:Zeile | Worst Case |
|---|---|---|
| Ausblenden vor dem Herunterfahren | `idle.py:105` | 2 s |
| Ton `akku_leer` abwarten | `app.py:105`, `app.py:1139` | 5 s |
| `sudo -n systemctl poweroff` | `power.py:41`, `power.py:218` | 60 s (normal unter 2 s) |
| `beende`: Leser, Sim, Ereignisse, Befehle, Ereignisse nach, Befehle nach, Outbox (7 Schritte) | `app.py:1655` bis `app.py:1670` | 7 × 5 = **35 s** |
| `gehoert.dienst_ende`, **synchron auf der Ereignisschleife, ohne Zeitgrenze** (`fsync`) | `app.py:1669`, `gehoert_puffer.py:88` | unbegrenzt (SD-Stau) |
| `_raeume_auf`: Sync beenden | `app.py:1613`, `ABBRUCH_SYNC_WARTEN_S = 15`, `app.py:93` | 15 s |
| `_raeume_auf`: pausiere_hart, player, töne, sim, leser, outbox, gehoert, ha (8 Schritte) | `app.py:1614` bis `app.py:1634` | 8 × 5 = **40 s** |
| rsync nach SIGTERM, dann SIGKILL | `sync.py:109`, `sync.py:1887` | 10 s (läuft innerhalb der 15 s oben) |
| Einlesen von MPD nach Abbruch | `sync.py:108`, `sync.py:686` | 5 s (innerhalb der 15 s oben) |
| MQTT: `offline` senden, dann `klient.stoppen` im Thread (`join(5)`) | `ha.py:73`, `ha.py:472`, `ha.py:340` | 2 s + 5 s (innerhalb der 5 s von `_warte`) |
| Threads, die `wait_for` nicht abbrechen kann (`to_thread`), vor dem Prozessende | `app.py:1738` (`asyncio.run`) | **unbegrenzt**, bis systemd nach 90 s SIGKILL schickt |

Die Zeitgrenzen im Dienst addieren sich auf **35 + 15 + 40 = 90 s**, genau die Vorgabe von systemd, ohne Reserve. Kommen zwei, drei Schritte an ihre
Grenze, läuft der Dienst in SIGKILL. Das passiert nur im Stau, aber ein Stau ist genau die Lage mit laufendem rsync.

### Die Übeltäter bei einem laufenden Sync mit Kopien

- **Löschen der Originale.** `sync.py:1057` ruft `await asyncio.to_thread(self._entferne, u)`. `_entferne` (`sync.py:1071`) benennt um und löscht dann mit
  `shutil.rmtree` (`sync.py:256`). Bei einer sehr langen Einzeldatei (viele hundert MB bis GB) auf einer SD mit voll beschäftigtem Schreibpuffer
  sind das Sekunden bis zig Sekunden. Der Thread ist nicht abbrechbar (`_pruefe_abbruch_aufraeumen` wirkt nur **zwischen** den Ordnern, `sync.py:705`).
  Bricht `_raeume_auf` ab, läuft der Thread weiter, und `asyncio.run` wartet unter 3.11 auf ihn.
- **`fsync` im Stau.** Auf einem ext4-Dateisystem mit viel frisch von rsync geschriebenem Inhalt zwingt jedes `fsync` (data=ordered) auch fremde
  Daten mit auf die Platte. Das betrifft `gehoert.dienst_ende` (synchron auf der Schleife, `app.py:1669`), `sp.speichern` nach jedem Löschen
  (`sync.py:1065`), `_teilfolgen_pflegen` (`sync.py:1681`, mehrfach je Ziel-Schritt, `sync.py:1567`), den Zeiger (`app.py:1087`) und die Outbox.
  Auf einer SD mit 5 bis 10 MB/s hinterherzuhinken heißt: eine einzelne Schreibung braucht 10 s und mehr.
- **Das Aushängen von `/` und der letzte `sync`.** Hat rsync hunderte MB in `.box/` und `--temp-dir` geschrieben und Linux hängt noch dahinter,
  ist das Leeren der Puffer beim Herunterfahren die Wartezeit, und sie sieht von außen wie „Pi hängt“ aus (grüne LED flackert, Ring aus). Das sieht man im Dienst-Journal
  nicht, nur in den systemd-Zeilen am Ende (`Unmounting`, `Syncing filesystems`).
- **Hauptknopf bricht den Sync nicht ab.** Nur der Akku-Tiefstand schickt `SyncAbbrechen` (`idle.py:496`). Beim Hauptknopf und beim Leerlauf läuft der Lauf durch das Ausblenden, den Ton und `systemctl poweroff` hindurch bis zum SIGTERM weiter, also auch eine laufende Löschphase.
  Das ist der Grund, warum der Löschvorgang überhaupt mitten ins Herunterfahren fällt.

## 4. Kandidaten nach Wahrscheinlichkeit

1. **Nicht abbrechbarer Thread beim Prozessende** (`rmtree` eines Originals, `fsync`, `teilfolgen`) hält `asyncio.run` auf (Python 3.11, `shutdown_default_executor` ohne Frist). Dauer: bis der Thread fertig ist, höchstens 90 s, dann SIGKILL.
   Das passt zu „dauerte ewig, ging dann doch aus“.
2. **SD-Stau durch rsync und Löschen**: `fsync` auf der Schleife (`gehoert.dienst_ende`) oder die Frist-Summe der `_warte`-Schritte (bis 90 s) geht aus. Auch ohne Fehler im Dienst.
3. **Schreibpuffer beim Aushängen** (nach dem Ende von `tobiboxd`, Wartezeit ohne Spur im Dienst-Journal).
4. **MPD-Stopp**: MPD kann bei einem laufenden `update` und viel Last nach SIGTERM etwas brauchen. Niedrig; das Standard-Timeout ist ebenfalls 90 s.
5. **`sudo -n systemctl poweroff`** langsam (bis 60 s `ABSCHALT_FRIST_S`), wenn die SD so beschäftigt ist, dass `sudo` und PAM nicht vorankommen. Niedrig.
6. **`pisugar-poweroff`** (3 s Countdown, bis zu 100 Versuche) oder ein anderer Dienst (`tailscaled`, `NetworkManager`, `pisugar-server`), der mit seinen 90 s ausläuft. Nur das Journal klärt das.
7. Ton und Ausblenden: höchstens 7 s, keine Erklärung für „ewig“.

## 5. Echte Fehler und Lücken (nicht behoben)

- **F1: Ein Herunterfahren bricht einen laufenden Sync nicht ab.** `idle.py:459` bis `idle.py:465` (Hauptknopf) und `idle.py:400` (Leerlauf) geben nie
  `SyncAbbrechen` aus, nur der Akku-Tiefstand (`idle.py:496`). Dadurch läuft rsync und die Löschphase bis zum SIGTERM durch. Vorschlag für ein Design-Update:
  beim Beschluss zum Herunterfahren dieselbe Abbruchlinie wie beim Tiefstand (`SyncAbbrechen("herunterfahren")`) und die Löschphase nach jedem Original prüfen.
- **F2: Kein Schutz vor dem Warten auf Threads beim Ende.** Unter Python 3.11 hängt das Prozessende an `to_thread`-Threads (`sync.py:1057` und andere,
  `app.py:1738`). Weder `_entferne` noch die `fsync`-Schreiber haben eine Abbruchmarke. Eine Lösung wäre ein harter `os._exit` nach `beende` oder ein eigener Executor
  mit `shutdown(wait=False)`; das ist ein Design-Entscheid.
- **F3: Zeitgrenzen addieren sich auf 90 s** (35 + 15 + 40, siehe Abschnitt 3) bei `TimeoutStopSec=90`. Es gibt keinen Puffer. B14 wollte genau das Gegenteil
  (Zeit zum Speichern geben), wirkt im Stau aber wie ein verstecktes SIGKILL kurz vor dem Ende. Empfohlen: Gesamtgrenze kleiner als 90 s (etwa 45 s) in `beende`/`_raeume_auf`.
- **F4: B6 hat Lücken.** `_herunterfahren_laeuft()` (`app.py:722`) schützt nur die Wege über `auswahl`/`ziele`/`Takt`.
  - `_sync_starten` und `_lauf_starten` (`app.py:1148`, `app.py:1165`) prüfen es nicht. Ein `SyncStarten`, das **vor** dem Beschluss in `self.befehle` stand, läuft danach noch an.
  - `_start_sync_nach_netz` (`app.py:1148`) wartet bis zu 30 s (`NETZ_KLASSE_WARTEN_S`, `app.py:98`) und startet dann ohne erneute Prüfung. Das trifft vor allem den Start-Sync am Lader kurz nach dem Einschalten.
  - Während der 2 s Ausblenden (`idle.py:353`) ist `modus` noch nicht `herunterfahren`; `Takt` (`app.py:1038`) oder `AuswahlNeu` können in dem Fenster noch starten.
  - Kommt `HerunterfahrenFehlgeschlagen` (zum Beispiel nach der 60-s-Frist von `systemctl poweroff`, während das Herunterfahren schon läuft), wechselt `idle` zurück in `aktiv` (`idle.py:590`) und ein Takt-Sync kann **während des Herunterfahrens** neu starten.
- **F5: `gehoert.dienst_ende` blockiert die Ereignisschleife mit `fsync` und hat keine Zeitgrenze** (`app.py:1669`). Im Stau steht dann die ganze Beendigung still,
  weil auch die `wait_for`-Frist in dieser Zeit nicht ablaufen kann.
- **F6 (klein): Docstring ohne Gegenstück.** `beende` nennt `ExecStopPost` mit Pause (`app.py:1647`), die Einheit hat keinen.

## 6. Journal morgen: was zu suchen ist

Befehle, nach dem Start des Pi:

```
journalctl -b -1 -u tobiboxd -o short-precise --no-pager | tail -120
journalctl -b -1 -o short-precise --no-pager | tail -100
journalctl -b -1 -o short-precise --no-pager | grep -E 'Stopping|Stopped|Unmounting|Unmounted|Reached target|Shutting down|Syncing|SIGKILL|timed out|Killing|pisugar|poweroff'
```

Wenn die letzten Zeilen fehlen (Journald schreibt alle 30 s), ist das selbst ein Hinweis auf ein spätes Ende; die `short-precise`-Zeitstempel dann mit dem Ende vergleichen.
Zusätzlich die Dienst-Protokolldatei ansehen, wenn `[protokoll] datei` gesetzt ist (`config.py`; dort steht das Ereignisprotokoll mit denselben Namen).

Zeiten, in dieser Reihenfolge, als `T0` bis `T9` notieren:

| Nr. | Zeile (Suchtext) | Bedeutung |
|---|---|---|
| T0 | `herunterfahren` `angefordert` (Quelle `idle`, Grund `hauptknopf`) | Beschluss; ab jetzt darf kein neuer Sync starten (B6) |
| T1 | `herunterfahren` `ausblenden_beginnt` (nur bei laufender Wiedergabe) | 2 s davor |
| T2 | `herunterfahren` `ton_wartet_nicht` | der Ton hat die 5 s ausgereizt |
| T3 | `power` `herunterfahren` `ausgefuehrt` | `systemctl poweroff` gestartet; Ausfall: `herunterfahren` `fehler` oder `fehlgeschlagen` (dann F4) |
| T4 | `Stopping tobiboxd.service` und `Stopping Tobi Box` (systemd) | systemd hat SIGTERM geschickt; T4 minus T3 sollte unter 2 s liegen |
| T5 | `sync` `abgebrochen` mit `grund: dienst_beendet`; `sync` `sync` `fehler`; `aufraeumen` `geloescht` **nach T0** | ein Lauf war noch aktiv; wenn `geloescht` nach T0 steht, ist F1 bestätigt |
| T6 | `beende` `zeitueberschreitung` mit `schritt` (`sync`, `ereignisse`, `befehle`, `outbox`, `gehoert`, `ha` …) | welcher Schritt die 5 s oder 15 s ausgereizt hat |
| T7 | `ende` `ok` (Quelle `app`) | `beende` ist durch; T7 minus T4 = Zeit im Dienst selbst |
| T8 | `tobiboxd.service: Deactivated successfully` oder `State 'stop-sigterm' timed out. Killing` / `Failed with result 'timeout'` / `Main process exited, code=killed, status=9/KILL` | **das entscheidet**: wurde das Ende im Dienst nach 90 s abgeschnitten? |
| T9 | `Stopped mpd.service`, `Unmounting /`, `Reached target Power-Off`, `pisugar-poweroff` | was nach dem Dienst noch Zeit gebraucht hat |

Auswertung:

- **T8 zeigt `timed out` oder `KILL`, T7 fehlt:** F2 oder F3 (Thread hielt das Prozessende, oder die Summe der Fristen). Dann in T5 nachsehen, welche Arbeit noch lief
  (`aufraeumen`, `teilfolgen`, `speichern_fehler`) und ob nach T4 noch Zeilen von `sync` stehen. Es ist wahrscheinlich Kandidat 1 oder 2.
- **T7 liegt kurz nach T4, danach lange Lücke bis `Reached target Power-Off`:** Kandidat 3 oder 4 (Aushängen, MPD, `tailscaled`); die systemd-Zeilen zeigen den Dienst, der ausläuft.
- **T3 liegt lange nach T0 (mehr als 8 s):** `sudo`/Ton-Wartezeit, Kandidat 5.
- **Zwischen T4 und T7 mehr als 20 s ohne Zeile:** fsync-Stau auf der Ereignisschleife (F5), besonders wenn `gehoert` zuletzt zu sehen ist.
- **Nach T0 noch `sync` `gestartet`:** F4 bestätigt (die Zeile `start_sync angefordert` und `sync gestartet` mit Zeit nach T0 benennen, wer ihn ausgelöst hat: `grund` ist `takt`, `auswahl_neu`, `start_lader`, `ziel_fehlt`, `ha`).
- **`herunterfahren fehlgeschlagen` oder `herunterfahren simulation_zurueck`:** das Herunterfahren wurde zurückgenommen (F4, letzter Punkt).
- **Neustart-Spuren:** beim nächsten Start Reste `.loeschen-*` im Medienordner oder eine halbe `.box/`-Folge und ein unsauberer Zustand der Auswahl (`var/auswahl*`) deuten auf ein hartes SIGKILL mitten im Löschen. Der Start räumt `LOESCHEN_PRAEFIX`-Reste auf (`sync.py:942`); die Zeile `aufraeumen` beim ersten Lauf zeigt es.

Zusätzlich bei Tobias erfragen: Hat die Box nach dem Knopfdruck noch Ton gemacht, wann ging der Ring aus, wie lange blinkte die grüne LED am Pi und wann ging der PiSugar aus?
Das ordnet die Wartezeit (Dienst, Aushängen oder `pisugar-poweroff`) ohne Journal ein.

## Nachtrag S3-B4 (08.12.): neuer Schritt `zeiger`

Seit S3-B4 schreibt ein eigener Schreiber `resume.json`; der Ausführer wartet nicht mehr darauf. Dafür gibt es zwei Stellen, an denen das Beenden auf ihn wartet:

- **`beende` (Dienstende):** neuer Schritt `zeiger` nach `befehle_nach`, Frist `ZEIGER_ENDE_WARTEN_S` = 10 s (so viel, wie vorher `befehle` und `befehle_nach` zusammen auf das Schreiben warten durften). Der Schritt ist nicht `fest`: `_warte` kappt ihn auf den Rest von `ENDE_GESAMT_S` (16 s), mindestens 0,2 s. Er zählt zu den bis zu 20 Mindestschritten, die Rechnung in `test_f3_zahlen_passen_zusammen` (etwa 30 s, `TimeoutStopSec` 45 s) bleibt unverändert gültig.
- **`Herunterfahren`:** Das Leeren läuft parallel zum Warten auf `akku_leer` (5 s), Frist `ZEIGER_VOR_HERUNTERFAHREN_S` = 8 s. Es liegt vor dem `poweroff`, nicht im Stopp-Auftrag von systemd, und verbraucht deshalb nichts vom `TimeoutStopSec`. Schlimmster Fall bis `poweroff`: 8 s.
- Bei Zeitüberschreitung steht `beende zeiger_offen` mit der Zahl noch offener Zeiger im Journal. In dem Fall fehlt der letzte Hörstand; `resume.json` bleibt als alter, ganzer Stand erhalten (atomares Schreiben).

## Nachtrag 08.12.: Befund S3-B5 und Lösung

`pisugar-poweroff.service` (Hersteller, `DefaultDependencies=no`, `WantedBy=shutdown.target`) startet gleich zu Beginn des Herunterfahrens, parallel zum Stoppen der Dienste. Ohne Netzteil kappt der PiSugar den Strom vor dem Ende von `tobiboxd` und vor dem Aushängen der SD-Karte; am Netzteil dauert es etwa 2 min (Einzelheiten: `abnahme_s3.md`, S3-B5).

Lösung (Entscheidung Tobias 08.12., Variante B): Die Hersteller-Einheit wird deaktiviert. Der systemd-shutdown-Hook `deploy/pi/system-shutdown/tobibox-pisugar-aus` (nach `/usr/lib/systemd/system-shutdown/`) läuft als Allerletztes, wenn alle Dienste gestoppt und die Dateisysteme nur noch lesbar sind. Er liest `OPTS` aus `/etc/default/pisugar-poweroff` (Zeile als Text, nicht per `source`), entfernt `--countdown`/`-c` und ruft `/usr/bin/pisugar-poweroff` mit `--countdown 0` auf. Er wirkt bei `poweroff` und `halt` (wie die Hersteller-Einheit), nicht bei `reboot`/`kexec`. Messung an Box 1 offen.
