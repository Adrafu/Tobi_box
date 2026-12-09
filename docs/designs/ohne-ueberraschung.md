# Ohne Überraschung: Design

Rev. 3 · 04.12. · **Angenommen (Tobias, 04.12.: „Ja, freigeben“, mit den Vertragsänderungen aus Abschnitt 7)** · Entstehung: `docs/egm/ohne-ueberraschung/`
(Fakten, Concepts Brief, Entwurf Rev. 1 bis 3, drei Goldfisch-Reviews, `resolve.md`).

**Rev. 3.2 (07.12., Nachtrag aus der Abnahme Ü-3; Ü3-B9 und Ü3-B10):** Ü3-B9: Ein von `idle` abgelehntes Ziel (`offline`, `regel`, `zu_frueh`) bleibt offenes
Ziel (W1 6.3) und beginnt den nächsten erlaubten Lauf mit der Ziel-Phase; Abheben oder ein anderer Tobie löscht es. Ü3-B10 (Entscheidung Tobias, Variante A):
Der Ton `holen` kommt beim Beginn des Holens, auch wenn das Warten aus dem Stillsein kommt (`aus_still`), genau einmal je Warten. Kam er dort nicht (10-s-Grenze,
Serie über einen normalen Lauf, Selbststart S9, K3-Fall S11), kommt er beim Start. Damit gilt die Angabe „Start der nächsten Folge nach K3 aus dem Stillsein mit
Ton `holen`“ unten nur für diesen Fall. Geändert: Punkt 6, Feld `aus_still`, Tabellen W1, W4, S5, S11, S15 und Abschnitt 8. Die Ablehnung von `idle` (B9)
steht in `spielen-waehrend-sync.md` Rev. 5 (6.3).

**Rev. 3.1 (04.12., PL, Klarstellungen aus Ü-0, kein neues Verhalten):** Absatz „Namen“ in 5.2 (Präfix „OÜ-“ in anderen Dokumenten); A11 bei Ablehnung im
Lernwarten: neue Meldung wie im Vertrag `mqtt-v1.md` 4.2 (die Ablehnung löscht den Eintrag); Prüfpunkt `medien` nur „lesbar“; Ziel `serie` ohne Folge: `folge` ist `null`;
alte Überraschungs-Serie bis Ü3: Häkchen „Auf die Boxen“ erlaubt wie bei jeder Serie. Aus dem Code-Review Ü-1 (CB4, CB5, CB7, CB8): A1 gilt auch im Warten am Anfang; jeder kurze Hauptknopf löscht `kein_selbststart`;
Hauptknopf im Stillsein `fehlt` bei schon laufender Ziel-Phase → Warten wie S5; Start der nächsten Folge nach K3 aus dem Stillsein mit Ton `holen`. Prüfung der Verträge: `docs/egm/ohne-ueberraschung/review_vertraege_ue0.md`.
Grundlage: `concepts_brief.md` (Ü1 bis Ü3), `resolve.md` (Ü4 bis Ü7 von Tobias, PL-Festlegungen zu OB1 bis OB16, OH1 bis OH15, R2-1 bis R2-16), `fakten.md`.
Bezüge: `docs/designs/box-software.md`, `docs/designs/spielen-waehrend-sync.md` (W1, Rev. 3), `docs/designs/auswahl-je-box.md`,
`docs/designs/ha-oberflaeche.md`, `docs/protocol/core-interface.md`, `docs/protocol/mqtt-v1.md`, `docs/protocol/ha-websocket-v1.md`,
`docs/protocol/reader-v1.md`, `docs/data-model.md`.

**Rev. 2 gegenüber Rev. 1:** kein neuer Modus, sondern Felder (OB3); eigener Ring blau pulsierend (Ü4); eigene Ansage für gesperrte Tonies (Ü5);
Selbststart auch unter „leiser“ (Ü6); jedes Ende des Wartens ohne Spielen endet im Stillsein (OB1); Warten auf Konfiguration und Bibliothek (OB2);
Ton `fehlt` einmal je Auflegen, Sicherheitsnetz 10 min, K3-Frist ab Wechsel der Art (OB5); Hauptknopf fragt neu an (OB16); Statuszeile in HA (OH7);
Reihenfolge Box vor HA als Pflicht (OH2); Oberfläche nach der echten Seite (OH1); Verträge als Tabelle (OB10, OH6).

**Rev. 3 gegenüber Rev. 2:** Feld `kein_selbststart` und eine Prüfung `selbststart_erlaubt` für jeden Start ohne Tastendruck (R2-1); Neustart-Schutz
wird vor dem Warten auf Daten entschieden (R2-2); Warten am Anfang und am Ende (S4) getrennt (R2-3); Felder `medien_art`, `k3_seit`, Bezugszeit des
Netzes, Antwortfrist (R2-4); Konfiguration zuerst entscheidet sofort (R2-5); Ring-Vorrang unter „stumm“ (R2-6); Gute Nacht wie „leiser“ (Ü7);
`still_angesagt` und Ton `holen` (R2-8); Vorrang der Zeilen, Vorgangs-ID (R2-9); Lernwarten (R2-10); fehlende Zeilen (R2-11); `_ziel_still_vorbereiten`
bleibt (R2-12); Ziel im Status (R2-13); Antwortfelder der Löschbefehle (R2-14); P7-Stellen als Liste (R2-15); `docs/plan/` (R2-16).

## 1. Ziel

Die Box spielt nur, was zu einem Tobie gehört. Hat sie nichts Passendes, sagt sie kurz, warum, pulsiert blau und bleibt still. Kommt das Hörspiel
oder die Zuordnung, während der Tobie liegt, startet es von selbst. Die Überraschungs-Serie entfällt ganz, in der Box, in HA und in den Verträgen.

