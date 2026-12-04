# Review Verträge Ü-0 (Ohne Überraschung), Goldfisch

Stand: 04.12. · Prüfer: frischer Agent ohne Gesprächsverlauf · Grundlage: `docs/designs/ohne-ueberraschung.md` (Rev. 3), Abschnitte 3, 5, 6, 7 · Geprüft: `git diff` der zehn Dateien (nicht committet). Nichts geändert.

Gelesen wurden nur die Dateien aus dem Auftrag. `box/config/tobibox.toml*`, `include/config.h` und `*.pw` wurden nicht geöffnet.

## Ergebnis in einem Satz

Die Verträge setzen das Design im Kern richtig um. Die Tabellen in `core-interface.md` sind vollständig und stimmen mit dem Design überein. Es gibt keinen blockierenden Befund. Es gibt vier wichtige Befunde (V1 bis V4) und mehrere kleine.

## Was geprüft wurde und gut ist

- **Tabellen (Frage 3):** Ich habe die Zeilen per Skript verglichen. Das Design hat 49 Zeilen (A1 bis A11 mit A10a, D1 bis D6, W1 bis W13, S1 bis S18). `core-interface.md` hat dieselben 49 mit Präfix „OÜ-“. Es fehlt keine Zeile und es steht keine zu viel da. Der Inhalt ist gleich. Es weichen nur Formulierungen ab: „wie heute“ wurde zu „wie bisher“, und bei A11, W12, W13, S12, S18 stehen ausführlichere Texte (siehe V1, V2). Zusätzlich steht in `core-interface.md` die Zeile „(bleibt wie W1 Rev. 3) Warten (still), `ZielHolen(vorgemerkt)`“. Sie stammt aus W1 und ist sachlich richtig, steht aber nicht in der Warten-Tabelle des Designs (V12).
- **Markdown-Tabellen:** Ich habe alle Tabellen der zehn Dateien auf die Spaltenzahl geprüft. In geänderten Zeilen ist keine kaputt. Die Treffer in `core-interface.md:321`, `reader-v1.md:539`, `auswahl-je-box.md:406`, `ha-oberflaeche.md:911` und `:1183` waren schon vorher so (unmaskierte `|` im Text). Sie gehören nicht zu diesem Paket.
- **Töne und Texte** sind in allen Dateien gleich: „Diesen Tobie kenne ich noch nicht.“, „Diesen Tobie kann ich nicht lesen.“, „Dieses Hörspiel ist noch nicht auf der Box.“. Die Tonliste in `core-interface.md` (Zeile 391, Regel 2 in Zeile 555) hat `gesperrt` und `fehlt`.
- **Status-Feld `still`:** `mqtt-v1.md:208`, `core-interface.md` (`ZustandMelden` Zeile 395 und 12.1 Zeile 1766), `box-software.md` und `ha-oberflaeche.md:355-357` stimmen überein: Werte `ohne_zuordnung`, `gesperrt`, `fehlt`, `serie_id` und `folge` nur bei `fehlt`, kein neuer Wert für `sitzung`.
- **Fehlercodes:** `ueberraschung_existiert` und `ueberraschung_immer` sind in `ha-websocket-v1.md` und `ha-oberflaeche.md` überall weg. `ueberraschung_fehlt` und `ueberraschung_ungueltig` stehen nur noch im Design und im Vermerk in `auswahl-je-box.md`.
- **Reihenfolge Box vor HA (P7)** und die P7-Sätze „wird wie `normal` gelesen“ bzw. Grund `immer` wie `tobie` sind überall als Übergang formuliert.
- **Überraschung als heutiges Verhalten (Frage 4):** Ich habe `grep -n -i berraschung` je Datei durchgesehen (209 Treffer). Fast alle sind Änderungsvermerke, Geschichte oder P7-Sätze. Echte Reste sind in V9 und V10.
- **Nicht gelistete Verträge (Frage 5):** `docs/protocol/review-stufe0.md` und `docs/plan/` sind nicht geändert. Geändert wurden nur die zehn Dateien aus dem Auftrag.

## Befunde

### V1 wichtig: Das angenommene Design wurde nach der Annahme geändert, ohne Vermerk

`docs/designs/ohne-ueberraschung.md` steht im `git diff` mit drei Änderungen (Zeilen 112-113, 135, 220):
1. neuer Absatz „Namen“ (Präfix „OÜ-“ in anderen Dokumenten),
2. Zeile A11: Zusatz „endet es durch die Frist, ohne zweite Meldung …; bei Ablehnung durch HA meldet die Box ihn neu“,
3. `selftest`: Zusatz „eine leere Box ist mit ‚Auswahl je Box‘ möglich und kein Fehler“.

