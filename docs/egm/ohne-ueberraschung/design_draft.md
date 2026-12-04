# Ohne Überraschung: Design-Entwurf

Rev. 2 · 04.12. · Projektleitung · Entwurf, nicht angenommen.
Grundlage: `concepts_brief.md` (Ü1 bis Ü3), `resolve.md` (Ü4 bis Ü6 von Tobias, PL-Festlegungen zu OB1 bis OB16 und OH1 bis OH15), `fakten.md`.
Bezüge: `docs/designs/box-software.md`, `docs/designs/spielen-waehrend-sync.md` (W1, Rev. 3), `docs/designs/auswahl-je-box.md`,
`docs/designs/ha-oberflaeche.md`, `docs/protocol/core-interface.md`, `docs/protocol/mqtt-v1.md`, `docs/protocol/ha-websocket-v1.md`,
`docs/protocol/reader-v1.md`, `docs/data-model.md`.

**Rev. 2 gegenüber Rev. 1:** kein neuer Modus, sondern Felder (OB3); eigener Ring blau pulsierend (Ü4); eigene Ansage für gesperrte Tonies (Ü5);
Selbststart auch unter „leiser“ (Ü6); jedes Ende des Wartens ohne Spielen endet im Stillsein (OB1); Warten auf Konfiguration und Bibliothek (OB2);
Ton `fehlt` einmal je Auflegen, Sicherheitsnetz 10 min, K3-Frist ab Wechsel der Art (OB5); Hauptknopf fragt neu an (OB16); Statuszeile in HA (OH7);
Reihenfolge Box vor HA als Pflicht (OH2); Oberfläche nach der echten Seite (OH1); Verträge als Tabelle (OB10, OH6).

## 1. Ziel

Die Box spielt nur, was zu einem Tobie gehört. Hat sie nichts Passendes, sagt sie kurz, warum, pulsiert blau und bleibt still. Kommt das Hörspiel
oder die Zuordnung, während der Tobie liegt, startet es von selbst. Die Überraschungs-Serie entfällt ganz, in der Box, in HA und in den Verträgen.

Nicht Ziel: Änderungen an Lernmodus, Vormerkung „nächster neuer Tobie“ und Meldung unbekannter Tobies.

## 2. Begriffe

- **Stillsein:** Ein Tobie liegt, die Box spielt nichts und holt nicht gerade sein Ziel. Kein eigener Modus: `pausiert` (unter „stumm“ `gehalten`) mit
  `still_grund` gesetzt.
- **Grund des Stillseins** (`still_grund`): `ohne_zuordnung` (Kennung gelesen, keine Zuordnung), `gesperrt` (Kennung nicht lesbar), `fehlt` (Zuordnung da,
  Hörspiel nicht auf der Box, Holen läuft nicht).
- **Warten auf Medien, Ziel, Ziel-Phase, offenes Ziel:** wie W1 (`spielen-waehrend-sync.md` Abschnitt 2).

## 3. Entscheidungen

### Von Tobias (04.12.)

- **Ü1 Tobie ohne Zuordnung:** Ansage „Diesen Tobie kenne ich noch nicht.“, Ring kurz magenta, Meldung an HA, dann still. Wird er zugeordnet, während er
  liegt: wie neu aufgelegt.
- **Ü2 Warten:** solange das Ziel geholt wird, ohne 2-Minuten-Grenze; Start ab dem ersten Track. Geht Holen nicht: Ansage „Dieses Hörspiel ist noch
  nicht auf der Box.“, dann still. Kommt es später, während der Tobie liegt: Start von selbst.
- **Ü3 Bestand:** Die Überraschungs-Serie wird gelöscht, von Tobias selbst in HA (6.4).
- **Ü4 Ring im Stillsein:** blau pulsierend, bis der Tobie zugeordnet ist bzw. bis sein Hörspiel da ist.
- **Ü5 Gesperrter Tonie:** Ansage „Diesen Tobie kann ich nicht lesen.“, dann still, keine Meldung an HA.
- **Ü6 Selbststart unter „leiser“:** ja, mit der leisen Lautstärke. Nie unter „stumm“, nie im Lernmodus, nie nach Neustart oder Start durch Strom.

### Festlegungen der Projektleitung (PL, 04.12.)

- **P2 K3 bleibt:** Serie da, nur Lesezeichen-Folge oder -Track fehlt: warten, nach 2 Minuten oder bei `ende` die nächste vorhandene Folge. Die
  2 Minuten zählen ab dem Moment, in dem die Art zu „nur Lesezeichen fehlt“ wird (OB5). Ü2 gilt nur, wenn vom Tobie nichts spielbar ist.
