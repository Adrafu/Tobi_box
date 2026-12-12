# PiSugar: Anbindung und nächtlicher Wecker (nur Beschreibung)

Stand: 10.11. (AP 4.3; nachgezogen mit Ein/Aus, Schritt 1, AP E1-8). Dieses Dokument beschreibt, wie die Box mit dem PiSugar
spricht und wie sie nachts am Lader zum Sync geweckt werden könnte. Es ist
**keine Anleitung zum Einrichten**. Der Wecker wird erst gebaut, wenn Tobias
es entscheidet (Abschnitt 5). Gebaut ist der Wecker nicht, es gibt dafür
keinen Code.

Quellen sind die README des Projekts `PiSugar/pisugar-power-manager-rs` und die
PiSugar-Wiki (Stand der Recherche 09.11.). Was dort **nicht** steht, ist unten
als „am Gerät prüfen“ markiert.

**Nachtrag Ein/Aus, Schritt 1 (10.11.):** Der nächtliche Wecker des PiSugar für den Sync **wird nicht gebraucht**. Am Sockel (Strom am Eingang) ist die Box ohnehin
immer bereit und schaltet nie von selbst ab (CUJ 23); ohne Strom fährt sie nach 10 min Pause herunter (CUJ 16, 24). Den nächsten Sync-Anstoß geben der Takt (`[sync] intervall_s`),
das Andocken (Sync-Check, CUJ 25) und HA. Die Abschnitte 4 bis 6 bleiben als Beschreibung der Möglichkeit stehen; die Wiederholung des Start-Syncs, von der sie reden, ist **entfallen**.
„Lader“ heißt jetzt **Strom am Eingang aus jeder Quelle**. Zwei Quellen liefern ihn: `pisugar-server` (`get battery_power_plugged`, Abschnitt 2) und der Leser (Zeile `LADER`,
`docs/protocol/reader-v1.md`); bei Widerspruch gilt der Leser, solange seine Verbindung steht. Hängt `pisugar-server`, liefert der Leser den Wert allein; ohne Leser (Firmware 1.x) gilt
nur `pisugar-server`. Meldet keine Quelle einen Wert, gilt der Strom nach 60 s als „kein Strom“. „Einschalten bei Strom“ des PiSugar entscheidet bis Schritt 2, ob die Box am Sockel nach
`Hauptknopf` lang wieder startet (Messung M9 im Entwurf `docs/egm/ein-aus/design_draft.md`, 10.3). Das Hauptknopf-Verhalten und die Frist haben **keinen** neuen Befehl an den PiSugar zur Folge
(`set_anti_mistouch` ist nicht nötig).

**Nachtrag HW5 (10.12.):** Überholt durch die Hardware-Prüfung (`docs/egm/hardware-pruefung/resolve.md`, HW5): Der Dienst prüft bei jedem Start Anti-Mistouch (soll: aus) und „Einschalten bei Strom“ (`auto_power_on`, soll: an, `[strom] auto_power_on`) und setzt sie bei Abweichung (`get anti_mistouch`, `set_anti_mistouch false`, `get auto_power_on`, `set_auto_power_on true`). `button_enable` gehört **nicht** dazu (CR-R2): Es schaltet nur die benutzerdefinierte Shell-Zeile der Taste (leer); die Tastenereignisse `single`/`double`/`long` kommen immer. **Grenze des Gegenlesens (CR-R3):** `get` liest die Konfigurationsdatei des `pisugar-server`, nicht den Chip, und `set` speichert dort zuerst. Antwortet der Server beim Setzen mit `I2C not connected`, ist der Wert gespeichert, der Chip aber nicht erreicht: Das zählt als nicht erledigt und wird beim nächsten Versuch erneut gesetzt, auch wenn das Gegenlesen passt. HW5 sichert damit vor allem die Konfigurationsdatei des Servers ab (fehlt sie, etwa nach neuer SD-Karte, gelten wieder die Werkswerte). Fehler stehen nur im Journal (`einstellung`). Schalter `[strom] pisugar_einstellungen = false` rührt nichts an. **Am Pi zu prüfen:** Befehlsnamen und Antwortformate, z. B. `echo "get auto_power_on" | nc -q 0 127.0.0.1 8423`; danach `journalctl -u tobiboxd | grep einstellung`.

## 1. Wie die Box mit dem PiSugar spricht

