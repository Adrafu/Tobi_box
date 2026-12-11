# Design: Ladesockel Tobi Box (USB-C-Stecker, hoher Kragen)

* **Autor:** Tobias (Projektleitung: Claude als „Elefant“)
* **Datum:** 2026-11-10
* **Stand:** **Rev. 6** (11.12.), Rev. 5 nach Review der Rev. 4
  (`review_rev4.md`) und Resolve H1–H5 (`resolve.md`), Rev. 6 nach der
  Hardware-Prüfung (`../hardware-pruefung/resolve.md`, `review.md`)
* **Grundlage:** `concepts_brief.md`, `resolve.md` (R3, R4, R7–R10, H1–H5),
  `software_folgen.md`, `hardware/ladesockel/` (Druckmuster),
  `docs/plan/stueckliste-und-psp.md` (Rev. 3.24), `docs/designs/box-software.md`,
  `docs/egm/ein-aus/design_draft.md`,
  `docs/egm/hardware-pruefung/resolve.md` (HW2 bis HW9, P-HW1, P-HW6)
* **Frühere Stände:** Rev. 1 bis 5 im Git-Verlauf dieser Datei
* **Nicht mehr gültig:** `einkaufsliste_muster.md` (Rev. 3, Magnet-Stecker;
  brauchbar nur die Zeile zum Netzteil), `einkaufsliste_buchse.md`
  (Breakout-Suche, überholt durch die Buchsen-Platine, Abschnitt 4.5)

Werte mit **(R)** sind Richtwerte. Das Druckmuster und Messungen am echten
Stecker legen sie fest. In eckigen Klammern steht der Review-Befund:
`[H1]` bis `[H15]` aus `review_rev4.md`, `[HP-H…]` aus
`../hardware-pruefung/review.md`.

### Rev. 6 (11.12.): was sich gegenüber Rev. 5 ändert

Nur angenommene Entscheidungen, nichts Neues. Quelle in Klammern.

| # | Änderung | Quelle |
|---|---|---|
| 1 | **Auflage:** Nur gerades Abheben. Der Sockel bekommt eine breite, feste Auflage, die das Kippen verhindert; der Stecker trägt nie das Hebelmoment. Neue Anforderung A13, Test T2 mit Kippen nach vorn und hinten (20/40/60 N). Wie die Auflage gebaut wird, ist offen (Abschnitt 4.4, 9) | HW4, P-HW6, HP-H3 |
| 2 | **Buchsen-Platine:** Die drei widersprüchlichen Fassungen der Buchse (Sink-Breakout, Einbaubuchse mit Litzen, austauschbares Modul) sind eine: eine eigene kleine Platine, **von innen mit Schulter** durch das Taschendach eingesetzt, bestellt mit der Träger-Platine (Abschnitt 4.5, Stückliste) | P-HW6, HW2, HP-H15 |
| 3 | **Stecktiefe** ist ein eigener Parameter mit Toleranz. T0 misst Kontakt (auch CC) und Abzugskraft bei voller Tiefe und bei 0 / 0,5 / 1,0 / 1,5 mm davor. Die Solltiefe folgt aus dem Ergebnis (Abschnitt 4.2, T0) | P-HW6, HP-H14 |
| 4 | **Widersprüche aus Rev. 5 bereinigt:** A1 und T1 verlangen bei 90°/270° nicht mehr „liegt stabil“, sondern „kippelt, Stecker bleibt frei“ (wie 4.2). Abschnitt 6 (120-s-Zähler, kein Sync über den Hotspot) ist durch einen Verweis auf das Ein/Aus-Design und `software_folgen.md` ersetzt. Plan-Stand Rev. 3.24 | P-HW6, HP-H26, S1–S11 |
| 5 | **Ladeeingang:** Entladewiderstand ~10 kΩ und TVS-Diode an der Buchse; Messung am Ladeeingang gehört in das Tor T1 der Hardware-Prüfung (Abschnitt 5) | P-HW1, HP-H2, HP-H20 |
| 6 | **Start durch Strom:** Ein liegender Tobie spielt beim Andocken aus Aus nicht (ändert S4 aus `software_folgen.md`); T5 angepasst | HW8 |
| 7 | **Akku am Sockel:** Ladegrenze ca. 80 % (Ladeschutz), Temperaturmessung im geschlossenen Gehäuse bleibt Pflicht (neuer Test T11) | HW6, HP-H12 |
| 8 | **Magnete:** Der Satz „keine Magnete in der Box“ gilt für den Sockel. Der Deckel bekommt einen Magneten für die Tonies, der Hall-Schalter entfällt; das betrifft den Sockel nicht | HW3 |