- **P3 Hauptknopf im Stillsein:** wiederholt die Ansage, höchstens alle 10 s (die erste Ansage zählt mit). Bei `fehlt` fragt er zusätzlich neu an (OB16).
- **P5 Daten noch nicht da:** siehe 5.2, Block „Auflegen“ (OB2, OH9).
- **P6 Zuordnung entfernt, während der Tobie spielt:** Die Box spielt weiter, bis er abgehoben wird.
- **P7 Übergang:** Box und HA lesen `typ = "ueberraschung"` wie `normal`. Die Box liest den Auswahl-Grund `immer` wie `tobie`. **Reihenfolge ist Pflicht**:
  erst alle Boxen im Einsatz neu (Box 2 ist noch nicht im Einsatz und bekommt den neuen Stand vorher), dann HA (OH2).
- **P8 Selbststart** nur, wenn auch der Hauptknopf jetzt spielen dürfte (Gute Nacht, Lernmodus und Konflikte im Kern sperren) (OB6).
- **P9 Ton `fehlt` einmal je Auflegen** (`still_angesagt`); spätere Wechsel ins Stillsein ohne Ton (OB5).

## 4. Ablauf im Überblick

1. Tobie aufgelegt, Konfiguration da, keine Zuordnung: Meldung an HA, Ton `unbekannt`, Ring kurz magenta, dann blau pulsierend, Stillsein `ohne_zuordnung`.
2. Zuordnung kommt (`KonfigGeladen`), Tobie liegt: wie neues Auflegen mit dieser Zuordnung (weiter mit 3).
3. Zuordnung da, Hörspiel da: spielt wie heute.
4. Zuordnung da, Hörspiel fehlt, nicht „stumm“: Warten wie W1 (Antwortfrist 5 s still; bei `laeuft` Ton `holen`, Komet `laedt`). Gewartet wird, solange die
   Ziel-Phase läuft (Sicherheitsnetz 10 min ohne neue Datei). Der erste Track da: spielt.
5. Holen geht nicht oder endet, ohne dass etwas spielbar ist: Ton `fehlt` (einmal je Auflegen), blau pulsierend, Stillsein `fehlt`. `app` behält das offene Ziel (W1 6.3).
6. Startet später eine Ziel-Phase für dieses Ziel (`ZielHolen(laeuft)`): wieder Warten (Komet, kein Ton). Kommt das Hörspiel: Ton `holen`, spielt.
7. Das gilt nur, solange die Box an ist: Das Stillsein zählt im Leerlauf wie `pausiert`, die Box schaltet nach der Leerlaufzeit ab.

## 5. Box

### 5.1 Sitzung: Felder

Neue Felder im Zustand der Sitzung: `still_grund` (s. 2), `still_ziel` (das Ziel bei `fehlt`), `still_angesagt` (bool, je Auflegen), `still_ton_zuletzt`
(Zeit), `wartet_daten` (bool, seit Zeit). `modus` bleibt `pausiert` bzw. `gehalten`. Der Eintritt ins Stillsein löscht `ziel`, `serie_id`, `datei`, Index,
Track und Position (wie `_warten_beginnen`, OB9). Abheben und jedes neue Auflegen löschen alle `still_*`-Felder. `ZustandMelden` bekommt `still`
(`still_grund` oder `None`) für Ring und Status. Der Hilfsname `_still` (Antwortfrist) wird umbenannt.

### 5.2 Zeilen der Tabelle „Wiedergabe-Sitzung“

**Auflegen**