Auf dem Pi läuft der Dienst `pisugar-server`. Das Modul `power.py` fragt ihn
über TCP auf `127.0.0.1:8423` (Einstellungen `[strom] pisugar_host` und
`pisugar_port`). Jede Frage ist eine Textzeile, die Antwort ist eine Zeile der
Form `name: wert`. Beispiel von Hand:

```
echo "get battery" | nc -q 0 127.0.0.1 8423
```

Der Server kennt vier Wege: TCP (8423), Unix-Socket
(`/tmp/pisugar-server.sock`), WebSocket (8422) und HTTP (8421). Nur HTTP
verlangt eine Anmeldung (Standard `admin`/`admin` in
`/etc/pisugar-server/config.json`); TCP und Socket nicht. Die vollständige
Befehlsliste liefert der Server selbst auf die Anfrage `help xx`.

## 2. Die Befehle, die `power.py` benutzt

| Befehl in `power.py` | Bestätigt? | Antwort laut Quelle | Anmerkung |
|---|---|---|---|
| `get battery` | ja | `battery: <Zahl>` (Prozent, Kommazahl) | Passt zu `parse_antwort`. |
| `get battery_power_plugged` | ja, nur neue Modelle | `battery_power_plugged: true\|false` | Der PiSugar 3 gehört zu den neuen Modellen. Genau das Richtige für „Netzteil steckt“. |
| `get battery_charging` | ja | `battery_charging: true\|false` | Für neue Modelle ausdrücklich nicht empfohlen (nimm `battery_power_plugged`). Der Rückfall in `power.py` ist harmlos. |
| `get rtc_time` | ja | `rtc_time: <ISO-8601-Zeit>` | Mit Zeitzone. Passt zu `parse_rtc`. |
| `rtc_rtc2pi` | ja | in der Quelle keine Antwort angegeben | Setzt die Systemuhr aus der RTC. Siehe Abschnitt 3. |

Weitere Befehle, die für den Wecker wichtig wären:

| Befehl | Wirkung |
|---|---|
| `rtc_pi2rtc` | Systemzeit in die RTC schreiben. |
| `rtc_alarm_set <ISO-Zeit> <repeat>` | Weckzeit setzen. Beispiel der Quelle: `rtc_alarm_set 2020-06-26T16:09:34+08:00 127`. |
| `rtc_alarm_disable` | Wecker ausschalten. |
| `get rtc_alarm_enabled` | `rtc_alarm_enabled: true\|false` |
| `get rtc_alarm_time` | `rtc_alarm_time: <ISO-Zeit>` |
| `set_button_enable <single\|double\|long> <0\|1>` | Schaltet nur die Shell-Zeile der Taste (leer). Die Box braucht es nicht (CR-R2). |
| `get safe_shutdown_level` / `get safe_shutdown_delay` | Akkustand und Wartezeit für das sichere Herunterfahren des PiSugar. |

## 3. Befunde zu `power.py`

Die vier Befehle aus dem Gedächtnis sind **richtig geschrieben** und kommen in
der Quelle vor. Abweichungen gibt es nicht bei den Namen. Offen sind zwei
Punkte, beide nur am Gerät zu klären:

1. **Antwort auf `rtc_rtc2pi`.** Die Quelle gibt keine Antwortzeile an.
   `PiSugarStrom._frage` erwartet genau eine Zeile und wirft einen Fehler
   (`PiSugarFehler`), wenn der Server die Verbindung ohne Antwort schließt.
   Der Fehler fängt `Power.start` ab und schreibt nur eine Warnung ins
   Protokoll. Dann bleibt aber die Systemuhr unverändert, obwohl der Befehl
   vielleicht gewirkt hat. Am Pi prüfen: `echo "rtc_rtc2pi" | nc -q 1 127.0.0.1 8423`.
2. **Antwortname bei `get battery_power_plugged`.** Die Quelle nennt den Namen
   in der Antwort gleich dem Namen im Befehl. `parse_antwort` prüft genau das.
   Antwortet die installierte Version anders, wirft `lader()` einen Fehler
   und `Power.pruefe` meldet keinen Lader. Der Sync im Hotspot (Lader oder
   Akku über 50 %) und die Lader-Regel der Abschaltung fallen dann auf
   „unbekannt“ zurück, also auf die vorsichtige Seite.