Offene Punkte ohne Entscheidung sind mit **„offen, Entscheidung Tobias“**
markiert und in Abschnitt 9 gesammelt.

---

## 1. Idee

Der Sockel ist eine Mulde. In ihrer Mitte steht ein länglicher, konischer
**Kragen**. In einem Schacht darin sitzt der USB-C-Stecker des
Netzteilkabels, seine Spitze 2 mm unter der Kragenkante. Die Box hat unten
eine passende **Tasche**. In der Tasche hängt ein kurzer **Zapfen**, und in
dem sitzt die einzige USB-C-Buchse der Box. Beim Abstellen führt der Kragen
die Tasche, der Zapfen taucht in den Schacht, und der Stecker steckt.
Unterwegs lädt die Box an derselben Buchse mit einem gewinkelten Kabel.

- **Kein Metall erreicht die Kontakte:** Sie liegen im Stecker, und der
  Stecker liegt im Schacht.
- **Keine Elektronik im Sockel, keine Magnete für den Sockel** (der Magnet im
  Deckel für die Tonies ist etwas anderes, HW3).

## 2. Entscheidungen, auf denen das aufbaut

| # | Inhalt |
|---|---|
| D1, D4, D6 | Kinder docken selbst an, zwei Einzelsockel, keine LED am Sockel |
| R3 | Zwei neue Markennetzteile (Raspberry Pi 15 W, 5,1 V/3 A, festes Kabel) |
| R4 | Tobias testet allein |
| R8 | Andocken weckt die Box kurz: Ton und LED-Ring zeigen Laden und Ladestand |
| R9 | USB-C-Stecker im Sockel |
| R10 | Eine USB-C-Buchse im Boden, auch für unterwegs. Kein Pololu #5398 |
| H1 | Abzugskraft messen, danach Gewicht oder Befestigung |
| H2 | Hoher Kragen statt Rippen (4a) |
| H4 | Offene Steckermündung akzeptiert wie bei jedem USB-C-Kabel |
| H5 | Buchse fest und robust eingebaut, nicht tauschbar |
| HW4 | Nur gerades Abheben, breite feste Auflage, Stecker trägt nie das Hebelmoment (11.11.) |
| HW6 | Ladegrenze ca. 80 %, Temperatur im geschlossenen Gehäuse messen (11.11.) |
| HW8 | Start durch Strom: liegender Tobie bleibt still (11.11.) |
| P-HW6 | Buchsen-Platine von innen mit Schulter, Stecktiefe als Parameter (11.11.) |

---

## 3. Anforderungen