| Zustand | Ereignis | Aktion | neuer Zustand |
|---|---|---|---|
| `leer`, `pausiert`, `beendet` | `PLACED`, Konfiguration noch nicht geladen | nichts melden, nichts ansagen; `wartet_daten` | `pausiert` (wartet) |
| `leer`, `pausiert`, `beendet` | `PLACED`, Kennung gelesen, keine Zuordnung, nicht Lernmodus | `Melden("unbekannt")`, `TonSpielen("unbekannt")` | Stillsein `ohne_zuordnung` |
| `leer`, `pausiert`, `beendet` | `PLACED` gesperrt (Kennung nicht lesbar) | `TonSpielen("gesperrt")`, keine Meldung | Stillsein `gesperrt` |
| `leer`, `pausiert`, `beendet` | `PLACED`, Zuordnung da, Bibliothek noch nicht geladen | `wartet_daten` | `pausiert` (wartet) |
| `pausiert` (wartet) | `KonfigGeladen` oder `BibliothekGeladen`, jetzt beides da | wie `PLACED` | je nach Fall |
| `pausiert` (wartet) | 15 s seit dem Auflegen (Takt) | entscheiden mit dem, was da ist; ohne Bibliothek gilt das Ziel als fehlend → Warten | je nach Fall |
| `leer`, `pausiert`, `beendet` | `PLACED`, Ziel fehlt, nicht „stumm“ | Warten wie W1 | Warten |
| `leer`, `pausiert` | `PLACED`, Ziel fehlt, „stumm“ | `TonSpielen("hinweis")`, `SyncBedarf` ohne Ziel (E8) | `gehalten`, Stillsein `fehlt` |
| Neustart, Start durch Strom | Tobie liegt, keine Zuordnung oder Ziel fehlt | kein Ton (Entscheidung G); bei `ohne_zuordnung` `Melden` | Stillsein, Selbststart gesperrt (Ü6) |
| beliebig | `PLACED` desselben Tobies mit neuer Vorgangs-ID im Stillsein | keine zweite Ansage, keine zweite Meldung | unverändert |
| beliebig | `PLACED` eines anderen Tobies | `still_*` löschen, wie heute | je nach Tobie |

**Warten** (W1, geändert)

| Zustand | Ereignis | Aktion | neuer Zustand |
|---|---|---|---|
| Warten | Frist 2 Minuten | nur bei K3 (Beginn beim Wechsel der Art); sonst entfällt | `spielt` (nächste Folge) |
| Warten | 10 min ohne neue Datei des Ziels | wie `ZielHolen(ende)` | s. nächste Zeile |
| Warten | `ZielHolen(ende)` oder Antwortfrist abgelaufen, nichts spielbar (Serie fehlt, Folgen-Ziel fehlt, Folgen-Tobie ohne weiteren Track) | `holen` löschen; `TonSpielen("fehlt")`, wenn noch nicht angesagt | Stillsein `fehlt` |
| Warten | `ZielHolen(ende)`, nur Lesezeichen fehlt (K3) | nächste vorhandene Folge | `spielt` |
| Warten | `StummBeginnt`, `LernenGeaendert(True)`, `HerunterfahrenAngefordert`, `DienstEndet` | Warten beenden ohne Ton | Stillsein `fehlt` (unter „stumm“ `gehalten`) |
| Warten | `KonfigGeladen`, Zuordnung entfernt | `Melden("unbekannt")`, `TonSpielen("unbekannt")` | Stillsein `ohne_zuordnung` |
| Warten | `KonfigGeladen`, Zuordnung zeigt anders / gleich | wie W1 | wie W1 |

**Stillsein**

| Zustand | Ereignis | Aktion | neuer Zustand |
|---|---|---|---|
| Stillsein `ohne_zuordnung` | `KonfigGeladen`, Zuordnung für diesen Tobie jetzt da | wie `PLACED` mit der Zuordnung (B3) | je nach Ziel |
| Stillsein | `KonfigGeladen` ohne Änderung für diesen Tobie | nichts | unverändert |
| Stillsein `fehlt` | `KonfigGeladen`, Zuordnung zeigt anders | wie `PLACED` mit der neuen Zuordnung | je nach Ziel |
| Stillsein `fehlt` | `KonfigGeladen`, Zuordnung entfernt | `TonSpielen("unbekannt")`, `Melden("unbekannt")` | Stillsein `ohne_zuordnung` |
| Stillsein `fehlt` | `ZielHolen(laeuft)` für `still_ziel` | Komet, kein Ton, Frist wie W1 (Sicherheitsnetz); sofort prüfen, ob schon spielbar | Warten |
| Stillsein `fehlt` | `ZielHolen` für ein anderes Ziel, `ZielHolen(vorgemerkt)` | nichts | unverändert |
| Stillsein `fehlt` | `BibliothekGeladen`, Ziel jetzt spielbar, Selbststart erlaubt (Ü6, P8) | `TonSpielen("holen")`, Abspielen ab Lesezeichen | `spielt` |
| Stillsein `fehlt` | `BibliothekGeladen`, Ziel jetzt spielbar, Selbststart gesperrt | Ziel still setzen; der nächste Hauptknopf spielt | `pausiert` mit Ziel |
| Stillsein `fehlt` | `BibliothekGeladen`, Serie jetzt da, nur Lesezeichen fehlt | wie `PLACED` (K3) | Warten |
| Stillsein | Hauptknopf kurz, nicht Lernmodus | Ansage wiederholen (höchstens alle 10 s); bei `fehlt` zusätzlich `SyncBedarf("ziel_fehlt", ziel)` | unverändert / Warten |
| Stillsein | Hauptknopf im Lernmodus, Vor, Zurück, `FolgeZuEnde`, `TrackWechsel`, `PlayerFehler`, Kopfhörer, Gute Nacht | nichts (Player-Ereignisse sind veraltet) | unverändert |
| Stillsein | `LernenGeaendert(True)` | nichts; Ende des Lernwartens wie Auflegen | unverändert |
| Stillsein | `REMOVED` | `still_*` löschen | `pausiert` |
| Stillsein `gehalten` („stumm“) | `StummEndet` | Ziel inzwischen spielbar: `pausiert` mit Ziel; sonst Stillsein | `pausiert` |
| `spielt`, `pausiert` | `KonfigGeladen`, Zuordnung entfernt | weiter wie bisher (P6) | unverändert |