Ein Sicherheitshinweis: Der Server hört nach der Quelle auf `0.0.0.0:8423`,
also auf allen Netzen. Auf der Box sollte er nur auf `127.0.0.1` hören. Das
steht in `/etc/pisugar-server/config.json` (Schlüssel für die Adresse am Gerät
nachsehen). Die Box selbst ist über Tailscale im Netz, eine offene
Strom-Schnittstelle gehört nicht dazu.

Die Tasten (Einfach, Doppel, Lang) führt der PiSugar als Shell-Befehle aus,
siehe `docs/plan/stueckliste-und-psp.md`, Punkt 4. Sie laufen nicht über
diese TCP-Befehle.

## 3a. Hauptknopf: Wie kommt die Taste zur Box? (Review B2, 09.11., **am Pi prüfen**)

**Befund am Pi (01.12., Pi 3 A+ mit PiSugar 3 Plus, `pisugar-server` 2.4.x, Modell „PiSugar 3“):**

- Der PiSugar 3 Plus hat **zwei Taster**: **Power** und **BTN**.
- **BTN** meldet `single`, `double` und `long` als eigene Zeile an **jeden offenen TCP-Client** auf 8423 (`nc -d 127.0.0.1 8423`).
  Es gibt keinen Abfrage-Befehl; man muss verbunden bleiben und zuhören. Ein langer Druck meldet nur `long`, kein zusätzliches
  `single`. Das gilt auch mit `button_enable … false` (das schaltet nur die Shell-Befehle `button_shell` ab, die leer sind).
  Damit war der frühere Platzhalter `taste_befehl = "get button_event"` falsch: Die Box muss den Strom **abonnieren**, nicht abfragen (umgesetzt, siehe unten).
- **Power** meldet über TCP **nichts**. Kurz: Akkustand-LEDs. Kurz und dann lang: einschalten. Lang: **hart aus** (Vorgabe
  `soft_poweroff: false`).
- **Soft-Poweroff** (`set_soft_poweroff true`, `set_soft_poweroff_shell <befehl>`): Lang auf Power schaltet **nicht** ab, der
  Server führt den Befehl als root aus, und zwar **etwa zweimal pro Sekunde ohne Ende**, bis der Pi aus ist oder Soft-Poweroff
  wieder abgeschaltet wird (gemessen: 36 Aufrufe in 20 s, mehr als eine Minute lang). Über TCP kommt dabei keine Meldung.
  Ein Befehl dort muss also mehrfaches Aufrufen vertragen (einmal auslösen, dann nichts mehr). Nach dem Test wieder `false`.
- Weitere Vorgaben ab Werk: `auto_power_on: false`, `safe_shutdown_level: 0`, `safe_shutdown_delay: 0`.
- BTN schaltet einen ausgeschalteten PiSugar **nicht** ein (geprüft nach `sudo poweroff` und Power lang).
- **Entscheidung Tobias (01.12.), Weg B:** Der Arcade-Hauptknopf liegt parallel zu **BTN**. Kurz und lang kommen als `single` und
  `long` über den TCP-Strom. Der ESP32 liest dieselbe BTN-Leitung als Weckquelle und drückt im Zustand Aus den Power-Taster.
  Soft-Poweroff bleibt aus. Offen: Spannung der BTN-Leitung messen (Breadboard). Die Box-Software abonniert den Strom (`[strom] taste_pisugar`).

Das Modul `power.py` hat eine Methode `taste(art)`, die ein `Hauptknopf`-Ereignis (kurz oder lang) in den Kern gibt. Die Recherche
vom 09.11. (README `PiSugar/pisugar-power-manager-rs`) fand keinen Befehl für Tastenereignisse; der Befund am Pi (oben) zeigt den
richtigen Weg: den Strom abonnieren.

Die Box macht das so (Weg B), eingeschaltet mit `[strom] taste_pisugar` (Vorgabe: an bei `quelle = "pisugar"`, sonst aus):

```toml
[strom]
quelle = "pisugar"
# taste_pisugar = true     # Vorgabe bei quelle = "pisugar"; false schaltet den Tastenstrom ab
```

`power.taste_lauf` hält eine **eigene, dauerhaft offene** Verbindung zum `pisugar-server` (`pisugar_host`/`pisugar_port`, dieselben
wie für die Abfragen) und liest Zeile um Zeile: `single` ist Hauptknopf kurz (Pause/Weiter), `long` ist Hauptknopf lang
(Herunterfahren). `double` und alles andere haben keine Bedeutung (nur eine DEBUG-Zeile im Protokoll). Leerzeichen und
Groß-/Kleinschreibung zählen nicht. Bricht die Verbindung ab oder ist der Server nicht erreichbar, verbindet die Box neu, mit
Wartezeiten von 1 s bis höchstens 30 s. Das Protokoll bekommt je Ausfall eine Warnung (`taste`/`verbindung_verloren`) und bei der
Wiederverbindung eine INFO-Zeile (`wieder_verbunden`).