Nicht Ziel: Änderungen an Lernmodus, Vormerkung „nächster neuer Tobie“ und Meldung unbekannter Tobies.

## 2. Begriffe

- **Stillsein:** Ein Tobie liegt, die Box spielt nichts und holt nicht gerade sein Ziel. Kein eigener Modus: `pausiert` (unter „stumm“ `gehalten`) mit
  `still_grund` gesetzt.
- **Grund des Stillseins** (`still_grund`): `ohne_zuordnung` (Kennung gelesen, keine Zuordnung), `gesperrt` (Kennung nicht lesbar), `fehlt` (Zuordnung da,
  Hörspiel nicht auf der Box, Holen läuft nicht).
- **Selbststart:** jeder Start oder Eintritt ins Warten ohne Auflegen und ohne Tastendruck (Zuordnung kommt, Hörspiel kommt, Ziel-Phase startet).
- **Warten am Anfang:** Der Tobie hat noch nicht gehört, sein Ziel fehlt (`pausiert`, `medien_ziel`). **Warten am Ende (S4):** Der Tobie hat gehört, die
  nächste Folge oder der nächste Track fehlt (`beendet`). Beides wie W1 (`spielen-waehrend-sync.md` Abschnitt 2 und 7.2).
- **Ziel, Ziel-Phase, offenes Ziel:** wie W1.

## 3. Entscheidungen

### Von Tobias (04.12.)

- **Ü1 Tobie ohne Zuordnung:** Ansage „Diesen Tobie kenne ich noch nicht.“, Ring kurz magenta, Meldung an HA, dann still. Wird er zugeordnet, während er
  liegt: wie neu aufgelegt (außer nach Neustart oder Start durch Strom, Ü6).
- **Ü2 Warten:** solange das Ziel geholt wird, ohne 2-Minuten-Grenze; Start ab dem ersten Track. Geht Holen nicht: Ansage „Dieses Hörspiel ist noch
  nicht auf der Box.“, dann still. Kommt es später, während der Tobie liegt: Start von selbst.
- **Ü3 Bestand:** Die Überraschungs-Serie wird gelöscht, von Tobias selbst in HA (6.4).
- **Ü4 Ring im Stillsein:** blau pulsierend, bis der Tobie zugeordnet ist bzw. bis sein Hörspiel da ist.
- **Ü5 Gesperrter Tonie:** Ansage „Diesen Tobie kann ich nicht lesen.“, dann still, keine Meldung an HA.
- **Ü6 Selbststart unter „leiser“:** ja, mit der leisen Lautstärke. Nie unter „stumm“, nie im Lernmodus, nie nach Neustart oder Start durch Strom.
- **Ü7 Selbststart unter Gute Nacht:** wie unter „leiser“ (leise, von selbst).

### Festlegungen der Projektleitung (PL, 04.12.)

- **P2 K3 bleibt:** Serie da, nur Lesezeichen-Folge oder -Track fehlt: warten, nach 2 Minuten oder bei `ende` die nächste vorhandene Folge. Die
  2 Minuten zählen ab dem Moment, in dem die Art `nur_lesezeichen` ist (beim Auflegen oder beim Wechsel). Ü2 gilt nur, wenn vom Tobie nichts spielbar ist.
- **P3 Hauptknopf im Stillsein:** wiederholt die Ansage, höchstens alle 10 s (die erste Ansage zählt mit). Bei `fehlt` fragt er zusätzlich neu an (OB16).
- **P5 Daten noch nicht da:** siehe 5.2, Block „Warten auf Daten“ (OB2, OH9, R2-5).
- **P6 Zuordnung entfernt, während der Tobie spielt:** Die Box spielt weiter, bis er abgehoben wird.
- **P7 Übergang:** Box und HA lesen `typ = "ueberraschung"` wie `normal`. Die Box liest den Auswahl-Grund `immer` wie `tobie`. **Reihenfolge ist Pflicht**:
  erst alle Boxen im Einsatz neu (Box 2 ist noch nicht im Einsatz und bekommt den neuen Stand vorher), dann HA (OH2). Die Stellen stehen in 7.1.
- **P8 Selbststart** nur, wenn `selbststart_erlaubt`: nicht „stumm“, nicht Lernmodus, nicht `kein_selbststart` (Ü6, Ü7). „leiser“ und Gute Nacht
  sperren nicht.
- **P9 Ton `fehlt` einmal je Auflegen** (`still_angesagt`); spätere Wechsel ins Stillsein ohne Ton. Gilt, solange derselbe Tobie liegt (R2-8).
- **P10 Neustart und Start durch Strom** (R2-2, R2-11): Die Entscheidung fällt beim Auflegen zuerst, vor jedem Warten auf Daten, und steht danach in
  `kein_selbststart`. Fehlt das Ziel, holt die Box es (`SyncBedarf` mit Ziel), spielt aber erst auf Tastendruck.

## 4. Ablauf im Überblick

1. Tobie aufgelegt, Konfiguration da, keine Zuordnung: Meldung an HA, Ton `unbekannt`, Ring kurz magenta, dann blau pulsierend, Stillsein `ohne_zuordnung`.
2. Zuordnung kommt (`KonfigGeladen`), Tobie liegt: wie neues Auflegen mit dieser Zuordnung (weiter mit 3), ohne zweite Ansage.
3. Zuordnung da, Hörspiel da: spielt wie heute.
4. Zuordnung da, Hörspiel fehlt, nicht „stumm“: Warten wie W1 (Antwortfrist 5 s still; bei `laeuft` Ton `holen`, Komet `laedt`). Gewartet wird, solange die
   Ziel-Phase läuft (Sicherheitsnetz 10 min ohne Fortschritt). Der erste Track da: spielt.