Entfällt: alle Zeilen mit „Überraschung“, der Rückfall auf die Überraschung, S3 aus der Überraschung, „Rückfall erkennen“, `ueberraschung_fehlt`,
`_ziel_still_vorbereiten`, der Fehlerton-Zweig beim Auflegen. Die W1-Zeilen „`pausiert`: still tauschen“ und K9 gelten nur für echtes `pausiert` mit Hörspiel,
nicht für das Stillsein. Fehlerton bleibt für Player-Fehler und `serie_leer`.

Protokoll: neues Ereignis `session still` mit `grund` und, bei `fehlt`, dem Ende-Grund der Ziel-Phase (`nicht_in_auswahl`, `offline` …).

### 5.3 Töne und Ring

- Ton `unbekannt`: neuer Text „Diesen Tobie kenne ich noch nicht.“
- Neuer Ton `gesperrt`: „Diesen Tobie kann ich nicht lesen.“
- Neuer Ton `fehlt`: „Dieses Hörspiel ist noch nicht auf der Box.“
- Alle drei in `events.TonSpielen`, `make_sounds.py`, `make_sprache.py`, `lautheit.json`, `toene-liste.md`; in `_TOENE_UNTER_STUMM` (werden zu `hinweis`).
- **Ring `still`** (Ü4): blau, langsam pulsierend (atmend), gedämpft wie `laedt` (12 bis 25 %, in „leiser“ und Gute Nacht 3 bis 5 %), solange
  `ZustandMelden.still` gesetzt ist. Unterscheidet sich vom Kometen `laedt` (umlaufender Punkt = es wird geholt). Vorrang wie `laedt`. Davor beim
  Auflegen ohne Zuordnung wie heute 1 s magenta. Auch im Leerlauf mit liegendem Tobie. Unter „stumm“ wie heute (kein Pulsieren).

### 5.4 Bibliothek, Prüfung, Status

- `library`: `typ = "ueberraschung"` wird gelesen wie `normal` (P7). Status der Überraschung und `ueberraschung_ungueltig` entfallen.
- `selftest`: Prüfpunkt „Überraschungs-Serie“ entfällt; `medien` prüft „Medienordner lesbar“.
- `cli status`: Zeile zur Überraschung entfällt.
- `auswahl` (Box): Grund `immer` gelesen wie `tobie` (P7); `immer_passt_nicht` entfällt, `kein_platz` nur aus der Platzrechnung.
- Status an HA: neues optionales Feld `still` (`ohne_zuordnung` | `gesperrt` | `fehlt`), bei `fehlt` mit `serie` und `folge` des Ziels (OH7).

### 5.5 `idle`, `app`, `sync`

Keine neue Logik. `ZielHolen` wie W1. Das offene Ziel bleibt (W1 6.3); mit ihm startet ein späterer Lauf die Ziel-Phase, deren `laeuft` die Sitzung aus dem
Stillsein ins Warten holt. Der Hauptknopf im Stillsein `fehlt` stellt die Anfrage neu; die Sperre je Ziel in `idle` bremst.

## 6. HA

### 6.1 Auswahl

`auswahl.py`: Stufe `immer` und die `typ`-Ausnahmen entfallen; Grund `immer` wird nicht mehr geschickt; `ueberraschung_immer` entfällt. Ergibt die Rechnung keine
Einträge, zeigt „Auf den Boxen“ „Keine Einträge in der Auswahl“ statt des alten Stands; veröffentlicht wird weiterhin nichts (OH3).

