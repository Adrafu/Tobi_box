# Ohne Überraschung: Design-Entwurf

Rev. 1 · 04.12. · Projektleitung · Entwurf, nicht angenommen.
Grundlage: `concepts_brief.md` (Entscheidungen Ü1 bis Ü3 von Tobias, 04.12.), `fakten.md` (Bestand mit Belegstellen, Abschnitte 1 bis 9).
Bezüge: `docs/designs/box-software.md`, `docs/designs/spielen-waehrend-sync.md` (W1, Rev. 3), `docs/designs/auswahl-je-box.md`,
`docs/designs/ha-oberflaeche.md`, `docs/protocol/core-interface.md`, `docs/protocol/mqtt-v1.md`, `docs/protocol/ha-websocket-v1.md`, `docs/data-model.md`.

## 1. Ziel

Die Box spielt nur, was zu einem Tobie gehört. Hat sie nichts Passendes, sagt sie kurz, warum, und bleibt still. Kommt das Hörspiel,
während der Tobie liegt, startet es von selbst. Die Überraschungs-Serie entfällt ganz, in der Box, in HA und in den Verträgen.

Nicht Ziel: neue Funktionen für Eltern in HA; Änderungen an Lernmodus, Warteschlange „nächster neuer Tobie“ und Meldung unbekannter Tobies.

## 2. Begriffe

- **Still mit Tobie:** Ein Tobie liegt, die Box spielt nichts und wartet nicht auf ein laufendes Holen. Neuer Zustand der Sitzung (5.1).
- **Grund des Stillseins:** `unbekannt` (keine Zuordnung, auch gesperrter Tobie) oder `fehlt` (Zuordnung da, Hörspiel nicht auf der Box, Holen läuft nicht).
- **Warten auf Medien, Ziel, Ziel-Phase, offenes Ziel:** wie W1 (`spielen-waehrend-sync.md` Abschnitt 2).

## 3. Entscheidungen

### Von Tobias (04.12.)

- **Ü1 Unbekannter Tobie:** Ansage „Diesen Tobie kenne ich noch nicht.“, Ring magenta, Meldung an HA, dann still. Wird er zugeordnet, während er liegt:
  wie neu aufgelegt.
- **Ü2 Warten:** solange das Ziel geholt wird, ohne 2-Minuten-Grenze; Start ab dem ersten Track. Geht Holen nicht: Ansage „Dieses Hörspiel ist noch
  nicht auf der Box.“, dann still. Kommt es später, während der Tobie liegt: Start von selbst.
- **Ü3 Bestand:** Die vorhandene Überraschungs-Serie wird gelöscht. Tobias löscht sie selbst in HA, nach dem Bau (6.4).

### Festlegungen der Projektleitung (PL, 04.12., zur Prüfung)

- **P1 Gesperrter Tobie** (Kennung nicht lesbar): wie unbekannt, ohne Meldung an HA (heute auch keine).
- **P2 K3 bleibt:** Serie da, nur Lesezeichen-Folge oder -Track fehlt: warten, nach 2 Minuten oder bei `ende` die nächste vorhandene Folge (W1 K3).
  Ü2 gilt nur, wenn vom Tobie gar nichts spielbar ist. Begründung: Hier gibt es etwas Richtiges zu hören, und Tobias hat K3 so entschieden.
- **P3 Hauptknopf im Stillsein:** wiederholt die Ansage (`unbekannt` bzw. `fehlt`), höchstens alle 10 s (wie Ton `holen` im Warten, E6).
- **P4 Ring im Stillsein:** `unbekannt` wie heute (magenta, 1 s), danach wie `fehlt`: schwaches Glühen wie in der Pause. Der Ring zeigt so, dass die Box
  wach ist und den Tobie gesehen hat.
- **P5 Bibliothek beim Auflegen noch nicht geladen** (Start): Die Sitzung entscheidet erst bei `BibliothekGeladen` (still, ohne Ton). Heute spielt sie sofort
  die Überraschung.
- **P6 Zuordnung entfernt, während der Tobie spielt:** Die Box spielt weiter, bis er abgehoben wird (kein Abbruch mitten im Hörspiel). Beim nächsten Auflegen gilt Ü1.
- **P7 Übergang:** Die Box liest `typ = "ueberraschung"` weiter ohne Fehler, behandelt solche Serien aber wie normale Serien. HA legt keine mehr an und
  schickt den Grund `immer` nicht mehr. So passt jede Reihenfolge des Einspielens (Box und HA einzeln).