Die alten Schlüssel `taste_befehl` und `taste_intervall_s` (Abfrage) sind **veraltet**: Sie werden beim Laden der Konfiguration
angenommen, aber ignoriert, mit einer Warnung (`veraltete_schluessel`).

Prüfen am Pi: Protokoll der Box mitlesen, dann BTN (oder den Arcade-Knopf) kurz und lang drücken; die Box muss pausieren
beziehungsweise herunterfahren. Mit `nc -d 127.0.0.1 8423` sieht man dieselben Zeilen.

Ein zweiter, davon unabhängiger Weg: **Knopf am GPIO.** Hängt der Arcade-Knopf zusätzlich an einem GPIO, steht `[tasten] pin_haupt`
(dann kommt der Hauptknopf über `controls`).

Fehlen `taste_pisugar` (aus) **und** `pin_haupt` bei `[tasten] quelle = "gpio"`, schreibt der Dienst beim Start die Warnung
`hauptknopf`/`ohne_quelle` ins Protokoll: Dann gehen Pause, Weiter und Abschalten per Hauptknopf nicht.

## 4. Der Wecker: Idee und Ablauf

**Wecker und „Einschalten bei Strom“ schließen sich aus (CR-R4):** Mit `auto_power_on = true` (Vorgabe seit HW5) lehnt der `pisugar-server` jedes `rtc_alarm_set` ab („auto_power_on is in conflict with alarm function“). Wer den Wecker baut, muss `[strom] auto_power_on = false` setzen.

Ziel (CUJ 16, „Später kann der PiSugar-Wecker die Box am Lader nachts zum Sync
wecken“): Die Box ist nachts ausgeschaltet, am Lader. Der PiSugar schaltet sie
zu einer festen Uhrzeit ein, die Box synchronisiert und fährt wieder herunter.

Der Ablauf mit den Teilen, die es schon gibt:

1. Die Box fährt herunter (Leerlauf nach 10 min ohne Strom, seit Ein/Aus Schritt 1; oder Hauptknopf lang). *Am Lader/Sockel gibt es keinen Leerlauf mehr.*
2. Der PiSugar schaltet die Box zur Weckzeit ein (RTC-Alarm).
3. Beim Start liest `power.py` die RTC und setzt die Systemuhr (`rtc_rtc2pi`), außer die NTP-Marke von `timesyncd` besteht schon (Dienst-Neustart).
   Die Zeit gilt dann als vertrauenswürdig, wenn die RTC plausibel ist.
   **Früher (B-239, U4-B8, `SYSTEM_REV` 6):** Die Einheit `tobibox-rtc.service` (Oneshot, nach `pisugar-server`, vor `tobibox-update-waechter` und `tobiboxd`) ruft
   `tobibox rtc-stellen` auf und löst `rtc_rtc2pi` schon beim Start aus. Sonst setzen zuerst `fake-hwclock` und `systemd-timesyncd` den gespeicherten Stand,
   und die Journal-Zeiten der ersten etwa 30 s stehen nach hartem Neustart bis zu 60 s zu früh. Regeln wie in `Power.start`: nur ohne NTP-Marke, nur bei
   plausibler RTC (ab 2026-01-01), höchstens etwa 3 s Warten auf den Server; der Befehl endet immer mit 0, das Ergebnis steht im Journal
   (`journalctl -u tobibox-rtc`: `gestellt`, `ntp_schon_da`, `rtc_unbrauchbar`, `server_fehlt`, `stellen_fehlgeschlagen`). `Power.start` stellt danach
   noch einmal (gleiche RTC) oder lässt es wegen der NTP-Marke. Die Einheit hängt nicht an `tobibox-fruehton` (Ordnungs-Zyklus über `sysinit.target`).
   Am Pi zu prüfen: Journal nach hartem Neustart, Startzeit bis „bereit“ (die Einheit wartet auf `pisugar-server`).