### 6.2 Medien und Dienste

- `typ` bleibt Pflichtfeld in `serie.json`; HA schreibt `normal` und liest `ueberraschung` wie `normal`.
- `serie/create` und `serie_anlegen` nehmen `typ` weiter an, gültig ist nur `normal` (nicht additiv vermeiden); `ueberraschung_existiert` entfällt.
- `folge/verschieben`: Ausnahme „Überraschung nur für Admins“ entfällt. `hub.py`, `lernmodus.py`: Verbot „Ziel ist die Überraschung“ entfällt.
- `serien/list`: Feld `ueberraschung` entfällt (siehe 7, nicht additiv).

### 6.3 Oberfläche (echte Seite: `tobibox-app.js`, `texte.js`, `seiten/*`)

| Stelle | Änderung |
|---|---|
| `texte.js:100`, `:128` | Fehlertexte `ueberraschung_immer`, `ueberraschung_existiert` entfallen |
| `texte.js:1193`, `:1196` | `grund.immer`, `plakette.immer` entfallen |
| `serie.js:231-239`, `:312`, `:384`, `:567` | Sonderfälle der Überraschung (Zielwahl, Häkchen) entfallen |
| `technik.js:278`, `tobies.js:357`, `online.js:50` | Filter `typ !== 'ueberraschung'` entfallen |
| Statuszeile (`texte.js` Status, `geraete.js`) | drei neue Sätze für `still` (OH7): „{Box}: Ein Tobie liegt auf, die Box kennt ihn noch nicht.“, „{Box}: Ein Tobie liegt auf, den die Box nicht lesen kann.“, „{Box}: „{Serie}“ ist noch nicht auf der Box.“ |
| `tobibox-panel.js` | Agent prüft, ob die Seite noch geladen wird; wenn nicht, wird sie mit ihren Tests entfernt (eigener Commit) |

Die vorhandenen Texte zu Papierkorb und „Diesen Tobie vergessen“ (`texte.js:341-345`, `:1071-1076`) stimmen nach dem Umbau und bleiben.

### 6.4 Bestand (Ü3), Checkliste für Tobias

Gleich nach dem Einspielen von HA (ein Zeitpunkt):
1. In HA prüfen, ob Tobies auf die Überraschungs-Serie oder eine ihrer Folgen zeigen; wenn ja, neu zuordnen.
2. Die Serie in den Papierkorb legen.
3. Alte „Gehört“-Einträge der Serie bleiben und erscheinen wie bei jeder gelöschten Serie.

## 7. Änderungen an Verträgen (nur mit Zustimmung von Tobias)

| Vertrag | Änderung | additiv |
|---|---|---|
| `core-interface.md` | Sitzungstabelle (5.2), Felder `still_*`, `ZustandMelden.still`, Töne `gesperrt` und `fehlt`, Text `unbekannt`, `ueberraschung_fehlt` entfällt, Zuordnungsregeln (691-703), Lernen-Ablehnung (1186-1206), `Gesperrt` (1233), Prüfung `medien` (1716 ff.), Tonliste, `Serie.typ` (314), S3/Rückfall-Zeilen (17, 1543-1544, 1556-1559) | intern |
| `data-model.md` | `serie.json` `typ` (nur `normal` geschrieben, `ueberraschung` gelesen wie `normal`), Regeln 14 und 25, Zeilen zur Überraschung (794-800, 457, 1274-1276), `zuordnungen` (513-514) | ja |
| `mqtt-v1.md` | Status-Feld `still` (neu, optional); Grund `immer` wird nicht mehr gesendet (Box liest ihn weiter); Texte 234, 586, 680, 723, 733 (Box-Verhalten bei unbekanntem Tobie, Ablehnung, Lernmodus) | ja |
| `ha-websocket-v1.md` | `serien/list.ueberraschung` entfällt; `serie/create` `typ` nur `normal`; Fehlercodes `ueberraschung_existiert`, `ueberraschung_immer` entfallen; `folge/verschieben` (110, 755-766) | **nein** (Feld und Codes entfallen; einziger Nutzer ist die eigene Seite, gleich mit eingespielt) |
| `reader-v1.md` | 447-449: Entsperren gilt als neues Auflegen | ja |
| Designs | `box-software.md` (Sitzungstabelle, Töne, Ring, CUJs), `spielen-waehrend-sync.md` Rev. 4 (Rückfall, S3, S5, 2 Minuten nur K3, R5 entfällt, E8, 7.4), `auswahl-je-box.md` (Stufe `immer`, P4, `kein_platz`), `ha-oberflaeche.md` (Banner, Anlegen, Verschieben, Statuszeile) | – |
| Betrieb und Werkzeuge | `docs/timing.md:58`, `docs/betrieb/` (`mac-prototyp.md`, `toene-liste.md`, `pi-installation.md`, `auswahl-je-box.md`), `homeassistant/README.md`, `box/sounds/sprache/README.md`, `box/lautheit.json`, `box/tools/lautheit.py`, `box/tools/make_sprache.py`, `.gitignore`, Beispiel-Medien `box/medien-beispiel/ueberraschung/` | – |