| # | Anforderung | Herkunft |
|---|---|---|
| A1 | Box lädt bei 0° und 180°. Bei 90° und 270° liegt sie auf dem Kragen und **kippelt gewollt** (Abschnitt 4.2), der Stecker bleibt frei. | R9, H2, HP-H26 |
| A2 | Kragen und Mulde führen die Box ohne Zielen. Der Kragen führt ≥ 6 mm, bevor der Stecker die Buchse berührt. | D1 |
| A3 | Kind hebt die Box einhändig ab, der Sockel bleibt stehen. | H1 |
| A4 | Seitliches Hebeln an der steckenden Box stützen Kragen und Tasche ab, nicht der Stecker, auch beim Kippen nach vorn und hinten. | R9, HW4 |
| A5 | Unterwegs lädt die Box mit gewinkeltem Kabel in der Kabelrinne und steht dabei aufrecht. | R10 |
| A6 | Kein Metallteil in der Mulde erreicht die Kontakte. | G1 |
| A7 | Andocken weckt die Box kurz (Ablauf in Abschnitt 6). | R8 |
| A8 | Ladestrom am Sockel wie am Kabel (±10 %). | E7 |
| A9 | Keine Kleinteile, auch nicht nach einem Bruch. | Punkte 14–15, H15 |
| A10 | Flüssigkeit in der Mulde läuft ab. | M9 |
| A11 | Keine Anzeige am Sockel. | D6 |
| A12 | Das Netzteilkabel ist kurz geführt, keine lose Schlaufe im Kinderbereich. | H14 |
| A13 | Nur gerades Abheben ist vorgesehen. Eine breite, feste Auflage verhindert das Kippen der gesteckten Box; der Stecker trägt nie das Hebelmoment. | HW4, HP-H3 |

---

## 4. Mechanik

Das Koordinatensystem: x quer (links–rechts), y nach hinten, Höhen über dem
Mulden-Boden. Die lange Seite von Kragen und Tasche liegt in x.

### 4.1 Maße (R)

| Teil | Maß |
|---|---|
| Mulde | 124 × 124 mm innen, Wände 60°, 20 mm hoch, 2° Gefälle zur Rinne mit 4 Ablaufbohrungen |
| Kragen (fest mit der Mulde gedruckt) | unten 38 × 20, oben 32 × 14, 14 hoch |
| Schacht im Kragen | 14 × 8, Steckerspitze bei 12 (2 mm unter der Kante) |
| Tasche in der Box | Öffnung 39 × 21, oben 33 × 15, 14 tief |
| Buchsen-Zapfen in der Tasche | 13 × 7, darin die **Buchsen-Platine** (Abschnitt 4.5; Maße nach Messung der gekauften Buchse), Buchsenöffnung 5,5 mm über der Bodenfläche, ragt nicht über die Bodenfläche |
| Stecktiefe | **eigener Parameter mit Toleranz**, nicht mehr nur „Spitze 12 − Öffnung 5,5“. Rev. 5 rechnet 6,5 mm Stecklänge gegen 6,7 mm Metallschale (0,2 mm Luft) aus einer Kette von sieben gedruckten Maßen, bei ±0,2 mm je Maß also ±0,5 mm [HP-H14]. Solltiefe: **offen, Entscheidung Tobias** nach T0 |
| Kabelrinne in der Box | aus der Tasche gerade nach hinten bis zur Rückkante, 18 breit, 8 tief |

### 4.2 Was die Maße leisten

| Lage | Ergebnis |
|---|---|
| 0° / 180° | Tasche über Kragen, Zapfen im Schacht (±0,5 mm), Stecker steckt voll (Spitze 12 − Öffnung 5,5 = 6,5 mm Stecklänge, Nennwert; die Toleranz der Stecktiefe steht in 4.1) |
| Führung vor Kontakt | Kragenhöhe 14 − 6,5 = **7,5 mm** Führung, bevor der Stecker die Buchse berührt |
| 90° / 270° | Die Tasche passt nicht über den Kragen, die Box liegt auf ihm. Weil die Kabelrinne nach hinten läuft, trägt nur eine Auflage. **Die Box kippelt absichtlich** (bis ~12,8°, dann liegt sie auf dem Mulden-Boden), damit man merkt, dass sie falsch steht. Auch gekippt bleibt der Zapfen **~4,5 mm über der Steckerspitze** |
| Box auf dem Tisch | flacher Boden, Zapfen und Buchse liegen innen |

Das Druckmuster rechnet das mit Asserts nach (`hardware/ladesockel/`).

### 4.3 Stecker im Sockel [H6, H7]

- Das feste Kabel des Netzteils kommt von hinten in den Sockel. Der Stecker
  sitzt in einem **TPU-Halter** unter dem Schacht.