## 4. Ablauf im Überblick

1. Tobie aufgelegt, keine Zuordnung: Meldung an HA, Ton `unbekannt`, Ring magenta, **still** (`unbekannt`).
2. Zuordnung kommt (`KonfigGeladen`), Tobie liegt: wie neues Auflegen mit dieser Zuordnung (weiter mit 3).
3. Zuordnung da, Hörspiel da: spielt wie heute.
4. Zuordnung da, Hörspiel fehlt, nicht „stumm“: Warten wie W1 (Antwortfrist 5 s still; bei `laeuft` Ton `holen`, Ring `laedt`). Gewartet wird, **solange
   die Ziel-Phase läuft**. Der erste Track da: spielt.
5. Holen geht nicht oder endet, ohne dass etwas da ist: Ton `fehlt`, **still** (`fehlt`). `app` behält das offene Ziel (W1 6.3).
6. Startet später eine Ziel-Phase für dieses Ziel (`ZielHolen(laeuft)`), während der Tobie liegt: wieder Warten (Ring `laedt`, kein Ton). Kommt das
   Hörspiel: Ton `holen`, spielt (S3 neu).

## 5. Box

### 5.1 Sitzung: Zustand „still“

Neuer Modus der Sitzung `still` mit Feld `still_grund` (`unbekannt` | `fehlt`) und dem Ziel (bei `fehlt`). Kein Abspielen, kein Zeiger, keine Sitzung in „Gehört“.
`ZustandMelden` und `SitzungGeaendert` melden `still` als `pausiert` nach außen (MQTT unverändert, wie W1 Abschnitt 9).

### 5.2 Zeilen der Tabelle „Wiedergabe-Sitzung“ (neu oder geändert)

| Zustand | Ereignis | Aktion | neuer Zustand |
|---|---|---|---|
| `leer`, `pausiert`, `beendet` | `PLACED`, keine Zuordnung (oder gesperrt), nicht Lernmodus | `Melden("unbekannt")` (nicht bei gesperrt), `TonSpielen("unbekannt")`, Ring magenta | `still` (`unbekannt`) |
| `leer`, `pausiert`, `beendet` | `PLACED`, Bibliothek noch nicht geladen | nichts; Entscheidung bei `BibliothekGeladen` (P5) | wartet auf Bibliothek |
| Warten | `ZielHolen(ende)` oder Antwortfrist abgelaufen, Ziel fehlt weiter, Serie fehlt oder Folgen-Ziel fehlt | `holen` löschen, `TonSpielen("fehlt")` | `still` (`fehlt`) |
| Warten | `ZielHolen(ende)` oder **2 Minuten**, nur Lesezeichen fehlt (K3) | nächste vorhandene Folge (wie W1) | `spielt` |
| Warten | Frist 2 Minuten (Serie oder Folgen-Ziel fehlt) | **entfällt** (Ü2): weiter warten, solange `laeuft` | Warten |
| `still` (`unbekannt`) | `KonfigGeladen`, Zuordnung für diesen Tobie jetzt da | wie `PLACED` mit der Zuordnung (B3) | je nach Ziel |
| `still` (`unbekannt`) | Entsperrt (Kennung jetzt lesbar) | wie `PLACED` mit der Kennung | je nach Ziel |
| `still` (`fehlt`) | `ZielHolen(laeuft)` für dieses Ziel | Ring `laedt`, kein Ton, kein neuer `SyncBedarf` | Warten |
| `still` (`fehlt`) | `BibliothekGeladen`, Ziel jetzt da, nicht „stumm“ | `TonSpielen("holen")`, Abspielen ab Lesezeichen (S3 neu) | `spielt` |
| `still` (`fehlt`) | `KonfigGeladen`, Zuordnung zeigt jetzt anders | wie `PLACED` mit der neuen Zuordnung | je nach Ziel |
| `still` | Hauptknopf kurz | Ansage wiederholen, höchstens alle 10 s (P3) | `still` |
| `still` | `REMOVED` | nichts zu speichern | `leer` |
| `still` | `StummBeginnt` | nichts | `still` |
| `still`, „stumm“ | `BibliothekGeladen`, Ziel jetzt da | nicht starten (E8); der nächste Hauptknopf spielt | `pausiert` mit Ziel |
| `spielt`, `pausiert` | `KonfigGeladen`, Zuordnung entfernt | weiter wie bisher (P6) | unverändert |
| beliebig | `PLACED` mit Zuordnung, Folgen-Tobie, Lesezeichen-Track fehlt und kein weiterer Track (heute `folge_fehlt` mit Überraschung, `fakten.md` D) | wie Folgen-Ziel fehlt: Warten, sonst `still` (`fehlt`) | Warten / `still` |