Der Kopf nennt weiter „Rev. 3, angenommen“. Der A11-Zusatz ändert eine Entscheidung (vorher „ohne zweite Meldung“, jetzt „bei Ablehnung neue Meldung“). Er stimmt mit `mqtt-v1.md` 4.2 und `core-interface.md` 9.8 überein und ist fachlich richtig. Er steht aber nicht in dem, was Tobias freigegeben hat.
Vorschlag: In den Kopf des Designs einen Vermerk setzen („Rev. 3a, 04.12., Ü-0: Klarstellung A11, Namen, selftest; Tobias informiert“) und Tobias die A11-Änderung kurz zeigen. Oder die Änderung zurücknehmen und nur in `core-interface.md` führen.

### V2 wichtig: `data-model.md` Regel 25 behauptet eine Bestätigung, die es nicht gibt

`docs/data-model.md:1309-1316`: Die Regel hieß „Offen (05.11., …): Fehlende Folge oder fehlender Track … von Tobias noch nicht bestätigt“. Jetzt steht „**Bestätigt (04.12., Ü2; vorher offen seit 05.11.)**“, und der Satz „von Tobias noch nicht bestätigt“ ist gestrichen. Ü2 bestätigt nur das Verhalten bei fehlender Serie oder Folge (Warten, dann Stillsein). Der zweite Teil der Regel (`zeiger_track_fehlt`, fehlender Track) wird durch Ü2 nicht entschieden. Das Design 7 nennt „Regel 25“ nur als Stelle, in der die Überraschung zu streichen ist.
Vorschlag: Die Überschrift bei „Offen“ lassen, nur den Überraschungs-Teil ändern, zum Beispiel: „(Ohne Überraschung, 04.12., Ü2: bei fehlender Folge Warten, dann Stillsein; der Teil zu `zeiger_track_fehlt` bleibt offen.)“

### V3 wichtig: Zeilennamen ohne Präfix in `spielen-waehrend-sync.md` und `box-software.md`

Das Design 5.2 verlangt in anderen Dokumenten das Präfix („OÜ-W4“), damit es keine Verwechslung mit W1 S1–S8 und W1-S4 gibt. `core-interface.md` hält sich daran. Diese Stellen nicht:
- `spielen-waehrend-sync.md:53` („S5 gilt nur noch für `nur_lesezeichen`“, gemeint ist W1-S5) und `:93` („`ohne-ueberraschung.md`, S5, S9“, gemeint sind OÜ-S5, OÜ-S9). Im selben Dokument bedeutet S5 also zwei Dinge. Ebenso `:92` (W3, W8), `:256`, `:258` (W2 bis W9), `:265` (W10), `:274` (A9), `:282` (A10a, W10), `:354`.
- `box-software.md:1492` („dort A10“), `:1530` (W2, W3), `:1532` (W6 bis W9), `:1540` („A1 bis A11, D1 bis D6, W1 bis W13, S1 bis S18“), `:788` (S1), `:781` und `:1488-1489` (A4, A5). Dort steht in derselben Tabelle „W1, 04.12.“ für das andere Design.
Vorschlag: Überall „OÜ-A4“, „OÜ-W3“, „OÜ-S5“ schreiben.

### V4 wichtig: Selbststart-Bedingungen fehlen oder sind zu allgemein, an mehreren Stellen

Das Design koppelt jeden Start ohne Tastendruck an `selbststart_erlaubt` (nicht „stumm“, nicht Lernmodus, nicht nach Neustart oder Strom-Start). Folgende Sätze nennen das nicht und sind dadurch falsch oder irreführend:
- `data-model.md:1264-1268`: „Kommt die Serie, während der Tobie liegt, startet die Wiedergabe von selbst.“ Kein Vorbehalt.
- `mqtt-v1.md:678-679` (4.1 Schritt 1): „sagt … Ton `unbekannt`“ ohne Ausnahme für Neustart-Schutz (A4) und „stumm“ (dann `hinweis`).
- `mqtt-v1.md:710-713` (4.1 Schritt 6): „läuft der Tobie noch, wechselt er auf die Serie“. Nach Design S1 startet die Box nur, wenn `selbststart_erlaubt`; sonst setzt sie das Ziel still (`_ziel_still_vorbereiten`) und wartet auf den Hauptknopf.
- `ha-websocket-v1.md:952` und `:1043` (`zuordnung/remove`): „Danach sagt die Box für den Tobie ‚Diesen Tobie kenne ich noch nicht.‘ …“. Nach P6 und S18 spielt die Box weiter, bis der Tobie abgehoben wird. Die Ansage kommt erst beim nächsten Auflegen (oder im Stillsein/Warten nach W11, S4).
- `box-software.md:1530`: „sonst Stillsein `fehlt` mit Ton `fehlt`“. Der Ton kommt nur einmal je Auflegen (P9) und nicht bei `still_angesagt`.
Vorschlag: Jeweils kurz die Bedingung ergänzen („wenn `selbststart_erlaubt`“, „einmal je Auflegen“, „beim nächsten Auflegen“).