5. Holen geht nicht oder endet, ohne dass etwas spielbar ist: Ton `fehlt` (einmal je Auflegen), blau pulsierend, Stillsein `fehlt`. `app` behält das offene Ziel (W1 6.3).
6. Startet später eine Ziel-Phase für dieses Ziel (`ZielHolen(laeuft)`): wieder Warten mit Komet und Ton `holen` beim Beginn des Holens (07.12., Ü3-B10, genau einmal je Warten). Kommt das Hörspiel: spielt, ohne zweiten Ton (kam der Ton beim Beginn nicht, beim Start).
7. Nach Neustart oder Start durch Strom, unter „stumm“ und im Lernmodus startet nichts von selbst; ist das Hörspiel inzwischen da, spielt der Hauptknopf.
8. Das gilt nur, solange die Box an ist: Das Stillsein zählt im Leerlauf wie `pausiert`, die Box schaltet nach der Leerlaufzeit ab.

## 5. Box

### 5.1 Sitzung: Felder

Neue Felder im Zustand der Sitzung:

| Feld | Typ | Bedeutung | gelöscht bei |
|---|---|---|---|
| `still_grund` | `ohne_zuordnung` \| `gesperrt` \| `fehlt` \| `None` | Grund des Stillseins | Abheben, anderer Tobie, Übergang in Warten oder Spielen |
| `still_ziel` | Ziel \| `None` | das fehlende Ziel bei `fehlt` | wie `still_grund` |
| `still_angesagt` | bool | Ton `fehlt` oder `unbekannt` schon gespielt (P9) | Abheben, anderer Tobie (nicht bei „wie Auflegen“ desselben Tobies) |
| `still_ton_zuletzt` | Zeit \| `None` | letzte Ansage, für die 10-s-Sperre des Hauptknopfs (P3) | Abheben, anderer Tobie |
| `aus_still` | bool | dieses Warten kam aus dem Stillsein; Ton `holen` beim Beginn des Holens, sonst beim Start, genau einmal (R2-8; 07.12., Ü3-B10) | Ende des Wartens; nach dem Ton `holen` aus |
| `kein_selbststart` | bool | Tobie vom Dienst-Neustart oder Start durch Strom (P10) | Abheben, anderer Tobie |
| `wartet_daten` | Zeit \| `None` | Auflegen, Konfiguration oder Bibliothek fehlt noch (seit) | Entscheidung, Abheben, anderer Tobie |
| `medien_art` | `serie_fehlt` \| `folge_fehlt` \| `nur_lesezeichen` \| `None` | Art des fehlenden Ziels im Warten am Anfang | Ende des Wartens |
| `k3_seit` | Zeit \| `None` | Beginn der 2-Minuten-Frist (nur `nur_lesezeichen`) | Ende des Wartens |
| `holen_seit` | Zeit \| `None` | Zeit von `ZielHolen(laeuft)`, Bezug des Netzes (`max(holen_seit, letzte_datei)`) | Ende des Wartens |

`modus` bleibt `pausiert` bzw. `gehalten`. Der Eintritt ins Stillsein löscht `ziel`, `serie_id`, `datei`, Index, Track und Position (wie
`_warten_beginnen`, OB9). Gilt nicht für das Warten am Ende (S4): Es endet nie im Stillsein.

`ZustandMelden` bekommt `still` (`still_grund` oder `None`), `still_serie` und `still_folge` (aus `still_ziel`) für Ring und Status (R2-13).
Der Hilfsname `_still` (Antwortfrist) wird umbenannt.

`selbststart_erlaubt(z)` = nicht `stumm`, nicht `lernt`, nicht `kein_selbststart`. Ruhe „leiser“ und Gute Nacht sperren nicht (Ü6, Ü7).

`_ziel_still_vorbereiten` bleibt, ohne den Überraschungs-Zweig: Es setzt ein spielbares Ziel still (`pausiert` bzw. `gehalten` mit Ziel), der nächste
Hauptknopf spielt (R2-12).

### 5.2 Zeilen der Tabelle „Wiedergabe-Sitzung“

**Namen:** Die Zeilen A, D, W, S gelten in diesem Design. Andere Dokumente schreiben sie mit Präfix („OÜ-W4“, „OÜ-S12“), damit sie nicht mit W1 S1–S8 oder W1-S4 (Warten am Ende) verwechselt werden.

**Vorrang:** Je Block gilt die erste passende Zeile. A1 und A2 gehen allen anderen Auflege-Zeilen vor. Ausgangszustände der Auflege-Zeilen:
`leer`, `pausiert`, `beendet`, `gehalten` (nicht `spielt`; dort wie heute).

**Auflegen**

Vor A3 bis A10 gilt immer zuerst, wie heute: Warten auf die Strom-Messung (HW8), dann die Prüfung „Tobie vom Dienst-Neustart oder Start durch Strom“
(`neustart_uid` bei Modus `leer`, `_start_entscheiden`). Das Ergebnis setzt `kein_selbststart` (P10).