Entfällt: alle Zeilen mit „Überraschung“, „Rückfall“ auf die Überraschung, S3 aus der Überraschung (`spielt`, `beendet`, `pausiert` still tauschen), die Prüfung
„Rückfall erkennen“, `ueberraschung_fehlt`.

Unter „stumm“: Ton `unbekannt` und `fehlt` werden zu `hinweis` (`_TOENE_UNTER_STUMM`). Kein Warten (E8), sofort `still` (`fehlt`) ohne `SyncBedarf` mit Ziel.

Dienst-Neustart oder Start durch Strom mit liegendem Tobie (Entscheidung G): unbekannt → `still` ohne Ton; Ziel fehlt → `pausiert` mit Ziel, kein Warten.

### 5.3 Töne und Ring

- Ton `unbekannt`: neuer Text „Diesen Tobie kenne ich noch nicht.“ (`make_sprache.py`, `toene-liste.md`).
- Neuer Ton `fehlt`: „Dieses Hörspiel ist noch nicht auf der Box.“ (`events.TonSpielen`, `make_sounds.py`, `make_sprache.py`, `lautheit.json`, Tests).
- Ring: `still` (`unbekannt`) magenta wie heute, danach schwaches Glühen wie Pause; `still` (`fehlt`) schwaches Glühen. Vorrang wie Pause.

### 5.4 Bibliothek, Prüfung, Status

- `library`: `typ = "ueberraschung"` wird gelesen, aber wie `normal` behandelt (P7). Status der Überraschung (`keine`, `mehrere`, `leer`) und `ueberraschung_ungueltig` entfallen.
- `selftest`: Prüfpunkt „Überraschungs-Serie“ entfällt; `medien` prüft nur noch „Medienordner lesbar“.
- `cli status`: Zeile zur Überraschung entfällt.
- `auswahl` (Box): Grund `immer` bleibt lesbar (P7), wird aber wie `tobie` behandelt; `immer_passt_nicht` entfällt.

### 5.5 `idle`, `app`, `sync`

Keine neue Logik. `ZielHolen` wie W1. Die Frist von 2 Minuten bleibt nur für K3 (P2). Das offene Ziel (W1 6.3) bleibt; mit ihm startet ein späterer Lauf die
Ziel-Phase, deren `laeuft` die Sitzung aus `still` (`fehlt`) wieder ins Warten holt.

## 6. HA

### 6.1 Auswahl

`auswahl.py`: Stufe `immer` entfällt. Grund `immer` wird nicht mehr geschickt. Fehlercode `ueberraschung_immer` entfällt.

### 6.2 Medien und Dienste

- `serie/create` und Dienst `serie_anlegen`: kein `typ` mehr (immer `normal`); `ueberraschung_existiert` entfällt.
- `folge/verschieben`: Ausnahme „Überraschung nur für Admins“ entfällt.
- `hub.py`, `lernmodus.py`: Verbot „Ziel ist die Überraschung“ entfällt (es gibt keine mehr).
- Papierkorb eines Tobies oder einer Serie mit Zuordnung: Status `ueberraschung` in der Antwort entfällt.

### 6.3 Oberfläche

Entfällt: Banner (fehlt, mehrere, leer), Knopf „Überraschungs-Serie anlegen“, Marke „Überraschung“, Filter in Technik, Suche, Online-Suche und Zielwahl.
Neue Texte:
- Papierkorb eines Tobies mit Zuordnung: „Die Box kennt diesen Tobie danach nicht mehr.“
- Verschieben der Folge eines Folgen-Tobies: „Dieser Tobie findet seine Folge dann nicht mehr, bis sie zurück ist.“

### 6.4 Bestand (Ü3)

Nach dem Einspielen von Box und HA löscht Tobias die Überraschungs-Serie in HA wie jede andere Serie (Papierkorb). Agents und Projektleitung löschen nichts.