### V5 klein: `ha-websocket-v1.md` Änderungsvermerk nennt `folge/delete`, im Vertrag stand dort nie ein Feld `ueberraschung`

`ha-websocket-v1.md:9` sagt, das Feld entfalle in `serien/list`, `serie/delete` und `folge/delete` (Nr. 8). Im Vertrag stand es bei Nr. 8 nicht (die Antwort von `folge/delete` hat `eintrag` und `betroffene_tobies`). Das Design 7 nennt „527, 694-697, 1898“ (serien/list, serie/delete, Nr. 67). Vorschlag: „und `folge/delete`“ streichen, oder „im Code“ ergänzen.

### V6 klein: Stufe `immer` steht noch an zwei Stellen als gültig

- `ha-websocket-v1.md:3116`: `auswahl_grund` nennt `immer` als möglichen Wert der Kurzform. HA sendet ihn nicht mehr.
- `data-model.md:402`: „Ziele aus den Stufen `immer` und `tobie`“.
- `mqtt-v1.md:235`: „in den Stufen `immer` und `tobie`“ (mit Zusatz, aber verwirrend).
Vorschlag: `immer` streichen oder „(nur Altwert)“ anfügen.

### V7 klein: Aussage zum Häkchen „Auf die Boxen“ bei der Alt-Überraschungs-Serie widerspricht sich

- `auswahl-je-box.md:217`: „Ob … ein Häkchen gesetzt werden darf, ist offen.“ (neue offene Frage, die das Design nicht stellt)
- `data-model.md:714`: „sinnlos, weil sie nicht mehr immer dabei ist“ (die Begründung stimmt nicht: Ohne `immer` ist das Häkchen sinnvoll).
- `ha-oberflaeche.md:435`: „entfällt es“.
- `ha-websocket-v1.md` (Nr. 67): Fehlercode `ueberraschung_immer` entfällt, also ist das Häkchen erlaubt.
Vorschlag: Eine Linie: „Die Alt-Serie ist wie jede andere Serie; das Häkchen ist erlaubt.“ Die offene Frage streichen.

### V8 klein: Fehlende Änderungsvermerke im Kopf

`mqtt-v1.md`, `data-model.md` und `reader-v1.md` haben keinen Eintrag „Änderung 04.12. (Ohne Überraschung)“ im Kopf, `core-interface.md` und `ha-websocket-v1.md` schon. In `mqtt-v1.md` fehlt vor allem der Hinweis, dass `still` ein neues optionales Statusfeld ist und eine alte HA es ignoriert (Abschnitt 8 Versionsregel). Das steht nur in der Zeile 208. Vorschlag: je einen Vermerk wie bei den anderen Änderungen.

### V9 klein: `box-software.md` Arbeitsplan nennt die Überraschung noch als Soll

Nur ein Teil ist mit „(Überholt …)“ markiert (Zeile 2551). Es fehlen die Marker bei `:2405` (`library.py`: „Überraschungs-Serie (nur über typ)“), `:2417` (`test_library.py`), `:2480-2481` (`medien-beispiel/ueberraschung/`), `:2573` (CUJ 6: „Überraschungs-Serie“), `:2612` (CUJ 20), `:2668` (CUJ 7a). Das sind alte Paketlisten (Geschichte), aber ohne Vermerk lesen sie sich wie heutiges Soll. Vorschlag: ein Sammelsatz am Anfang der Pakettabelle „Stufe 1: Überraschung durch Ohne Überraschung überholt“. Betrieb und Beispiel-Medien sind laut Design 7 ohnehin eigene Arbeit.

### V10 klein: `ha-websocket-v1.md` kleine Textreste

