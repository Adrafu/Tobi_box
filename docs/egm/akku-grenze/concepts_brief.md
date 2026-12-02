# Ladegrenze für den Akku: Concepts Brief (EGM Schritt 1)

Stand 02.12. · Anlass: Tobias möchte, dass die Box nicht dauernd bei 100 % am Lader steht. Eine Höchstgrenze für das Laden
(z. B. 80 %) soll einstellbar werden, möglichst bald.

## 1. Problem

Die Boxen hängen oft tagelang am Lader oder am Sockel. Seit Ein/Aus (3.19) bleibt eine Box mit Strom am Eingang immer
bereit, der Pi läuft also durch. Der Akku (PiSugar 3 Plus, 5000 mAh, LiPo) steht dann dauernd bei 100 %. Das lässt ihn
schneller altern.

## 2. Was schon feststeht (Bestand und Recherche, 02.12.)

Recherche: `research_pisugar.md` (mit Nachtrag der Projektleitung). Kurz:

- **Verbaut:** PiSugar 3 Plus, `pisugar-server` 2.4.x, meldet sich als Modell „PiSugar 3“ (`docs/betrieb/pisugar-wecker.md`, 3a).
- **Die Software-Ladegrenze des Servers wirkt beim PiSugar 3 nicht.** `set_battery_charging_range` wird angenommen und
  gespeichert, die Umschaltung läuft im Server aber nur für andere Modelle (`pisugar-core/src/lib.rs` Zeile 653, selbst
  nachgeprüft).
- **Der PiSugar 3 hat dafür einen Ladeschutz in der Firmware** („Battery Input Protection“, `set_battery_input_protect`).
  Laut Hersteller-Doku (docs.pisugar.com, I2C-Datenblatt Punkt 13) begrenzt er auf **etwa 80 %**. **Nur an oder aus**, die
  Grenze ist nicht einstellbar. Er ist ab Werk aus und **nach einem Neustart wieder aus**; er muss also bei jedem Start neu
  gesetzt werden. Ob er bei ausgeschaltetem Pi am Lader wirkt, ist nicht belegt.
- **Der Ladeschalter (`set_allow_charging`) springt bei jedem Ausschalten wieder auf „an“** (Datenblatt Punkt 3). Ein
  „Laden aus“ der Box-Software kann den Akku also nicht dauerhaft vom Laden abschneiden.
- **Laden direkt schalten** geht auch: `set_allow_charging true|false` (Bit 6 in Register 0x02). Das kann die Box-Software
  selbst nach ihrer eigenen Grenze tun. Das wirkt aber nur, solange die Box-Software läuft. Ob ein „Laden aus“ einen
  Neustart oder Stromverlust übersteht, ist nicht belegt.
- **Die Box nutzt heute** `get battery_power_plugged` für „Strom am Eingang“ (`power.py`). Der Rückfall auf
  `get battery_charging` ist gefährlich, sobald das Laden pausiert: Der meldet dann „kein Strom“ (`charging` = Strom und
  Laden erlaubt).
- **HA zeigt heute** „Akku 80 %, lädt.“, sobald Strom anliegt (`ha-oberflaeche.md` 5.1.1, Feld `lader`). Mit Grenze lädt
  die Box dort nicht mehr.

## 3. Drei Wege

| Weg | Was | Einstellbar | Wirkt bei Pi aus | Aufwand |
|---|---|---|---|---|
| **H** Hardware-Ladeschutz | Ladeschutz des PiSugar an (`bat_protect` in der Server-Konfiguration) | nur an/aus, Grenze 60–80 % fest | wahrscheinlich ja | kein Box-Code, nur Einrichtung und Messung |
| **S** Eigene Grenze in der Box | `power.py` schaltet das Laden über `set_allow_charging` nach eigener Grenze und Hysterese | ja, z. B. 80 % | nein, nur solange die Box-Software läuft; vor dem Herunterfahren Laden wieder erlauben | Box-Code, Tests, Messung |
| **H + S** | H als Grundschutz, S nur, falls H nicht reicht | | | erst H, S später |

Für alle Wege muss am Pi gemessen werden (Befehle in `research_pisugar.md`, „Am Pi zu prüfen“ und Nachtrag):

- M1: Bei welchem Stand stoppt der Ladeschutz, wann lädt er wieder?
- M2: Läuft der Pi bei gestopptem Laden aus dem Netzteil, ohne den Akku zu leeren?
- M3: Übersteht „Laden aus“ bzw. der Ladeschutz ein Herunterfahren und einen leeren Akku?
- M4: Was melden `battery_power_plugged`, `battery_charging` und `battery` bei gestopptem Laden? Wie weit springt die
  Prozentanzeige beim Umschalten?

## 4. Offene Fragen an Tobias

| Nr. | Frage | Antwort |
|---|---|---|
| L1 | Welcher Weg: H, S oder erst H und S später? | **Erst H (Hardware-Ladeschutz), dann sehen.** S nur, falls H nicht reicht (Tobias, 02.12.) |
| L2 | Grenze je Box oder für beide gleich? | **Je Box einzeln** |
| L3 | Einstellbar wo: nur `tobibox.toml` (schnell, kein Vertrag) oder auf der HA-Seite „Geräte“ (Vertragsänderung `mqtt-v1.md` / `data-model.md`, braucht Tobias' Ja)? | **Gleich in HA, Seite „Geräte“.** Die Vertragsänderung wird als Diff entworfen; übernommen erst nach Tobias' ausdrücklichem Ja |
| L4 | „Voll laden“ für eine Reise: kurz aufheben können? Wenn ja, wie und wie lange? | **Immer in HA einstellbar:** die Grenze entweder **dauerhaft** oder **nur für 24 Stunden** auf 100 % stellen (bei Weg H: Ladeschutz aus) |
| L5 | Darf die Projektleitung während AW5 lesende Befehle am Pi laufen lassen (nur `get …`, `dpkg`, Konfiguration ansehen)? | **Ja, lesend jetzt.** Die Projektleitung hat keinen SSH-Schlüssel für den Pi (nur Passwort), deshalb führt Tobias die Befehle aus |
| L6 | Ladeschutz an Box 1 von Hand einschalten und messen: wann? | **Jetzt parallel zu AW5**, Schritt für Schritt im Chat |

## 5. Grenzen

- Am Pi und in HA wird während der Abnahme AW5 nichts geändert ohne Absprache mit Tobias.
- Verträge (`docs/protocol/`, `docs/data-model.md`) ändern sich nur mit Tobias' ausdrücklicher Zustimmung.
- Der `pisugar-server` wird nicht verändert (kein eigener Build), nur über seine Befehle und seine Konfiguration genutzt.
