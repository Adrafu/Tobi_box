# Lücke ohne Netz: Concepts Brief (Brainstorm)

Stand 09.12. · Status: **Brainstorm: Grundentscheidungen von Tobias (09.12.), Einzelheiten offen** · EGM-Schritt 1

## Anlass

Abnahme P1-A von Start mit Polster, Schritt 7 (`docs/egm/start-polster/abnahme_p1a.md`, 09.12., Box 1, Hotspot):

- **P1A-B2:** Folgen-Tobie „Die drei !!! – Das rote Phantom“, nur Track 1 auf der Box, Hotspot aus (Ziel-Ende `netz_weg`). Wiederaufgelegt, spielt sofort (richtig).
  Am Ende des Tracks endet die Sitzung wie an einem Folgenende (`beendet`, Pause `folgenende`). Das Lesezeichen springt von Track 0 bei 437 s auf
  Track 0 bei 0 s. Als das Netz zurückkam, holte der Sync das Ziel, die Box spielte aber nicht weiter, obwohl der Tobie lag.
  Bei einem Serien-Tobie ginge sie in die nächste Folge; der Rest der Folge wäre übersprungen.
- **P1A-B3:** HA „Geräte“ zeigte dabei „Box 1 ist bereit. Es liegt kein Tobie auf.“, obwohl der Tobie lag.

## Was feststeht (aus dem Bestand)

- `docs/designs/spielen-waehrend-sync.md` (W1, Rev. 6) 7.2, Zeile „`beendet` + Warten (W1-S4) … `ZielHolen(ende)` und Track fehlt weiter, oder 10 min ohne neue Datei“:
  Warten beenden; zuerst die übrigen vorhandenen Tracks derselben Folge, **sonst wie heutiges Folgenende** (nächste vorhandene Folge, sonst `beendet`).
  Code: `box/src/tobibox/session.py` `_folge_zu_ende`, Zweig `teil` ohne `holt` fällt auf das normale Folgenende durch (Zeiger Folge-Tobie Track 0, Serien-Tobie nächste Folge).
- `docs/designs/ohne-ueberraschung.md`: fehlt ein Hörspiel beim Auflegen, sagt die Box es an, wird still (Ring blau pulsierend) und startet von selbst, wenn es spielbar wird (`fehlt`).
- `docs/designs/ha-oberflaeche.md` 5.1.1: ein Satz „… ist bereit. Es liegt kein Tobie auf.“ für `leer`, `beendet`, `gehalten`, `unbekannt`. Der Status in
  `docs/protocol/mqtt-v1.md` meldet nur im Stillsein (`still`), dass ein Tobie liegt.

## Entscheidungen von Tobias (09.12.)

- **L1 Still warten, dann weiter:** Fehlt mitten in einer Folge der nächste Track und wird gerade nicht geholt (ohne Netz, Ziel-Ende), wartet die Box still
  wie beim fehlenden Tobie in „Ohne Überraschung“. Das Lesezeichen bleibt am fehlenden Track. Kommen Netz und Track, spielt sie von selbst weiter, solange der Tobie liegt.
- **L2 Auch an der Folge:** Bei einem Serien-Tobie gilt das auch, wenn die ganze nächste Folge fehlt. Die Box überspringt nie eine Folge, nur weil sie noch fehlt.
- **L3 Box meldet „Tobie liegt“:** neues optionales Status-Feld in `mqtt-v1` (Vertragsänderung, Grundsatz zugestimmt). HA sagt dann zum Beispiel
  „Box 1 ist fertig mit „Serie“. Der Tobie liegt noch.“ statt „Es liegt kein Tobie auf.“

## Offene Fragen für den Entwurf

- **Q1 Ansage und Ring:** Welche Ansage beim Übergang ins stille Warten mitten in der Folge (die von „Ohne Überraschung“ passt nicht wörtlich)? Ring wie Stillsein `fehlt`?
- **Q2 Was nie kommt:** Track oder Folge nicht auf dem NAS, nicht in der Auswahl oder weggelassen (kein Platz). Dann wartet die Box vergeblich. Unterscheiden, oder wie heute weiter?
- **Q3 Dauer:** Wie lange wartet die Box still? Bis zum Abheben, bis zum Ausschalten durch `idle`, oder eine Frist?
- **Q4 Mit Netz, aber ohne Holen:** Gilt L1 auch, wenn das Netz da ist, das Holen aber vorbei ist (z. B. Sync-Fehler, 10 min ohne neue Datei)?
- **Q5 Feld und Sätze:** Name und Inhalt des Feldes (L3), Sätze in HA für `beendet`, `gehalten`, `unbekannt` mit und ohne Tobie; ältere HA ignoriert das Feld.

## Weiter

Fakten im Code sammeln (Agent), dann Entwurf `design_draft.md`, dann Goldfische (Box und HA).