- Der Halter lässt **±0,5 mm seitlich** Spiel, damit der Zapfen den Stecker
  ausrichtet. **Axial liegt er auf einer festen Schulter.** Die Steckkraft
  von 5–20 N geht in den Sockel, nicht in den TPU.
- Der Kragen ist fest. Er nimmt die seitlichen Kräfte auf (A4).
- **Auflage (HW4, A13):** Die gesteckte Box liegt breit und fest auf, nicht nur
  mit dem Taschendach auf der Kragen-Oberkante (32 × 14 mm). Sonst wippt sie,
  und der Stecker wird zum Drehpunkt [HP-H3]. Die Kragenprobe mit Boxboden
  (T1, T2) zeigt, ob der Stecker beim Kippen nach vorn und hinten unbelastet
  bleibt. **Ausführung der Auflage** (zum Beispiel feste Anschläge am
  Mulden-Rand), Halter starr oder gelenkig und Druckrichtung des Kragens:
  **offen, Entscheidung Tobias**, nach dem Kippversuch. Die Rechnung für 90°/270°
  (Kippeln bis ~12,8°) darf sich durch die Auflage nicht ändern; das SCAD
  rechnet es nach.
- **Bruch:** Ein beschädigter Stecker wird mit dem Netzteil getauscht (~10 €).
  Ein Ersatz-Netzteil liegt bereit. Den Tausch macht Tobias, Werkzeug: Torx.

### 4.4 Sockel

- Außen ~155 × 155 mm, Höhe ~35 mm (R).
- **Halt (H1):** Zuerst die Abzugskraft des echten Steckers mit einer
  Federwaage messen (T0, dazu der Kontakt bei 0 / 0,5 / 1,0 / 1,5 mm vor dem
  Anschlag, Abschnitt 4.2).
  - Unter ~8 N reicht ~1 kg Stahl im Boden.
  - Darüber wird der Sockel mit Klebepads (3M Dual Lock) oder zwei
    Schrauben am Möbel befestigt.
  - Das Druckmuster hat beide Optionen.
- **Kabel (H14):** im Sockel mit Zugentlastung geklemmt. Hinten kommt es kurz
  heraus und läuft am Möbel entlang zur Steckdose. Überlänge wird im Sockel
  aufgewickelt. Elternhinweis: Steckdose außer Reichweite.
- Boden mit Torx verschraubt, eingeklebte TPU-Füße.
- **Akku (HW6):** Der Sockel hält die Box am Strom. Der Ladeschutz des PiSugar
  begrenzt auf ca. 80 % (setzt der Dienst bei jedem Start). Die Temperatur der
  Zelle beim Laden im geschlossenen Gehäuse misst T11.

### 4.5 Box-Boden

- Tasche, Zapfen und Kabelrinne wie in 4.1.
- **Buchsen-Platine (H5, P-HW6, HP-H15):** Eine eigene kleine Platine trägt
  die USB-C-Buchse, die zwei Widerstände 5,1 kΩ an CC1/CC2 und Lötflächen für
  die Litzen. Sie ist **breiter als der Buchsenraum** und wird **von innen**
  durch das Taschendach eingesetzt. Eine **Schulter** am Zapfen hält die
  Abzugskraft von 8 bis 20 N; der Kleber dichtet nur. Getauscht wird nur bei
  geöffneter Box. Die Platine kommt vom Hersteller bestückt, in dieselbe
  Bestellung wie die Träger-Platine (HW2). Das ersetzt das Sink-Breakout, die
  Einbaubuchse mit Litzen und das austauschbare Modul der Rev. 5.
  Platinenmaße, Buchsentyp, Wand- und Schulterstärke im Zapfen: **offen,
  Entscheidung Tobias**, nach T0 (Maße der gekauften Buchse). Das Zapfenmaß
  13 × 7 bleibt, bis die Maße feststehen.
- **Schutz am Ladeeingang (P-HW1):** Entladewiderstand ~10 kΩ und TVS-Diode (5 V)
  an der Buchse. Ob sie auf der Buchsen-Platine oder der Träger-Platine
  sitzen: **offen, Entscheidung Tobias**.
