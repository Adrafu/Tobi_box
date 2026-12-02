# Recherche: Ladegrenze beim PiSugar 3 Plus (pisugar-server 2.4.x)

Stand der Recherche: Quellcode des Repos `PiSugar/pisugar-power-manager-rs` (Branch HEAD, Cargo-Version 2.4.1 in `pisugar-server/Cargo.toml` und `pisugar-core/Cargo.toml`), gelesen per `gh api` am 2026-12-02. Nichts am Repo geändert, nichts auf dem Pi ausgeführt.

## Zusammenfassung

Der Server kennt die Befehle `set_battery_charging_range <min>,<max>` und `get battery_charging_range`, dazu `set_allow_charging` und `get battery_allow_charging`. Die Grenze wird in der Software des Servers umgesetzt: Ein Poll-Schritt prüft den Akkustand etwa einmal pro Sekunde und schreibt dann das Bit „allow charging“ (Bit 6 im Steuerregister 0x02) über I2C. Der Code zeigt aber einen wichtigen Haken: Die Umschaltlogik läuft nur für Modelle, die **nicht** `PiSugar_3` sind (und zusätzlich nur bei zwei LEDs). Nach dem gelesenen Quellcode wird `auto_charging_range` auf dem PiSugar 3 in Version 2.4.1 daher **nicht aktiv umgesetzt**, obwohl der Befehl angenommen und in `/etc/pisugar-server/config.json` gespeichert wird. Ob das auf dem Pi so ist, muss man am Gerät prüfen (Liste unten). Zum Verhalten bei ausgeschaltetem Pi ist im Repo nichts belegt: Der Server setzt das Register beim Start nicht zurück, und welchen Wert die PiSugar-3-Firmware nach Stromverlust behält, steht nirgends im Quellcode oder in der öffentlichen Doku. Die einzige Empfehlung zur Grenze im Repo ist „60, 90“ (doc/config.md). Im Wiki steht nichts zur Registertabelle; die Doku-Seite docs.pisugar.com war nicht abrufbar.

## Frage 1: Befehle rund ums Laden