## 7. Änderungen an Verträgen (nur mit Zustimmung von Tobias)

- **`core-interface.md`:** Sitzungstabelle (5.2), Modus `still`, `TonSpielen` `fehlt`, Text Ton `unbekannt`, `ueberraschung_fehlt` entfällt, Zeilen zu S3 und
  zum Rückfall (W1), Abschnitt 9 (Fälle), `Gesperrt`.
- **`data-model.md`:** `serie.json` `typ` (nur `normal`; `ueberraschung` wird gelesen wie `normal`, P7), Regeln 14 und 25, die Zeilen zur Überraschung
  (Fehlerton, genau eine), `zuordnungen` (unbekannt und gesperrt spielen nichts).
- **`mqtt-v1.md`:** Auswahl-Grund `immer` entfällt (Empfänger lesen ihn noch, P7).
- **`ha-websocket-v1.md`:** `serie/create` ohne `typ`, Fehlercodes `ueberraschung_existiert` und `ueberraschung_immer` entfallen, `folge/verschieben`.
- **`reader-v1.md`:** Entsperren: „wie neu aufgelegt“ statt „beendet die Überraschung“.
- **Designs:** `box-software.md` (Sitzungstabelle, Töne, CUJs), `spielen-waehrend-sync.md` Rev. 4 (Rückfall, S3, S5, 2 Minuten nur für K3, R5 entfällt),
  `auswahl-je-box.md` (Stufe `immer`, P4, `kein_platz` durch die Überraschung), `ha-oberflaeche.md` (Banner, Anlegen, Verschieben).

## 8. Tests (Auszug)

- **Kern:** jede Zeile aus 5.2; unbekannt und gesperrt ohne Spiel; `KonfigGeladen` im Stillsein startet (B3); Warten ohne 2-Minuten-Grenze; K3 mit 2 Minuten;
  `still` (`fehlt`) und spätere Ziel-Phase; Start aus `still` mit Ton `holen`; „stumm“; Hauptknopf höchstens alle 10 s; Neustart mit liegendem Tobie;
  Folgen-Tobie ohne weiteren Track.
- **Bibliothek:** `typ = "ueberraschung"` wie normal; kein Status mehr.
- **HA:** Auswahl ohne `immer`; Anlegen ohne `typ`; Oberfläche ohne Banner und Knopf (jsdom).
- **CUJ:** neuer Tobie auflegen, zuordnen, während er liegt: Ansage, still, dann Hörspiel (ggf. Warten). Hörspiel fehlt offline: Ansage `fehlt`, still; Netz
  zurück: Ziel-Phase, Start mit Ton `holen`.
- Bestehende Tests mit der Überraschung (rund 30 Dateien Box, 10 HA, `fakten.md` Abschnitt 8) werden angepasst oder entfallen.

## 9. Risiken und offene Punkte

- **R1 Langes Warten über das Relais:** Ohne 2-Minuten-Grenze kann ein Kind minutenlang den Kometen sehen. Gewollt (Ü2); der Hauptknopf gibt Ton `holen`.
- **R2 Stillsein ohne Ende:** Ein Tobie im Stillsein bleibt still, bis er abgehoben wird oder sein Hörspiel kommt. Der Leerlauf (Abschalten) zählt `still` wie
  `pausiert`.
- **R3 Ältere Box mit neuem HA:** Ohne Überraschung spielt eine alte Box bei unbekannten Tobies den Fehlerton. Darum zuerst die Box einspielen (P7).
- **R4 Abnahme W1:** Die Schritte zum Rückfall (W1-4 Schritte 4 und 5) prüfen wir nach diesem Bau neu.

## 10. Arbeitspakete (Vorschlag)

- **Ü-0 Verträge** (nach Freigabe durch Tobias): Haiku je Datei, PL prüft.
- **Ü-1 Box** (Sonnet): Sitzung, Töne, Ring, Bibliothek, Prüfung, Status.
- **Ü-2 HA** (Sonnet): Auswahl, Medien, Dienste, Oberfläche, Übersetzungen.
- **Ü-3 Abnahme** am Pi mit Tobias, zusammen mit dem Rest von W1-4; danach löscht Tobias die Überraschungs-Serie (Ü3).

Reihenfolge: Ü-0, dann Ü-1, Box einspielen, dann Ü-2.