| Nr. | Ereignis, Bedingung | Aktion | neuer Zustand |
|---|---|---|---|
| A1 | `PLACED` derselben Kennung, neue Vorgangs-ID, im Stillsein, in `wartet_daten` oder im Warten am Anfang | `figur.vorgang` übernehmen; keine zweite Ansage, keine zweite Meldung | unverändert |
| A2 | `PLACED` eines anderen Tobies | alle Felder aus 5.1 löschen, dann A3 bis A10 | je nach Fall |
| A3 | Konfiguration noch nicht geladen | nichts melden, nichts ansagen; `wartet_daten` | `pausiert` (wartet) |
| A4 | Kennung gelesen, keine Zuordnung, nicht im Lernwarten | `Melden("unbekannt")`; `TonSpielen("unbekannt")`, außer bei `kein_selbststart` (Entscheidung G) | Stillsein `ohne_zuordnung` |
| A5 | gesperrt (Kennung nicht lesbar) | `TonSpielen("gesperrt")`, außer bei `kein_selbststart`; keine Meldung | Stillsein `gesperrt` |
| A6 | Zuordnung da, Bibliothek noch nicht geladen | `wartet_daten` | `pausiert` (wartet) |
| A7 | Zuordnung da, Ziel spielbar | wie heute (spielt; bei `kein_selbststart` still mit Ziel; unter „stumm“ `gehalten`) | wie heute |
| A8 | Ziel fehlt, nicht „stumm“, nicht `kein_selbststart` | Warten am Anfang wie W1; `medien_art`, bei `nur_lesezeichen` `k3_seit` setzen | Warten |
| A9 | Ziel fehlt (Art `serie_fehlt` oder `folge_fehlt`), „stumm“ | `TonSpielen("hinweis")`, `SyncBedarf` ohne Ziel (E8) | `gehalten`, Stillsein `fehlt` |
| A10 | Ziel fehlt (Art `serie_fehlt` oder `folge_fehlt`), `kein_selbststart` | kein Ton, `SyncBedarf("ziel_fehlt", ziel)` (P10) | Stillsein `fehlt` |
| A10a | nur Lesezeichen fehlt (`nur_lesezeichen`), „stumm“ oder `kein_selbststart` | wie heute: nächste vorhandene Folge still setzen (`_ziel_still_vorbereiten`), nie Stillsein (P2) | `pausiert` mit Ziel (unter „stumm“ `gehalten`) |
| A11 | Ende des Lernwartens, Tobie nicht gelernt | wie A4 bis A10; endet es durch die Frist, ohne zweite Meldung (der Tobie ist schon gemeldet); bei Ablehnung durch HA meldet die Box ihn neu (`mqtt-v1.md` 4.2) | je nach Fall |

Leere Serie ohne `soll`: wie heute Fehlerton `serie_leer`.

**Warten auf Daten** (`pausiert` mit `wartet_daten`)

| Nr. | Ereignis | Aktion | neuer Zustand |
|---|---|---|---|
| D1 | `KonfigGeladen`, keine Zuordnung oder Aktion | sofort entscheiden (A4 bzw. Aktion) | je nach Fall |
| D2 | `KonfigGeladen` mit Zuordnung und Bibliothek da, oder `BibliothekGeladen` mit Konfiguration da | entscheiden (A7 bis A10) | je nach Fall |
| D3 | 15 s seit dem Auflegen (Takt), Konfiguration fehlt | weiter still warten; Protokoll `wartet_daten abgelaufen` | unverändert |
| D4 | 15 s seit dem Auflegen, Konfiguration da, Bibliothek fehlt | Ziel gilt als fehlend: A8 bis A10 | je nach Fall |
| D5 | `REMOVED` | `wartet_daten` löschen | `pausiert` (wie heute) |
| D6 | `StummBeginnt`, `LernenGeaendert` | nichts; entschieden wird bei D1, D2, D4 mit dem dann gültigen Stand | unverändert |

`wartet_daten` steht im `_takt` vor den Frühausgängen (`medien_ziel`, `lern_wartet_bis`, `strom_wartet_bis`). `KonfigGeladen` und `BibliothekGeladen`
behandeln `wartet_daten` und das Stillsein in eigenen Zweigen **vor** dem Standardweg `_konfig_figur` (der würde einen `pausiert`-Tobie mit Zuordnung
sofort starten).

**Warten am Anfang** (W1, geändert)

| Nr. | Ereignis | Aktion | neuer Zustand |
|---|---|---|---|
| W1 | `ZielHolen(laeuft)` für das Ziel | `holen_seit` setzen; Ton `holen` (höchstens alle 10 s) und Komet, auch wenn das Warten aus dem Stillsein kommt (07.12., Ü3-B10); bei `aus_still` danach `aus_still` aus, wenn der Ton kam | Warten |
| W2 | Antwortfrist 5 s ohne `laeuft`, Art `nur_lesezeichen` | wie heute: nächste vorhandene Folge | `spielt` |
| W3 | Antwortfrist 5 s ohne `laeuft`, sonst | `holen` löschen; `TonSpielen("fehlt")`, wenn nicht `still_angesagt` | Stillsein `fehlt` |
| W4 | `BibliothekGeladen`, Ziel jetzt spielbar | Abspielen wie W1; bei `aus_still` zuerst `TonSpielen("holen")`, nur wenn der Ton in diesem Warten noch nicht kam (07.12., Ü3-B10) | `spielt` |
| W5 | `BibliothekGeladen`, Art wechselt zu `nur_lesezeichen` | `k3_seit` setzen (nur beim ersten Wechsel) | Warten |
| W6 | `k3_seit` + 2 min (Takt) | nächste vorhandene Folge; Folgen-Tobie ohne weiteren Track: wie W8 | `spielt` |
| W7 | `ZielHolen(ende)`, Art `nur_lesezeichen` | nächste vorhandene Folge; Folgen-Tobie ohne weiteren Track: wie W8 | `spielt` |
| W8 | `ZielHolen(ende)`, nichts spielbar (Serie fehlt, Folgen-Ziel fehlt, Folgen-Tobie ohne weiteren Track) | `holen` löschen; `TonSpielen("fehlt")`, wenn nicht `still_angesagt` | Stillsein `fehlt` |
| W9 | 10 min ohne Fortschritt, Bezug `max(holen_seit, letzte_datei)` (Takt) | wie `ZielHolen(ende)` (W7 bzw. W8) | je nach Art |
| W10 | `StummBeginnt`, `LernenGeaendert(True)`, `HerunterfahrenAngefordert`, `DienstEndet` | Warten beenden ohne Ton; bei `nur_lesezeichen` nächste vorhandene Folge still setzen (wie A10a) | Stillsein `fehlt` bzw. `pausiert` mit Ziel (unter „stumm“ `gehalten`) |
| W11 | `KonfigGeladen`, Zuordnung entfernt | `Melden("unbekannt")`; `TonSpielen("unbekannt")`, wenn nicht `still_angesagt` | Stillsein `ohne_zuordnung` |
| W12 | `KonfigGeladen`, Zuordnung zeigt anders / gleich | wie W1 Rev. 3 | wie W1 |
| W13 | `REMOVED`, Hauptknopf, Vor, Zurück, `ZielHolen(vorgemerkt)` (Antwortfrist 30 s) | wie W1 Rev. 3 | wie W1 |

