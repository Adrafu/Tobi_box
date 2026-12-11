# Tobi Box — Übergabe für neuen Chat

> **Überholt (Stand 11.12.):** Diese Übergabe stammt vom 05.11. und ist nicht mehr der Stand. Gültig sind `CLAUDE.md` (Aktueller Stand) und `docs/plan/backlog.md` (alles Offene). Angaben hier zu Hardware, Pins (zum Beispiel RC522, GPIO-Belegung) und Ablauf sind veraltet.

Stand: 05.11.2026 · für Fortsetzung in einem frischen Chat (gerne neuestes Modell)

Dieses Dokument ist selbsttragend: ein neuer Chat kann damit nahtlos weitermachen,
ohne den bisherigen Verlauf zu kennen.

---

## 1. Projekt in einem Satz

NFC-Audiobox im Toniebox-Stil für Tobias' Zwillinge — **zwei baugleiche, mobile
Boxen**, reines Audiogerät (der frühere TV-Teil ist abgetrennt). **Echte
Tonie-Figuren** dienen als Schlüssel für **eigene Hörspiele vom eigenen Server**;
die Original-Tonie-Inhalte sind egal. Auch von Freunden geborgte Figuren sollen
etwas abspielen, damit die Kinder nicht enttäuscht sind.

## 2. Hardware — gesetzt

- **Rechner:** Raspberry Pi 3 Model A+ (die Pi Zero 2 W war ausverkauft; passt
  ohne Umbau auf den PiSugar 3 Plus).
- **NFC-Leser:** **PN5180** für **beide** Boxen. Begründung: echte Tonies nutzen
  ISO 15693 (NXP ICODE SLIX-L), das kann nur der PN5180; er liest zusätzlich die
  eigenen NTAG215-Karten (ISO 14443A). **Der RC522 entfällt endgültig** (kein
  ISO 15693).
- **Leser-Anbindung:** PN5180 → ESP32-S3 SuperMini, der sich am Pi als
  **USB-Tastatur** ausgibt. Phoniebox V3 unterstützt USB-Leser nativ, kein
  eigenes Lese-Plugin nötig. Lib: tueddy/PN5180 (auf ESP32-S3 erprobt, ESPuino).
- **Software-Basis:** Phoniebox V3 + eigene Plugins.
- Weiteres: Akkubetrieb (mobil: Auto, Wohnwagen, unterwegs), Kopfhörer per Klinke,
  Einschalten mit einem Druck, **kein Mikrofon / keine Aufnahme**.

## 3. Tonie-Hardwaretest (Etappe 2) — Stand

Testaufbau am Tisch: PN5180 + ESP32-S3, Sketch `~/Documents/Arduino/tonie_test/`
auf dem Mac. Passwort zum Entsperren der Privacy-Mode-Tonies liegt in `config.h`
auf dem Mac (nicht in geteilten Dokumenten).

**Bestätigt:**
- PN5180 liest NTAG-Karte (~176 ms) und Tonies zuverlässig.
- Privacy-Mode: gesperrter Tonie wird als „irgendein Tonie" erkannt (→
  Überraschungs-Hörspiel). Mit dem Passwort entsperrt → **stabile UID**
  (beginnt mit `E0 04 03`). Einmal entsperrt bleibt er offen, bis eine echte
  Toniebox ihn wieder sperrt (harmlos).
- Lesezeiten: ~176 ms Karte, ~137 ms gesperrter Tonie, ~58 ms offener Tonie.
- **Firmware-Fixes:** doppeltes `RF_ON` entfernt (war fixe 500 ms Verlust) →
  Feld-an von 73 % auf ~53 % gesenkt; `sameCard()` vergleicht per UID → kein
  doppeltes „AUFGELEGT" beim Übergang entsperrt→offen.
- **Test 5 (Durchlesen durch 2 mm): BESTANDEN.** Zentriert 100 % Treffer, 58 ms,
  Feld nur 15,9 % an (2 mm Schaumstoff als PETG-Ersatz, RF-technisch gleichwertig).
- **MagSafe-Gegenprobe:** Tonie durch eine SP-Connect-MagSafe-Hülle → ebenfalls
  **100 % ohne messbaren Verlust**, weil der Magnetring ein freies Zentrum hat
  und die Kopplung durch die Mitte läuft.

