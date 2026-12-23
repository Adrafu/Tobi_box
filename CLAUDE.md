# Tobi Box — Arbeitsregeln

Zwei baugleiche, mobile NFC-Audioboxen (Raspberry Pi 3A+, eigene
Box-Software auf MPD, PN5180 an ESP32-S3). Projektplan und Stand: `docs/plan/`.

## Rollen

- **Projektleiter / Koordinator (Haupt-Session, „Elefant“):** behält den
  Überblick, führt Entscheidungen und Design-Dokumente, schreibt **keinen Code**.
- **Umsetzung:** jeder Code wird an Agents vergeben, immer mit dem
  **billigsten passenden Modell**:
  - Haiku: Recherche, Zusammenfassen, Boilerplate, einfache Tests, Doku-Abgleich
  - Sonnet: Firmware, Plugin-Logik, Tests mit Hardware-Bezug, Code-Reviews
  - Opus: nur, wenn Sonnet nachweislich nicht reicht
- **Tobias:** entscheidet Trade-offs, testet an der echten Hardware.

## Vorgehen: Elephant-Goldfish-Model (Google, EGM)

1. Brainstorm: offene Rückfragen, bis Problem und Grenzen klar sind →
   `docs/egm/<thema>/concepts_brief.md`
2. Draft: Design-Dokument abschnittsweise → `docs/egm/<thema>/design_draft.md`
3. Review durch **Goldfische**: frische Agents ohne Gesprächsverlauf, sie
   sehen nur das Dokument und die darin referenzierten Dateien → Report im
   selben Ordner
4. Resolve: Befunde mit Tobias durchgehen, Entscheidungen festhalten
5. Erst dann Umsetzung durch Agents, angenommene Designs nach `docs/designs/`

EGM artifact directory: docs/egm

## Aktueller Stand

Was offen ist, steht nur in `docs/plan/backlog.md` (Kanban, seit 10.12.). Diese Liste zeigt den Stand, nicht das Offene.

- Angenommenes Design der Box-Software: `docs/designs/box-software.md`
  (Entstehung und Reviews: `docs/egm/software-prototyp/`).
- Angenommenes Design der HA-Oberfläche: `docs/designs/ha-oberflaeche.md`
  (Entstehung, Prototyp und Reviews: `docs/egm/ha-ui/`). Bau ab Paket A0.
- Angenommenes Design Stufe B „Gehört“: `docs/designs/gehoert.md` (Entstehung und Reviews:
  `docs/egm/stufe-b/`). Bau ab B2a.
- Angenommenes Design Online-Suche (Cover und Angaben): `docs/designs/online-suche.md` (Entstehung und Reviews:
  `docs/egm/online-suche/`). Gebaut und abgenommen (OS5, 22.11.), Rev. 2.8; eingespielt. Einspielen künftig über das HA-Terminal direkt von GitHub, nicht per Upload vom Mac.
- Angenommenes Design Altersfilter der Bibliothek: `docs/designs/altersfilter.md` (Entstehung und Reviews:
  `docs/egm/altersfilter/`). Gebaut und abgenommen (AF3, 23.11.); eingespielt (93f0c02).
- Angenommenes Design Auswahl je Box (was vom NAS auf die Boxen kommt): `docs/designs/auswahl-je-box.md` (Entstehung und Reviews:
  `docs/egm/auswahl-je-box/`). Gebaut AW1 bis AW4 (b6e11fe), an Box 1 abgenommen (AW5, 04.12., `docs/egm/auswahl-je-box/abnahme_aw5.md`); B14 (Startzeit, Dauer-Speicher `var/dauern.json`) behoben (e0f07d5).
- Angenommenes Design Ladeschutz für den Akku (PiSugar hält am Strom bei etwa 80 %): `docs/designs/akku-ladeschutz.md` (Entstehung, Messungen und Reviews:
  `docs/egm/akku-grenze/`). Gebaut LS0 bis LS3 (94b450b), eingespielt (49c1bd8) und an Box 1 abgenommen (LS4, 03.12., `docs/egm/akku-grenze/abnahme_ls4.md`); offen M1 von unten und Box 2.