Quelle: [pisugar-server/src/cmds.rs](https://github.com/PiSugar/pisugar-power-manager-rs/blob/HEAD/pisugar-server/src/cmds.rs)

Die Befehle werden über clap in snake_case gebildet (Enum-Variante `BatteryChargingRange` wird zu `battery_charging_range`).

| Befehl | Quelle (cmds.rs) | Parameter / Antwort |
|---|---|---|
| `set_battery_charging_range <min>,<max>` | Enum Zeilen 32-35, Handler 385-391; Test Zeile 568 (`"set_battery_charging_range 30.0,80.0"`) | Zwei Fließkommazahlen, durch Komma getrennt. Ein Wert oder keiner schaltet die Funktion aus. Antwort bei Erfolg: `done`. |
| `get battery_charging_range` | Zeilen 322-326 | Liefert `min,max` (z. B. `60,90`) oder leer, wenn aus. |
| `set_allow_charging true\|false` | Enum Zeile 45, Handler 399 | Schaltet das Laden direkt im Register. Wird nicht in `config.json` gespeichert. |
| `get battery_allow_charging` | Zeile 323 | `true` / `false`. |
| `get battery_charging` | Zeile 327 | `power_plugged && allow_charging` (siehe Frage 2). |
| `get battery_power_plugged` | Zeile 322 | Bit 7 von CTR1. |
| `set_battery_input_protect true\|false` | Zeilen 37, 393 | Siehe Frage 6. |
| `get battery_input_protect_enabled` | Zeile 328 | Gleiche Bedeutung; `get input_protect` (Zeile 368) ist ein Alias. |
| `set_full_charge_duration <Sekunden>` | Zeilen 41-44, Handler 395-398 | Speichert in der Config, Antwort `done`. |
| `get full_charge_duration` | Zeilen 330-333 | Sekundenwert oder leer. |
| `get battery_output_enabled` / `set_battery_output` | Zeilen 329, 34-36 / 389 | Ausgang an/aus (nicht Laden). |

Modelle: Die Befehle sind modellunabhängig definiert. Die Batterie-Schicht für `PiSugar_3` (`PiSugar3Battery`) implementiert die gleichen Methoden. Die Wirkung ist aber je nach Modell verschieden (Frage 2). Das Modell „PiSugar 3 Plus“ ist im Quellcode nicht eigens geführt. Der Server kennt nur `PiSugar 2 (4-LEDs)`, `PiSugar 2 (2-LEDs)`, `PiSugar 2 Pro` und `PiSugar 3` ([pisugar-core/src/model.rs](https://github.com/PiSugar/pisugar-power-manager-rs/blob/HEAD/pisugar-core/src/model.rs), Konstanten Zeilen 8-11). Die Sekundärquelle [digitalhabitat.github.io Gardenbot-Seite](https://digitalhabitat.github.io/gardenbot/systems/power-system/pisugar) nennt das Board „Pisugar 3 Plus“ mit Power-IC auf I2C 0x57 und stützt damit die Zuordnung zu `PiSugar_3`. Das ist eine Sekundärquelle.

Antwortformat: Die Antwort hat die Form `<cmd>: <Wert>` (Display-Implementierung `Response`, cmds.rs Zeilen 220-262). Für Setter ist der Wert `done`, bei Fehlern der Fehlertext. Die genaue Präfix-Form des Befehlsnamens am Pi ist nicht im Quellcode belegt; am Gerät prüfen.

Ergänzung: Die Socket-Zugänge sind in [pisugar-server/src/tcp.rs](https://github.com/PiSugar/pisugar-power-manager-rs/blob/HEAD/pisugar-server/src/tcp.rs) und [stream.rs](https://github.com/PiSugar/pisugar-power-manager-rs/blob/HEAD/pisugar-server/src/stream.rs) zu finden. Antworten werden zeilenweise mit `\n` beendet (stream.rs Zeilen 128-131).

## Frage 2: Wo wirkt die Ladegrenze?

Quellen: [pisugar-core/src/lib.rs](https://github.com/PiSugar/pisugar-power-manager-rs/blob/HEAD/pisugar-core/src/lib.rs), [pisugar-core/src/pisugar3.rs](https://github.com/PiSugar/pisugar-power-manager-rs/blob/HEAD/pisugar-core/src/pisugar3.rs)

**Software, nicht Firmware.** Der Server setzt die Grenze selbst um. Der Mikrocontroller speichert nur das Bit, das der Server schreibt.

Ablauf:
- `lib.rs` Zeile 40: `I2C_READ_INTERVAL` = 100 ms. `main.rs` ruft `core.poll()` in diesem Takt auf (main.rs Zeilen 191-198).
- `lib.rs`, `fn poll` (ab Zeile 583), Abschnitt `// slower`: Die Ladelogik läuft nur, wenn `poll_check_at + 1 s <= now`, also etwa **einmal pro Sekunde**.
- Entscheidend, `lib.rs` Zeile 653: `if self.model != Model::PiSugar_3 && self.led_amount().unwrap_or(4) == 2 {`. Der PiSugar 3 ist damit **von der Ladelogik ausgenommen**. Zusätzlich hat `PiSugar_3` laut `model.rs` vier LEDs, die zweite Bedingung ist also ohnehin nicht erfüllt.
- Hysterese: Es gibt keine eigene Hysterese. Laden startet, wenn `Akkustand < begin` und Laden aus ist (Zeile 657). Laden wird beendet, wenn `Akkustand >= end` und Laden an ist (Zeile 662), jedoch erst nach `full_charge_duration` Sekunden (Standard `BAT_FULL_CHARGE_DURATION = 5 * 60` aus Zeile 49, also 300 s). Zusätzlich gilt `>= 99.9` als voll. Die Lücke zwischen begin und end ist die einzige Hysterese.
- Register (nur Modelle außer PiSugar 3 über diese Logik; die PiSugar-3-Batterie-Schicht hat die gleichen Methoden):
  - PiSugar 3, `pisugar3.rs` Zeilen 565-582: `is_allow_charging` liest Bit 6 von CTR1; `toggle_allow_charging` maskiert `0b1011_1111` und setzt bei `enable` das Bit `0b0100_0000`. CTR1 ist I2C-Register **0x02** (`IIC_CMD_CTR1`, Zeile 21). `is_charging` = Bit 7 (Netzteil) und Bit 6 (allow) gleichzeitig (Zeilen 579-582).

Befund: Auf einem PiSugar 3 setzt der Server laut Quellcode nur dann Bit 6, wenn ein Befehl `set_allow_charging` gesendet wird oder `set_battery_charging_range` ohne Werte aufgerufen wird (`lib.rs` 453-462, dort `toggle_allow_charging(true)`). Die automatische Umschaltung nach Akkustand findet auf diesem Modell nicht statt.

Offene Punkte, die der Quellcode nicht klärt: ob der Server in einer neueren Version (Git-Stand nach 2.4.1) das für PiSugar 3 nachgezogen hat, und welche Version auf dem Pi läuft. Dazu `dpkg -s pisugar-server` prüfen (Befehl unten). Im CHANGELOG ist nichts zu dieser Frage zu finden. Die Datei endet bei v1.7.4, die Cargo-Version ist 2.4.1, das Changelog ist also nicht mehr gepflegt.

## Frage 3: Verhalten bei ausgeschaltetem Pi oder ohne Server

Quellen: [pisugar3.rs](https://github.com/PiSugar/pisugar-power-manager-rs/blob/HEAD/pisugar-core/src/pisugar3.rs) (Batterie-Init Zeilen 466-487, `toggle_allow_charging`), [lib.rs](https://github.com/PiSugar/pisugar-power-manager-rs/blob/HEAD/pisugar-core/src/lib.rs)

- Der Server schreibt Bit 6 nur bei Befehlen oder in der Ladelogik. Beim Start (`PiSugar3Battery::init`) setzt er Bit 6 **nicht** zurück. Init setzt nur Soft-Poweroff, Auto-Power-On (CTR1 Bit 4), Anti-Mistouch, Eingangsschutz, Version (Zeilen 466-487).
- Ob der Mikrocontroller einen Wert von CTR1 bei Stromverlust behält oder auf den Standard „laden erlaubt“ zurückfällt, steht **nicht** im Repo.
- PiSugar-3-Registerdoku: Die Wiki-Seite [PiSugar-3-Series](https://github.com/PiSugar/PiSugar/wiki/PiSugar-3-Series) enthält keine Registertabelle und keine Bitdefinitionen. Sie sagt: „This wiki will no longer be updated.“ Die neue Doku ist docs.pisugar.com; die Seite war für diese Recherche nicht abrufbar. Der Standardwert von CTR1 und das Verhalten nach Neustart sind daher **nicht belegt**.
- Die Repo-Datei [doc/pisugar3.md](https://github.com/PiSugar/pisugar-power-manager-rs/blob/HEAD/doc/pisugar3.md) beschreibt nur I2C-Adresse und Schreibschutz (Register 0x0B: 0x29 vor Schreiben, 0x00 danach). Sie sagt nichts zu Laden.
- Gefahr: Wenn das Register „Laden aus“ über Stromverlust behält, lädt der Akku nicht, bis jemand den Befehl wieder setzt. Diese Gefahr ist nach dem Code möglich, aber **nicht belegt**. Am Gerät prüfen (Liste unten).

## Frage 4: Speicherung in config.json

Quellen: [doc/config.md](https://github.com/PiSugar/pisugar-power-manager-rs/blob/HEAD/doc/config.md), [pisugar-core/src/config.rs](https://github.com/PiSugar/pisugar-power-manager-rs/blob/HEAD/pisugar-core/src/config.rs), [lib.rs](https://github.com/PiSugar/pisugar-power-manager-rs/blob/HEAD/pisugar-core/src/lib.rs)

- Der Pfad lautet laut Doku `/etc/pisugar-server/config.json`, **nicht** `/etc/pisugar/config.json` (doc/config.md, Abschnitt „/etc/pisugar-server/config.json“).
- Schlüssel: `auto_charging_range` (Typ `Option<(f32, f32)>`, in JSON als `[begin, end]`, config.rs Zeilen 84-86). Dazu `full_charge_duration` (Sekunden, config.rs Zeilen 88-90).
- Speichern: `set_charging_range` ruft `save_config()` auf (lib.rs 453-462). `set_full_charge_duration` ruft ebenfalls `save_config()` auf (cmds.rs 395-398). `set_allow_charging` speichert **nicht**.
- Nach Neustart: Die Konfiguration wird beim Start geladen (`new_with_path`, lib.rs 300-349). Die Grenze wird aber nur über die Ladelogik angewendet, und die ist auf PiSugar 3 deaktiviert (Frage 2). Auf dem PiSugar 3 bleibt die Grenze also in der Datei stehen, ohne dass sie wirkt.
- Doku-Vorschlag: `auto_charging_range` „suggested value (60, 90)“, `full_charge_duration` „suggested value 120“ (doc/config.md).

## Frage 5: Bekannte Issues und Einschränkungen

Suche in den GitHub-Issues des Repos (Suchbegriffe: charging, charging range, allow_charging, hysteresis, stop charging, PiSugar 3):

- Kein Issue zur Ladegrenze auf dem PiSugar 3 gefunden. Es gibt keinen Treffer für „hysteresis“ oder „stop charging“.
- [#16](https://github.com/PiSugar/pisugar-power-manager-rs/issues/16) (geschlossen, 2020): „Full Charge Duration“ delay mechanism is not working. Die Verzögerung nach Vollladung war also früher kaputt. Ob der Fehler behoben ist, ist aus dem Quellcode nicht ersichtlich.
- [#111](https://github.com/PiSugar/pisugar-power-manager-rs/issues/111) (geschlossen, 2024): [BUG] Battery level fluctuations PiSugar 3 plus. Relevant für Hysterese, weil schwankende Messwerte Umschaltungen auslösen können.
- [#49](https://github.com/PiSugar/pisugar-power-manager-rs/issues/49) (geschlossen, 2022): Charging-Status bei Solar oder Qi.
- [#28](https://github.com/PiSugar/pisugar-power-manager-rs/issues/28) (geschlossen, 2021): `battery_power_plugged` zeigt false trotz Netzteil.
- [#135](https://github.com/PiSugar/pisugar-power-manager-rs/issues/135) (geschlossen, 2025-12-30): Hohe CPU-Last des Dienstes.
- [#134](https://github.com/PiSugar/pisugar-power-manager-rs/issues/134) (geschlossen, 2025-12-26): Server läuft nicht auf Trixie / Zero W.

Versionsfrage: Die Befehle sind in Version 2.4.1 (Cargo) vorhanden. Wann sie eingeführt wurden, ist nicht belegt; das CHANGELOG nennt nur v1.4.3 „improved charging control“ für PiSugar 2 mit zwei LEDs und hat keinen Eintrag für die Befehle.

## Frage 6: „Input protect“ beim PiSugar 3

Quelle: [pisugar3.rs](https://github.com/PiSugar/pisugar-power-manager-rs/blob/HEAD/pisugar-core/src/pisugar3.rs), `read_bat_input_protected` / `toggle_bat_input_protected` (Zeilen 237-250), Register `IIC_CMD_BAT_CTR` = **0x20** (Zeile 36). Bit 7 von 0x20 bestimmt den Zustand. In der Config heißt die Option `bat_protect` (config.rs Zeilen 125-126), beim Start angewendet (pisugar3.rs Init).

Was es bewirkt, steht im Quellcode nicht. Der Name deutet auf Schutz des Akkus oder des Eingangs hin. Ob es das Laden beeinflusst, ist **nicht belegt**. Es ist ein anderes Register als das Ladebit (0x02, Bit 6). Die Doku nennt es nicht.

## Frage 7: Akkuschonung

- Im Repo gibt es nur den Vorschlag „60, 90“ für `auto_charging_range` (doc/config.md). Eine Begründung dazu steht nicht dabei.
- Zur allgemeinen Akkuschonung (Lithium-Ionen-Akkus altern bei dauerhaft hohem Ladestand schneller) gibt es im Repo keine Aussage. Diese allgemeine Aussage stammt nicht aus den Quellen dieser Recherche und ist deshalb nicht belegt.

## Am Pi zu prüfen

Lesende Befehle sind gefahrlos. Die Schreibbefehle nur auf Anweisung, einzeln und mit Rückmeldung.

Version und Modell:
```
dpkg -s pisugar-server | grep -i '^Version'
echo "get model" | nc -q 1 127.0.0.1 8423
echo "get firmware_version" | nc -q 1 127.0.0.1 8423
```

Ladezustand und Konfiguration (lesend):
```
echo "get battery" | nc -q 1 127.0.0.1 8423
echo "get battery_power_plugged" | nc -q 1 127.0.0.1 8423
echo "get battery_allow_charging" | nc -q 1 127.0.0.1 8423
echo "get battery_charging" | nc -q 1 127.0.0.1 8423
echo "get battery_charging_range" | nc -q 1 127.0.0.1 8423
echo "get full_charge_duration" | nc -q 1 127.0.0.1 8423
echo "get battery_input_protect_enabled" | nc -q 1 127.0.0.1 8423
grep -n charging /etc/pisugar-server/config.json
```

Register direkt lesen (lesend, I2C-Bus 1, Adresse 0x57; Bit 6 von 0x02 = allow, Bit 7 = Netzteil, 0x20 Bit 7 = input protect):
```
i2cget -y 1 0x57 0x02
i2cget -y 1 0x57 0x20
```

Ob die Ladelogik auf dem PiSugar 3 überhaupt läuft (Log der Ladeumschaltung, Quelle lib.rs 660 und 679, nur bei Modellen außer PiSugar 3):
```
journalctl -u pisugar-server --since "1 hour ago" | grep -i -E "enable charging|stop charging|charging"
```

Schreibend (nur mit Freigabe, einzeln): Grenze setzen, dann Ausgabe prüfen. Zum Test den Befehl `set_battery_charging_range 60,90` senden (Erwartung: `done`), danach `get battery_charging_range` (Erwartung: `60,90`). Wenn der Akku über 90 % liegt und Laden an ist, muss `get battery_allow_charging` nach einigen Sekunden `false` liefern. Liegt er unter 60 %, müsste es `true` sein. Bleibt das Bit auf `true`, obwohl der Akkustand über 90 % liegt, ist die Umschaltung auf dem PiSugar 3 nicht aktiv (Befund nach Quellcode). Der Test kann je nach Akkustand einige Stunden dauern. Zurücksetzen mit `set_battery_charging_range` ohne Werte (schaltet die Funktion aus).

Verhalten bei Stromverlust (nur mit Freigabe, Tobias testet am Breadboard oder der Box): `set_allow_charging false`, Pi herunterfahren, Netzteil trennen und wieder anschließen, Pi starten, `get battery_allow_charging` lesen. Bleibt `false` stehen, behält das Register den Wert über Neustart und Stromverlust. Danach `set_allow_charging true` nicht vergessen.

## Nachtrag Projektleitung (02.12.): „Input protect“ ist ein Ladeschutz in der Firmware

Nachgeprüft im selben Repo (Stand HEAD, per `gh api`). Die Aussage in Frage 6 („Wirkung nicht belegt“) ist damit überholt.

- **Weboberfläche des Servers**, `pisugar-webui/src/locale/en-US.js` Zeilen 70-71: Der Schalter heißt
  „Battery Input Protection“, die Beschreibung lautet sinngemäß: Das Laden stoppt, wenn der Akku 60 bis 80 % erreicht hat,
  und das verlängert die Lebensdauer. Die chinesische Fassung (`zh-CN.js`) nennt ihn „充电保护“ (Ladeschutz). Auf Deutsch steht dort
  (`de-DE.js`) „Batterie-Eingangschutz“.
- Der Schalter wird **nur beim PiSugar 3** angezeigt (`MainWindow.vue` Zeilen 418-430, `v-if="isModel3"`) und sendet
  `set_battery_input_protect true|false` (Zeilen 1209-1212). Der Regler für die Ladegrenze (`set_battery_charging_range`) wird
  dagegen nur für `isModel2Adv` gesendet (Zeilen 1202-1207). Das passt zu `lib.rs` Zeile 653: Für den PiSugar 3 gibt es keine
  Software-Grenze im Server, dafür den Schutz in der Firmware.
- Der Server schreibt dabei nur Bit 7 von Register 0x20 (`pisugar3.rs` Zeilen 237-250). Die Grenze selbst (60 bis 80 %) regelt also
  der Mikrocontroller des PiSugar. **Sie ist nicht einstellbar**, nur an oder aus. Welcher Wert genau gilt (60, 80 oder ein Bereich
  mit Wiederanlauf) ist nicht belegt.
- **Speichern:** `set_battery_input_protect` schreibt nur das Register, nicht `config.json` (`cmds.rs` Zeile 393). Beim Start des
  Servers wird der Schlüssel `bat_protect` aus `config.json` angewendet, wenn er gesetzt ist (`pisugar3.rs` Zeilen 479-482,
  `config.rs` Zeile 126). Wer den Schutz dauerhaft will, setzt `"bat_protect": true` in der Konfigurationsdatei des Servers.
- **Nicht belegt, am Pi zu prüfen:** ob der Schutz auch bei ausgeschaltetem Pi wirkt (er sitzt in der Firmware, also
  wahrscheinlich ja); ob das Bit einen Stromverlust (Akku ganz leer) übersteht; bei welchem Stand das Laden genau stoppt und wieder
  anläuft; ob der Pi am Netzteil weiterläuft, ohne den Akku zu leeren, wenn das Laden gestoppt ist; was `get battery_charging`
  und `get battery_power_plugged` dann melden.
- **Pfad der Server-Konfiguration:** Die Repo-Doku nennt `/etc/pisugar-server/config.json`, `docs/betrieb/pisugar-wecker.md`
  nennt `/etc/pisugar/config.json`. Am Pi nachsehen, welcher stimmt.

Zusätzliche Befehle am Pi (lesend):

```
echo "get battery_input_protect_enabled" | nc -q 1 127.0.0.1 8423
echo "get input_protect" | nc -q 1 127.0.0.1 8423
ls /etc/pisugar-server/ /etc/pisugar/ 2>/dev/null
```

## Nachtrag 2 (02.12.): Hersteller-Doku docs.pisugar.com

Gelesen (Hinweis von Tobias): https://docs.pisugar.com/docs/product-wiki/battery/pisugar3/pisugar-3-series und das
I2C-Datenblatt https://docs.pisugar.com/docs/product-wiki/battery/pisugar3/pisugar-3-i2c. Diese Seiten gehen den Angaben aus
dem Quellcode vor.

- **Ladeschutz, Register 0x20 Bit 7 („Charging protection“, Datenblatt Punkt 13):** begrenzt den Akku auf **etwa 80 %**
  (Übersicht, „Hardware Battery Protection“; das Datenblatt nennt dazu etwa 3,8 V). Die Seite empfiehlt ihn für langes Dauerladen
  und schätzt etwa achtmal so viele Ladezyklen. Eine einstellbare Prozentgrenze gibt es nicht. Wo das Laden genau stoppt und wieder
  anläuft, steht nicht dort.
- **Wichtig: „off by default, resets to off when restarting“** (Punkt 13). Der Ladeschutz ist ab Werk aus und **nach einem
  Neustart wieder aus**. Ob ein Neustart des Pi gemeint ist oder des PiSugar (Akku leer, Reset), sagt die Seite nicht. Folge: Wer
  ihn will, muss ihn **bei jedem Start neu setzen** (der `pisugar-server` tut das mit `"bat_protect": true` in seiner
  Konfiguration, die Box-Software könnte es ebenfalls tun und regelmäßig nachprüfen).
- **Ladeschalter, Register 0x02 Bit 6 (Punkt 3):** „1 is on, 0 is off“, und er wird **bei jedem Ausschalten wieder auf „an“
  gesetzt**. Ein „Laden aus“ von der Box-Software (Weg S) übersteht also kein Ausschalten. Das ist die sichere Seite.
- **Bit 7 von 0x02 (Punkt 2):** Strom am Eingang erkannt (misst die Spannung am Eingang). Das ist `battery_power_plugged`.
- **Schreibschutz, Register 0x0B (Punkt 1):** 0x29 schreiben macht die anderen Register beschreibbar (ab Firmware 1.2.4).
- **Messung beim Laden:** Der PiSugar 3 (auch Plus) unterbricht das Laden alle 3 s kurz und misst die Spannung. Die
  Prozentanzeige beim Laden ist also nur eingeschränkt genau.
- **Durchreichen (Pi vom Netzteil, wenn das Laden steht):** steht nicht ausdrücklich dort. Nur: der PiSugar 3 läuft beim An- und
  Abstecken ohne Unterbrechung weiter (UPS).
- **Firmware:** neueste laut Übersicht 1.4.0.

Damit bleiben am Pi zu messen: M1 (wo stoppt der Schutz, wann lädt er wieder), M2 (läuft der Pi vom Netzteil, ohne den Akku zu
leeren), M3 neu gefasst (überlebt der Schutz einen Neustart des Pi, ein Herunterfahren mit Pi aus am Lader, einen Neustart des
`pisugar-server`?), M4 (was melden `battery_power_plugged`, `battery_charging`, `battery` bei aktivem Schutz).

## Messung am Pi (Box 1), Schritt 1, 02.12. (nur lesen, Tobias)

Box 1 am Strom. Ergebnis:

| Abfrage | Wert |
|---|---|
| `model` | PiSugar 3 |
| `firmware_version` | v1.3.4 (Schreibschutz 0x0B gibt es ab 1.2.4; der Server setzt ihn bei jedem Schreiben selbst, `pisugar3.rs` `i2c_write_byte`) |
| `battery` / `battery_v` | 100 / 4,12 V |
| `battery_power_plugged` | true |
| `battery_allow_charging` / `battery_charging` | true / true |
| `battery_charging_range` | leer (aus) |
| `battery_input_protect_enabled` | false |
| Paket `pisugar-server` | 2.4.1-1 (gleicher Stand wie der gelesene Quellcode) |
| Konfiguration | `/etc/pisugar-server/config.json` (es gibt kein `/etc/pisugar/`); `auto_charging_range`, `full_charge_duration`, `bat_protect` alle `null` |

Folge: `docs/betrieb/pisugar-wecker.md` nennt den falschen Pfad (`/etc/pisugar/config.json`); beim nächsten Doku-Abgleich berichtigen.

## Messung am Pi (Box 1), Schritt 2, 02.12.: Ladeschutz eingeschaltet

`set_battery_input_protect true` → `done`. 5 s später: `battery_input_protect_enabled: true`, `battery_allow_charging: true`,
`battery_charging: true`, `battery_power_plugged: true`, `battery: 99.87`, `battery_v: 4,10 V` (vorher 4,12 V).

Befund M4 (erster Teil): Der Ladeschutz wirkt **nicht** über den Ladeschalter. `battery_allow_charging` und damit
`battery_charging` bleiben `true`. Aus den Abfragen des Servers ist also **nicht** abzulesen, ob der Akku gerade wirklich lädt.
Für HA heißt das: „lädt“ lässt sich mit Ladeschutz nicht aus diesen Werten ableiten, höchstens aus dem Verlauf von Spannung und
Prozent. Ab jetzt läuft auf dem Pi ein Mitschrieb alle 5 min (`~/akku-log.csv`: Zeit; Prozent; Spannung; Strom am Eingang;
Ladeschutz).

## Mitschrieb Box 1 mit Ladeschutz, erste 15 min (02.12.)

Box am Strom, Ladeschutz an seit etwa 10:58.

| Zeit | Akku % | Spannung V | Strom | Schutz |
|---|---|---|---|---|
| 11:00 | 100 | 4,106 | ja | an |
| 11:05 | 98,4 | 4,098 | ja | an |
| 11:10 | 97,1 | 4,074 | ja | an |
| 11:15 | 96,0 | 4,068 | ja | an |

Befund: Der Schutz wirkt sofort, das Laden steht. Der Akku **fällt am Strom** um etwa 1,3 Punkte je 5 min (etwa 16 % je Stunde).
Das passt zum Verbrauch des Pi aus dem Akku. Vorläufig heißt das: **Der Pi läuft bei gestopptem Laden aus dem Akku, nicht aus dem
Netzteil** (M2 eher „nein“). Offen ist, was bei etwa 80 % passiert: Hält der PiSugar dort (Netzteil übernimmt) oder lädt er wieder
an und pendelt? Erwartet etwa gegen 12:15.

## Mitschrieb Box 1 bis 12:36 (02.12.)

| Zeit | Akku % | Spannung V | Zeit | Akku % | Spannung V |
|---|---|---|---|---|---|
| 11:20 | 93,9 | 4,027 | 12:00 | 92,2 | 3,986 |
| 11:25 | 94,7 | 4,043 | 12:05 | 92,6 | 3,998 |
| 11:30 | 93,4 | 4,021 | 12:11 | 91,9 | 3,983 |
| 11:35 | 92,3 | 3,991 | 12:16 | 91,3 | 3,975 |
| 11:40 | 92,6 | 3,994 | 12:21 | 88,8 | 3,918 |
| 11:45 | 93,2 | 4,013 | 12:26 | 88,5 | 3,912 |
| 11:50 | 92,2 | 3,985 | 12:31 | 87,3 | 3,895 |
| 11:55 | 90,5 | 3,951 | 12:36 | 89,3 | 3,930 |

Strom und Schutz in allen Zeilen „ja“ und „an“.

Befund (korrigiert den Befund der ersten 15 min):

- Der schnelle Abfall am Anfang (etwa 16 % je Stunde) hält **nicht** an. Seit 11:20 fällt der Akku nur noch um etwa
  **3 bis 4 Punkte je Stunde** (93,9 auf 89,3 in 76 min, Spannung etwa 0,08 V je Stunde). Der Anfang war vermutlich vor allem
  das Absinken der Spannung nach dem Vollladen, kein echter Verbrauch.
- Die Werte springen: viermal steigt der Stand zwischen zwei Messungen (bis +2 Punkte). Das passt zur bekannten Unruhe der
  Messung (Ladepause alle 3 s) und zu wechselnder Last (Wiedergabe während AW5).
- **M2 ist damit offen**, nicht „eher nein“: Der Akku gibt etwas ab, aber deutlich weniger, als der Pi allein aus dem Akku
  brauchen würde. Ob das Netzteil den Pi teilweise trägt, zeigt erst der Verlauf an der Grenze.
- Etwa 80 % (laut Hersteller etwa 3,8 V) ist noch nicht erreicht. Bei diesem Tempo erwartet **gegen 15:00**.
- Nachtrag Tobias: Die Box **synchronisiert seit einigen Stunden** (AW5, WLAN und Schreiben auf die Karte), also eher hohe Last.
  Ein Pi 3A+ unter dieser Last braucht grob 2 W. Allein aus dem Akku (5000 mAh, etwa 18 Wh) wären das etwa 10 % je Stunde.
  Gemessen sind 3 bis 4 %. **Das spricht dafür, dass das Netzteil den größten Teil trägt** (M2 eher „ja“). Belegt ist es
  erst, wenn der Stand an der Grenze stehen bleibt. Die Sprünge passen zur wechselnden Last beim Synchronisieren.

## Mitschrieb Box 1 bis 12:46 (02.12.)

| Zeit | Akku % | Spannung V |
|---|---|---|
| 12:41 | 88,7 | 3,918 |
| 12:46 | 88,3 | 3,906 |

Befund: Seit 12:21 bleibt der Stand bei **etwa 88 %** (88,8 / 88,5 / 87,3 / 89,3 / 88,7 / 88,3), trotz Synchronisieren.
Beim Tempo davor wären es schon 1 bis 2 Punkte weniger. Vorläufige Deutung (Tobias und Projektleitung):

- Der Ladeschutz stoppt das Laden, das **Netzteil trägt den Pi**, der Akku ruht. Der Abfall von 100 auf etwa 88 % war vor
  allem das Absinken der Spannung nach dem Vollladen. Das spricht für **M2 „ja“**.
- Von oben her pendelt nichts und fällt nichts auf 80 %. Die „etwa 80 %“ des Herstellers beschreiben vermutlich, **bis wohin
  er von unten lädt**. Das klärt erst M1 (entladen auf etwa 60 %, dann anstecken).
- 25 min sind wegen der Unruhe der Messung (± 1 Punkt) noch kurz. Bestätigung durch eine weitere Stunde Mitschrieb.

## Mitschrieb Box 1 bis 13:27 (02.12.)

| Zeit | Akku % | Spannung V | Zeit | Akku % | Spannung V |
|---|---|---|---|---|---|
| 12:51 | 85,5 | 3,879 | 13:11 | 85,4 | 3,873 |
| 12:56 | 85,7 | 3,880 | 13:16 | 81,6 | 3,840 |
| 13:01 | 88,1 | 3,894 | 13:22 | 83,7 | 3,864 |
| 13:06 | 85,0 | 3,870 | 13:27 | 82,0 | 3,846 |

Befund (korrigiert den Befund bis 12:46):

- **Kein Halt bei 88 %.** Das war die Unruhe der Messung. Die **Spannung fällt seit 11:20 gleichmäßig um etwa 0,08 bis
  0,09 V je Stunde** (4,027 V um 11:20, 3,906 V um 12:46, 3,846 V um 13:27). In Prozent sieht das ungleichmäßig aus, weil die
  Umrechnung des PiSugar nicht linear ist. Zuletzt etwa 9 Punkte je Stunde.
- Damit gilt wieder: **Der Akku gibt am Strom dauernd ab**, der Pi läuft also zumindest zum Teil aus dem Akku (M2 eher
  „nein“).
- Die Frage ist jetzt, was an der Grenze passiert (etwa 80 %, etwa 3,8 V, erwartet gegen 14:00): Lädt der PiSugar wieder an
  (dann pendelt er knapp unter 80 %), oder fällt er weiter (dann liefe der Akku am Strom leer; genau dafür ist die Notregel in
  Design 4.6 da).
- Sicherheitsgrenze für die Messung (Tobias einverstanden, 02.12.): fällt der Akku unter 70 %, Schutz von Hand aus
  (`echo "set_battery_input_protect false" | nc -q 1 127.0.0.1 8423`).

## Mitschrieb Box 1 bis 14:27 (02.12.)

| Zeit | Akku % | Spannung V | Zeit | Akku % | Spannung V |
|---|---|---|---|---|---|
| 13:32 | 81,6 | 3,839 | 14:02 | 81,6 | 3,842 |
| 13:37 | 82,8 | 3,859 | 14:07 | 80,7 | 3,830 |
| 13:42 | 80,9 | 3,834 | 14:12 | 79,9 | 3,831 |
| 13:47 | 80,3 | 3,830 | 14:17 | 78,9 | 3,815 |
| 13:52 | 80,7 | 3,834 | 14:22 | 82,2 | 3,846 |
| 13:57 | 78,5 | 3,814 | 14:27 | 80,2 | 3,830 |

Befund:

- **Er hält bei etwa 80 %.** Seit 13:42 liegt der Mittelwert bei etwa 80,4 % und 3,83 V, am Anfang und am Ende gleich. Beim Tempo
  davor wären es etwa 4 Punkte weniger. Tiefster Wert 78,5 %. Die 70-%-Grenze wird vorerst nicht gebraucht.
- **Offen ist, wie er hält.** Das Muster sieht nach Nachladen in Stößen aus: zwischen den Sprüngen fällt der Stand etwa im alten
  Tempo, bei etwa 3,815 V springt er in einem Schritt um rund 3 Punkte (13:57 auf 14:02, 14:17 auf 14:22). Ähnliche Sprünge gab
  es aber schon vor der Grenze; mit 5-min-Werten ist das nicht zu belegen.
- **Falls es Nachladen in Stößen ist,** fließt die Energie des Pi weiter durch den Akku (beim Synchronisieren etwa 9 Punkte je
  Stunde, grob zwei volle Ladungen am Tag), nur bei 80 % statt bei 100 %. Dann ist M2 „nein“, und nach Design 11 kommt
  Stufe S auf den Tisch. Ob das besser ist als 100 % in Ruhe, entscheidet Tobias.
- **Schwankung für die Schätzung „lädt“ (Design 4.5):** zwischen zwei 5-min-Werten bis 3,6 Punkte (78,5 bis 82,2). Die Schwelle
  +2 liegt in Reichweite; der Test „79/80“ ist zu mild. Die 10-s-Messung (unten) wird als Prüfdaten für 4.5 aufbewahrt.
- **M1 von unten** ist kein Tor mehr: Die Nachladeschwelle (etwa 3,81 bis 3,82 V) ist von oben sichtbar. Der Lauf von unten zeigt
  nur noch, wo er beim Einladen stoppt, und wandert nach LS4. **M2 bleibt Tor.**

Nächste Messung (lesend): einmal `get battery_i`, dann etwa 60 min Mitschrieb alle 10 s (`~/akku-10s.csv`), mit Angabe, ob die
Box dabei synchronisiert.

`get battery_i` (14:3x): `battery_i: 0`. Der PiSugar 3 meldet keinen Strom; das hilft nicht weiter.

10-s-Mitschrieb gestartet 14:33 (`~/akku-10s.csv`, etwa 60 min), Box synchronisiert dabei weiter. Erste Zeilen: 14:33:14
79,2 % / 3,815 V, 14:33:26 81,3 % / 3,840 V; wieder ein Sprung um 2 Punkte bei etwa 3,815 V, diesmal innerhalb von 12 s.

## 10-s-Mitschrieb, erste 7 min (14:33 bis 14:40, Box synchronisiert)

Die Zeilen kommen paarweise im Abstand von 1 bis 2 s; vermutlich läuft die Schleife zweimal (zweimal gestartet). Das schadet
nicht, beide enden nach etwa 60 min.

Befund:

- **Schnelles Schwanken statt langsamer Säge.** Innerhalb von Sekunden bis einer Minute springt der Stand zwischen 77,6 und
  85,3 % (3,807 bis 3,875 V), z. B. 14:35:26 77,6 % → 14:35:50 85,3 % → 14:36:02 81,6 %. Ein Trend über die 7 min ist nicht zu
  sehen; Mitte etwa 81 % / 3,835 V. Die „Sprünge“ im 5-min-Mitschrieb waren zufällig erwischte Punkte dieses Schwankens.
- **Deutung:** So schnell ändert sich der Ladestand nicht. Es ändert sich die Spannung an den Klemmen, je nachdem, ob gerade
  Ladestrom hinein- oder Laststrom herausfließt. Der PiSugar schaltet das Laden an der Schwelle (etwa 3,82 V) offenbar in
  kurzen Abständen an und aus. Der **Ladestand bleibt bei etwa 80 %**, mit sehr flachen, kurzen Zyklen.
- **Woher der Pi den Strom nimmt:** Vor der Schwelle fiel die Spannung über mehr als 2 h gleichmäßig (etwa 0,08 V je Stunde). Das
  ist mehr als bloßes Absinken nach dem Vollladen: Bei gesperrtem Laden zieht der Pi offenbar aus dem Akku. Der PiSugar hat also wohl keinen
  Weg am Akku vorbei. Damit würde auch Stufe S (`set_allow_charging false`) den Akku nicht ruhen lassen, sondern ihn weiter
  leeren und tiefere Zyklen erzeugen.
- **Vergleich mit heute (ohne Schutz):** Ohne Schutz hält der Lader den Akku bei 4,2 V (100 %) und trägt den Pi direkt. Mit Schutz
  liegt er bei etwa 3,83 V (80 %) mit sehr flachen Zyklen. Nach allem, was über Lithium-Akkus bekannt ist, altert er bei
  dauernd vollem Stand deutlich stärker als bei flachen Zyklen um 80 %. **Ladeschutz an ist also besser als heute; Stufe S
  bringt mit dieser Hardware nichts.**
- **Für „lädt“ (Design 4.5):** Der Stand schwankt innerhalb einer Minute um bis zu ±4 Punkte. Der Vergleich der Mediane mit +2
  Punkten reicht nicht sicher. Vorschlag der Projektleitung: Ist der Schutz an und der Median der letzten 3 min mindestens 77 %,
  gilt `laedt = false` („am Strom“), ohne Vergleich. Sonst wie bisher, Schwelle +3. Der ganze 10-s-Mitschrieb kommt als Prüfdaten
  in die Tests von LS1.

**Entscheidung Tobias (02.12.): M2 bestanden.** Eingetragen in `resolve.md` 4 und Design Rev. 2.2.

## 10-s-Mitschrieb vollständig (14:33 bis 15:12)

Daten: `mitschrieb_box1_10s.csv` (ab 14:41 liefen drei Schleifen; exakt doppelte Zeilen entfernt). Mittel je 5 min: 80,9 /
81,0 / 80,8 / 80,9 / 81,1 / 81,2 / 81,2 / 80,9 %, Spannung durchgehend 3,835 bis 3,838 V. Einzelwerte 77,3 bis 85,3 %.
**Der Ladestand steht über 40 min still bei etwa 81 %.** Probe der Regel aus Design 4.5: Median der letzten 3 min nie unter 80 %
(also greift „Schutz an und ≥ 77 % → `laedt = false`“); der Vergleich der Mediane über 15 min liegt zwischen −1 und +1, die
Schwelle +3 würde also auch ohne die 77-%-Regel nicht auslösen.