Ü-0 (Haiku) sucht dazu jede weitere Fundstelle mit `grep -i berraschung` und legt die vollständige Liste vor.

## 8. Tests

- **Kern:** eine Tabelle „Zeile aus 5.2 → Test“ im Testmodul; jede Zeile mit mindestens einem Test. Zusätzlich:
  - Invariantentest über zufällige Ereignisfolgen: Stillsein ⇒ `figur` gesetzt, keine Zeigerfelder, kein `medien_ziel`; nie `Abspielen` einer fremden Serie;
    nie Fehlerton aus Auflegen oder Warten-Ende.
  - Nach außen: `ZustandMelden.sitzung` ist nie ein neuer Wert; `still` gesetzt genau im Stillsein.
  - Kein `ZeigerSpeichern` für einen vorigen Tobie (OB9). Ton `fehlt` einmal je Auflegen über mehrere gescheiterte Läufe (P9). K3-Frist ab Wechsel der Art.
- **Ring:** `still` blau pulsierend, gedämpft, Vorrang, Leerlauf, „stumm“.
- **`app`** mit echter `ZielVermittlung`: offenes Ziel überlebt `regel`, `offline`; Stillsein → Ziel-Phase → Warten → Start (CUJ).
- **Bibliothek, Auswahl:** `typ = "ueberraschung"` wie `normal`; Grund `immer` wie `tobie`.
- **HA:** Auswahl ohne `immer`; leere Rechnung; `serie/create` nur `normal`; Statuszeile (jsdom); keine Überraschungs-Sonderfälle in der Seite.
- **Suchtest:** `ueberraschung` kommt in `box/src` und `homeassistant/custom_components` nur noch an den P7-Stellen vor.
- **CUJ:** neuer Tobie: auflegen, zuordnen, während er liegt: Ansage, Pulsieren, dann Hörspiel (ggf. Warten). Hörspiel fehlt offline: Ansage `fehlt`, Pulsieren;
  Netz zurück: Ziel-Phase, Komet, Start mit Ton `holen`.

## 9. Risiken und offene Punkte

- **R1 Langes Warten über das Relais:** Ohne 2-Minuten-Grenze kann ein Kind minutenlang den Kometen sehen. Gewollt (Ü2); der Hauptknopf gibt Ton `holen`.
- **R2 Stillsein bis zum Abschalten:** Die Box schaltet im Leerlauf ab; „startet von selbst“ gilt nur, solange sie an ist.
- **R3 Reihenfolge:** HA vor einer Box im Einsatz entzieht dieser Box die Überraschung (Fehlerton bei unbekannten Tobies). Darum P7 als Pflicht.
- **R4 Abnahme W1:** Die Schritte zum Rückfall (W1-4 Schritte 4 und 5) prüfen wir nach diesem Bau neu.
- **R5 Vormerkung „nächster neuer Tobie“:** erst „kenne ich noch nicht“, Sekunden später das Hörspiel. Bleibt (OH14).

## 10. Arbeitspakete (Vorschlag)

- **Ü-0 Verträge** (nach Freigabe durch Tobias): Haiku je Datei, PL prüft; vollständige Fundstellen-Liste.
- **Ü-1 Box** (Sonnet): Sitzung, Töne, Ring, Bibliothek, Auswahl, Prüfung, Status.
- **Ü-2 HA** (Sonnet): Auswahl, Medien, Dienste, Oberfläche, Statuszeile, Übersetzungen; `tobibox-panel.js` prüfen.
- **Ü-3 Abnahme** am Pi mit Tobias, zusammen mit dem Rest von W1-4: zuerst Box (Ü-1 eingespielt), dann HA (Ü-2), dann Checkliste 6.4.

Reihenfolge: Ü-0, dann Ü-1, Box einspielen und prüfen, dann Ü-2, HA einspielen, gleich danach 6.4.