Die 2-Minuten-Frist gibt es nur noch bei `nur_lesezeichen` (P2). Die Frist nach der Restregel (W1 R2-5) gilt nur für diese Art.

**Warten am Ende (S4)**: unverändert nach W1 Rev. 3 (Zeilen „`beendet` + Warten“, Frist, Netz 10 min, Track-Lücke, Zurück). Ein Tobie im S4-Warten
kommt nie ins Stillsein und behält seinen Zeiger. Unter „stumm“ wie W1 (kein S4-Weiter).

**Hinweis Lücke ohne Netz (09.12., `luecke-ohne-netz.md` 4.2):** Das stille Warten am Ende (fehlender Teil, Box holt nicht, Tobie liegt) teilt sich mit diesem Design den Ring `STILL` und das Statusfeld `still` (Grund `luecke`). Es ist selbst **kein** Stillsein: Es setzt kein `still_grund` und gehört zum Warten am Ende. Der Test in `test_session_ohne_ueberraschung.py` (774) bleibt wahr.

**Stillsein**

| Nr. | Zustand | Ereignis | Aktion | neuer Zustand |
|---|---|---|---|---|
| S1 | `ohne_zuordnung` | `KonfigGeladen`, Zuordnung für diesen Tobie jetzt da | `selbststart_erlaubt`: wie Auflegen mit der Zuordnung (A7, A8), `still_angesagt` bleibt (B3). Sonst: Ziel spielbar → still mit Ziel (`_ziel_still_vorbereiten`); Ziel fehlt → Stillsein `fehlt` ohne Ton, `SyncBedarf("ziel_fehlt", ziel)` (unter „stumm“ ohne Ziel) | je nach Ziel |
| S2 | beliebig | `KonfigGeladen` ohne Änderung für diesen Tobie | nichts | unverändert |
| S3 | `fehlt` | `KonfigGeladen`, Zuordnung zeigt anders | wie S1 mit der neuen Zuordnung | je nach Ziel |
| S4 | `fehlt` | `KonfigGeladen`, Zuordnung entfernt | `Melden("unbekannt")`; Ton `unbekannt` nur bei `selbststart_erlaubt` | Stillsein `ohne_zuordnung` |
| S5 | `fehlt` | `ZielHolen(laeuft)` für `still_ziel`, `selbststart_erlaubt` | `aus_still`, Ton `holen` und Komet (07.12., Ü3-B10); sofort prüfen, ob schon spielbar (dann W4, ohne zweiten Ton) | Warten |
| S6 | `fehlt` | `ZielHolen(laeuft)` für `still_ziel`, nicht erlaubt | `holen` merken, Ring bleibt blau pulsierend | unverändert |
| S7 | `fehlt` | `ZielHolen(ende)` für `still_ziel` | `holen` löschen | unverändert |
| S8 | `fehlt` | `ZielHolen` für ein anderes Ziel, `ZielHolen(vorgemerkt)` | nichts | unverändert |
| S9 | `fehlt` | `BibliothekGeladen`, Ziel jetzt spielbar, `selbststart_erlaubt` | `TonSpielen("holen")`, Abspielen ab Lesezeichen | `spielt` |
| S10 | `fehlt` | `BibliothekGeladen`, Ziel jetzt spielbar, nicht erlaubt | `_ziel_still_vorbereiten`; der nächste Hauptknopf spielt | `pausiert` mit Ziel (unter „stumm“ `gehalten`) |
| S11 | `fehlt` | `BibliothekGeladen`, Serie jetzt da, nur Lesezeichen fehlt, `selbststart_erlaubt` | wie A8 (`k3_seit` setzen), `aus_still` (Ton `holen` kommt beim Start, 07.12., Ü3-B10) | Warten |
| S12 | beliebig | Hauptknopf kurz, nicht Lernmodus | `kein_selbststart` löschen (der Druck zeigt: das Kind will hören); Ansage wiederholen (höchstens alle 10 s); bei `fehlt` zusätzlich `SyncBedarf("ziel_fehlt", ziel)`, unter „stumm“ Ton `hinweis` und `SyncBedarf` ohne Ziel | unverändert |
| S13 | beliebig | Hauptknopf im Lernmodus, Vor, Zurück, `FolgeZuEnde`, `TrackWechsel`, `PlayerFehler`, Kopfhörer, Gute Nacht | nichts (Player-Ereignisse sind veraltet) | unverändert |
| S14 | beliebig | `StummBeginnt` | Felder bleiben | `gehalten`, Stillsein |
| S15 | beliebig | `StummEndet`, `LernenGeaendert(False)` | Ziel inzwischen spielbar: `_ziel_still_vorbereiten` (kein Selbststart); läuft gerade die Ziel-Phase für `still_ziel` und ist der Selbststart jetzt erlaubt: wie S5 (mit Ton `holen`, 07.12., Ü3-B10); sonst Stillsein | `pausiert` bzw. Warten |
| S16 | beliebig | `LernenGeaendert(True)` | nichts | unverändert |
| S17 | beliebig | `REMOVED` | alle Felder aus 5.1 löschen | `pausiert` |
| S18 | `spielt`, `pausiert` mit Hörspiel | `KonfigGeladen`, Zuordnung entfernt | weiter wie bisher (P6) | unverändert |