4. Der Kern bekommt `Bereit` und den Lader-Zustand. `idle.py` stößt am Lader
   genau einmal den Sync an (`SyncStarten("start_lader")`). Ob er läuft,
   entscheidet `sync` nach der Netz-Regel.
5. Während der Sync läuft, schaltet `idle.py` nie ab. Sobald er fertig ist
   und kein Tobie liegt, fährt die Box sofort herunter. Gab es keinen Sync zu
   tun, gilt die Leerlauf-Regel (10 min, aber nur ohne Strom; am Strom bleibt die Box bereit).

Damit braucht die Box für den Wecker **keine neue Logik im Kern**. Es fehlt nur
das Setzen der Weckzeit.

### Was dazukommen müsste (nicht gebaut)

- **Weckzeit setzen:** Einmal am Gerät, oder bei jedem Start, ein Aufruf
  `rtc_alarm_set <Zeit mit Zeitzone> 127`. Der Wert `127` heißt laut Quelle
  „jeden Wochentag“ (`1111111`). Wie die Bits den Wochentagen zugeordnet sind,
  steht nicht in der Quelle. Für „jede Nacht“ reicht `127`.
- **Wo:** Am einfachsten ein kleiner Eintrag beim Herunterfahren, der die
  Weckzeit setzt (`abschalt_kommando` in `[strom]`), oder ein eigener
  Dienst-Schritt. Eine Entscheidung dafür gibt es noch nicht.
- **Uhr:** Die RTC muss stimmen. Dafür gibt es `rtc_pi2rtc`, solange die Box
  mit NTP-Zeit läuft. **Das macht die Box jetzt selbst (B-217):** Sobald die
  Systemzeit über NTP sicher ist (`zeit_ok`, Quelle `ntp`), liest sie `get rtc_time`
  und stellt die RTC mit `rtc_pi2rtc`, wenn sie um mehr als 5 s abweicht oder
  unbrauchbar ist. Höchstens einmal je Start des Dienstes; im Journal steht
  `power rtc gestellt` (mit alter RTC-Zeit und Abweichung), bei einem Fehler eine
  WARNUNG `rtc stellen_fehler`. Notbremse: `[strom] rtc_stellen = false`.
  Ein Lesefehler der RTC (Server startet noch) wird in den nächsten Durchgängen
  wiederholt, höchstens 3-mal; die Prüfung läuft nach der Messung von Akku und
  Lader (R11-3, R11-5). Beim Neustart des Dienstes auf einem Pi mit laufendem
  NTP setzt der Start die Systemuhr **nicht** aus der RTC (R11-1); sonst
  vergliche die Prüfung die RTC mit einer Uhr, die eben aus ihr kam.
  Am Pi bestätigt (11.12.): `rtc_pi2rtc` antwortet genau `rtc_pi2rtc: done` (R11-4).
  Am Pi zu prüfen: `journalctl -u tobiboxd | grep "power rtc"`.

### Am Gerät zu prüfen, bevor man sich darauf verlässt

- Schaltet der PiSugar 3 Plus die Box nach einem sauberen Herunterfahren
  durch den RTC-Alarm wieder ein? Die Wiki führt „Timing boot“ für die
  PiSugar-3-Reihe als unterstützt. Der genaue Ablauf (wie lange der PiSugar
  nach dem Herunterfahren die Spannung hält, was mit `auto_power_on` ist)
  steht nicht in der Quelle.
- Bleibt der Alarm nach dem Wecken gesetzt (wiederholend), oder muss er jedes
  Mal neu gesetzt werden?
- Wie viel Akku kostet das? Am Lader ist das egal, ohne Lader sollte die Box
  nicht wecken. Der Wecker ist nur für „am Lader“ gedacht.
- Reicht die Zeit zwischen Wecken und dem ersten Sync (WLAN, Tailscale)? Die
  Netz-Klasse kann beim Start noch `offline` sein; dann meldet `sync`
  `SyncAbgebrochen("netz_weg")`, und die Box fährt herunter, ohne es später
  noch einmal zu versuchen. Das ist eine Lücke im Entwurf (Abschnitt 6).

## 5. Entscheidung für Tobias

Ob der nächtliche Wecker gebaut wird, entscheidet Tobias nach dem Pi-Probelauf
mit dem PiSugar. Bis dahin gilt: Der Sync läuft auf den Takt im Dienst und auf
den HA-Knopf, solange die Box an ist, und beim Start am Lader.

Vor der Entscheidung zu klären:

1. Soll die Box nachts überhaupt am Lader stehen und ausgeschaltet sein? Oder
   steht sie tagsüber im Zimmer und läuft einfach?
2. Welche Uhrzeit? (Das Heim-WLAN und das NAS müssen dann an sein.)
3. Soll die Box nach dem Sync wirklich herunterfahren? Mit dem jetzigen
   `idle.py` tut sie das, sobald kein Tobie liegt.

## 6. Lücken, die beim Schreiben aufgefallen sind

- **Erledigt (Rev. 3.16 und 3.17), seit Ein/Aus Schritt 1 (10.11.) geändert:** Der Start-Sync wartet beim Start auf die erste
  Netz-Klasse (höchstens 30 s). Seine **Wiederholung alle 10 min (höchstens 6-mal) ist entfallen**: Am Sockel ist die Box bereit, den nächsten Anstoß geben der Takt, das Andocken und HA.
  Die folgende Beschreibung ist der Stand vor Rev. 3.16.
- **Kein zweiter Versuch beim Start-Sync.** Kommt `SyncAbgebrochen` mit
  `netz_weg` oder `regel`, wartet die Box nicht auf bessere Netzverhältnisse.
  Beim nächtlichen Wecker würde die Box dann herunterfahren, ohne
  synchronisiert zu haben. Mögliche Lösung (nach Entscheidung): ein paar
  Minuten auf die Netz-Klasse `home` warten, bevor `idle.py` aufgibt.
- **Lader unbekannt beim Start.** Meldet `power.py` den Lader nie (Fehler im
  `pisugar-server`), startet kein Sync beim Start. Das ist die vorsichtige
  Seite.

## Ladeschutz (seit 02.12.)

**Was er tut.** Der PiSugar 3 lädt mit Ladeschutz nur bis etwa 80 %. Gemessen an Box 1: Er hält bei etwa 3,83 V, die Anzeige springt dort zwischen 77 und 85 %. Das schont den Akku. Die Box-Software schaltet den Ladeschutz bei jedem Start ein und prüft ihn alle 2 s (B-216, 11.12.; vorher alle 10 s; `[strom] intervall_s`). Nach einem Neustart des PiSugar ist er sonst aus.

**Bedienen.** In HA auf der Box-Seite unter „Geräte“, Zeile „Ladeschutz“:

- **An**: der Schutz ist dauerhaft an (Vorgabe).
- **24 Stunden aus**: z. B. vor einer Reise voll laden. Danach ist er wieder an.
- **Aus**: der Schutz ist dauerhaft aus.

Alternativ geht es über die Auswahl-Entität „Ladeschutz“ am Gerät der Box.

**Anzeige.** HA zeigt „lädt“ nur, wenn der Akku wirklich steigt. Sonst steht dort „am Strom“. Die ersten 15 min nach dem Anstecken zeigt HA neutral „am Strom“.

**Notregel.** Fällt der Akku am Strom unter 30 %, setzt die Box den Ladeschutz aus und meldet es in HA (oranger Hinweis). Bis 50 % lädt der Akku dann voll durch; danach gilt wieder die Einstellung aus HA. Die Notregel endet auch, wenn der Strom getrennt wird oder der Dienst neu startet.

**Nachsehen am Pi (nur lesen).**

```
echo "get battery_input_protect_enabled" | nc -q 1 127.0.0.1 8423
```

Die Antwort ist `battery_input_protect_enabled: true` (Schutz an) oder `false` (aus). Im Protokoll des Dienstes stehen die Zeilen `power` und `ladeschutz` mit den Ereignissen `gesetzt`, `gescheitert`, `wieder_gut`, `notregel_an` und `notregel_aus`.

**Notbremse.** In `tobibox.toml` unter `[strom]` die Zeile `ladeschutz = false` eintragen, dann den Dienst neu starten. Die Box fasst den Ladeschutz dann nicht mehr an und schaltet ihn auch nicht aus. Soll er aus sein, geht das einmal von Hand:

```
echo "set_battery_input_protect false" | nc -q 1 127.0.0.1 8423
```

Die Notregel gilt dann nicht.

**Hinweis.** Die Ladegrenze des Servers (`set_battery_charging_range`, `auto_charging_range`) wirkt beim PiSugar 3 nicht. Bitte nicht benutzen. `bat_protect` in `/etc/pisugar-server/config.json` bleibt `null`; die Box-Software ist dafür zuständig.