- Die Zuleitung läuft zum Ladeeingang des PiSugar (Lötpads oder
  USB-C-Eingang des PiSugar, am Muster festlegen) [H10], ≥ 3 cm von der
  NFC-Antenne entfernt.
- **Schmutz (H9):** Die Tasche zeigt nach unten, Krümel fallen eher heraus als
  hinein. Elternhinweis: Tasche und Schacht gelegentlich auspinseln.

### 4.6 Flüssigkeit

- Der Kragen steht 14 mm hoch. Der Mulden-Boden läuft zur Rinne ab.
- Wasser im Schacht oder im Stecker trocknet wie bei jedem USB-C-Kabel (H4).
- T7 prüft das, auch die Spannung am nassen Stecker.

---

## 5. Elektrik

```
 Steckdose          Sockel                               Box
 Netzteil 5,1 V/3 A ─ festes Kabel ─► Stecker im Schacht ═► Buchse im Zapfen ─► PiSugar 3 Plus
 (Raspberry Pi 15 W)                  (TPU-Halter)           (5,1 kΩ an CC)
                                                             unterwegs: gewinkeltes Kabel
```

- Im Sockel gibt es keine Elektronik.
- Das Netzteil schaltet bei USB-C erst ein, wenn es die 5,1 kΩ der Box sieht.
  Ob das Pi-Netzteil das tut, misst T0 (Spannung am freien Stecker, dazu die
  Leerlaufspannung, der PiSugar-Eingang nennt 4,5 bis 5,2 V [HP-H20]). Für die
  Entscheidung H4 ist das egal, für die Doku nicht.
- Rückspeisung: Ob an der Buchse bei Akkubetrieb Spannung liegt, misst T8 an
  der Box [H10]. Die Messung am Ladeeingang (Pad 8 im Akkubetrieb, Abklingen
  nach dem Abziehen, Leerlaufspannung, schwache Quellen 0,5 A und 1 A) gehört
  ins Tor T1 der Hardware-Prüfung (Messung 2 in `review.md`), weil sie
  `STROM_IN` entscheidet [P-HW1, HP-H2].
- Schutz: Entladewiderstand ~10 kΩ und TVS-Diode an der Buchse (Abschnitt 4.5).
- Akku: Ladegrenze ca. 80 % (HW6), Abschnitt 4.4.

---

## 6. Software (Verweis)

Die Software-Seite des Andockens steht nicht mehr hier, damit sie sich nicht
widerspricht. Maßgeblich sind:

- das Ein/Aus-Design `docs/egm/ein-aus/design_draft.md` (Z03, Z13, CUJ 25:
  Strom kommt, Andocken, Abziehen; mit Strom keine Abschaltfrist) und
  `docs/designs/box-software.md`,
- die Entscheidungen S1 bis S11 in `software_folgen.md`, Abschnitt 10. Der
  120-s-Zähler (S2) und „kein Sync über den Hotspot“ aus Rev. 5 gelten nicht
  mehr; Sync einmal je Andocken, auch über den Hotspot (S7, S8),
- **HW8 (11.11.):** Startet die Box, weil Strom kommt, bleibt sie still bereit,
  auch mit liegendem Tobie. Das ändert S4 („spielt wie bisher“) für den Start
  aus Aus am Sockel.

Was nur den Sockel betrifft und noch offen ist:

- **Falsch herum abgestellt [H12]:** Die Box lädt nicht und wacht nicht auf.
  Vorschlag, noch nicht entschieden: HA meldet abends, wenn eine Box nicht am
  Lader ist. **Offen, Entscheidung Tobias.**
- **Zuerst am Muster prüfen:** Gerät die Box am Sockel in eine Startschleife,
  wenn sie herunterfährt, während Strom anliegt? (T5)

---

## 7. Tests (Tobias, R4)