Entfällt: alle Zeilen mit „Überraschung“, der Rückfall auf die Überraschung, S3 aus der Überraschung (W1-Zeilen „Überraschung im Rückfall“,
„`pausiert`: still tauschen“ und K9), „Rückfall erkennen“, `ueberraschung_fehlt`, der Fehlerton-Zweig beim Auflegen. Fehlerton bleibt für
Player-Fehler und `serie_leer`.

Protokoll: neues Ereignis `session still` mit `grund` und, bei `fehlt`, dem Ende-Grund der Ziel-Phase (`nicht_in_auswahl`, `offline` …).

### 5.3 Töne und Ring

- Ton `unbekannt`: neuer Text „Diesen Tobie kenne ich noch nicht.“
- Neuer Ton `gesperrt`: „Diesen Tobie kann ich nicht lesen.“
- Neuer Ton `fehlt`: „Dieses Hörspiel ist noch nicht auf der Box.“
- Alle drei in `events.TonSpielen`, `make_sounds.py`, `make_sprache.py`, `lautheit.json`, `toene-liste.md`; in `_TOENE_UNTER_STUMM` (werden zu `hinweis`).
- **Ring `still`** (Ü4): blau, langsam pulsierend (atmend), gedämpft wie `laedt` (12 bis 25 %, in „leiser“ und Gute Nacht 3 bis 5 %), solange
  `ZustandMelden.still` gesetzt ist. Unterscheidet sich vom Kometen `laedt` (umlaufender Punkt = es wird geholt). Vorrang in `led.py`: über Pause,
  unter Lernmodus, `laedt` und „stumm“ (steht hinter dem Zweig „stumm“). Unter „stumm“ kein Pulsieren. Davor beim Auflegen ohne Zuordnung wie heute
  1 s magenta. Auch im Leerlauf (`strom != "aktiv"`) mit liegendem Tobie.

### 5.4 Bibliothek, Prüfung, Status

- `library`: `typ = "ueberraschung"` wird gelesen wie `normal` (P7). Status der Überraschung und `ueberraschung_ungueltig` entfallen.
- `selftest`: Prüfpunkt „Überraschungs-Serie“ entfällt; `medien` prüft nur „Medienordner lesbar“ (eine leere Box ist mit „Auswahl je Box“ möglich und kein Fehler).
- `cli status`: Zeile zur Überraschung entfällt.
- `auswahl` (Box): Grund `immer` gelesen wie `tobie` (P7); `immer_passt_nicht` entfällt, `kein_platz` nur aus der Platzrechnung.
- Status an HA: neues optionales Feld `still` als Objekt `{grund, serie_id, folge}` (`grund`: `ohne_zuordnung` | `gesperrt` | `fehlt`; `serie_id` und
  `folge` nur bei `fehlt`, aus `ZustandMelden.still_serie`/`still_folge`). Den Namen der Serie sucht HA in der eigenen Bibliothek (OH7, R2-13).

### 5.5 `idle`, `app`, `sync`

Keine neue Logik. `ZielHolen` wie W1. Das offene Ziel bleibt (W1 6.3); mit ihm startet ein späterer Lauf die Ziel-Phase, deren `laeuft` die Sitzung aus dem
Stillsein ins Warten holt. Der Hauptknopf im Stillsein `fehlt` stellt die Anfrage neu; die Sperre je Ziel in `idle` bremst. Nach Neustart mit fehlendem
Ziel kommt `SyncBedarf` mit Ziel (P10); W1 7.4 („nach Neustart kein Ziel“) wird damit geändert.

## 6. HA

### 6.1 Auswahl

`auswahl.py`: Stufe `immer` und die `typ`-Ausnahmen entfallen; Grund `immer` wird nicht mehr geschickt; `ueberraschung_immer` entfällt. Ergibt die Rechnung keine
Einträge, zeigt „Auf den Boxen“ „Keine Einträge in der Auswahl“ statt des alten Stands; veröffentlicht wird weiterhin nichts (OH3).

### 6.2 Medien und Dienste

- `typ` bleibt Pflichtfeld in `serie.json` und in den Antworten (`serien/list`, `serie/get`); HA schreibt `normal` und liest `ueberraschung` wie `normal`.
- `serie/create` und `serie_anlegen` nehmen `typ` weiter an, gültig ist nur `normal`; `ueberraschung_existiert` entfällt.
- `folge/verschieben`: Ausnahme „Überraschung nur für Admins“ entfällt. `hub.py`, `lernmodus.py`: Verbot „Ziel ist die Überraschung“ entfällt.
- Feld `ueberraschung` entfällt in den Antworten von `serien/list`, `serie/delete` und `folge/delete` (`media.py:1089`, `:1491`; nicht additiv, 7).
- `serie/auf_boxen`: Fall `ueberraschung_immer` entfällt (`media.py:1167-1173`, `hub.py:890`).
- Prüfungen auf `typ == "normal"` lesen `ueberraschung` wie `normal` (P7), damit die alte Serie bis Ü3 nicht abgelehnt wird: `eingang.py:1115`,
  `neu_einsortieren.py:360`, `online.py:1037, 1738, 1787, 2239`, `media.py:1603`. Ü-2 prüft jede Stelle.