- Angenommenes Design Spielen während des Syncs (W1, Ziel zuerst holen, ab erstem Track spielen): `docs/designs/spielen-waehrend-sync.md` (Entstehung und Reviews:
  `docs/egm/spielen-waehrend-sync/`). Angenommen 04.12., gebaut W1-0 bis W1-3 (03aa868); Abgenommen mit Ü-3 (07.12.): `docs/egm/spielen-waehrend-sync/abnahme_w1.md`, `docs/egm/ohne-ueberraschung/abnahme_ue3.md`.
- Angenommenes Design Ohne Überraschung (Überraschungs-Serie entfällt, unbekannter oder fehlender Tobie: Ansage, dann still, Start von selbst): `docs/designs/ohne-ueberraschung.md` (Entstehung und Reviews:
  `docs/egm/ohne-ueberraschung/`). Angenommen 04.12., gebaut Ü-0 bis Ü-2 (0c2eef4); An Box 1 und in HA abgenommen (Ü-3, 07.12., `docs/egm/ohne-ueberraschung/abnahme_ue3.md`); HA eingespielt (af033ac), Überraschungs-Serie entfernt. Niedrige Befunde Ü3-B1, B2, B7, B11, B12 behoben (d14b3dd) und mit dem Stand von S3 eingespielt; die Idee Ü3-B8 wurde zum Design Schneller Start.
- Angenommenes Design Schneller Start bei langen Einzeldateien (HA baut eine Box-Kopie in Stücken unter `.box/`, Start über den Hotspot unter 30 s): `docs/designs/schneller-start.md` (Entstehung und Reviews:
  `docs/egm/schneller-start/`). Angenommen 07.12. (Rev. 3.2), F4 gemessen (Hotspot Fall A 4,6 s, Fall B 9,5 s), gebaut S0 bis S2 (S1 `1d60754`, S2 `92c6033`). Abnahme S3 an Box 1 läuft (`docs/egm/schneller-start/abnahme_s3.md`): Schritte 1 bis 3 bestanden; Befund S3-B1 (kein Original hat Lautheits-Tags, es gibt keinen `rsgain`-Lauf) → P57: HA baut sofort ohne Tags (`fe52c95`, eingespielt). Stand 09.12.: Schritte 1 bis 5 bestanden (zuhause 2,5 s, Hotspot 13,5 s); S3-B4 bis S3-B8 behoben und an Box 1 bestätigt (u. a. Schreibpuffer-Grenze, `nmcli` ohne Suchlauf); S3-B9 entschieden (still, keine Ansage, Tobias 10.12.); S3-B10 und S3-B11 löst Start mit Polster (Ordner-Kopien, stille Lücke, Polster), bestätigt über den Hotspot mit P4 Schritte 5 und 6 (10.12.). Schritt 6 (Fall B) bestanden 09.12. (8,3 s), Schritt 9 im Journal belegt (10.12.); offen Schritte 7 (Übergänge anhören) und 10 (Original ersetzen).
- Angenommenes Design Start mit Polster (stille Lücke 5 s, Start erst mit 45 s Polster, Box-Kopie auch für Ordner-Folgen mit einem Track ab 10 MB, Zeiger immer im Original): `docs/designs/start-polster.md` (Entstehung und Reviews:
  `docs/egm/start-polster/`). Angenommen 09.12. (Rev. 2), Verträge freigegeben; P0 und P1 gebaut (efb40b0, 9f9b71f, Ring d1c120e), Abnahme P1-A an Box 1 bestanden (09.12., `docs/egm/start-polster/abnahme_p1a.md`). P3 (Box Ordner-Kopie) gebaut 10.12. (3d89eb4), mit e11c822 auf Box 1 eingespielt. F3a gemessen (höchstens etwa 71 GB), Kontingent 500 GB (Tobias 10.12.); F3b (Bauzeit) wird beim ersten echten Bau in P4 gemessen. Drei P3-Vertragsklärungen freigegeben (d0e7936). P2 (HA Ordner-Kopie) gebaut (deed801, Code-Review behoben 66e63f5). N3-B2 „Folge fertig“ angenommen (Verträge eda0740), gebaut FF1 Box (af3cba4), FF2 HA (078b80f). Start mit Polster ist am 11.12. auf Box 1 eingespielt (Stand `511b192`, Testtag T0 bis T3, B-040 bis B-043); HA-Einspielung CP2-10/CR10 offen (B-049). Abnahme P4 mit FF3 offen (`docs/egm/start-polster/abnahme_p4.md`).