| # | Test | Bestanden, wenn |
|---|---|---|
| T0 | Vorab am echten Netzteil: Abzugskraft des Steckers (Federwaage), Spannung am freien Stecker, Leerlaufspannung, Maße von Stecker und Buchse. **Kontakt (auch CC) und Abzugskraft bei voller Stecktiefe und bei 0 / 0,5 / 1,0 / 1,5 mm davor** [P-HW6] | Werte notiert. Daraus folgen Gewicht oder Befestigung, die Solltiefe und die Maße im Druckmuster |
| T1 | Kragenprobe, dann Druckmuster: Box 50× abstellen, auch schräg (5–10°), verdreht (bis 15°), mit Versatz, aus 5–10 cm fallen lassen | Bei 0°/180° steckt sie jedes Mal ohne Kraft. Bei 90°/270° kippelt sie gewollt auf dem Kragen, die Spitze bleibt frei (Zapfen ≥ 3 mm über der Steckerspitze) |
| T2 | Hebeln: steckende Box seitlich mit 20, 40, 60 N kippen, in alle Richtungen, **besonders nach vorn und hinten** (Kragenprobe mit Boxboden, mit der Auflage aus 4.4). Danach bis zum Versagen an einem Muster | Bis 60 N nichts beschädigt, **der Stecker bleibt unbelastet** (HW4). Beim Versagen bricht zuerst der Stecker oder Halter im Sockel, nie die Buchse, und es entstehen keine Kleinteile (Prüfzylinder) [H13, H15] |
| T3 | Abheben einhändig, senkrecht und schräg; dynamisch (ruckartig) | Sockel bleibt stehen |
| T4 | Ladestrom Sockel gegen Kabel | ±10 % |
| T5 | Wecken (R8): Andocken bei Box aus, Box an, leerem Akku, Leise-Zeit; Herunterfahren am Sockel; mit liegendem Tobie | Rückmeldung nach Ein/Aus-Design (Abschnitt 6), liegender Tobie spielt beim Start durch Strom nicht (HW8), keine Startschleife |
| T6 | Münze, Löffel, Alufolie in der Mulde, dann Box abstellen; Draht und Nadel in den Schacht | Nichts wird warm. Die Box steckt nicht oder lädt normal |
| T7 | Wasser und Saft in die Mulde und den Schacht, trocknen lassen | Läuft ab, danach normaler Betrieb. Spannung am nassen Stecker notiert |
| T8 | Unterwegs: Winkelkabel in der Rinne, Zug mit 20 N in alle Richtungen, auch ruckartig; Box hängt kurz am Kabel. Spannung an der Buchse bei Akkubetrieb | Box steht, Buchse unbeschädigt. Keine Rückspeisung |
| T9 | 2000× stecken | Steckkraft und Kontakt unverändert, T3 danach wiederholen |
| T10 | Sturz der Box aus 1 m (PSP 4.3.2) | Buchse und Zapfen fest, nichts lose |
| T11 | Wärme (HW6): Zelle beim Laden von leer, Box geschlossen im Sockel, Pi in Bereit, zwei Stunden, Ladeschutz auf ca. 80 % [HP-H12, Messung 12] | Zelle unter 45 °C |

---

## 8. Stückliste (beide Sockel und Boxen, R)

| Teil | Stk | ca. € |
|---|---|---|
| Netzteil Raspberry Pi 15 W USB-C, festes Kabel | 2 (+1 Ersatz) | 20 (+10) |
| Buchsen-Platine (Buchse, 2 × 5,1 kΩ, Lötflächen), vom Hersteller bestückt, mit der Träger-Platine bestellt | 2 (+1) | **offen**, mit der Träger-Platine zu rechnen (Rev. 5: 9 für das Breakout) |
| Gewinkeltes USB-C-Kabel für unterwegs (Abgangsrichtung zur Rinne passend) | 2 | 10 |
| Stahl ~1 kg je Sockel **oder** 3M Dual Lock / Schrauben | — | 6 |
| PETG und TPU (Druck), Schrauben, Kleber | — | 12 |
| Federwaage 0–50 N für T0, T2, T3 (falls nicht vorhanden) | 1 | 8 |
| entfällt: Pogo-Pins (Stückliste 1.1, 5 € je Box) | — | −10 |
| entfällt: Neodym-Magnete (Stückliste 1.1, 4 € je Box) | — | −8 |
| entfällt: Pololu #5398 (7 € je Box), USB-C-Breakout + Pigtail (4 € je Box) | — | −22 |
| **Summe (Stand Rev. 5, mit Breakout)** | | **~25 (mit Ersatzteilen ~35)** |