### 6.3 Oberfläche (echte Seite: `tobibox-app.js`, `texte.js`, `seiten/*`)

| Stelle | Änderung |
|---|---|
| `texte.js:100`, `:128` | Fehlertexte `ueberraschung_immer`, `ueberraschung_existiert` entfallen |
| `texte.js:1193`, `:1196` | `grund.immer`, `plakette.immer` entfallen |
| `texte.js` (bei `summe_leer`, `:1199`) | neuer Text „Keine Einträge in der Auswahl“ (OH3) |
| `serie.js:231-239`, `:312`, `:384`, `:567` | Sonderfälle der Überraschung (Zielwahl, Häkchen) entfallen; Prüfungen `s.typ === 'normal'` (`:317`, `:322`, `:390`) bleiben |
| `technik.js:278`, `tobies.js:357` | Filter `typ !== 'ueberraschung'` entfallen |
| `online.js:51` | Prüfung `=== 'normal'` bleibt (HA schreibt nur noch `normal`) |
| Statuszeile (`texte.js` Status, `geraete.js`) | drei neue Sätze für `still` (OH7): „{Box}: Ein Tobie liegt auf, die Box kennt ihn noch nicht.“, „{Box}: Ein Tobie liegt auf, den die Box nicht lesen kann.“, „{Box}: „{Serie}“ ist noch nicht auf der Box.“ (Name aus der eigenen Bibliothek; ohne Treffer „Ein Hörspiel ist noch nicht auf der Box.“) |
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
| `core-interface.md` | Sitzungstabelle (5.2), Felder aus 5.1, `ZustandMelden.still`, `still_serie`, `still_folge`, Töne `gesperrt` und `fehlt`, Text `unbekannt`, `ueberraschung_fehlt` entfällt, Zuordnungsregeln (691-703), Lernen-Ablehnung (1186-1206), `Gesperrt` (1233), Prüfung `medien` (1716 ff.), Tonliste, `Serie.typ` (314), S3/Rückfall-Zeilen (17, 1543-1544, 1556-1559) | intern |
| `data-model.md` | `serie.json` `typ` (nur `normal` geschrieben, `ueberraschung` gelesen wie `normal`), Regeln 14 und 25, Zeilen zur Überraschung (794-800, 457, 1274-1276), `zuordnungen` (513-514) | ja |
| `mqtt-v1.md` | Status-Feld `still` (neu, optional, Objekt `{grund, serie_id, folge}`); Grund `immer` wird nicht mehr gesendet (Box liest ihn weiter); Texte 234, 586, 680, 723, 733 (Box-Verhalten bei unbekanntem Tobie, Ablehnung, Lernmodus) | ja |
| `ha-websocket-v1.md` | Feld `ueberraschung` in `serien/list`, `serie/delete`, `folge/delete` entfällt (527, 694-697, 1898); `serie/create` `typ` nur `normal`; Fehlercodes `ueberraschung_existiert`, `ueberraschung_immer` entfallen; `serie/auf_boxen`; `folge/verschieben` (110, 755-766) | **nein** (Feld und Codes entfallen; einziger Nutzer ist die eigene Seite, gleich mit eingespielt) |
| `reader-v1.md` | 447-449: Entsperren gilt als neues Auflegen | ja |
| Designs | `box-software.md` (Sitzungstabelle, Töne, Ring, CUJs), `spielen-waehrend-sync.md` Rev. 4 (Rückfall, S3, S5, 2 Minuten nur K3, R5 entfällt, E8, 7.4 mit P10), `auswahl-je-box.md` (Stufe `immer`, P4, `kein_platz`), `ha-oberflaeche.md` (Banner, Anlegen, Verschieben, Statuszeile) | – |
| Betrieb und Werkzeuge | `docs/timing.md:58`, `docs/betrieb/` (`mac-prototyp.md`, `toene-liste.md`, `pi-installation.md`, `auswahl-je-box.md`), `homeassistant/README.md`, `box/sounds/sprache/README.md`, `box/lautheit.json`, `box/tools/lautheit.py`, `box/tools/make_sprache.py`, `.gitignore`, Beispiel-Medien `box/medien-beispiel/ueberraschung/` | – |
| `docs/plan/` | Ü1 bis Ü7, P2 bis P10 (R2-16) | – |

Ü-0 (Haiku) sucht dazu jede weitere Fundstelle mit `grep -i berraschung` und legt die vollständige Liste vor.

### 7.1 P7-Stellen (bleiben nach dem Bau, Grundlage des Suchtests)

- Box `library`: Lesen von `typ = "ueberraschung"` wie `normal`.
- Box `auswahl`: Lesen des Grunds `immer` wie `tobie`.
- HA Lesen von `serie.json` (`media.py`) und die Prüfungen aus 6.2 (`eingang.py`, `neu_einsortieren.py`, `online.py`, `media.py:1603`): `ueberraschung` wie `normal`.
- Tests dieser Stellen.

## 8. Tests