- `:1062` endet mit „3.8);“ (Semikolon ohne Fortsetzung, nach Streichung des Halbsatzes).
- `:3427` (Tabelle der Vorgaben): Zeile 13 entfernt, die Nummern springen von 12 auf 14.
- `serie/create` (`:582`): `typ` nur `normal`. Welcher Fehler kommt bei `typ="ueberraschung"`? Vermutlich `invalid_format`. Nicht beschrieben.
- `:16` nennt in einem älteren Vermerk noch `ueberraschung_immer` als Fehlercode. Das ist Geschichte, aber nebeneinander mit dem neuen Vermerk (`:9`) leicht zu übersehen.

### V11 klein: `reader-v1.md` beschreibt Box-Verhalten

`reader-v1.md:453-454` („Gesperrter Tonie: Die Box sagt …, bleibt still und meldet nichts an HA“) ist nicht in Design 7 genannt (dort nur 447-449, Entsperren gilt als neues Auflegen). Der Reader-Vertrag regelt die Zeilen zwischen ESP32 und Pi, nicht die Ansagen der Box. Vorschlag: Satz streichen oder auf `core-interface.md` verweisen.

### V12 klein: Kleine Abweichungen im Protokoll und in der Warten-Tabelle von `core-interface.md`

- `core-interface.md:1649`: Das Ereignis `session still` trägt zusätzlich `daten["serie"]` und `daten["folge"]`. Das Design nennt nur `grund` und den Ende-Grund. Harmlos, aber eine Erfindung.
- `core-interface.md` Zeile 1606 (Zeile „(bleibt wie W1 Rev. 3) … `ZielHolen(vorgemerkt)`“) steht nicht in der Tabelle des Designs, wird dort nicht ausgeschlossen. Das Design sagt nicht, ob W1 diese Zeile weiter hat. Vorschlag: im Design in 5.2 „Warten am Anfang“ einen Satz „ZielHolen(vorgemerkt): wie W1 Rev. 3“ ergänzen, damit Design und Vertrag gleich sind.
- `spielen-waehrend-sync.md:297`: „… `k3_seit` beginnt neu (Ohne Überraschung, 04.12., PL)“. Das Design legt das für das Warten nach der Restregel so nicht ausdrücklich fest; es sagt nur, die Frist nach der Restregel gelte nur für `nur_lesezeichen`. Die Zuordnung „PL“ ist eine Zuschreibung ohne Beleg.
- `mqtt-v1.md:208`: Bei `fehlt` mit einem Serien-Ziel ist `folge` leer. Ob das Feld dann fehlt oder `null` ist, sagt `mqtt-v1.md` nicht; `core-interface.md` 12.1 sagt `null`.

### V13 klein: Kopf von `spielen-waehrend-sync.md`

`spielen-waehrend-sync.md:3`: „Rev. 4 … Angenommen (Tobias, 04.12.: ‚Ja, freigeben‘, mit den Vertragsänderungen aus Abschnitt 10)“. Das Zitat gehört zur Annahme von Rev. 3. Die Annahme von Rev. 4 steckt in der Annahme von `ohne-ueberraschung.md` (Abschnitt 7). Vorschlag: „Angenommen mit `ohne-ueberraschung.md` (Tobias, 04.12.)“.
Außerdem nennt `box-software.md:27` noch „Rev. 3“ für `spielen-waehrend-sync.md`; Rev. 4 ist in Zeile 28 nur indirekt erwähnt.

## Antworten auf die fünf Fragen

1. **Übereinstimmung mit dem Design:** Ja, bis auf V2 (erfundene Bestätigung), V4 (fehlende Bedingungen), V11 und V12 (kleine Zusätze).
2. **Widersprüche zwischen den Dateien:** Keine bei `still`, Tönen, Fehlercodes und `typ`. Widersprüche nur beim Häkchen (V7) und bei der Stufe `immer` (V6).
3. **Tabellen:** Vollständig und gleich (siehe oben). Keine kaputte Tabelle in den geänderten Zeilen.
4. **Reste der Überraschung als heutiges Verhalten:** Keine in den Verträgen selbst. Reste nur in den Arbeitsplan-Listen von `box-software.md` (V9).
5. **Vertrag geändert, der nicht geändert werden sollte:** Keiner außerhalb der Liste. Zu weit gehen `reader-v1.md` (V11) und `data-model.md` Regel 25 (V2).

## Kurzfassung

- Blockierend: **0**
- Wichtig: **4** (V1, V2, V3, V4)
- Klein: **9** (V5 bis V13)

Die Verträge sind nach Behebung von V1 bis V4 bereit für Ü-1 und Ü-2. Die Tabellen in `core-interface.md` sind vollständig und stimmen mit dem Design überein.