- Angenommenes Design Box-Update aus HA (Knopf in HA, Rückfall ohne Netz): `docs/designs/box-update.md` (Rev. 3, angenommen 10.12.; Entstehung und Reviews: `docs/egm/update/`). Gebaut U1 bis U3 (4539848, a28281b, ee593c5), Review-Befunde behoben (B-060 bis B-064). Abnahme U4 an Box 2 bestanden (12.12., `docs/egm/update/abnahme_u4.md`; Fix U4-B5 MPD-Prüfung, Marke `box-v0.2.1`); beide Boxen auf `box-v0.3.1` (Box 1 22.12., Box 2 23.12.), Update per Knopf an Box 1 noch offen (B-240).
- Angenommenes Design Lücke ohne Netz (aus P1A-B2 und P1A-B3: Box wartet an einer Lücke ohne Netz still und spielt von selbst weiter, Lesezeichen bleibt; Box meldet „Tobie liegt“): `docs/designs/luecke-ohne-netz.md` (Entstehung und Reviews: `docs/egm/luecke-ohne-netz/`). Angenommen 09.12. (Rev. 2), Verträge freigegeben; Gebaut N0 (001deeb), N1 HA (66d9974), N2 Box (f9d54c9); eingespielt (HA und Box 1, e11c822) und abgenommen (N3, 10.12., alle 11 Schritte, `docs/egm/luecke-ohne-netz/abnahme_n3.md`; dabei Lautheit Pegel-Test am Pi bestanden). N3-B2 („Folge fertig“, `docs/egm/folge-fertig/`) gebaut, eingespielt und bestätigt (FF3, 10.12.).
- Lautheitsangleich (`rsgain` auf dem NAS, Plan 7.2, AP 3.9 in Stufe 3b) war nie gebaut; Fakten, Entwurf und Bau laufen ab 07.12. in `docs/egm/lautheit/`; läuft auf dem NAS (alle Dateien auf Box 1 getaggt), Pegel-Test am Pi bestanden (10.12., N3 Schritt 11); D6 in `box-software.md` nachgetragen (10.12.: Custom-Modus, rsgain 3.8, Schleife statt cron, P57).
- Verträge (Stufe 0): `docs/protocol/`, `docs/data-model.md`. Agents ändern
  sie nicht eigenmächtig.

## Regeln

- **Backlog:** `docs/plan/backlog.md` (Kanban) ist die einzige Quelle für alles Offene (seit 10.12.). Regeln: `docs/plan/backlog-regeln.md`. Jede Änderung am Stand im selben Commit dort nachziehen.

- Das Tonie-Passwort wird **nie** committet. Firmware liest es aus
  `config.h` (gitignored), im Repo liegt nur `config.example.h`.
- Das Repo ist öffentlich: **keine echten Namen** der Kinder und der Partnerin, keine Passwörter, keine WLAN-Namen.
  In Dokumenten „die Partnerin“, „Box 1“/„Box 2“; im Prototyp Platzhalter. Echte Namen nur in HA (Einstellungen, Konten).
- Entscheidungen und Revisionsstand gehören in `docs/plan/`, nicht nur in den Chat.
- **Abnahmen und Tests mit Tobias** (am Mac, Breadboard, Pi) gehen wir **gemeinsam im Chat Schritt für
  Schritt** durch: ein Schritt mit Befehlen und dem, was er sehen oder hören soll; Tobias meldet das
  Ergebnis; erst dann der nächste Schritt. Keine ganze Liste zum Selbst-Abarbeiten schicken. Die
  Anleitungen in `docs/betrieb/` bleiben die Grundlage.
- Sprache der Dokumente: Deutsch, einfach und direkt.
- Begriff (Entscheidung F, 05.11.): Tonies und NFC-Karten zusammen heißen **Tobie** (Mehrzahl Tobies), in Dokumenten und Texten für Eltern. Im Code heißt ein Tobie aus historischen Gründen `figur`.