- **Kern:** eine Tabelle „Zeile aus 5.2 (A1 bis S18) → Test“ im Testmodul; jede Zeile mit mindestens einem Test. Zusätzlich:
  - Invariantentest über zufällige Ereignisfolgen: Stillsein ⇒ `figur` gesetzt, keine Zeigerfelder, kein `medien_ziel`; nie `Abspielen` einer fremden Serie;
    nie Fehlerton aus Auflegen oder Warten-Ende; nie `Abspielen` ohne Auflegen oder Tastendruck, wenn `selbststart_erlaubt` falsch ist.
  - Nach außen: `ZustandMelden.sitzung` ist nie ein neuer Wert; `still` gesetzt genau im Stillsein.
  - Kein `ZeigerSpeichern` für einen vorigen Tobie (OB9). Ton `fehlt` einmal je Auflegen über mehrere gescheiterte Läufe und mehrere `BibliothekGeladen` (P9).
    K3-Frist ab Wechsel der Art, nicht neu gesetzt durch weitere `laeuft`. Netz am Anfang ohne jede Datei (R2-4).
  - Neustart-Schutz: Dienst-Neustart mit liegendem Tobie, Konfiguration 10 s später, Zuordnung und Hörspiel da → spielt nicht. Dasselbe für Start durch
    Strom (R2-2). Neustart, Zuordnung kommt während er liegt → kein Start (Ü6).
  - S4-Warten endet nie im Stillsein; der Zeiger bleibt (R2-3).
  - Nur Lesezeichen fehlt unter „stumm“, nach Neustart oder bei `StummBeginnt` im Warten: nächste Folge still gesetzt, nie Stillsein, nie Ton `fehlt` (A10a, W10).
  - Hauptknopf im Stillsein nach Neustart löscht `kein_selbststart`; kommt das Hörspiel danach, startet es (S12).
  - Konfiguration zuerst ohne Zuordnung → Ansage sofort, nicht nach 15 s (R2-5).
- **Ring:** `still` blau pulsierend, gedämpft, Vorrang (über Pause, unter `laedt` und „stumm“), Leerlauf mit liegendem Tobie, unter „stumm“ kein Pulsieren.
- **`app`** mit echter `ZielVermittlung`: offenes Ziel überlebt `regel`, `offline`, `zu_frueh` (07.12., Ü3-B9: `idle` hält die Ablehnung in `abgelehnt` fest,
  `app` merkt das Ziel vor; Abheben oder ein anderer Tobie löscht es, `tobie_weg`); Stillsein → Ziel-Phase → Warten mit Ton `holen` beim Beginn → Start ohne zweiten Ton (CUJ).
- **Ton `holen` einmal je Warten (07.12., Ü3-B10):** Stillsein → `ZielHolen(laeuft)`: Ton beim Beginn, Start ohne Ton. Sperrt die 10-s-Grenze den Ton beim
  Beginn, kommt er beim Start. Nach dem Ton ist `aus_still` aus.
- **Bibliothek, Auswahl:** `typ = "ueberraschung"` wie `normal`; Grund `immer` wie `tobie`.
- **HA:** Auswahl ohne `immer`; leere Rechnung; `serie/create` nur `normal`; alte `ueberraschung`-Serie wird von den Prüfungen in 6.2 nicht abgelehnt;
  Statuszeile (jsdom); keine Überraschungs-Sonderfälle in der Seite.
- **Suchtest:** `ueberraschung` kommt in `box/src` und `homeassistant/custom_components` nur noch an den Stellen aus 7.1 vor.
- **CUJ:** neuer Tobie: auflegen, zuordnen, während er liegt: Ansage, Pulsieren, dann Hörspiel (ggf. Warten). Hörspiel fehlt offline: Ansage `fehlt`, Pulsieren;
  Netz zurück: Ziel-Phase, Ton `holen` und Komet beim Beginn des Holens, Start ohne zweiten Ton (07.12., Ü3-B10).

## 9. Risiken und offene Punkte

- **R1 Langes Warten über das Relais:** Ohne 2-Minuten-Grenze kann ein Kind minutenlang den Kometen sehen. Gewollt (Ü2); das Netz (10 min ohne Fortschritt) beendet es.
- **R2 Stillsein bis zum Abschalten:** Die Box schaltet im Leerlauf ab; „startet von selbst“ gilt nur, solange sie an ist.
- **R3 Reihenfolge:** HA vor einer Box im Einsatz entzieht dieser Box die Überraschung (Fehlerton bei unbekannten Tobies). Darum P7 als Pflicht.
- **R4 Abnahme W1:** Die Schritte zum Rückfall (W1-4 Schritte 4 und 5) prüfen wir nach diesem Bau neu.
- **R5 Vormerkung „nächster neuer Tobie“:** erst „kenne ich noch nicht“, Sekunden später das Hörspiel. Bleibt (OH14).
- **R6 Selbststart unter Gute Nacht** (Ü7): Ein Hörspiel kann am Abend leise von selbst starten, wenn es während Gute Nacht ankommt. Gewollt.
- **R7 Bibliothek langsamer als 15 s** (D4): Die Box sagt kurz „noch nicht auf der Box“, obwohl das Hörspiel da ist; mit `BibliothekGeladen` startet es von selbst (S9). Selten, hingenommen.

## 10. Arbeitspakete (Vorschlag)

- **Ü-0 Verträge** (nach Freigabe durch Tobias): Haiku je Datei, PL prüft; vollständige Fundstellen-Liste; Entscheidungen in `docs/plan/`.
- **Ü-1 Box** (Sonnet): Sitzung, Töne, Ring, Bibliothek, Auswahl, Prüfung, Status.
- **Ü-2 HA** (Sonnet): Auswahl, Medien, Dienste, Oberfläche, Statuszeile, Übersetzungen; `tobibox-panel.js` prüfen.
- **Ü-3 Abnahme** am Pi mit Tobias, zusammen mit dem Rest von W1-4: zuerst Box (Ü-1 eingespielt), dann HA (Ü-2), dann Checkliste 6.4.

Reihenfolge: Ü-0, dann Ü-1, Box einspielen und prüfen, dann Ü-2, HA einspielen, gleich danach 6.4.