Im Plan stehen 30 € (Stückliste 1.2). Die Summe ist mit der Buchsen-Platine neu zu rechnen (**offen**).

### 8.1 Abweichungen vom Plan (nach Annahme nachtragen)

| Stelle | Neu |
|---|---|
| Punkt 3, PSP 5.6.5, 8.2.4 | Andocken weckt kurz (R8, in 3.16 vermerkt) |
| Punkt 7, PSP 3.2.5, 3.6, 4.2.7 | eine Buchse im Boden, kein #5398, keine TPU-Lasche (R10, in 3.16 vermerkt) |
| Punkt 11, Abschnitt 1.4 | keine Reeds, kein Load-Switch |
| Punkt 13, PSP 4.7.1 | keine Magnete für den Sockel |
| Stückliste 1.1 | Pogo-Pins, Magnete, #5398, Breakout+Pigtail raus; Buchsen-Platine rein (Rev. 6, vorher Sink-Breakout) |
| Stückliste 1.2 | „Dual-Ladestation“ und „Load-Switch + Reed“ → zwei Sockel nach Rev. 6 |
| PSP 3.5.1–3.5.4 | Verpolschutz durch USB-C; Kontakte im Stecker; Münztest bleibt (T6) |
| PSP 3.5 neu | Messung T0, Kragenprobe und Druckmuster (T1, T2) |
| PSP 4.1 | Maßkonzept Box-Boden: Tasche 14 tief, Zapfen, Kabelrinne |
| PSP 4.3.2 | Sturztest prüft auch Buchse und Zapfen (T10) |
| PSP 4.4 | „Ladesockel (2×)“ |
| PSP 5.6.8 (neu) | Start am Lader, offen |

---

## 9. Offen

**Messungen und Arbeit (Reihenfolge der Hardware-Prüfung: Messungen 10, 11 und
12 vor dem Druck von Sockel und Boxboden):**

1. T0 messen (Abzugskraft, Kontakt bei 0 / 0,5 / 1,0 / 1,5 mm, Spannung am
   freien Stecker, Leerlaufspannung, Maße).
2. Kragenprobe mit Boxboden drucken (T1), dann Druckmuster und Hebeltest (T2).
3. Anschluss der Buchsen-Platine am PiSugar (Lötpads oder Eingang) am Muster
   festlegen.
4. Maße der echten Box (CAD) übernehmen: Tasche, Zapfen und Akku-Abstand.
5. Druckmuster (`druckmuster_fuehrung.scad`) auf Rev. 6 bringen: Parameter
   Stecktiefe, Buchsen-Platine mit Schulter, Auflage. Das ist Code und gehört
   in eine eigene Karte, nicht in diese Doku-Änderung.

**Offen, Entscheidung Tobias** (keine Entscheidung vorhanden):

- Ausführung der Auflage, Halter starr oder gelenkig, Druckrichtung des Kragens
  (4.4), nach dem Kippversuch.
- Solltiefe der Stecktiefe (4.1, 4.2), nach T0.
- Maße und Buchsentyp der Buchsen-Platine, Schulter (4.5), nach T0.
- Sitz von Entladewiderstand und TVS-Diode (4.5).
- Meldung „Box nicht am Lader“ in HA (Abschnitt 6).
- Kosten und Summe der Stückliste mit der Buchsen-Platine (Abschnitt 8).
- Annahme von Rev. 6 und Ablage nach `docs/designs/` (H26: erst danach).