**Drei Design-Regeln aus Test 5 (wichtig fürs CAD + Firmware):**
1. **Figur mittig über der Antenne** — der Sweet Spot ist schmal, daneben 0 %.
   CAD: Auflagefläche exakt über die Antennenmitte legen.
2. **Kein Vollmetall / kein Magnet direkt über der Antennenmitte** (killt das
   Feld). Ein **Magnetring mit freiem Zentrum** wäre ok, falls man die Figur
   magnetisch zentrieren will.
3. **UID-Entprellung in der Firmware:** Eine UID erst als Auslöser akzeptieren,
   wenn sie **2–3× identisch** gelesen wurde (CRC prüfen, falls die Lib das Flag
   liefert). Am äußersten Rand kippte einmal ein Byte der UID; zentriert ist sie
   bombenfest. Schützt davor, dass ein Randfehler die falsche Folge startet.

**Ergebnis Teil 2 (23.11., Rev. 3.23):**
- **Test 5b:** nicht magnetische Scheibe (etwa M8) mittig unter dem Tonie → 100 %,
  kein Verlust. Eine magnetische Scheibe bzw. der Deckel-Magnet ist noch zu prüfen.
- **Test 6:** Filz je 3 mm → bis 6 mm 100 %, 9 mm 50 bis 97 %, 12 mm etwa 45 %,
  ab 15 mm nichts.
- **Deckelstärke fürs CAD:** höchstens 3 mm über der Antenne, Antenne mit höchstens
  1 mm Luft darunter (Festlegung PL).
- **Test 7** (Strom) entfällt vorerst, kein USB-Messgerät.

## 4. Figuren einer Geschichte zuordnen — Konsequenz

**Eine automatische Erkennung der Figur ist nicht möglich.** Die Kennung (UID) ist
eine Seriennummer pro Exemplar; welche Figur das ist, steht nicht auf dem Chip,
und es gibt keine nutzbare öffentliche Liste „Kennung → Figur". Deshalb wird jede
Figur **einmal pro Exemplar manuell zugeordnet**, so einfach wie möglich — über
**Plugin 5.10 (Figuren-Zuordnung)**:

- **Weg A — erst auflegen, dann tippen:** Unbekannte Figur auflegen →
  Überraschungs-Ordner spielt sofort, LED zeigt „neue Figur" → auf der Handy-Seite
  die Serie antippen → gespeichert, Box wechselt sofort.
- **Weg B — erst tippen, dann auflegen:** Am Handy „Jetzt kommt ein neuer Tonie"
  + Serie wählen → Box wartet 2 min im Lernmodus → nächste aufgelegte Figur wird
  dieser Serie zugeordnet.
- Serie = Ordner mit Folgen; Resume (Plugin 5.4) gilt wie bei Karten.
  Zuordnungen werden zwischen beiden Boxen abgeglichen. Gesperrter Tonie ohne
  Kennung → immer Überraschungs-Ordner. Unterwegs ohne WLAN gilt Weg A, die
  Zuordnung folgt zu Hause.

## 5. Dokumente (aktueller Stand)

- `tobi-box-stueckliste-und-psp.md` — **Rev 3.7**, Hauptplan: Review, Stückliste,
  Pinplan, Plugins, Testkatalog, kritischer Pfad.
- `tobi-box-psp-baum.html` — **Rev 3.7**, PSP visuell.
- Laufkarte + Bestellliste — als Artefakte gepflegt (Rev 3.6/3.7).
- Firmware-Testsketch — `~/Documents/Arduino/tonie_test/` auf dem Mac (inkl.
  `config.h` mit Passwort).

## 6. Nächste Schritte

1. ~~Test 5b + 6~~ erledigt 23.11. → Deckel höchstens 3 mm über der Antenne.
2. **Test 7** (Strom) → Laufzeit/Poll-Intervall festzurren (vorerst ohne Messgerät).
3. **CAD** mit zentrierter Figuren-Auflage exakt über der Antenne, kein Metall
   in der Feldmitte.
4. **Box 1** nach Plan Rev 3.x aufbauen.
5. **Phoniebox-Plugins** schreiben: Resume (5.4), LED-Ring (5.5), PiSugar,
   Leise-Zeiten, Figuren-Zuordnung (5.10) inkl. **UID-Entprellung**.
